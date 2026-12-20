"""Opt-in root laboratory: isolated PID1/systemd and loopback SSH, no production authority."""
import base64
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path('/lab')
BASE = ROOT / 'baseline'
CANDIDATE = Path('/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270')
PYTHON = '/opt/apps/family_connect/friends-access/venv/bin/python'
RENEWAL = 'family-connect-credential-renewal.service'
DIRECTORY = 'family-connect-restricted-directory-sync.service'
SERIALIZER = Path('/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def put(path, raw, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw.encode() if isinstance(raw, str) else raw)
    path.chmod(mode)


def run(argv, **kwargs):
    result = subprocess.run(argv, capture_output=True, timeout=180, **kwargs)
    if result.returncode:
        raise RuntimeError((argv, result.returncode, result.stderr.decode()[-1500:]))
    return result.stdout


def unit(name):
    fields = ['ActiveState', 'SubState', 'MainPID', 'InvocationID', 'Result', 'ExecMainStatus',
              'ExecMainCode', 'ExecMainStartTimestampMonotonic', 'ExecStart', 'BindPaths', 'BindReadOnlyPaths', 'UnitFileState',
              'User', 'UMask', 'NoNewPrivileges', 'PrivateTmp', 'ProtectSystem', 'ProtectHome', 'ReadWritePaths', 'Restart', 'LimitCORE']
    return dict(line.split('=', 1) for line in run(['systemctl', 'show', name,
        '--property=' + ','.join(fields)]).decode().splitlines())


def write_unit(name, body):
    put('/etc/systemd/system/' + name, body, 0o644)


def load_runtime():
    sys.path[:0] = [str(CANDIDATE / 'renewal'), '/lab/api.pyz', '/lab/tests']
    for path in (CANDIDATE / 'renewal').glob('*.py'):
        module = importlib.import_module(path.stem)
        assert Path(module.__file__).resolve() == path
    from control.friends import restricted
    assert restricted.__file__.startswith('/lab/api.pyz/')


def config_cluster(cluster):
    from control.friends import profile_store as store
    from credential_renewal import canonical, digest
    baseline = {path.name: sha(path.read_bytes()) for path in BASE.glob('*.py')}
    candidate = {path.name: sha(path.read_bytes()) for path in (CANDIDATE / 'renewal').glob('*.py')}
    assert sha(encoded(baseline)) == 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
    assert sha(encoded(candidate)) == 'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575'
    put(ROOT / 'anchor.pub', base64.b64encode(cluster.service.anchor))
    put(cluster.nodes['RU'].live / 'admission.json', encoded(dict(version=2, eligibility='all_activated')))
    configs = {}
    for role, node in cluster.nodes.items():
        units = (['fc-http.service', 'fc-sync.timer', 'fc-sync.service', DIRECTORY.replace('.service', '.timer'), DIRECTORY]
                 if role == 'RU' else ['fc-bootstrap-' + role.lower() + '.service'])
        values = candidate if role == 'RU' else baseline
        config = dict(schema=1, role=node.role, live=str(node.live), state=str(node.state),
            database=str(ROOT / 'state/access.db') if role == 'RU' else None,
            anchor=str(ROOT / 'anchor.pub'), anchor_sha256=sha(cluster.service.anchor),
            api_archive='/lab/api.pyz', api_sha256=sha(Path('/lab/api.pyz').read_bytes()),
            service_units=units, source_files=values, source_sha256=sha(encoded(values)),
            admission_mode='all_activated', gateway_ids=cluster.identities, gateway_slot=role)
        if role != 'RU':
            profile_root = ROOT / ('profile-' + role)
            profile_root.mkdir(mode=0o750)
            os.chown(profile_root, 0, 41003)
            profile_root.chmod(0o750)
            profile = profile_root / 'profile.json'
            put(profile, (node.live / 'gateway.json').read_bytes(), 0o640)
            os.chown(profile, 0, 41003)
            control = ROOT / ('control-' + role)
            control.mkdir(mode=0o700)
            lock, operations = control / 'profile.lock', control / 'operations'
            put(lock, b'')
            operations.mkdir(mode=0o700)
            publisher = ROOT / ('publisher-' + role)
            publisher.mkdir(mode=0o1770)
            os.chown(publisher, 0, 41002)
            publisher.chmod(0o1770)
            directory = publisher / 'directory.json'
            put(directory, (node.live / 'directory.json').read_bytes())
            os.chown(directory, 41001, 41002)
            contract = ROOT / 'publisher.py'
            parent_info = publisher.stat()
            port = store.DirectoryPort(directory, dict(uid=41001, gid=41002, mode=0o600),
                dict(path=str(publisher), **store.metadata(parent_info), device=parent_info.st_dev, inode=parent_info.st_ino),
                ((str(contract), store.digest(contract.read_bytes()), store.metadata(contract.stat())),))
            locator = store.Locator(profile, lock, operations, 41003, port)
            locator.validate()
            locator_path = profile_root / 'locator.json'
            put(locator_path, store.encode(dict(schema=1, lock_version=1, profile=str(profile), lock=str(lock),
                operations=str(operations), reader_gid=41003, directory=dict(path=str(directory), metadata=port.expected,
                publisher_parent=port.publisher_parent, publisher_contract=port.publisher_contract))), 0o640)
            os.chown(locator_path, 0, 41003)
            config.update(live=str(publisher), profile_locator=str(locator_path), profile_locator_sha256=digest(locator_path.read_bytes()))
        destination = CANDIDATE / 'node-fleet.json' if role == 'RU' else ROOT / (role + '.json')
        put(destination, canonical(config))
        configs[role] = config
    controller = dict(schema=2, node_config=str(CANDIDATE / 'node-fleet.json'),
        coordinator_state=str(ROOT / 'state/coordinator'), nl_source_sha256=sha(encoded(baseline)),
        approved_leaf_crl_schedule=True, ssh=dict(key='/lab/ssh/client-NL', known_hosts='/lab/ssh/pins-NL', target='root@127.0.0.2'),
        secondary=dict(source_sha256=sha(encoded(baseline)), ssh=dict(key='/lab/ssh/client-NL2', known_hosts='/lab/ssh/pins-NL2', target='root@127.0.0.3')))
    put(CANDIDATE / 'controller-fleet.json', canonical(controller))
    put(ROOT / 'configs.json', canonical(configs))
    return configs


def ssh_setup():
    run(['systemctl', 'stop', 'ssh.socket', 'ssh.service'])
    run(['systemctl', 'mask', 'ssh.socket', 'ssh.service'])
    for role, address in [('NL', '127.0.0.2'), ('NL2', '127.0.0.3')]:
        directory = ROOT / 'ssh'
        directory.mkdir(mode=0o700, exist_ok=True)
        for kind in ['client', 'host']:
            run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(directory / (kind + '-' + role))])
        public = (directory / ('client-' + role + '.pub')).read_text().strip()
        put(directory / ('authorized-' + role), 'restrict,command="' + PYTHON + ' /lab/dispatch.py ' + role + '" ' + public + '\n')
        host = (directory / ('host-' + role + '.pub')).read_text().split()
        put(directory / ('pins-' + role), address + ' ' + ' '.join(host[:2]) + '\n')
        config = directory / ('sshd-' + role)
        put(config, '\n'.join(['Port 22', 'ListenAddress ' + address,
            'HostKey ' + str(directory / ('host-' + role)), 'AuthorizedKeysFile ' + str(directory / ('authorized-' + role)),
            'PidFile /run/sshd-' + role + '.pid', 'PermitRootLogin prohibit-password', 'PasswordAuthentication no',
            'KbdInteractiveAuthentication no', 'UsePAM no', 'AllowUsers root', 'LogLevel VERBOSE', 'StrictModes yes']) + '\n')
        write_unit('fc-sshd-' + role.lower() + '.service', '[Service]\nExecStart=/usr/sbin/sshd -D -e -f ' + str(config) + '\n')
    Path('/run/sshd').mkdir(exist_ok=True)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', 'fc-sshd-nl.service', 'fc-sshd-nl2.service'])
    for role in ['nl', 'nl2']:
        assert unit('fc-sshd-' + role + '.service')['ActiveState'] == 'active'


