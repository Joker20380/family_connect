"""Actual PID1 and authenticated PAM closure steps over three isolated host kernels."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import test_mesh_successor_kernel as substrate


def sources():
    roots = ('control', 'scripts', 'tests/fixtures', 'messenger', 'device_identity', 'deploy/friends/restricted/maintenance')
    names = {path.relative_to(substrate.SOURCE).as_posix() for root in roots
             for path in (substrate.SOURCE/root).rglob('*.py') if not path.is_symlink()}
    names.update(json.loads((substrate.SOURCE/'deploy/friends/restricted/http-runtime-files.json').read_bytes()))
    names.update(('deploy/control-ha/sqlite-handoff-v2.json',
                  'deploy/friends/restricted/nl-control-state-contract.json',
                  'deploy/friends/restricted/ru-state-projection-v1.json'))
    assert 20 < len(names) < 1500
    assert not {'control/__init__.py', 'scripts/__init__.py'} & names
    return tuple(sorted(names))


def inside(root):
    guests = {}
    result = dict(result='FAIL', canonical_transfer='NOT_RUN', authority_transfer_permitted=False,
        production_writes=0, shared_kernel=False, shared_filesystem=False)
    started = time.monotonic()
    files = sources()
    result['sources'] = {name: hashlib.sha256((substrate.SOURCE/name).read_bytes()).hexdigest() for name in files}
    try:
        kernel, initrd = substrate.prepare(root, files=files, agent='closure_agent.py')
        assert all(hashlib.sha256((root/'rootfs/opt/fc-rpc-source'/name).read_bytes()).hexdigest() == checksum
                   for name, checksum in result['sources'].items()), 'INSTALLED_SOURCE_SNAPSHOT_CHANGED'
        networks = dict(RU=[('ru', 'listen=:23456', '52:54:00:87:00:02')],
            NL2=[('nl2', 'listen=:23457', '52:54:00:87:00:06')],
            NL1=[('ru', 'connect=127.0.0.1:23456', '52:54:00:87:00:01'),
                 ('nl2', 'connect=127.0.0.1:23457', '52:54:00:87:00:05')])
        initial = {}
        for role in substrate.ROLES:
            guests[role] = substrate.Guest(root, role, kernel, initrd, networks=networks[role])
            initial[role] = guests[role].ready()
        assert len({value['identity']['machine_id'] for value in initial.values()}) == 3
        assert len({value['boot_id'] for value in initial.values()}) == 3
        controller = guests['NL1']
        hosts = {role: guest.request('setup', controller=initial['NL1']['identity']) for role, guest in guests.items()}
        reader = guests['RU'].request('prepare-reader')
        controller.request('hold', hosts=hosts)
        participants = {role: dict(machine_id=value['identity']['machine_id'], boot_id=value['boot_id'])
            for role, value in initial.items()}
        common = dict(operation='isolated-physical-closure-'+os.urandom(8).hex(),
            manifest_sha256=hashlib.sha256(b'isolated-physical-closure-capture-delivery-inactive-apply').hexdigest(),
            expires_at=int(time.time())+550, participants=participants,
            retirement_sha256=hashlib.sha256((substrate.SOURCE/'scripts/mesh_http_retirement.py').read_bytes()).hexdigest())
        result['operation'] = common['operation']
        result['state_preflight'] = guests['RU'].request('state-preflight', common=common,
            recipient=initial['NL1']['identity'], _timeout=60)
        plans = {}
        for role in ('NL1', 'NL2', 'RU'):
            plans[role] = guests[role].request('plan', common=common, reader=reader, peers=plans, _timeout=90)
        recipient = controller.request('prepare-capture')
        capture_policy = guests['RU'].request('prepare-source-capture', hosts=plans, recipient=recipient, _timeout=90)
        assert capture_policy['result'] == 'PHYSICAL_CAPTURE_RPC_PREPARED'
        result['held_native_processes'] = {role: dict(local=value['held_local'], pam=value['held_pam']) for role, value in plans.items()}
        http = int('http' in plans['RU']['proofs'])
        chat = int('chat' in plans['NL1']['proofs'])
        cohort = int('cohort' in plans['RU']['proofs'])
        assert controller.request('connect', hosts=plans, _timeout=120)['preflight'] == 21+2*http+5*chat+8*cohort
        result['capture_rpc_preflight'] = controller.request('prepare-capture-client', prepared=capture_policy, _timeout=90)
        assert result['capture_rpc_preflight']['result'] == 'PHYSICAL_CAPTURE_RPC_PREFLIGHT_PASS'
        assert len(controller.request('execute', phase='witness', _timeout=90)['answers']) == 3+chat+cohort
        assert len(controller.request('execute', phase='fence', _timeout=180)['answers']) == 9+2*chat+3*cohort
        payload = controller.request('payload')
        for role in ('RU', 'NL2', 'NL1'):
            guests[role].request('release', payload=payload, _timeout=80)
        completed = controller.request('execute', phase='retire', _timeout=180)
        assert len(completed['answers']) == 6+http+chat
        result['retirement'] = completed
        assert len(controller.request('execute', phase='settle', _timeout=90)['answers']) == 3*cohort
        assert len(controller.request('execute', phase='attest', _timeout=120)['answers']) == 3+http+chat+cohort
        result['physical_domain_proofs'] = controller.request('deliver-proofs', _timeout=60)
        result['independent_ru_proof_reads'] = guests['RU'].request('reader-proofs', hosts=plans, _timeout=90)
        expected = {role: value['sha256'] for role, value in result['physical_domain_proofs']['proofs'].items() if role != 'http'}
        assert result['independent_ru_proof_reads']['proofs'] == expected
        result['capture_rpc'] = controller.request('execute-capture', proofs=result['physical_domain_proofs'], _timeout=120)
        exported = guests['RU'].request('export-captured', recipient=recipient, _timeout=90)
        assert result['capture_rpc']['capture_sha256'] == exported['identity']['capture_sha256']
        result['capture_delivery'] = controller.request('receive-state', exported=exported, _timeout=150)
        assert result['capture_delivery']['result'] == 'PHYSICAL_CAPTURE_DELIVERY_APPLY_PASS'
        result['canonical_transfer'] = 'CAPTURE_DELIVERY_APPLY_PASS_ADMISSION_NOT_RUN'
        before = {role: guest.request('inspect') for role, guest in guests.items()}
        result['before_reboot'] = before
        result['after_reboot'] = {}
        result['real_local_and_pam_retirement'] = 'PASS'
        result['lost_response'] = controller.request('lose-response')
        replay = controller.request('execute', phase='retire', _timeout=60)
        assert replay == completed
        result['response_loss_readback_no_reexecution'] = 'PASS'
        for role in ('RU', 'NL2', 'NL1'):
            after = guests[role].reset()
            assert after['identity'] == initial[role]['identity'] and after['boot_id'] != initial[role]['boot_id']
            readback = guests[role].request('inspect')
            expected = dict(before[role], old_lease_boot_fenced=True,
                native=dict(before[role]['native'], engine_peers=0))
            assert readback == expected
            result['after_reboot'][role] = readback
        result['permanent_old_writer_fences_after_reboot'] = 'PASS'
        result['old_paid_leases_fail_closed_after_reboot'] = 'PASS'
        result.update(result='PHYSICAL_NATIVE_CLOSURE_PROOFS_PASS', elapsed_seconds=round(time.monotonic()-started, 3))
    finally:
        for guest in reversed(list(guests.values())):
            try:
                guest.request('flush', _timeout=3)
            except (OSError, ValueError, AssertionError):
                guest.disconnect()
            guest.stop()
        result['guests_stopped'] = True
        report = root/'result.json'
        report.write_text(json.dumps(result, sort_keys=True, indent=2)+'\n')
        os.chown(report, root.stat().st_uid, root.stat().st_gid)
        print(json.dumps({key: value for key, value in result.items() if key not in ('sources', 'retirement', 'held_native_processes')}, sort_keys=True), flush=True)


if __name__ == '__main__':
    substrate.main(inside_run=inside, entry_script=__file__)
