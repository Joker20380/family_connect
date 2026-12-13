"""Fresh networkless forced-command subprocess preboot; never physical acceptance."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/source')
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_root_sandbox as native


def command(arguments, **kwargs):
    return subprocess.run(arguments, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, **kwargs)


def demote():
    os.setgroups([])
    os.setgid(991)
    os.setuid(991)


def prepare():
    specification = importlib.util.spec_from_file_location('offline_preboot',
        '/source/tests/fixtures/owner_week_issuance_preboot.py')
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    module.prepare()
    command(['groupadd', '-g', '991', 'family-restricted'])
    command(['useradd', '-u', '991', '-g', '991', '-M', '-d', '/nonexistent', '-s', '/bin/sh', 'family-restricted'])
    command(['usermod', '-p', '*', 'family-restricted'])
    issuance.write('/usr/bin/sudo', Path('/inputs/dependencies/sudo').read_bytes(), 0o4755)
    issuance.write('/etc/pam.d/sudo', Path('/inputs/dependencies/sudo.pam').read_bytes(), 0o644)
    Path('/etc/sudoers.d').mkdir(exist_ok=True, mode=0o755)
    issuance.write('/etc/sudoers', 'Defaults !requiretty\nroot ALL=(ALL) ALL\n@includedir /etc/sudoers.d\n', 0o440)
    config = runtime.install_config_paths()
    audit = issuance.read('/work/source-audit.json')
    inventory = issuance.read('/inputs/inventory.private.json')
    properties = {name: inventory['consumers'][name]['installed_properties'] for name in ('renewal', 'directory')}
    units = runtime.renewal_units(audit, properties)
    for name, value in units.items():
        issuance.write(Path('/etc/systemd/system') / name, value, 0o644)
    runtime.runtime_state().mkdir(mode=0o700, exist_ok=True)
    for name, argv in audit['exec_argv'].items():
        result = subprocess.run([*argv, '--help'], capture_output=True, timeout=15)
        assert result.returncode == 0, 'EXACT_EXECSTART_IMPORTS_' + name.upper()
    verification = subprocess.run(['systemd-analyze', 'verify', '--man=no', *units],
        capture_output=True, timeout=20)
    assert verification.returncode == 0, 'REAL_UNIT_DEFINITION_VERIFY'
    staged = {}
    for role in issuance.ROLES:
        if role != 'RU':
            runtime.bind_publisher(role, '/inputs/mesh-core-publisher')
        staged[role] = runtime.stage_guest_payload(runtime.ROOT, Path('/guest-payloads') / role, role,
                                                  audit=audit, properties=properties)
    Path(native.KEY).parent.mkdir(parents=True, exist_ok=True)
    command(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', native.KEY])
    public = ' '.join(Path(native.KEY + '.pub').read_text().split()[:2])
    command(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', '/etc/fc-issuance-host'])
    host_public = ' '.join(Path('/etc/fc-issuance-host.pub').read_text().split()[:2])
    issuance.write(native.HOSTS, '127.0.0.1 ' + host_public + '\n')
    issuance.write(native.HOSTS_SECONDARY, '127.0.0.1 ' + host_public + '\n')
    issuance.write('/etc/fc-issuance-authorized_keys', 'restrict,command="/usr/bin/python3.14 -I -B '
        '/source/scripts/owner_week_issuance_runtime.py" ' + public + '\n', 0o644)
    issuance.write('/etc/ssh/sshd_config.issuance', 'Port 22\nListenAddress 127.0.0.1\n'
        'HostKey /etc/fc-issuance-host\nAuthorizedKeysFile /etc/fc-issuance-authorized_keys\n'
        'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nUsePAM no\n'
        'StrictModes yes\nAllowUsers family-restricted\nAllowTcpForwarding no\n', 0o600)
    Path('/run/sshd').mkdir(mode=0o755, exist_ok=True)
    Path('/run/sshd').chmod(0o755)
    answer = subprocess.run(['/opt/apps/family_connect/friends-access/venv/bin/python', '-I', '-c',
        'import cryptography; import control.friends.profile_store; import sys; print(sys.executable)'],
        capture_output=True, timeout=15)
    assert answer.returncode == 0, 'EXACT_INTERPRETER_IMPORTS'
    return dict(configurations=config, interpreter=answer.stdout.decode().strip(), unit_definitions='VERIFIED',
                exact_execstart_imports=True, staged=staged)


def invoke(raw):
    from production_transport import snapshot_command
    route = dict(key=native.KEY, known_hosts=native.HOSTS, target='family-restricted@127.0.0.1')
    return subprocess.run(snapshot_command(route), input=raw, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=30, env=dict(PATH='/usr/bin:/bin', LANG='C'))


def publisher(role):
    import shlex
    processes = []
    directory = runtime.ROOT / role / 'live/directory.json'
    previous = issuance.core.digest(directory.read_bytes())
    try:
        for name, definition in runtime.gateway_units(role).items():
            argv = shlex.split(next(line.removeprefix('ExecStart=') for line in definition.splitlines()
                                    if line.startswith('ExecStart=')))
            process = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                preexec_fn=demote, env=dict(PATH='/usr/bin:/bin', LANG='C', FC_LOCAL_CORE='1'))
            processes.append(process)
            time.sleep(.5)
            assert process.poll() is None, 'ACTUAL_PUBLISHER_START'
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and issuance.core.digest(directory.read_bytes()) == previous:
            assert all(process.poll() is None for process in processes), 'ACTUAL_PUBLISHER_EXIT'
            time.sleep(.1)
        assert issuance.core.digest(directory.read_bytes()) != previous, 'ACTUAL_PUBLICATION_TIMEOUT'
        module = runtime.snapshot_module()
        locator = module.store.Locator.load(runtime.ROOT / role / 'locator.json')
        snapshot = json.loads(module.snapshot(locator, issuance.core.canonical(module.SNAPSHOT_REQUEST)))
        import base64
        assert base64.b64decode(snapshot['directory']) == directory.read_bytes()
        return dict(binary_sha256=runtime.PUBLISHER_SHA, uid=991, gid=991,
            directory_sha256=issuance.core.digest(directory.read_bytes()), publisher_pids=[entry.pid for entry in processes],
            schema=list(sorted(json.loads(directory.read_bytes()))), cryptographic_signature_field=False,
            profile_checked=True, actual_binary_publication=True, systemd=False)
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def qualify(role):
    operation = 'preboot-receiver-' + role.lower() + '-' + str(time.time_ns())
    runtime.bind_publisher(role, '/inputs/mesh-core-publisher')
    publication = publisher(role)
    installation = runtime.install_receiver(role, 'preview-sandbox-' + '3' * 16, time.time() + 600)
    from production_transport import SshNode
    route = dict(key=native.KEY, known_hosts=native.HOSTS, target='family-restricted@127.0.0.1')
    rpc = SshNode('NL', native.SOURCE_SHA, forced=route)
    raw = issuance.core.canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'))
    before = invoke(raw)
    if before.returncode:
        stages = [stage for stage in ('IDENTITY', 'SOURCE', 'CONTEXT', 'CONFIGURATION', 'DISPATCH')
                  if (':' + stage + ':').encode() in (before.stderr or b'')]
        print(json.dumps(dict(receiver_failure_stages=stages, code=before.returncode)))
    assert before.returncode == 0, 'REAL_MAIN_SNAPSHOT'
    observed = rpc.call('inspect', operation)
    acquired = rpc.call('acquire', operation, observed)
    try:
        rpc.call('acquire', operation, observed)
    except Exception:
        replay = 'REFUSED'
    else:
        raise AssertionError('MUTATION_REPLAY')
    owner = issuance.read(runtime.ROOT / role / 'state/owner.json')
    assert owner['operation_id'] == operation
    intents = list(runtime.JOURNAL.glob('*.intent.json'))
    acknowledgements = list(runtime.JOURNAL.glob('*.ack.json'))
    assert len(intents) == len(acknowledgements)
    assert all(issuance.read(path)['outcome'] == 'PASS' for path in acknowledgements)
    negatives = []
    owner_path = runtime.ROOT / role / 'state/owner.json'
    owner_hash = issuance.core.digest(owner_path.read_bytes())
    targets = [(runtime.HELPER, b'\n', 'helper-sha'),
        (runtime.ROOT / role / 'locator.json', b' ', 'locator-sha'),
        (Path('/etc/systemd/system/fc-test-gateway.service'), b'\n', 'publisher-contract')]
    for path, suffix, category in targets:
        saved = path.read_bytes()
        try:
            path.write_bytes(saved + suffix)
            assert invoke(raw).returncode != 0, 'METADATA_CORRUPTION_ACCEPTED'
            negatives.append(category)
        finally:
            path.write_bytes(saved)
    profile = runtime.ROOT / role / 'canonical/profile.json'
    try:
        profile.chmod(0o600)
        assert invoke(raw).returncode != 0, 'PROFILE_MODE_GUARD'
        negatives.append('profile-mode')
    finally:
        profile.chmod(0o640)
    from production_transport import snapshot_command
    rejected = subprocess.run(snapshot_command(route)[:-1] + ['not-restricted-sync'], input=raw,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15)
    assert rejected.returncode != 0
    negatives.append('SSH_ORIGINAL_COMMAND')
    assert issuance.core.digest(owner_path.read_bytes()) == owner_hash, 'NEGATIVE_EFFECT_DETECTED'
    assert invoke(raw).returncode == 0, 'ORIGINAL_METADATA_RESTORE_READBACK'
    records = {path.name: issuance.read(path) for path in runtime.JOURNAL.glob('*.json')}
    assert len(records) < 100 and not any('payload' in value or 'stderr' in value or 'private_key' in value
                                        for value in records.values())
    return dict(role=role, installation=installation, snapshot_sha256=issuance.core.digest(before.stdout),
        publication=publication,
        helper_real_subprocess=True, inspect=True, acquired=True, replay=replay,
        native_SshNode_wire=True, ssh_transport='ACTUAL_PINNED_SSH_LOOPBACK_NOT_OWNER',
        journal_intents=len(intents), owner_operation=operation, negative_checks=negatives,
        receiver_records=records)


if __name__ == '__main__':
    sshd = None
    try:
        result = prepare()
        sshd = subprocess.Popen(['/usr/sbin/sshd', '-D', '-e', '-f', '/etc/ssh/sshd_config.issuance'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(.2)
        assert sshd.poll() is None, 'PREBOOT_SSHD_START'
        result['receivers'] = {role: qualify(role) for role in ('NL1', 'NL2')}
        result.update(status='PREBOOT_ONLY', physical_acceptance='NOT_RUN', production_connections=0,
                      production_mutations=0, systemd='NOT_RUN')
        Path('/work/runtime-preboot.json').write_text(json.dumps(result, sort_keys=True))
        print(json.dumps(dict(status=result['status'], receivers=list(result['receivers']),
            actual_publishers=2, exact_execstart_imports=result['exact_execstart_imports'],
            unit_definitions=result['unit_definitions'], role_payloads=list(result['staged']),
            physical_acceptance='NOT_RUN'), sort_keys=True))
    finally:
        if sshd is not None and sshd.poll() is None:
            sshd.terminate()
            sshd.wait(timeout=5)
        for path in Path('/work').glob('*.json'):
            os.chown(path, int(os.environ['OUTPUT_UID']), int(os.environ['OUTPUT_GID']))