def service_setup(configs):
    put(ROOT / 'ssh-bound', '#!/bin/sh\nexec /run/family-connect-ssh-original "$@"\n', 0o755)
    for role, config in configs.items():
        for name in config['service_units']:
            if name.endswith('.timer'):
                write_unit(name, '[Timer]\nOnActiveSec=1day\nUnit=' + name.replace('.timer', '.service') + '\n[Install]\nWantedBy=timers.target\n')
            elif name.startswith('fc-bootstrap-'):
                write_unit(name, '[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=' + PYTHON + ' /lab/publisher.py ' + role + '\n')
            else:
                write_unit(name, '[Service]\nType=oneshot\nExecStart=/usr/bin/true\n')
    write_unit('fc-http.service', '[Service]\nExecStart=/usr/bin/sleep infinity\n')
    baseline_config = dict(configs['RU'], source_files={path.name: sha(path.read_bytes()) for path in BASE.glob('*.py')},
        source_sha256='e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc')
    put(ROOT / 'baseline-node.json', encoded(baseline_config))
    baseline_controller = dict(json.loads((CANDIDATE / 'controller-fleet.json').read_bytes()), node_config='/lab/baseline-node.json')
    put(ROOT / 'baseline-controller.json', encoded(baseline_controller))
    write_unit(RENEWAL, '[Unit]\nDescription=ISOLATED runtime14 activation\n[Service]\nType=oneshot\nUser=root\nUMask=0077\n'
        'ExecStart=' + PYTHON + ' -I ' + str(SERIALIZER) + ' --runtime /lab/baseline --config /lab/baseline-controller.json\n'
        'TimeoutStartSec=10min\nRestart=no\nNoNewPrivileges=yes\nPrivateTmp=yes\nProtectSystem=strict\n'
        'ProtectHome=yes\nBindReadOnlyPaths=/usr/bin/ssh:/run/family-connect-ssh-original /lab/ssh-bound:/usr/bin/ssh\n'
        'ReadWritePaths=/lab/state /lab/publisher-NL /lab/publisher-NL2 /lab/control-NL /lab/control-NL2 '
        '/lab/profile-NL /lab/profile-NL2 /lab/evidence\nLimitCORE=0\nRestrictAddressFamilies=AF_UNIX AF_INET AF_INET6\n')
    write_unit(RENEWAL.replace('.service', '.timer'), '[Timer]\nOnActiveSec=2s\nAccuracySec=100ms\nUnit=' + RENEWAL + '\n[Install]\nWantedBy=timers.target\n')
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'enable', DIRECTORY.replace('.service', '.timer')])
    run(['systemctl', 'start', 'fc-http.service', 'fc-sync.timer', DIRECTORY.replace('.service', '.timer'),
         'fc-bootstrap-nl.service', 'fc-bootstrap-nl2.service'])
    state = unit(RENEWAL)
    assert '/lab/baseline-controller.json' in state['ExecStart']
    assert str(SERIALIZER) in state['ExecStart']
    assert '/run/family-connect-ssh-original' in state['BindReadOnlyPaths'] and '/lab/ssh-bound' in state['BindReadOnlyPaths']
    put(ROOT / 'evidence/effective-unit.json', encoded(state))


