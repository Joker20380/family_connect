"""Three private KVM kernels: host admission, real PID1 boot fences and restricted RPC.

This boundary qualification does not replace canonical full-state transfer acceptance.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.test_mesh_host_rpc_kernel import Guest, command
from scripts.mesh_whole_state import RECEIVERS
from control.capture_mailbox import IMPORTS, NATIVE
from scripts import mesh_kernel_resources as resources

SOURCE = Path(__file__).resolve().parents[1]
FILES = ('control/capture_gate.py', 'control/capture_receiver.py', 'control/capture_mailbox.py',
    'control/mesh_host_rpc.py', 'scripts/mesh_http_retirement.py', 'scripts/mesh_whole_state.py',
    'scripts/mesh_state_projection.py', 'scripts/mesh_successor_receiver.py', 'scripts/mesh_successor_host.py',
    'scripts/mesh_host_rpc.py', 'scripts/mesh_rpc_outbound.py', 'scripts/mesh_runtime_history.py',
    'tests/fixtures/mesh_host_rpc/successor_agent.py')
ROLES = ('RU', 'NL2', 'NL1')
ENGINES = dict(awg='906d6795af1dd4adee7b11bf1e7fa133d4795c8a8d6e2099b34a026f810a3278',
    **{'amneziawg-go': 'e7f00e47d6df853ade5dcd2fe79240f01ff897d75088c768316a444c27c87e0f'},
    xray='4f7a4436f86798bbb5c875014e352021a1673710a45e170ccc507c5f59341940')


def host_capacity(profile=None):
    profile = resources.validate_profile(resources.resource_profile() if profile is None else profile)
    available_cpus = len(os.sched_getaffinity(0))
    load = os.getloadavg()[0]
    memory = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    available_memory = int(memory['MemAvailable'].split()[0]) * 1024
    assert available_cpus >= 6 and math.isfinite(load) and 0 <= load <= available_cpus / 2, 'ISOLATED_CPU_HEADROOM'
    required_memory = 6 * 1024**3 + (profile['container_memory_mib']-2400)*resources.MIB
    cgroup_available = resources.parent_memory_headroom()
    assert available_memory >= required_memory, 'ISOLATED_MEMORY_HEADROOM'
    assert cgroup_available == resources.UNKNOWN or cgroup_available >= required_memory, 'ISOLATED_CGROUP_MEMORY_HEADROOM'
    return dict(cpus=3, guest_cpus=1, guests=3, available_cpus=available_cpus,
                load_average=load, available_memory=available_memory, required_memory=required_memory,
                cgroup_available_memory=cgroup_available, resource_profile=profile,
                memory_limit=str(profile['container_memory_mib'])+'m', pids_limit=160)


def cpu_accounting():
    try:
        root = Path('/sys/fs/cgroup')
        return dict(quota=(root/'cpu.max').read_text().strip(),
                    statistics={name: int(value) for name, value in
                                (line.split() for line in (root/'cpu.stat').read_text().splitlines())})
    except (OSError, ValueError) as error:
        return dict(result='ACCOUNTING_UNAVAILABLE', error_type=type(error).__name__)


def extract(archive, member, output, checksum):
    with tarfile.open(archive, 'r:*') as source:
        entry = source.getmember(member)
        assert entry.isfile() and entry.size < 64*1024**2
        raw = source.extractfile(entry).read()
    assert hashlib.sha256(raw).hexdigest() == checksum, 'NATIVE_INPUT_HASH'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    output.chmod(0o600)


def prepare(root, *, files=FILES, agent='successor_agent.py', memory_observation=False):
    assert agent in ('successor_agent.py', 'closure_agent.py')
    assert len(files) == len(set(files)) and 0 < len(files) < 1500
    assert all(not Path(name).is_absolute() and '..' not in Path(name).parts and
        (SOURCE/name).resolve() == SOURCE/name and (SOURCE/name).is_file() and
        (SOURCE/name).stat().st_size < 8*1024**2 for name in files)
    assert sum((SOURCE/name).stat().st_size for name in files) < 64*1024**2
    tree = root/'rootfs'
    tree.mkdir()
    command(['tar', '-xf', str(root/'rootfs.tar'), '-C', str(tree)], timeout=120)
    (tree/'.dockerenv').unlink(missing_ok=True)
    (tree/'var/lib/dbus/machine-id').unlink(missing_ok=True)
    (tree/'etc/fstab').write_text('/dev/vda / ext4 defaults 0 1\n')
    for name in files:
        target = tree/'opt/fc-rpc-source'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE/name, target)
        target.chmod(0o600)
    shutil.copytree(root/'native', tree/'opt/fc-native-input')
    for name in ENGINES:
        (tree/'opt/fc-native-input'/name).chmod(0o700)
    mailbox = tree/'opt/apps/family_connect/mailbox-pilot/app'
    for name, checksum in IMPORTS:
        destination = mailbox/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root/'native'/Path(name).name, destination)
    unit = tree/'etc/systemd/system/fc-kernel-fixture.service'
    unit.write_text('[Unit]\nAfter=local-fs.target fc-mesh-physical-qualify.service fc-mesh-physical-rpc-qualify.service\n[Service]\nType=simple\n'
        'ExecStart=/usr/bin/python3 -I -B /opt/fc-rpc-source/tests/fixtures/mesh_host_rpc/'+agent+'\n'
        'Restart=on-failure\nRestartSec=1\nUMask=0077\nStandardOutput=journal+console\n'
        'StandardError=journal+console\n[Install]\nWantedBy=multi-user.target\n')
    wants = tree/'etc/systemd/system/multi-user.target.wants'
    wants.mkdir(exist_ok=True)
    (wants/unit.name).symlink_to('../'+unit.name)
    if memory_observation:
        assert agent == 'closure_agent.py' and 'scripts/mesh_kernel_resources.py' in files
        sampler = tree/'etc/systemd/system/fc-kernel-memory.service'
        sampler.write_text('[Unit]\nAfter=local-fs.target\n[Service]\nType=simple\n'
            'ExecStart=/usr/bin/python3 -I -B /opt/fc-rpc-source/scripts/mesh_kernel_resources.py\n'
            'UMask=0077\nStandardOutput=journal+console\nStandardError=journal+console\n'
            '[Install]\nWantedBy=multi-user.target\n')
        (wants/sampler.name).symlink_to('../'+sampler.name)
    for role in ROLES:
        (tree/'etc/fc-fixture-role').write_text(role+'\n')
        (tree/'etc/hostname').write_text('fc-physical-'+role.lower()+'\n')
        with (root/(role+'.img')).open('wb') as output:
            output.truncate(2*1024**3)
        command(['mkfs.ext4', '-q', '-F', '-d', str(tree), str(root/(role+'.img'))], timeout=120)
    return next((tree/'boot').glob('vmlinuz-*')), next((tree/'boot').glob('initrd.img-*'))


def inside(root):
    guests = {}
    result = dict(result='FAIL', production_writes=0, shared_kernel=False, shared_filesystem=False,
        canonical_transfer='NOT_RUN', business_rpc='NOT_RUN', authority_transfer_permitted=False,
        admission_scope='BOUNDED_FIXTURE_SIGNER_NOT_CANONICAL_ADMISSION')
    started = time.monotonic()
    result['sources'] = {name: hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() for name in FILES}
    try:
        kernel, initrd = prepare(root)
        result['kernel_sha256'] = hashlib.sha256(kernel.read_bytes()).hexdigest()
        networks = dict(RU=[('ru', 'listen=:23456', '52:54:00:87:00:02')],
            NL2=[('nl2', 'listen=:23457', '52:54:00:87:00:06')],
            NL1=[('ru', 'connect=127.0.0.1:23456', '52:54:00:87:00:01'),
                 ('nl2', 'connect=127.0.0.1:23457', '52:54:00:87:00:05')])
        initial = {}
        for role in ROLES:
            guests[role] = Guest(root, role, kernel, initrd, networks=networks[role])
            initial[role] = guests[role].ready()
        (root/'initial-network.json').write_text(json.dumps({role: {name: value[name] for name in ('network', 'routes')}
            for role, value in initial.items()}, sort_keys=True)+'\n')
        assert len({value['identity']['machine_id'] for value in initial.values()}) == 3
        assert len({value['boot_id'] for value in initial.values()}) == 3
        assert all(value['pid1'] == 'systemd' for value in initial.values())
        result['initial_hosts'] = {role: {name: value[name] for name in ('boot_id', 'kernel', 'pid1')}
            | dict(machine_id=value['identity']['machine_id']) for role, value in initial.items()}
        issuer = dict(initial['NL1']['identity'], public=initial['NL1']['identity']['authority_public'])
        hosts = {role: guest.request('setup', _timeout=90, controller=issuer)
                 for role, guest in guests.items()}
        result['hardened_pid1_initial_qualification'] = 'PASS'
        controller = guests['NL1']
        controller.request('connect', hosts=hosts)
        active = controller.request('activate', _timeout=120)
        assert all(active[role]['result'] == 'ACTIVE' for role in ('RU', 'NL1'))
        assert active['NL2']['result'] == 'INJECT_AFTER_REAL_LOCAL_EFFECT'
        uncertain = guests['NL2'].request('crash-activation', envelope=active['NL2']['envelope'], _timeout=60)
        assert uncertain['state'] == 'EXECUTING' and uncertain['active']['result'] == 'ACTIVE'
        guests['NL2'].request('flush')
        rebooted = guests['NL2'].reset()
        blocked = guests['NL2'].request('pending')
        assert rebooted['boot_id'] != initial['NL2']['boot_id'] and blocked['state'] == 'EXECUTING'
        assert blocked['active']['boot_qualified'] and 'Result=exit-code' in blocked['unit']
        reconciled = controller.request('reconcile-activation', _timeout=90)
        assert reconciled['original_boot'] != reconciled['boot_id']
        assert reconciled['result'] == 'PROVEN_COMPLETED_WITHOUT_REEXECUTION'
        result['signed_restricted_admission_rpc'] = 'RU_NL1_PASS_NL2_SIGNED_LOCAL_CRASH_INJECTION'
        result['real_effect_sigkill_reboot_reconciliation_rpc'] = 'PASS'
        original = controller.request('readback')
        result['actual_rpc_history_rollover'] = controller.request('outbound-history', _timeout=120)
        for guest in guests.values():
            guest.request('native-setup', _timeout=90)
        controller.request('business', _timeout=120)
        controller.request('business', _timeout=120)
        for guest in guests.values():
            native = guest.request('native-state')
            assert native['peer_count'] == native['paid_records'] == native['engine_peers'] == 1
        result['business_rpc'] = 'REAL_NATIVE_REGISTRATION_PAID_ENFORCEMENT_IDEMPOTENT'
        for role in ROLES:
            assert guests[role].request('inspect')['old_writer_refused']
        for role in ('NL2', 'NL1', 'RU'):
            guest = guests[role]
            guest.request('flush')
            after = guest.reset()
            assert after['identity'] == initial[role]['identity'] and after['boot_id'] != initial[role]['boot_id']
            readback = guest.request('inspect')
            assert readback['observation']['boot_qualified'] and readback['observation']['result'] == 'ACTIVE'
            assert readback['observation']['certificate'] == original[role]['certificate']
            assert 'Result=success' in readback['unit'] and 'Result=success' in readback['rpc_unit']
            assert readback['old_writer_refused']
            current = controller.request('readback')
            assert all(current[name]['certificate'] == original[name]['certificate'] for name in ROLES)
            controller.request('business', _timeout=120)
            assert guest.request('native-state')['peer_count'] == 1
            result[role+'_kernel_reboot'] = 'PASS'
        controller.request('business', _timeout=120, revoke=True)
        for guest in guests.values():
            native = guest.request('native-state')
            assert native['engine_peers'] == 0 and native['peer_count'] == 1
            assert native['transport_states'] == {'1'*32: 'revoked'}
        result['native_revocation'] = 'PASS'
        result['automatic_local_rpc_requalification'] = 'PASS'
        result.update(result='PHYSICAL_RECEIVER_BOUNDARY_PASS', elapsed_seconds=round(time.monotonic()-started, 3))
    finally:
        for guest in reversed(list(guests.values())):
            try:
                network = guest.request('network', _timeout=3)
                (root/(guest.role+'-network.json')).write_text(json.dumps(network, sort_keys=True)+'\n')
                guest.request('flush', _timeout=3)
            except (OSError, ValueError, AssertionError):
                guest.disconnect()
            guest.stop()
        result['guests_stopped'] = True
        report = root/'result.json'
        report.write_text(json.dumps(result, sort_keys=True, indent=2)+'\n')
        os.chown(report, root.stat().st_uid, root.stat().st_gid)
        print(json.dumps(result, sort_keys=True), flush=True)


def run_container(root, name, profile, entry_script, output):
    return subprocess.run(['docker', 'run', '--name', name, '--rm', '--network', 'none',
        '--device', '/dev/kvm', *resources.docker_resources(profile), '--user', '0:0',
        '--entrypoint', 'python3', '-e', 'PYTHONDONTWRITEBYTECODE=1', '-v', str(SOURCE)+':/src:ro',
        '-v', str(root)+':/work', 'family-connect-qemu-check:local', '/src/scripts/'+Path(entry_script).name,
        '--inside', '--evidence', '/work'], stdout=output, stderr=subprocess.STDOUT, timeout=600)


def main(*, inside_run=inside, entry_script=__file__):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--nl-archive', type=Path)
    parser.add_argument('--ru-archive', type=Path)
    parser.add_argument('--authority-sources', type=Path)
    parser.add_argument('--authority-runtime', type=Path)
    parser.add_argument('--mailbox-code', type=Path)
    parser.add_argument('--mailbox-runtime', type=Path)
    parser.add_argument('--normal-api', type=Path)
    parser.add_argument('--maintenance-api', type=Path)
    parser.add_argument('--snapshot-api', type=Path)
    parser.add_argument('--mesh-core', type=Path)
    parser.add_argument('--inside', action='store_true')
    arguments = parser.parse_args()
    os.umask(0o077)
    root = arguments.evidence.resolve()
    if arguments.inside:
        inside_run(root)
        return
    assert Path('/dev/kvm').exists() and os.path.ismount('/mnt/data')
    assert root.is_relative_to(Path('/mnt/data/family-connect-work')) and shutil.disk_usage(root.parent).free > 12*1024**3
    assert arguments.nl_archive and arguments.ru_archive
    assert (arguments.authority_sources is None) == (arguments.authority_runtime is None)
    assert (arguments.mailbox_code is None) == (arguments.mailbox_runtime is None)
    normal_inputs = (('normal-api.pyz', arguments.normal_api,
        '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'),
        ('maintenance-api.pyz', arguments.maintenance_api,
        '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4'),
        ('snapshot-api.pyz', arguments.snapshot_api,
        '6dd51ead36a977abd4e6afee978d81df229ac767a6315bc4b2347328bde60c84'),
        ('mesh-core', arguments.mesh_core,
        '968216f5ddc5442229d667e07ce1a9bbd038a9574e0edd8709f396980d0c39ff'))
    assert all(path is None for name, path, checksum in normal_inputs) or all(path is not None for name, path, checksum in normal_inputs)
    profile = resources.resource_profile(closure=Path(entry_script).name == 'test_mesh_closure_kernel.py',
        normal_runtime=all(path is not None for name, path, checksum in normal_inputs))
    capacity = host_capacity(profile)
    root.mkdir(mode=0o700, exist_ok=False)
    (root/'host-resource-preflight.json').write_text(json.dumps(capacity, sort_keys=True)+'\n')
    (root/'resource-profile.json').write_text(json.dumps(profile, sort_keys=True)+'\n')
    for role, hashes in RECEIVERS.items():
        archive = arguments.ru_archive if role == 'RU' else arguments.nl_archive
        for filename, suffix, checksum in zip(('awg-gateway.py', 'paid-transport.pyz'), ('.py', '.pyz'), hashes):
            extract(archive, 'opt/apps/family_connect/friends-awg/'+filename, root/'native'/(role+suffix), checksum)
    extract(arguments.nl_archive, 'opt/apps/family_connect/mailbox-pilot/accept_membership.py', root/'native/chat.py', NATIVE)
    for name, checksum in IMPORTS:
        extract(arguments.nl_archive, 'opt/apps/family_connect/mailbox-pilot/app/'+name, root/'native'/Path(name).name, checksum)
    for name, checksum in ENGINES.items():
        directory = 'friends-tcp' if name == 'xray' else 'friends-awg'
        extract(arguments.nl_archive, 'opt/apps/family_connect/'+directory+'/'+name, root/'native'/name, checksum)
    if arguments.authority_sources is not None:
        for name, path in [('authority-sources', arguments.authority_sources), ('authority-runtime', arguments.authority_runtime)]:
            assert path.is_file() and 0 < path.stat().st_size < 64*1024**2
            shutil.copyfile(path, root/'native'/(name+'.json'))
    if arguments.mailbox_code is not None:
        for name, path in [('mailbox-code', arguments.mailbox_code), ('mailbox-runtime', arguments.mailbox_runtime)]:
            assert path.is_file() and 0 < path.stat().st_size < 32*1024**2
            shutil.copyfile(path, root/'native'/(name+'.tar.gz'))
    for name, path, checksum in normal_inputs:
        if path is not None:
            assert path.is_file() and 0 < path.stat().st_size < 64*1024**2
            assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum, 'NORMAL_RUNTIME_INPUT_PIN'
            shutil.copyfile(path, root/'native'/name)
    name = 'fc-successor-kernel-'+os.urandom(5).hex()
    export = name+'-export'
    created = False
    try:
        command(['docker', 'create', '--name', export, 'fc-host-rpc-kernel-base:20261210'])
        created = True
        command(['docker', 'export', '-o', str(root/'rootfs.tar'), export], timeout=120)
        command(['docker', 'rm', export])
        created = False
        with (root/'run.log').open('wb') as output:
            process = run_container(root, name, profile, entry_script, output)
        assert process.returncode == 0, 'PHYSICAL_RECEIVER_FAILED:inspect private run.log'
        print((root/'result.json').read_text())
    finally:
        if created:
            command(['docker', 'rm', '-f', export])
        subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)


if __name__ == '__main__':
    main()
