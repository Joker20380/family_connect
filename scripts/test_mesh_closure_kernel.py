"""Actual PID1 and authenticated PAM closure steps over three isolated host kernels."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import test_mesh_successor_kernel as substrate
from scripts import mesh_kernel_resources as resources


def closure_profile(root):
    present = [(root/'native'/name).is_file() for name in
        ('normal-api.pyz', 'maintenance-api.pyz', 'snapshot-api.pyz', 'mesh-core')]
    assert all(present) or not any(present), 'INCOMPLETE_NORMAL_RUNTIME'
    profile = resources.resource_profile(closure=True, normal_runtime=all(present))
    assert json.loads((root/'resource-profile.json').read_text()) == profile, 'RESOURCE_PROFILE_MISMATCH'
    assert json.loads((root/'host-resource-preflight.json').read_text())['resource_profile'] == profile, 'PREFLIGHT_PROFILE_MISMATCH'
    return profile


def sources():
    roots = ('control', 'scripts', 'tests/fixtures', 'messenger', 'device_identity', 'deploy/friends/restricted/maintenance')
    names = {path.relative_to(substrate.SOURCE).as_posix() for root in roots
             for path in (substrate.SOURCE/root).rglob('*.py') if not path.is_symlink()}
    names.update(json.loads((substrate.SOURCE/'deploy/friends/restricted/http-runtime-files.json').read_bytes()))
    names.update(('deploy/control-ha/sqlite-handoff-v2.json',
                  'deploy/friends/restricted/nl-control-state-contract.json',
                  'deploy/friends/restricted/ru-state-projection-v1.json',
                  'deploy/server-load/monitor.py'))
    names.update(path.relative_to(substrate.SOURCE).as_posix() for path in
                 (substrate.SOURCE/'deploy/friends/mesh-successor').iterdir() if path.is_file() and
                 (path.suffix == '.py' or path.suffix == '.in'))
    assert 20 < len(names) < 1500
    assert not {'control/__init__.py', 'scripts/__init__.py'} & names
    return tuple(sorted(names))


def timed_request(result, stage, guest, action, *, decision=None, **options):
    started = time.monotonic()
    timing = dict(stage=stage, host_started_at=time.time(), completed=False)
    if decision is not None:
        timing.update(decision_observed_at=decision['observed_at'], valid_until=decision['valid_until'],
            lease_clock='HOST_WALL_ESTIMATE_OF_SOURCE_DECISION',
            lease_remaining_start_seconds=decision['valid_until']-timing['host_started_at'])
    result.setdefault('stage_timings', []).append(timing)
    try:
        answer = guest.request(action, **options)
        timing['completed'] = True
        return answer
    finally:
        timing.update(duration_seconds=time.monotonic()-started, host_finished_at=time.time())
        if decision is not None:
            timing['lease_remaining_end_seconds'] = decision['valid_until']-timing['host_finished_at']


def inside(root):
    profile = closure_profile(root)
    normal = profile['experimental']
    guests = {}
    result = dict(result='FAIL', canonical_transfer='NOT_RUN', authority_transfer_permitted=False,
        production_writes=0, shared_kernel=False, shared_filesystem=False, resource_profile=profile)
    observer = resources.MemoryObserver(root) if normal else None
    def observe(stage):
        if observer is not None:
            result.setdefault('memory_observations', []).append(observer.observe(stage))
    started = time.monotonic()
    result['cpu_before'] = substrate.cpu_accounting()
    files = sources()
    result['sources'] = {name: hashlib.sha256((substrate.SOURCE/name).read_bytes()).hexdigest() for name in files}
    try:
        if normal:
            result['container_memory_limit'] = resources.container_limit_check(profile)
        kernel, initrd = substrate.prepare(root, files=files, agent='closure_agent.py', memory_observation=normal)
        assert all(hashlib.sha256((root/'rootfs/opt/fc-rpc-source'/name).read_bytes()).hexdigest() == checksum
                   for name, checksum in result['sources'].items()), 'INSTALLED_SOURCE_SNAPSHOT_CHANGED'
        networks = dict(RU=[('ru', 'listen=:23456', '52:54:00:87:00:02')],
            NL2=[('nl2', 'listen=:23457', '52:54:00:87:00:06')],
            NL1=[('ru', 'connect=127.0.0.1:23456', '52:54:00:87:00:01'),
                 ('nl2', 'connect=127.0.0.1:23457', '52:54:00:87:00:05')])
        initial = {}
        for role in substrate.ROLES:
            guests[role] = substrate.Guest(root, role, kernel, initrd, networks=networks[role],
                memory_mib=profile['guest_memory_mib'][role])
            assert guests[role].memory_mib == profile['guest_memory_mib'][role]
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
        if normal:
            identity = guests['RU'].request('paid-fixture')
            for role in ('NL1', 'NL2'):
                assert guests[role].request('paid-fixture', identity=identity) == identity
            result['gateway_staging'] = {}
            for role in ('NL1', 'NL2'):
                material = guests['RU'].request('gateway-material', role=role)
                staged = guests[role].request('prepare-gateway', material=material, _timeout=90)
                assert staged['result'] == 'ACTUAL_PHYSICAL_GATEWAY_STAGED'
                result['gateway_staging'][role] = staged
        plans = {}
        for role in ('NL2', 'NL1', 'RU'):
            chat_snapshot = guests['RU'].request('chat-snapshot') if role == 'NL1' else None
            plans[role] = guests[role].request('plan', common=common, reader=reader, peers=plans,
                                               chat_snapshot=chat_snapshot, _timeout=90)
        recipient = controller.request('prepare-capture')
        capture_policy = guests['RU'].request('prepare-source-capture', hosts=plans, recipient=recipient, _timeout=90)
        assert capture_policy['result'] == 'PHYSICAL_CAPTURE_RPC_PREPARED'
        result['held_native_processes'] = {role: dict(local=value['held_local'], pam=value['held_pam']) for role, value in plans.items()}
        http = int('http' in plans['RU']['proofs'])
        chat = int('chat' in plans['NL1']['proofs'])
        cohort = int('cohort' in plans['RU']['proofs'])
        connected = controller.request('connect', hosts=plans, _timeout=120)
        expected_steps = 21+2*http+5*chat+8*cohort
        if normal:
            assert connected == dict(preflight=None, sequence_steps=expected_steps, result='ROUTES_READY_PREFLIGHT_PENDING')
        else:
            assert connected['preflight'] == expected_steps
        result['capture_rpc_preflight'] = controller.request('prepare-capture-client', prepared=capture_policy, _timeout=90)
        assert result['capture_rpc_preflight']['result'] == 'PHYSICAL_CAPTURE_RPC_PREFLIGHT_PASS'
        if normal:
            successor_identity = controller.request('successor-identity')
            successor_hosts = {role: guest.request('prepare-successor', controller=successor_identity, _timeout=60)
                for role, guest in guests.items()}
            gateways = {}
            for role in ('NL1', 'NL2'):
                gateways[role] = guests[role].request('bind-gateway', _timeout=90)
                assert gateways[role]['result'] == 'ACTUAL_PHYSICAL_GATEWAY_PREPARED'
                guests[role].request('gateway-maintenance-key', public=successor_identity['maintenance'][role])
            receivers = controller.request('connect-successor', hosts=successor_hosts, gateways=gateways, _timeout=90)
            assert receivers['result'] == 'PHYSICAL_DISTRIBUTED_RECEIVERS_PREPARED'
            result['physical_maintenance_preflight'] = controller.request('maintenance-preflight', _timeout=90)
            load = controller.request('prepare-load')
            for guest in guests.values():
                guest.request('install-load', public=load['public'])
            controller.request('finish-load')
            result['normal_runtime_preflight'] = controller.request('prepare-normal-runtime', _timeout=90)
            assert result['normal_runtime_preflight']['result'] == 'ACTUAL_NORMAL_RUNTIME_STAGED_INACTIVE'
            result['canonical_preflight'] = controller.request('prepare-composition', _timeout=90)
            assert result['canonical_preflight']['result'] == 'CANONICAL_PHYSICAL_COMPOSITION_READY_NOT_CLOSED'
            assert set(result['canonical_preflight']['pid1_preflight']) == {'namespace', 'load'}
            assert result['canonical_preflight']['closure_steps'] == expected_steps
            assert result['canonical_preflight']['closure_preflight']['result'] == 'CLOSURE_SOURCE_GRAPH_VERIFIED_NOT_CLOSED'
        result['pending_input_preflight'] = controller.request('pending-input-preflight')
        assert len(timed_request(result, 'witness', controller, 'execute', phase='witness', _timeout=90)['answers']) == 3+chat+cohort
        assert len(timed_request(result, 'fence', controller, 'execute', phase='fence', _timeout=180)['answers']) == 9+2*chat+3*cohort
        payload = timed_request(result, 'payload', guests['RU'] if normal else controller, 'payload')
        decision = payload['paid']['decisions'][0]

        def measured(stage, guest, action, **options):
            return timed_request(result, stage, guest, action, decision=decision, **options)

        for role in ('RU', 'NL2', 'NL1'):
            measured('release-'+role, guests[role], 'release', payload=payload, _timeout=80)
        completed = measured('retire', controller, 'execute', phase='retire', _timeout=180)
        assert len(completed['answers']) == 6+http+chat
        result['retirement'] = completed
        assert len(measured('settle', controller, 'execute', phase='settle', _timeout=90)['answers']) == 3*cohort
        assert len(measured('attest', controller, 'execute', phase='attest', _timeout=120)['answers']) == 3+http+chat+cohort
        result['physical_domain_proofs'] = measured('deliver-proofs', controller, 'deliver-proofs', _timeout=60)
        result['independent_ru_proof_reads'] = measured('reader-proofs', guests['RU'], 'reader-proofs', hosts=plans, _timeout=90)
        expected = {role: value['sha256'] for role, value in result['physical_domain_proofs']['proofs'].items() if role != 'http'}
        assert result['independent_ru_proof_reads']['proofs'] == expected
        assert normal == ('normal_runtime_preflight' in result)
        result['capture_rpc'] = (measured('capture', controller, 'canonical', phase='capture', _timeout=150) if normal else
            measured('capture', controller, 'execute-capture', proofs=result['physical_domain_proofs'], _timeout=120))
        exported = measured('export-captured', guests['RU'], 'export-captured', recipient=recipient, _timeout=90)
        assert result['capture_rpc']['capture_sha256'] == exported['identity']['capture_sha256']
        if normal:
            measured('prepare-delivery', controller, 'prepare-delivery', exported=exported)
            result['capture_delivery'] = measured('delivery', controller, 'canonical', phase='continue', _timeout=150)
            assert result['capture_delivery']['result'] == 'TARGET_VERIFIED_INACTIVE'
            observe('before-admission-activation')
            result['admission'] = measured('admission', controller, 'canonical', phase='admit', _timeout=150)
            assert result['admission']['admission'] == 'SUCCESSOR_ACTIVATION_DISPATCHED'
            observe('after-publications-before-scheduled-renewal')
            result['scheduled_renewal'] = measured('scheduled-renewal', controller, 'normal-acceptance', phase='scheduled', _timeout=135)
            renewal = result['scheduled_renewal']['operation_id']
            result['gateway_renewal'] = {role: guests[role].request('normal-acceptance', phase='gateway', operation=renewal)
                for role in ('NL1', 'NL2')}
            assert len({value['crl_sha256'] for value in result['gateway_renewal'].values()}) == 1
            assert len({value['floor'] for value in result['gateway_renewal'].values()}) == 1
            material = controller.request('normal-acceptance', phase='api-material')
            result['existing_identity_api'] = guests['RU'].request('normal-acceptance', phase='existing-identity', material=material)
            result['canonical_transfer'] = 'ACTUAL_ADMISSION_API_SCHEDULED_RENEWAL_PASS'
        else:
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
        observe('before-reboot')
        for role in ('RU', 'NL2', 'NL1'):
            assert guests[role].request('reboot-preflight') == before[role]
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
        observe('completion-or-failure')
        result['flush'] = {}
        for guest in reversed(list(guests.values())):
            result['flush'][guest.role] = guest.flush_confirmed()
            guest.stop()
        result['guests_stopped'] = True
        if observer is not None:
            observer.stop()
        result['cpu_after'] = substrate.cpu_accounting()
        report = root/'result.json'
        report.write_text(json.dumps(result, sort_keys=True, indent=2)+'\n')
        os.chown(report, root.stat().st_uid, root.stat().st_gid)
        print(json.dumps({key: value for key, value in result.items() if key not in ('sources', 'retirement', 'held_native_processes')}, sort_keys=True), flush=True)


if __name__ == '__main__':
    substrate.main(inside_run=inside, entry_script=__file__)