def activate_candidate():
    import contextlib
    import fcntl
    from credential_renewal import atomic
    import runtime14_preacquire_verifier as verifier
    import re
    terminal_check('activation-precondition')
    timers = [RENEWAL.replace('.service', '.timer'), DIRECTORY.replace('.service', '.timer')]
    before = {name: unit(name) for name in timers}
    definitions = {name: sha(Path('/etc/systemd/system', name).read_bytes()) for name in timers}
    intent = dict(schema=1, candidate='e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575',
        timers=before, definitions=definitions, old_unit=unit(RENEWAL),
        transaction_sha256=sha((ROOT / 'state/coordinator/transaction.json').read_bytes()))
    atomic(ROOT / 'evidence/activation-intent.json', encoded(intent))
    for name in timers:
        assert before[name]['ActiveState'] in ['active', 'inactive']
        if before[name]['ActiveState'] == 'active':
            run(['systemctl', 'stop', name])
    for name in [RENEWAL, DIRECTORY]:
        assert unit(name)['ActiveState'] in ['inactive', 'failed'] and unit(name)['MainPID'] == '0'
    with contextlib.ExitStack() as stack:
        for path in ['coordinator/operation.lock', 'RU-state/operation.lock']:
            stream = stack.enter_context((ROOT / 'state' / path).open('rb'))
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert sha((ROOT / 'state/coordinator/transaction.json').read_bytes()) == intent['transaction_sha256']
        for role in ['RU', 'NL', 'NL2']:
            assert set(path.name for path in (ROOT / 'state' / (role + '-state')).iterdir()) <= {'operation.lock', 'archive', 'completed.json'}
        dropin = Path('/etc/systemd/system') / (RENEWAL + '.d') / 'zzzzzzz-runtime14-preacquire.conf'
        assert not dropin.exists()
        put(dropin, Path('/lab/review-dropin.conf').read_bytes(), 0o644)
        with dropin.open('rb') as stream:
            os.fsync(stream.fileno())
        descriptor = os.open(dropin.parent, os.O_RDONLY | os.O_DIRECTORY)
        os.fsync(descriptor)
        os.close(descriptor)
        run(['systemctl', 'daemon-reload'])
        after = unit(RENEWAL)
        assert str(CANDIDATE / 'controller-fleet.json') in after['ExecStart']
        assert after['BindReadOnlyPaths'] == intent['old_unit']['BindReadOnlyPaths']
        assert after['BindPaths'] == intent['old_unit']['BindPaths']
        protected = ['BindPaths', 'BindReadOnlyPaths', 'User', 'UMask', 'NoNewPrivileges', 'PrivateTmp',
            'ProtectSystem', 'ProtectHome', 'ReadWritePaths', 'Restart', 'LimitCORE']
        argv = re.search(r'argv\[\]=(.*?) ; ignore_errors=', after['ExecStart']).group(1).split()
        expected = [PYTHON, '-I', str(SERIALIZER), '--runtime', str(CANDIDATE / 'renewal'),
                    '--config', str(CANDIDATE / 'controller-fleet.json')]
        child = verifier.verify_launcher(SERIALIZER.read_bytes(), argv, expected,
            {name: after[name] for name in protected}, {name: intent['old_unit'][name] for name in protected})
        config_raw = (CANDIDATE / 'controller-fleet.json').read_bytes()
        verifier.verify_controller(config_raw, config_raw, CANDIDATE / 'node-fleet.json',
            {'NL1': verifier.BASELINE, 'NL2': verifier.BASELINE})
        atomic(ROOT / 'evidence/activation-child-argv.json', encoded(child))
        atomic(ROOT / 'evidence/activation-effective-unit.json', encoded(after))
    for name in timers:
        assert sha(Path('/etc/systemd/system', name).read_bytes()) == definitions[name]
        if before[name]['ActiveState'] == 'active':
            run(['systemctl', 'start', name])
        restored = unit(name)
        assert restored['ActiveState'] == before[name]['ActiveState']
        assert restored['UnitFileState'] == before[name]['UnitFileState']
    atomic(ROOT / 'evidence/activation-restored.json', encoded(dict(timers={name: unit(name) for name in timers})))


def timer_run(label, on_pause=None):
    before = unit(RENEWAL)['ExecMainStartTimestampMonotonic']
    timer = RENEWAL.replace('.service', '.timer')
    run(['systemctl', 'stop', timer])
    if unit(RENEWAL)['ActiveState'] == 'failed':
        run(['systemctl', 'reset-failed', RENEWAL])
    run(['systemctl', 'start', timer])
    deadline = time.monotonic() + 180
    released = False
    while time.monotonic() < deadline:
        if on_pause and not released and (ROOT / 'evidence/paused.json').exists():
            on_pause()
            put(ROOT / 'evidence/release', b'release')
            released = True
        state = unit(RENEWAL)
        if int(state['ExecMainStartTimestampMonotonic']) > int(before) and state['ActiveState'] in ['inactive', 'failed']:
            run(['systemctl', 'stop', timer])
            put(ROOT / ('evidence/' + label + '-unit.json'), encoded(state))
            put(ROOT / ('evidence/' + label + '-journal.txt'), run(['journalctl', '-u', RENEWAL, '--no-pager', '-o', 'short-precise']))
            return state
        time.sleep(0.1)
    raise TimeoutError('SERVICE_COMPLETION_UNKNOWN')


def independent_current():
    from node import construct
    from runtime_controller import LocalNode
    from production_transport import SshNode
    from production_controller import ProductionController
    config = json.loads((CANDIDATE / 'controller-fleet.json').read_bytes())
    node, source = construct(CANDIDATE / 'node-fleet.json')
    nodes = {'RU': LocalNode(node, source), 'NL': SshNode('NL', config['nl_source_sha256'], forced=config['ssh']),
        'NL2': SshNode('NL', config['secondary']['source_sha256'], forced=config['secondary']['ssh'])}
    controller = ProductionController(Path(config['coordinator_state']), nodes, node.validator)
    snapshot, gateway, current, changed = controller.read('fixture-independent-current-0001')
    return dict(snapshot=snapshot, gateway=gateway, current=current, pending_revocations=changed)


def terminal_check(label):
    record = json.loads((ROOT / 'state/coordinator/transaction.json').read_bytes())
    assert record['state'] == 'COMMITTED' and record['commit_decided']
    operation = record['operation_id']
    current = independent_current()
    for role in ['RU', 'NL', 'NL2']:
        state = ROOT / ('state/' + role + '-state')
        assert not (state / 'owner.json').exists()
        assert set(path.name for path in state.iterdir()) <= {'operation.lock', 'archive', 'completed.json'}
        completed = json.loads((state / 'completed.json').read_bytes())
        assert completed[operation]['result'] == 'CLEANED'
        assert (state / 'archive' / operation).is_dir()
    for role in ['NL', 'NL2']:
        destination = ROOT / ('state/RU-live/' + ('directory.json' if role == 'NL' else 'gateways/nl-amsterdam-2/directory.json'))
        assert destination.read_bytes() == (ROOT / ('publisher-' + role + '/directory.json')).read_bytes()
    assert unit(DIRECTORY.replace('.service', '.timer'))['ActiveState'] == 'active'
    put(ROOT / ('evidence/' + label + '-independent.json'), encoded(dict(operation=operation, record=record, readings=current)))
    return record


def useful_or_failure(cluster, mode):
    if mode.startswith('closure-'):
        from preowner import qualify
        return qualify(cluster, mode)
    from activated_identity_fixture import activate
    from test_friends_restricted import proof
    cluster.now = int(time.time())
    cluster.service.fetch(proof(cluster.service, cluster.device))
    with cluster.service.access.db() as database:
        database.execute('UPDATE devices SET revoked=1 WHERE device=?', (cluster.device.reference,))
    before_transaction = (ROOT / 'state/coordinator/transaction.json').read_bytes()
    before_materials = independent_current()['current']
    put(ROOT / 'evidence/fault.json', encoded(dict(mode=mode)))
    registration = {}
    def paused():
        if mode in ['registration', 'intent-death']:
            cluster.now = int(time.time())
            device = activate(cluster.service)
            registration['device'] = device.reference
            put(ROOT / 'evidence/registration.json', encoded(registration))
    state = timer_run(mode, on_pause=paused)
    put(ROOT / 'evidence/fault-consumed.json', (ROOT / 'evidence/fault.json').read_bytes())
    (ROOT / 'evidence/fault.json').unlink()
    record_path = ROOT / 'state/coordinator/transaction.json'
    after_transaction = record_path.read_bytes()
    if mode == 'registration':
        assert state['ExecMainStatus'] == '75'
        assert before_transaction == after_transaction
        receipt = json.loads((ROOT / 'state/coordinator/last-receipt.json').read_bytes())
        assert receipt['state'] == 'NOT_STARTED' and receipt['first_cause'] == 'STALE_NODE_STATE'
        current = independent_current()['current']
        for role in before_materials:
            assert current[role]['files'] == before_materials[role]['files']
            assert not (ROOT / ('state/' + role + '-state/owner.json')).exists()
        state = timer_run('separate-next-timer')
        assert state['ExecMainStatus'] == '0'
        record = terminal_check('separate-next-timer')
        assert record['operation_id'] != json.loads(before_transaction)['operation_id']
        with cluster.service.access.db() as database:
            assert database.execute('SELECT 1 FROM devices WHERE device=?', (registration['device'],)).fetchone()
        put(ROOT / 'evidence/useful-result.json', encoded(dict(result='PASS', previous_terminal_preserved=True,
            not_started_exit=75, new_timer_operation=record['operation_id'], registration_preserved=True)))
    elif mode == 'before-effects':
        assert state['ExecMainStatus'] == '73' and before_transaction == after_transaction
        assert timer_run('after-pre-effect-death')['ExecMainStatus'] == '0'
        terminal_check('after-pre-effect-death')
    elif mode == 'terminal-death':
        assert state['ExecMainStatus'] == '73'
        terminal_check('after-terminal-death')
        assert timer_run('after-terminal-noop')['ExecMainStatus'] == '0'
        assert record_path.read_bytes() == after_transaction
    else:
        record = json.loads(after_transaction)
        assert record['acquire_protocol'] == 'local-validated-intent-v1' and record['state'] != 'COMMITTED'
        def all_state():
            return {str(path.relative_to(ROOT / 'state')): sha(path.read_bytes())
                    for path in (ROOT / 'state').rglob('*') if path.is_file()}
        before = all_state()
        state = timer_run('blocked-next-scheduled')
        assert state['ExecMainStatus'] != '0' and record_path.read_bytes() == after_transaction
        assert before == all_state()
        wrapper = ('import hashlib,importlib.util,pathlib,subprocess,sys;'
            'path=pathlib.Path(sys.argv[1]);assert hashlib.sha256(path.read_bytes()).hexdigest()==sys.argv[2];'
            'spec=importlib.util.spec_from_file_location("accepted_serializer",path);'
            'module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);'
            'sys.exit(module.run_serialized(lambda:subprocess.run(sys.argv[3:],check=False).returncode))')
        command = ['systemd-run', '--unit=fc-explicit-recovery.service', '--wait', '--pipe', '--service-type=exec']
        source_unit = unit(RENEWAL)
        for name in ['User', 'UMask', 'NoNewPrivileges', 'PrivateTmp', 'ProtectSystem', 'ProtectHome',
                     'ReadWritePaths', 'Restart', 'LimitCORE', 'BindReadOnlyPaths']:
            command.append('--property=' + name + '=' + source_unit[name])
        command += [PYTHON, '-I', '-c', wrapper, str(SERIALIZER), sha(SERIALIZER.read_bytes()),
            PYTHON, '-E', '-s', '-B', str(CANDIDATE / 'renewal/runtime_controller.py'),
            '--config', str(CANDIDATE / 'controller-fleet.json'), '--mode', 'recover', '--operation', record['operation_id']]
        put(ROOT / 'evidence/explicit-recover-command.json', encoded(command))
        result = subprocess.run(command, capture_output=True, timeout=180)
        put(ROOT / 'evidence/explicit-recover.json', encoded(dict(exit=result.returncode, stdout=result.stdout.decode(), stderr=result.stderr.decode())))
        put(ROOT / 'evidence/explicit-recover-unit.json', encoded(unit('fc-explicit-recovery.service')))
        assert unit(DIRECTORY.replace('.service', '.timer'))['ActiveState'] == 'active'
        put(ROOT / 'evidence/after-recover-transaction.json', record_path.read_bytes())
        print(json.dumps(dict(stage='EXPLICIT_RECOVERY', exit=result.returncode, output=result.stdout.decode())), flush=True)
        recovered = json.loads(result.stdout)
        if mode == 'intent-death':
            assert recovered['result'] == 'RECOVERY_REQUIRED' and result.returncode == 75
            current = independent_current()['current']
            expected = record['before']['RU']
            assert expected['database_sha256'] != current['RU']['database_sha256']
            assert {key: value for key, value in expected.items() if key != 'database_sha256'} == {
                key: value for key, value in current['RU'].items() if key != 'database_sha256'}
            assert record['acquired'] == record['quiesced'] == []
            for role in ['RU', 'NL', 'NL2']:
                state_root = ROOT / ('state/' + role + '-state')
                assert set(path.name for path in state_root.iterdir()) <= {'operation.lock', 'archive', 'completed.json'}
                assert record['operation_id'] not in json.loads((state_root / 'completed.json').read_bytes())
                assert not (state_root / 'archive' / record['operation_id']).exists()
                assert current[role]['files'] == before_materials[role]['files']
            with cluster.service.access.db() as database:
                assert database.execute('SELECT 1 FROM devices WHERE device=?', (registration['device'],)).fetchone()
            put(ROOT / 'evidence/deployment-blocker.json', encoded(dict(result='NO_GO',
                reason='EXPLICIT_RECOVERY_CANNOT_ACQUIRE_RU_AFTER_POST_INTENT_REGISTRATION',
                operation=record['operation_id'], before_database_sha256=expected['database_sha256'],
                current_database_sha256=current['RU']['database_sha256'], registration_preserved=True,
                owners=0, new_archives=0, material_effects=0, acquire_protocol=record['acquire_protocol'])))
        else:
            assert recovered['result'] == 'ABORTED' and result.returncode == 75
            for role in ['RU', 'NL', 'NL2']:
                state_root = ROOT / ('state/' + role + '-state')
                assert not (state_root / 'owner.json').exists()
                assert json.loads((state_root / 'completed.json').read_bytes())[record['operation_id']]['result'] == 'CLEANED'
            assert timer_run('after-explicit-recovery')['ExecMainStatus'] == '0'
            terminal_check('after-explicit-recovery')


def main():
    os.umask(0o077)
    assert os.geteuid() == 0 and Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert os.stat('/proc/self/ns/net').st_ino != int(os.environ['FC_HOST_NETNS'])
    assert json.loads(run(['ip', '-j', 'link']))[0]['ifname'] == 'lo'
    assert len(json.loads(run(['ip', '-j', 'link']))) == 1
    ROOT.chmod(0o700)
    CANDIDATE.chmod(0o700)
    load_runtime()
    from test_multi_gateway_renewal import make_fleet
    (ROOT / 'state').mkdir(mode=0o700)
    (ROOT / 'evidence').mkdir(mode=0o700)
    cluster = make_fleet(ROOT / 'state', now=int(time.time()) - 12000)
    cluster.now = int(time.time())
    configs = config_cluster(cluster)
    import runtime14_preacquire_verifier as verifier
    bindings = {}
    for role, name in [('RU', 'RU'), ('NL', 'NL1'), ('NL2', 'NL2')]:
        source = CANDIDATE / 'renewal' if role == 'RU' else BASE
        config = CANDIDATE / 'node-fleet.json' if role == 'RU' else ROOT / (role + '.json')
        bindings[name] = verifier.verify_closure(name, source, config, config.read_bytes(), '/lab/api.pyz')
    put(ROOT / 'evidence/versioned-source-bindings.json', encoded(bindings))
    ssh_setup()
    service_setup(configs)
    for role in configs:
        source = CANDIDATE / 'renewal' if role == 'RU' else BASE
        config = CANDIDATE / 'node-fleet.json' if role == 'RU' else ROOT / (role + '.json')
        output = run([PYTHON, '-c', 'import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
            'from node import construct;node,source=construct(Path(sys.argv[2]));print(source)', str(source), str(config)])
        put(ROOT / ('evidence/construct-' + role + '.txt'), output)
    state = timer_run('initial')
    print(json.dumps(dict(stage='INITIAL_NATIVE_TIMER', unit=state)), flush=True)
    assert state['ExecMainStatus'] == '0', 'INITIAL_NATIVE_TIMER_REFUSED'
    terminal_check('initial')
    if len(sys.argv) > 1 and sys.argv[1] == 'closure-delivery-install':
        from activation_fixture import activate_exact
        activate_exact()
    else:
        activate_candidate()
    if len(sys.argv) > 1:
        useful_or_failure(cluster, sys.argv[1])


if __name__ == '__main__':
    main()
