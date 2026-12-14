"""Finite OWNER login experiment. Never install on the host or in production."""

import argparse
import ast
import base64
import fcntl
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_successor as core


USER = 'fc-login'
UID = 993
HOME = Path('/home/fc-login')
PACKAGE = HOME / 'owner'
JOURNAL = HOME / 'login-journal'
SETTINGS = HOME / 'login.json'
AGENT = '/run/user/993/fc-login-agent.sock'
MARKER = Path('/opt/fc-test/login-recovery.json')
FIELDS = ('Id,LoadState,ActiveState,SubState,MainPID,InvocationID,ControlGroup,'
          'ExecStart,FragmentPath,UnitFileState')
SESSIONS = {}
OWNER_PIDFDS = {}
CLOSED_SESSIONS = {}
USER_PROPERTIES = ('Sessions', 'Linger', 'State')
SESSION_PROPERTIES = ('Class', 'Id', 'User', 'Name', 'Service', 'Remote', 'Leader', 'State')


def require(value, reason):
    core.require(value, reason)


def guest_scope(*, user=False):
    require(Path('/etc/fc-owner-kvm-test').read_text().strip() == 'NO_PRODUCTION_AUTHORITY',
            'LOGIN_SANDBOX_ONLY')
    require(Path('/etc/fc-fixture-role').read_text().strip() == 'RU', 'LOGIN_RU_ONLY')
    require(Path('/proc/1/comm').read_text().strip() == 'systemd', 'LOGIN_SYSTEMD_PID1')
    require(os.geteuid() == (UID if user else 0), 'LOGIN_UID')
    require(not sandbox.run(['ip', 'route', 'show', 'default']).stdout.strip(), 'LOGIN_DEFAULT_ROUTE')
    require(any((entry / 'name').read_text().strip() == 'fc.fixture'
                for entry in Path('/sys/class/virtio-ports').glob('*') if (entry / 'name').is_file()),
            'LOGIN_KVM_CONTROL')


def adapt_accepted_source(raw, settings):
    require(core.digest(raw) == core.LOGIN_SOURCE_SHA256, 'ACCEPTED_LOGIN_SOURCE')
    replacements = dict(PLAN_DIR=str(PACKAGE), OPERATION=settings['operation'],
        OWNER_UNIT=settings['owner_unit'], LAUNCHER_UNIT=settings['launcher_unit'],
        PLAN_SHA=settings['plan_sha256'], CONFIG_SHA=settings['config_sha256'],
        EXPIRY=settings['expires_at'], INSTALL_NAME='sandbox-login-recovery')
    source = raw.decode()
    parsed = ast.parse(source)
    lines = source.splitlines(keepends=True)
    found = set()
    for node in parsed.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in replacements:
                require(node.lineno == node.end_lineno, 'LOGIN_SOURCE_ASSIGNMENT')
                value = repr(replacements[name])
                lines[node.lineno - 1] = name + ' = ' + ('Path(' + value + ')' if name == 'PLAN_DIR' else value) + '\n'
                found.add(name)
    require(found == set(replacements), 'LOGIN_SOURCE_CONSTANTS')
    source = ''.join(lines)
    old_ports = "config['ports'] == [49212, 49196]"
    require(source.count(old_ports) == 1, 'LOGIN_SOURCE_PORT_BINDING')
    source = source.replace(old_ports, "config['ports'] == " + repr(settings['ports']))
    compile(source, '<sandbox-bound-accepted-login>', 'exec')
    return source.encode()


def load_accepted(settings):
    path = PACKAGE / 'accepted_login.py'
    raw = core.read_bound(path, settings['accepted_source'])
    specification = importlib.util.spec_from_file_location('_sandbox_accepted_login', path)
    module = importlib.util.module_from_spec(specification)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def user_state(unit):
    result = sandbox.run(['systemctl', '--user', 'show', unit, '--no-pager', '-p', FIELDS], check=False)
    require(result.returncode in (0, 4), 'LOGIN_USER_MANAGER_UNAVAILABLE')
    return dict(line.split('=', 1) for line in result.stdout.decode().splitlines() if '=' in line)


def process_observation(settings, state_reader=user_state):
    before = state_reader(settings['owner_unit'])
    require(before.get('LoadState') == 'loaded' and before.get('ActiveState') == 'active'
            and before.get('SubState') == 'running', 'LOGIN_OWNER_NOT_RUNNING')
    require(re.fullmatch('[a-f0-9]{32}', before.get('InvocationID', '')), 'LOGIN_INVOCATION')
    pid = int(before.get('MainPID', '0'))
    require(pid > 0, 'LOGIN_MAINPID')
    descriptor = os.pidfd_open(pid)
    try:
        poller = select.poll()
        poller.register(descriptor, select.POLLIN)
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        start = sandbox.process_start(pid)
        process = Path('/proc') / str(pid)
        status = (process / 'status').read_text().splitlines()
        require(next(line for line in status if line.startswith('Uid:')).split()[1:] == [str(UID)] * 4,
                'LOGIN_PROCESS_UID')
        cgroup = before.get('ControlGroup', '')
        require(cgroup.startswith('/user.slice/user-' + str(UID) + '.slice/user@' + str(UID) + '.service/')
                and ('0::' + cgroup) in (process / 'cgroup').read_text().splitlines(), 'LOGIN_CGROUP')
        require(str(pid) in (Path('/sys/fs/cgroup') / cgroup.lstrip('/') / 'cgroup.procs').read_text().split(),
                'LOGIN_MAINPID_MEMBERSHIP')
        argv = (process / 'cmdline').read_bytes().split(b'\0')
        for expected in (str(PACKAGE / 'owner-package/continuity_transport.py'),
                         str(PACKAGE / 'owner-package/owner.json'), settings['config_sha256']):
            require(expected.encode() in argv and expected in before.get('ExecStart', ''), 'LOGIN_PROCESS_BINDING')
        environment = dict(item.split(b'=', 1) for item in (process / 'environ').read_bytes().split(b'\0') if b'=' in item)
        require(environment.get(b'INVOCATION_ID', b'').decode() == before['InvocationID'], 'LOGIN_EFFECTIVE_INVOCATION')
        require(environment.get(b'SSH_AUTH_SOCK', b'').decode() == AGENT, 'LOGIN_EFFECTIVE_AGENT')
        namespace = os.open(process / 'ns/mnt', os.O_RDONLY)
        try:
            metadata = os.fstat(namespace)
            namespace_value = dict(device=metadata.st_dev, inode=metadata.st_ino,
                                   comparison='LIVE_PROCESS_ONLY_NOT_CROSS_SESSION_ID')
        finally:
            os.close(namespace)
        require(not poller.poll(0) and sandbox.process_start(pid) == start
                and state_reader(settings['owner_unit']) == before
                and Path('/proc/sys/kernel/random/boot_id').read_text().strip() == boot, 'LOGIN_PROCESS_CHANGED')
        return dict(pid=pid, starttime=start, boot_id=boot, invocation=before['InvocationID'],
                    cgroup=cgroup, namespace=namespace_value, unit=before, uid=UID,
                    operation=settings['operation'], config_sha256=settings['config_sha256'],
                    runtime_sha256=settings['runtime_sha256'], issued_at=settings['issued_at'], expires_at=settings['expires_at'],
                    forward_expires_at=settings['forward_expires_at'])
    finally:
        os.close(descriptor)


def prior_attempts(directory, operation):
    values = []
    for path in sorted(Path(directory).glob('launch-*.intent.json')):
        intent = json.loads(path.read_bytes())
        require(intent.get('operation') == operation, 'LOGIN_FOREIGN_INTENT')
        terminal = path.with_name(path.name.replace('.intent.json', '.result.json'))
        require(terminal.is_file(), 'LOGIN_UNFINISHED_INTENT_NO_REPLAY')
        result = json.loads(terminal.read_bytes())
        require(result.get('operation') == operation and result.get('invocation') == intent.get('invocation'),
                'LOGIN_RESULT_SCOPE')
        require(result.get('status') == 'PASS' and result.get('acknowledged') is True
                and isinstance(result.get('process'), dict), 'LOGIN_UNKNOWN_NO_REPLAY')
        values.append(result['process'])
    return values


def previous_process_gone(observation):
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    if boot != observation['boot_id']:
        return True
    try:
        return sandbox.process_start(observation['pid']) != observation['starttime']
    except (FileNotFoundError, ProcessLookupError):
        return True


def launch_once(settings, accepted, directory=JOURNAL, *, state_reader=user_state,
                observe=process_observation, execute=sandbox.run, invocation=None, now=None):
    directory = Path(directory)
    metadata = directory.lstat()
    require(stat.S_ISDIR(metadata.st_mode) and metadata.st_uid == os.geteuid()
            and stat.S_IMODE(metadata.st_mode) == 0o700 and directory.resolve() == directory, 'LOGIN_JOURNAL_METADATA')
    descriptor = os.open(directory / 'launch.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        metadata = os.fstat(descriptor)
        require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1 and metadata.st_uid == os.geteuid()
                and stat.S_IMODE(metadata.st_mode) == 0o600, 'LOGIN_LOCK_METADATA')
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return dict(status='REFUSED', reason='LOGIN_CONCURRENT_PRESERVED', dispatched=False)
        observed = state_reader(settings['owner_unit'])
        if not accepted.absent(observed):
            return dict(status='PRESERVED', state=observed, dispatched=False,
                        process=observe(settings) if accepted.running(observed) else None)
        previous = prior_attempts(directory, settings['operation'])
        require(all(previous_process_gone(value) for value in previous), 'LOGIN_PREVIOUS_PROCESS_ALIVE')
        current = int(time.time()) if now is None else now
        require(settings['issued_at'] <= current < settings['forward_expires_at'] - 300, 'LOGIN_WINDOW_CLOSED')
        require(settings['expires_at'] - settings['issued_at'] == core.WEEK
                and settings['forward_expires_at'] == settings['expires_at'] - 1, 'LOGIN_WINDOW_BINDING')
        plan, config = accepted.accepted_inputs()
        require(plan['operation'] == settings['operation'] and config['expires_at'] == settings['forward_expires_at'],
                'LOGIN_GENERATION_BINDING')
        require(accepted.usable_agent(AGENT, config), 'LOGIN_AGENT_PROOF')
        accepted.no_orphan()
        require(accepted.absent(state_reader(settings['owner_unit'])), 'LOGIN_OWNER_APPEARED')
        invocation = invocation if invocation is not None else os.environ.get('INVOCATION_ID', '')
        require(re.fullmatch('[a-f0-9]{32}', invocation), 'LOGIN_SYSTEMD_INVOCATION_REQUIRED')
        base = directory / ('launch-' + invocation)
        argv = accepted.command(AGENT)
        intent = dict(operation=settings['operation'], invocation=invocation, status='UNKNOWN',
                      issued_at=settings['issued_at'], expires_at=settings['expires_at'],
                      forward_expires_at=settings['forward_expires_at'], command_sha256=core.digest(core.canonical(argv)),
                      replay='FORBIDDEN', dispatched=False)
        sandbox.save(str(base) + '.intent.json', intent)
        sandbox.save(str(base) + '.dispatch.json', dict(intent, dispatched=True))
        result = dict(operation=settings['operation'], invocation=invocation, status='UNKNOWN', acknowledged=False)
        try:
            response = execute(argv, timeout=15, check=False)
            result.update(acknowledged=True, returncode=response.returncode,
                          stdout_sha256=core.digest(response.stdout), stderr_sha256=core.digest(response.stderr))
            if response.returncode:
                result.update(status='REFUSED', reason='LOGIN_START_REFUSED_NO_REPLAY')
            else:
                result.update(process=observe(settings), status='PASS')
        except Exception as error:
            result.update(reason=type(error).__name__)
            try:
                result['read_only_reconciliation'] = state_reader(settings['owner_unit'])
            except Exception as read_error:
                result['readback_error'] = type(read_error).__name__
        sandbox.save(str(base) + '.result.json', result)
        return result
    finally:
        os.close(descriptor)


def render_units(settings, settings_sha):
    require(settings['owner_unit'] != settings['launcher_unit'], 'LOGIN_UNIT_COLLISION')
    require(re.fullmatch('fc-mesh-owner-login-preview-sandbox-[a-z0-9-]+.service', settings['launcher_unit']),
            'LOGIN_UNIT_SCOPE')
    source = '/opt/fc-source/scripts/owner_week_login_sandbox.py'
    return {
        'fc-login-agent.service': ('[Service]\nType=exec\nRestart=no\nUMask=0077\n'
            'Environment=SSH_AUTH_SOCK=' + AGENT + '\nExecStart=/usr/bin/ssh-agent -D -a ' + AGENT + '\n'
            'ExecStartPost=/usr/bin/ssh-add ' + str(HOME / 'authority') + '\n'),
        settings['launcher_unit']: ('[Unit]\nRequires=fc-login-agent.service\nAfter=fc-login-agent.service\n'
            '[Service]\nType=exec\nRemainAfterExit=yes\nRestart=no\nUMask=0077\n'
            'ExecStart=/usr/bin/python3.14 -I ' + source + ' --login-run ' + settings_sha + '\n'
            '[Install]\nWantedBy=default.target\n')}


def install(spec, owner_config, accepted_raw):
    guest_scope()
    sandbox.validate_spec(spec)
    require(spec['operation'].endswith('-new'), 'LOGIN_SUCCESSOR_ONLY')
    require(not HOME.exists() and not MARKER.exists(), 'LOGIN_INSTALL_EXISTS_NO_REPLAY')
    require(sandbox.unit_state(spec['paths']['owner_unit'], allow_missing=True).get('MainPID', '0') == '0',
            'LOGIN_SYSTEM_OWNER_PRESENT')
    sandbox.save('/opt/fc-test/login-install.intent.json', dict(operation=spec['operation'], status='UNKNOWN', replay='FORBIDDEN'))
    sandbox.run(['groupadd', '-g', str(UID), USER])
    sandbox.run(['useradd', '-u', str(UID), '-g', str(UID), '-M', '-d', str(HOME), '-s', '/bin/sh', USER])
    sandbox.run(['usermod', '-p', '*', USER])
    for path in (HOME, PACKAGE, PACKAGE / 'owner-package', PACKAGE / 'journal', JOURNAL,
                 HOME / '.config', HOME / '.config/systemd', HOME / '.config/systemd/user',
                 HOME / '.config/systemd/user/default.target.wants'):
        path.mkdir(mode=0o700)
        os.chown(path, UID, UID)
    def owned(path, raw, mode=0o400):
        sandbox.put(path, raw, mode)
        os.chown(path, UID, UID)
    for name, source in [('authority', '/opt/fc-test/new'), ('identity.pub', '/opt/fc-test/new.pub'),
                         ('known_hosts', '/opt/fc-test/known_hosts')]:
        owned(HOME / name, Path(source).read_bytes())
    config = dict(owner_config, key=sandbox.binding(HOME / 'identity.pub'), pins=sandbox.binding(HOME / 'known_hosts'))
    runtime = Path(config['guard']).read_bytes()
    require(core.digest(runtime) == spec['runtime_sha256'], 'LOGIN_RUNTIME_PIN')
    owned(PACKAGE / 'owner-package/owner.json', core.canonical(config))
    owned(PACKAGE / 'owner-package/continuity_transport.py', runtime)
    settings = dict(operation=spec['operation'], owner_unit=spec['paths']['owner_unit'],
        launcher_unit='fc-mesh-owner-login-' + spec['operation'] + '.service', issued_at=spec['issued_at'],
        expires_at=spec['expires_at'], forward_expires_at=spec['forward_expires_at'],
        ports=[spec['ports'][node] for node in core.NODES], config_sha256=core.digest(core.canonical(config)),
        runtime_sha256=spec['runtime_sha256'], uid=UID, accepted_pin=core.LOGIN_SOURCE_SHA256,
        launcher_runtime_sha256=core.digest(Path(__file__).read_bytes()))
    plan = dict(operation=spec['operation'], created_at=spec['issued_at'], expires_at=spec['expires_at'],
        forward_expires_at=spec['forward_expires_at'], paths=dict(owner_unit=settings['owner_unit']),
        local=dict(root=str(PACKAGE), agent_socket=AGENT), runtime=dict(sha256=spec['runtime_sha256'],
        source_b64=base64.b64encode(runtime).decode()))
    settings['plan_sha256'] = core.digest(core.canonical(plan))
    owned(PACKAGE / 'plan.json', core.canonical(plan))
    owned(PACKAGE / 'plan.sha256', settings['plan_sha256'] + '\n')
    owned(PACKAGE / 'accepted_login.py', adapt_accepted_source(accepted_raw, settings))
    settings['accepted_source'] = sandbox.binding(PACKAGE / 'accepted_login.py')
    accepted = load_accepted(settings)
    owned(PACKAGE / 'journal/owner-launch-command.json', core.canonical(dict(operation=spec['operation'],
          expires_at=spec['forward_expires_at'], command=accepted.command(AGENT))))
    owned(SETTINGS, core.canonical(settings))
    units = HOME / '.config/systemd/user'
    for name, source in render_units(settings, core.digest(core.canonical(settings))).items():
        owned(units / name, source, 0o600)
    (units / 'default.target.wants' / settings['launcher_unit']).symlink_to('../' + settings['launcher_unit'])
    prepare_pam_session()
    sandbox.save(MARKER, dict(operation=spec['operation'], uid=UID, settings_sha256=core.digest(core.canonical(settings)),
                             premature_start=False, status='PREPARED_NOT_ACTIVATED'))
    return dict(status='PREPARED_NOT_ACTIVATED', settings_sha256=core.digest(core.canonical(settings)))


def prepare_pam_session():
    guest_scope()
    sandbox.put('/etc/systemd/logind.conf.d/fc-login-test.conf', '[Login]\nUserStopDelaySec=0\n', 0o644)
    for path in ('/etc/fc-owner-kvm-test', '/etc/fc-fixture-role'):
        Path(path).chmod(0o644)
    require(not Path('/var/lib/systemd/linger/' + USER).exists(), 'LOGIN_LINGER_FORBIDDEN')
    sandbox.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'sandbox-login-only', '-f', '/opt/fc-test/login-session'])
    sandbox.put(HOME / 'session_authorized_keys', Path('/opt/fc-test/login-session.pub').read_bytes(), 0o600)
    os.chown(HOME / 'session_authorized_keys', UID, UID)
    sandbox.put('/opt/fc-test/login-known-hosts', '[127.0.0.1]:2222 ' +
                ' '.join(Path('/opt/fc-test/host-RU.pub').read_text().split()[:2]) + '\n')
    sandbox.put('/etc/ssh/sshd_config.fc-login', 'Port 2222\nListenAddress 127.0.0.1\n'
        'HostKey /opt/fc-test/host\nPidFile /run/fc-login-sshd.pid\nUsePAM yes\nAllowUsers ' + USER + '\n'
        'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n'
        'AllowTcpForwarding no\nX11Forwarding no\nPermitTunnel no\nStrictModes yes\n'
        'AuthorizedKeysFile ' + str(HOME / 'session_authorized_keys') + '\n')
    sandbox.put('/run/systemd/system/fc-login-sshd.service', '[Service]\nRestart=no\n'
        'ExecStart=/usr/sbin/sshd -D -e -f /etc/ssh/sshd_config.fc-login\n', 0o644)
    sandbox.run(['systemctl', 'daemon-reload'])
    sandbox.run(['systemctl', 'start', 'systemd-logind.service', 'fc-login-sshd.service'])
    require(sandbox.unit_state('user@993.service', allow_missing=True).get('MainPID', '0') == '0',
            'LOGIN_PREMATURE_MANAGER')


def install_native_session():
    guest_scope()
    specification = json.loads(Path('/opt/fc-test/native-executor.json').read_bytes())
    require(specification['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and
            specification['production_credentials'] == [], 'LOGIN_NATIVE_SCOPE')
    require(not HOME.exists() and not MARKER.exists(), 'LOGIN_NATIVE_EXISTS_NO_REPLAY')
    sandbox.save('/opt/fc-test/native-session.intent.json', dict(operation=specification['fixture_operation'],
        status='UNKNOWN', replay='FORBIDDEN'))
    sandbox.run(['groupadd', '-g', str(UID), USER])
    sandbox.run(['useradd', '-u', str(UID), '-g', str(UID), '-M', '-d', str(HOME), '-s', '/bin/sh', USER])
    sandbox.run(['usermod', '-p', '*', USER])
    for path in (HOME, HOME / '.ssh', HOME / '.config', HOME / '.config/systemd',
                 HOME / '.config/systemd/user', HOME / '.config/systemd/user/default.target.wants', HOME / 'native'):
        path.mkdir(mode=0o700)
        os.chown(path, UID, UID)
    for name, source in (('.ssh/id_ed25519', 'native-admin'), ('.ssh/id_ed25519.pub', 'native-admin.pub'),
                         ('identity.pub', 'native-admin.pub'), ('native-known-hosts', 'native-known-hosts'),
                         ('test-signing-key', 'native-signing'), ('test-signing-key.pub', 'native-signing.pub')):
        destination = HOME / name
        sandbox.put(destination, Path('/opt/fc-test', source).read_bytes(), 0o600)
        os.chown(destination, UID, UID)
    unit = HOME / '.config/systemd/user/fc-native-test-agent.service'
    sandbox.put(unit, '[Unit]\nDescription=Disposable native qualification agent\n'
        '[Service]\nType=simple\nEnvironment=SSH_AUTH_SOCK=' + AGENT + '\n'
        'ExecStart=/usr/bin/ssh-agent -D -a ' + AGENT + '\n'
        'ExecStartPost=/usr/bin/python3.14 -I -B /opt/fc-source/scripts/owner_week_login_sandbox.py --native-agent-ready\n'
        'Restart=no\n[Install]\nWantedBy=default.target\n', 0o600)
    os.chown(unit, UID, UID)
    (unit.parent / 'default.target.wants' / unit.name).symlink_to('../' + unit.name)
    prepare_pam_session()
    result = dict(operation=specification['fixture_operation'], uid=UID, home=str(HOME), agent=AGENT,
        agent_unit=sandbox.binding(unit), status='PREPARED_NOT_ACTIVATED', accepted_generation=False)
    sandbox.save('/opt/fc-test/native-session.json', result)
    return result


def native_agent_ready():
    guest_scope(user=True)
    public = HOME / 'identity.pub'
    raw = core.read_bound(public, core.binding(public))
    expected = b' '.join(raw.split()[:2])
    require(raw.startswith(b'ssh-ed25519 ') and len(raw.split()) in (2, 3), 'LOGIN_NATIVE_AGENT_KEY')
    environment = dict(os.environ, SSH_AUTH_SOCK=AGENT)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = sandbox.run(['/usr/bin/ssh-add', '-L'], env=environment, check=False)
        if result.returncode in (0, 1):
            break
        time.sleep(.05)
    else:
        raise ValueError('LOGIN_NATIVE_AGENT_SOCKET_UNAVAILABLE')
    if result.returncode == 1:
        sandbox.run(['/usr/bin/ssh-add', str(HOME / '.ssh/id_ed25519')], env=environment)
    actual = sandbox.run(['/usr/bin/ssh-add', '-L'], env=environment).stdout.splitlines()
    require([b' '.join(line.split()[:2]) for line in actual] == [expected], 'LOGIN_NATIVE_AGENT_FOREIGN_KEY')
    before = Path(AGENT).stat()
    require(before.st_uid == UID and stat.S_ISSOCK(before.st_mode), 'LOGIN_NATIVE_AGENT_CUSTODY')
    sandbox.run(['/usr/bin/ssh-add', '-T', str(public)], env=environment)
    after = Path(AGENT).stat()
    require((before.st_dev, before.st_ino, before.st_uid) == (after.st_dev, after.st_ino, after.st_uid),
            'LOGIN_NATIVE_AGENT_CHANGED')
    return dict(uid=UID, signature_verified=True, socket_inode=after.st_ino, socket_device=after.st_dev)


def session_open(attempt):
    guest_scope()
    require(type(attempt) is int and attempt in (1, 2), 'LOGIN_SESSION_ATTEMPT')
    require(not SESSIONS, 'LOGIN_SESSION_ALREADY_OPEN')
    sandbox.save('/opt/fc-test/login-session-' + str(attempt) + '.intent.json', dict(attempt=attempt, status='UNKNOWN', replay='FORBIDDEN'))
    argv = ['ssh', '-F', '/dev/null', '-T', '-p', '2222', '-i', '/opt/fc-test/login-session',
            '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=/opt/fc-test/login-known-hosts', '-o', 'ConnectTimeout=5',
            USER + '@127.0.0.1', '/bin/cat >/dev/null']
    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    SESSIONS[attempt] = process
    return dict(status='DISPATCHED_NOT_YET_VERIFIED', pid=process.pid, starttime=sandbox.process_start(process.pid))


def session_close(attempt):
    guest_scope()
    require(attempt in SESSIONS, 'LOGIN_SESSION_NOT_OWNED')
    sandbox.save('/opt/fc-test/login-logout-' + str(attempt) + '.intent.json', dict(attempt=attempt, status='UNKNOWN', replay='FORBIDDEN'))
    process = SESSIONS[attempt]
    identity = dict(pid=process.pid, starttime=sandbox.process_start(process.pid))
    process.stdin.close()
    process.wait(timeout=20)
    require(process.returncode == 0, 'LOGIN_SESSION_EXIT')
    del SESSIONS[attempt]
    CLOSED_SESSIONS[attempt] = dict(identity, returncode=process.returncode, acknowledged=True)
    return dict(status='SSH_SESSION_CLOSED_USER_MANAGER_VERIFICATION_REQUIRED', returncode=process.returncode)


def as_user(arguments, *, check=True):
    return sandbox.run(['runuser', '-u', USER, '--', 'env', 'XDG_RUNTIME_DIR=/run/user/993',
        'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/993/bus', *arguments], check=check)


def login_properties(kind, identity, names, observations):
    argv = ['loginctl', 'show-' + kind, str(identity)]
    for name in names:
        argv.extend(['-p', name])
    observed = dict(argv=argv, returncode='UNKNOWN', properties={}, parse='UNKNOWN')
    observations.append(observed)
    result = sandbox.run(argv, check=False)
    observed['returncode'] = result.returncode
    observed['parse'] = 'COMMAND_ERROR'
    require(result.returncode == 0, 'LOGINCTL_COMMAND_ERROR')
    observed['parse'] = 'EMPTY_RESPONSE'
    require(bool(result.stdout.strip()), 'LOGINCTL_EMPTY_RESPONSE')
    observed['parse'] = 'MALFORMED_RESPONSE'
    for line in result.stdout.decode('utf-8', errors='strict').splitlines():
        name, separator, value = line.partition('=')
        require(separator and name in names and name not in observed['properties'] and len(value) < 1024,
                'LOGINCTL_MALFORMED_RESPONSE')
        observed['properties'][name] = value
    observed['parse'] = 'MISSING_PROPERTY'
    require(set(observed['properties']) == set(names), 'LOGINCTL_MISSING_PROPERTY')
    observed['parse'] = 'COMPLETE'
    return observed['properties']


def session_process(session, manager, sshd):
    pid = int(session['Leader'])
    start = sandbox.process_start(pid)
    cgroup = Path('/proc/' + str(pid) + '/cgroup').read_text()
    argv = Path('/proc/' + str(pid) + '/cmdline').read_bytes().split(b'\0')
    parents = sandbox.ancestors(pid)
    status = Path('/proc/' + str(pid) + '/status').read_text().splitlines()
    uids = [int(value) for value in next(line for line in status if line.startswith('Uid:')).split()[1:]]
    require(len(uids) == 4 and len(set(uids)) == 1 and uids[0] in (0, UID), 'LOGIN_SESSION_PROCESS_UID')
    if session['Class'] == 'user':
        require(int(sshd['MainPID']) in parents and any(b'sshd' in part for part in argv),
                'LOGIN_PAM_PROCESS_BINDING')
        require('/session-' + session['Id'] + '.scope' in cgroup, 'LOGIN_PAM_CGROUP')
    else:
        require('/user@993.service/' in cgroup or cgroup.rstrip().endswith('/user@993.service'),
                'LOGIN_MANAGER_CGROUP')
        require(pid == int(manager['MainPID']) or int(manager['MainPID']) in parents, 'LOGIN_MANAGER_LEADER')
    require(sandbox.process_start(pid) == start, 'LOGIN_SESSION_PROCESS_CHANGED')
    return dict(pid=pid, starttime=start, cgroup=cgroup, ancestors=parents, uids=uids)


def validate_sessions(user, sessions, manager, sshd, bind=session_process):
    require(user['Linger'] == 'no' and user['State'] == 'active', 'LOGIN_USER_STATE')
    identifiers = user['Sessions'].split()
    require(bool(identifiers), 'LOGIN_NO_USER_SESSION')
    require(len(identifiers) == len(set(identifiers)) and set(identifiers) == set(sessions), 'LOGIN_SESSION_INVENTORY')
    require(manager.get('read_returncode') == 0 and manager.get('ActiveState') == 'active'
            and manager.get('SubState') == 'running' and int(manager['MainPID']) > 0
            and re.fullmatch('[a-f0-9]{32}', manager['InvocationID']), 'LOGIN_MANAGER_STATE')
    users, managers, bindings = [], [], {}
    for identifier in sorted(sessions):
        session = sessions[identifier]
        require(all(name in session for name in SESSION_PROPERTIES), 'LOGIN_SESSION_MISSING_PROPERTY')
        require(session['Id'] == identifier and session['User'] == str(UID) and session['Name'] == USER,
                'LOGIN_SESSION_IDENTITY')
        require(session['Leader'].isdigit() and int(session['Leader']) > 0
                and session['State'] in ('active', 'online'), 'LOGIN_SESSION_VALUE')
        if session['Class'] == 'user':
            require(session['Service'] == 'sshd' and session['Remote'] == 'yes' and session['State'] == 'active',
                    'LOGIN_PAM_SESSION_BINDING')
            users.append(session)
        elif session['Class'] in ('manager', 'manager-early'):
            require(session['Service'] == 'systemd-user' and session['Remote'] == 'no', 'LOGIN_MANAGER_SESSION_BINDING')
            managers.append(session)
        else:
            raise core.Rejected('LOGIN_UNKNOWN_SESSION_CLASS')
        bindings[identifier] = bind(session, manager, sshd)
    require(len(users) == 1 and len(managers) <= 1, 'LOGIN_PAM_SESSION_COUNT')
    return dict(session=users[0], manager_sessions=managers, process_bindings=bindings)


def pam_observation(manager):
    observed = dict(status='UNKNOWN', commands=[], classes={}, result='UNKNOWN')
    try:
        user = login_properties('user', UID, USER_PROPERTIES, observed['commands'])
        sessions = {}
        for identifier in user['Sessions'].split():
            require(re.fullmatch('[a-zA-Z0-9]+', identifier), 'LOGIN_SESSION_ID_FORMAT')
            sessions[identifier] = login_properties('session', identifier, SESSION_PROPERTIES, observed['commands'])
            observed['classes'][identifier] = sessions[identifier]['Class']
        sshd = sandbox.unit_state('fc-login-sshd.service')
        observed['sshd'] = sshd
        require(sshd.get('ActiveState') == 'active' and sshd.get('SubState') == 'running'
                and int(sshd['MainPID']) > 1, 'LOGIN_SSHD_STATE')
        manager_start = sandbox.process_start(int(manager['MainPID']))
        parsed = validate_sessions(user, sessions, manager, sshd)
        require(login_properties('user', UID, USER_PROPERTIES, observed['commands']) == user, 'LOGIN_USER_CHANGED')
        for identifier, session in sessions.items():
            require(login_properties('session', identifier, SESSION_PROPERTIES, observed['commands']) == session,
                    'LOGIN_SESSION_CHANGED')
            require(sandbox.process_start(int(session['Leader'])) == parsed['process_bindings'][identifier]['starttime'],
                    'LOGIN_SESSION_PROCESS_CHANGED')
        require(sandbox.unit_state('user@993.service', allow_missing=True) == manager, 'LOGIN_MANAGER_CHANGED')
        require(sandbox.process_start(int(manager['MainPID'])) == manager_start
                and sandbox.unit_state('fc-login-sshd.service') == sshd, 'LOGIN_PAM_MANAGER_PROCESS_CHANGED')
        observed.update(status='PASS', result=parsed, user=user,
                        manager_process=dict(pid=int(manager['MainPID']), starttime=manager_start))
        return observed
    except Exception as error:
        observed['first_refusal'] = str(error)[:160] if isinstance(error, core.Rejected) else type(error).__name__
        raise
    finally:
        sandbox.save('/opt/fc-test/login-observation-' + str(time.monotonic_ns()) + '.result.json', observed)


def readback():
    marker = json.loads(MARKER.read_bytes())
    result = as_user(['/usr/bin/python3.14', '-I', str(Path(__file__)), '--observe', marker['settings_sha256']], check=False)
    journal = {path.name: json.loads(path.read_bytes()) for path in JOURNAL.glob('*.json')}
    value = dict(status='UNKNOWN', user_manager=sandbox.unit_state('user@993.service', allow_missing=True),
        journal=journal, acknowledged=result.returncode == 0)
    if result.returncode == 0:
        value.update(status='PASS', observation=json.loads(result.stdout))
        value['pam'] = pam_observation(value['user_manager'])
        value['session'] = value['pam']['result']['session']
    else:
        value.update(error_sha256=core.digest(result.stderr), error_type='USER_OBSERVATION_REFUSED')
    return value


def route_chain(spec, node, observed):
    port = spec['ports'][node]
    socket_unit = sandbox.unit_state(spec['paths']['socket_units'][node])
    proxy_unit = sandbox.unit_state(spec['paths']['proxy_units'][node])
    require(socket_unit.get('ActiveState') == 'active' and socket_unit.get('Listen') == spec['paths']['sockets'][node] + ' (Stream)'
            and socket_unit.get('Triggers', '').split() == [spec['paths']['proxy_units'][node]], 'LOGIN_SOCKET_UNIT')
    require(re.findall(r'127\.0\.0\.1:[0-9]+', proxy_unit.get('ExecStart', '')) == ['127.0.0.1:' + str(port)],
            'LOGIN_PROXY_DESTINATION')
    for unit in (socket_unit, proxy_unit):
        fragment = unit.get('FragmentPath')
        component = next((entry for entry in spec['components'].values() if entry['path'] == fragment), None)
        require(component is not None and sandbox.binding(fragment)['sha256'] == component['sha256'], 'LOGIN_UNIT_BYTES')
    metadata = Path(spec['paths']['sockets'][node]).lstat()
    require(stat.S_ISSOCK(metadata.st_mode) and metadata.st_uid == 0 and metadata.st_gid == 982
            and stat.S_IMODE(metadata.st_mode) == 0o660, 'LOGIN_SOCKET_METADATA')
    rows = [line.split() for line in Path('/proc/net/tcp').read_text().splitlines()[1:]]
    listeners = [row for row in rows if row[1] == '0100007F:' + format(port, '04X') and row[3] == '0A']
    require(len(listeners) == 1, 'LOGIN_LISTENER')
    inode = 'socket:[' + listeners[0][9] + ']'
    historical = [json.loads(path.read_bytes()) for path in (Path(spec['paths']['audit']) / 'sessions').glob('*-attached.json')]
    live = []
    for receipt in historical:
        try:
            if sandbox.process_start(receipt['pid']) == receipt['start'] and inode in sandbox.process_fds(receipt['pid']):
                live.append(receipt)
        except (FileNotFoundError, ProcessLookupError):
            pass
    require(len(live) == 1 and live[0]['expires_at'] == spec['forward_expires_at']
            and inode in live[0]['descriptors'], 'LOGIN_ATTACHED_SESSION')
    forwards = [json.loads(path.read_bytes()) for path in Path('/opt/fc-test').glob('login-forward-*.json')]
    matches = [value for value in forwards if live[0]['pid'] in value['ancestors']]
    require(len(matches) == 1, 'LOGIN_FORWARD_SESSION')
    forward = matches[0]
    require(forward['operation'] == spec['operation'] and forward['generation'] == 'new', 'LOGIN_FORWARD_GENERATION')
    config = json.loads((PACKAGE / 'owner-package/owner.json').read_bytes())
    require(forward['watchdog_sha256'] == config['guard_sha256'], 'LOGIN_GUARD_BINDING')
    connection = forward['connection'].split()
    require(connection[0] == connection[2] == '127.0.0.1', 'LOGIN_FORWARD_SCOPE')
    connected = [row for row in rows if row[1] == '0100007F:' + format(int(connection[1]), '04X')
                 and row[2] == '0100007F:0016' and row[3] == '01']
    require(len(connected) == 1, 'LOGIN_OWNER_CONNECTION')
    pid = observed['pid']
    require(sandbox.process_start(pid) == observed['starttime'], 'LOGIN_OWNER_STARTTIME')
    children = Path('/proc/' + str(pid) + '/task/' + str(pid) + '/children').read_text().split()
    clients = [child for child in children if 'socket:[' + connected[0][9] + ']' in sandbox.process_fds(child)]
    require(len(clients) == 1, 'LOGIN_OWNER_CLIENT')
    argv = Path('/proc/' + clients[0] + '/cmdline').read_bytes().split(b'\0')
    for selected in core.NODES:
        require(('127.0.0.1:' + str(spec['ports'][selected]) + ':' + sandbox.GATEWAYS[selected] + ':22').encode() in argv,
                'LOGIN_OWNER_DESTINATION')
    return dict(socket=dict(device=metadata.st_dev, inode=metadata.st_ino), socket_unit=socket_unit,
        proxy_unit=proxy_unit, listener_inode=listeners[0][9], session=live[0], forward=forward,
        owner=observed, owner_client=dict(pid=int(clients[0]), starttime=sandbox.process_start(clients[0])),
        historical_attached_count=len(historical), historical_forward_count=len(forwards), gateway=node)


def verify_routes(attempt):
    require(type(attempt) is int and attempt in (1, 2), 'LOGIN_ROUTE_ATTEMPT')
    sandbox.save('/opt/fc-test/login-route-' + str(attempt) + '.intent.json',
                 dict(attempt=attempt, status='UNKNOWN', replay='FORBIDDEN'))
    before = readback()
    require(before['status'] == 'PASS', 'LOGIN_OWNER_UNVERIFIED')
    require(attempt not in OWNER_PIDFDS, 'LOGIN_PIDFD_ALREADY_RESERVED')
    OWNER_PIDFDS[attempt] = os.pidfd_open(before['observation']['process']['pid'])
    spec = json.loads(Path('/opt/fc-test/new.json').read_bytes())
    results = {}
    for node in core.NODES:
        chain = route_chain(spec, node, before['observation']['process'])
        proxy = '/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_service_sandbox.py --proxy ' + spec['paths']['sockets'][node]
        response = sandbox.run(['ssh', '-F', '/dev/null', '-i', '/opt/fc-test/new', '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile=/opt/fc-test/known_hosts',
            '-o', 'ConnectTimeout=3', '-o', 'ConnectionAttempts=1', '-o', 'ProxyCommand=' + proxy,
            'root@' + sandbox.GATEWAYS[node], 'fixture-read-only'])
        record = json.loads(response.stdout)
        validate_receiver(record, node, 'new')
        results[node] = dict(chain=chain, record=record)
        after_chain = route_chain(spec, node, before['observation']['process'])
        require(all(after_chain[name] == chain[name] for name in
            ('socket', 'listener_inode', 'session', 'forward', 'owner', 'owner_client')), 'LOGIN_ROUTE_CHANGED')
    after = readback()
    require(after['status'] == 'PASS' and after['observation']['process'] == before['observation']['process'],
            'LOGIN_OWNER_CHANGED_DURING_ROUTES')
    sandbox.save('/opt/fc-test/login-route-' + str(attempt) + '.result.json', results)
    return dict(status='PASS', attempt=attempt, routes=results, before=before, after=after)


def validate_receiver(record, node, generation):
    require(isinstance(record, dict) and record['node'] == node.upper() and record['generation'] == generation
            and record['action'] == 'fixture-read-only', 'LOGIN_RECEIVER_RESPONSE')
    require(type(record['at']) in (int, float) and math.isfinite(record['at']) and record['at'] > 0,
            'LOGIN_RECEIVER_OBSERVATION_TIME')
    connection = record['connection'].split()
    source = next(link[2] for link in sandbox.LINKS['RU'] if link[0] == node)
    require(len(connection) == 4 and connection[0] == source and connection[2] == sandbox.GATEWAYS[node]
            and connection[3] == '22' and connection[1].isdigit() and 0 < int(connection[1]) < 65536,
            'LOGIN_RECEIVER_CONNECTION')


def forwarding_ready():
    observed = readback()
    if observed['status'] != 'PASS':
        return observed
    spec = json.loads(Path('/opt/fc-test/new.json').read_bytes())
    chains = {}
    try:
        for node in core.NODES:
            chains[node] = route_chain(spec, node, observed['observation']['process'])
    except core.Rejected as error:
        if str(error) not in ('LOGIN_LISTENER', 'LOGIN_ATTACHED_SESSION', 'LOGIN_FORWARD_SESSION',
                              'LOGIN_OWNER_CONNECTION', 'LOGIN_OWNER_CLIENT'):
            raise
        return dict(status='WAITING', first_condition=str(error), routes=chains, observation=observed)
    after = readback()
    require(after == observed, 'LOGIN_READY_PROCESS_CHANGED')
    return dict(status='PASS', routes=chains, observation=observed)


def logout_observation(attempt, previous, session):
    observed = dict(status='UNKNOWN', attempt=attempt, process=previous, session=session)
    try:
        require(attempt in CLOSED_SESSIONS, 'LOGIN_SSH_CLOSE_UNACKNOWLEDGED')
        observed['ssh_close'] = CLOSED_SESSIONS[attempt]
        result = sandbox.run(['loginctl', 'list-sessions', '--no-legend', '--no-pager'], check=False)
        observed['list_returncode'] = result.returncode
        require(result.returncode == 0, 'LOGIN_LOGOUT_LIST_ERROR')
        rows = [line.split() for line in result.stdout.decode().splitlines() if line.strip()]
        require(all(len(row) >= 3 and row[1].isdigit() for row in rows), 'LOGIN_LOGOUT_LIST_MALFORMED')
        observed['remaining_sessions'] = [row[0] for row in rows if row[1] == str(UID)]
        observed['session_absent'] = not observed['remaining_sessions'] and all(row[0] != session['Id'] for row in rows)
        require(attempt in OWNER_PIDFDS, 'LOGIN_PIDFD_NOT_RESERVED')
        poller = select.poll()
        poller.register(OWNER_PIDFDS[attempt], select.POLLIN)
        observed['pidfd_exited'] = bool(poller.poll(0))
        observed['old_process_gone'] = previous_process_gone(previous)
        cgroup = Path('/sys/fs/cgroup') / previous['cgroup'].lstrip('/') / 'cgroup.procs'
        try:
            observed['cgroup_empty'] = not cgroup.read_text().strip()
        except FileNotFoundError:
            observed['cgroup_empty'] = True
        manager = sandbox.unit_state('user@993.service', allow_missing=True)
        observed['manager'] = manager
        require(manager.get('read_returncode') == 0 and all(name in manager for name in ('MainPID', 'ActiveState', 'SubState')),
                'LOGIN_LOGOUT_MANAGER_READ_ERROR')
        observed['manager_stopped'] = (manager['MainPID'], manager['ActiveState'], manager['SubState']) == ('0', 'inactive', 'dead')
        try:
            Path(AGENT).lstat()
            observed['agent_socket_absent'] = False
        except FileNotFoundError:
            observed['agent_socket_absent'] = True
        spec = json.loads(Path('/opt/fc-test/new.json').read_bytes())
        listeners = [line.split()[1] for line in Path('/proc/net/tcp').read_text().splitlines()[1:] if line.split()[3] == '0A']
        observed['listeners_absent'] = all('0100007F:' + format(port, '04X') not in listeners for port in spec['ports'].values())
        observed['status'] = 'PASS' if all(observed[name] is True for name in
            ('session_absent', 'pidfd_exited', 'old_process_gone', 'cgroup_empty', 'manager_stopped',
             'agent_socket_absent', 'listeners_absent')) else 'WAITING'
        return observed
    except Exception as error:
        observed['first_refusal'] = str(error)[:160] if isinstance(error, core.Rejected) else type(error).__name__
        raise
    finally:
        sandbox.save('/opt/fc-test/login-logout-observation-' + str(time.monotonic_ns()) + '.result.json', observed)


def guest_action(action, request):
    guest_scope()
    if action == 'login-native-prepare':
        return install_native_session()
    if action.startswith('login-native-'):
        require(Path('/opt/fc-test/native-session.json').is_file(), 'LOGIN_NATIVE_NOT_PREPARED')
        if action == 'login-native-open':
            return session_open(request['attempt'])
        if action == 'login-native-close':
            return session_close(request['attempt'])
        if action == 'login-native-pam':
            return pam_observation(sandbox.unit_state('user@993.service', allow_missing=True))
        if action == 'login-native-closed':
            require(request['attempt'] in CLOSED_SESSIONS and not SESSIONS, 'LOGIN_NATIVE_NOT_CLOSED')
            state = sandbox.unit_state('user@993.service', allow_missing=True)
            require(state.get('MainPID', '0') == '0' and state.get('ActiveState') in ('inactive', 'failed'),
                    'LOGIN_NATIVE_MANAGER_REMAINS')
            require(not Path('/var/lib/systemd/linger/' + USER).exists(), 'LOGIN_LINGER_FORBIDDEN')
            return dict(closed=CLOSED_SESSIONS[request['attempt']], manager=state, linger=False,
                        observation='PAM_CLOSED_OWNER_DRAIN_STILL_REQUIRES_INDEPENDENT_READBACK')
        raise core.Rejected('LOGIN_NATIVE_ACTION')
    require(MARKER.is_file(), 'LOGIN_NOT_PREPARED')
    if action == 'login-open':
        return session_open(request['attempt'])
    if action == 'login-close':
        return session_close(request['attempt'])
    if action == 'login-readback':
        return readback()
    if action == 'login-ready':
        return forwarding_ready()
    if action == 'login-logout-observe':
        return logout_observation(request['attempt'], request['process'], request['session'])
    if action == 'login-verify':
        return verify_routes(request['attempt'])
    if action == 'login-repeat':
        from concurrent.futures import ThreadPoolExecutor
        marker = json.loads(MARKER.read_bytes())
        command = ['/usr/bin/python3.14', '-I', str(Path(__file__)), '--login-run', marker['settings_sha256']]
        before = readback()
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda unused: as_user(command, check=False), range(2)))
        parsed = [json.loads(reply.stdout) for reply in replies]
        require(all(value['status'] in ('PRESERVED', 'REFUSED') and value.get('dispatched') is False for value in parsed),
                'LOGIN_REPEAT_DISPATCHED')
        after = readback()
        require(before == after, 'LOGIN_REPEAT_CHANGED_OWNER')
        return dict(status='PASS', attempt=request['attempt'], replies=parsed, observation=after)
    if action == 'login-ended':
        observed = logout_observation(request['attempt'], request['process'], request['session'])
        require(observed['status'] == 'PASS', 'LOGIN_LOGOUT_NOT_COMPLETE')
        os.close(OWNER_PIDFDS.pop(request['attempt']))
        return observed
    raise core.Rejected('LOGIN_ACTION')


def rehearse(controller, guests, root, outcome):
    from scripts.owner_week_sandbox_errors import GuestRefusal
    outcome.update(selected_native_consumer='login-recovery', login=dict(status='UNKNOWN', attempts=[], ended=[], repeated=[]))
    def request(action, **fields):
        path = root / ('login-' + action + '-' + str(fields.get('attempt', 0)))
        outcome['active_stage'] = action.upper()
        sandbox.save(str(path) + '.intent.json', dict(action=action, fields=fields, status='UNKNOWN', replay='FORBIDDEN'))
        sandbox.save(str(path) + '.dispatch.json', dict(dispatched=True))
        try:
            value = controller.request(action, **fields)
        except GuestRefusal:
            sandbox.save(str(path) + '.result.json', dict(status='REFUSED', acknowledged=True))
            raise
        except Exception as error:
            sandbox.save(str(path) + '.result.json', dict(status='UNKNOWN', acknowledged=False,
                dispatched=True, error_type=type(error).__name__, replay='FORBIDDEN'))
            try:
                if action in ('login-close', 'login-ended'):
                    readback = controller.request('login-logout-observe', **fields)
                else:
                    readback = controller.request('login-readback')
                sandbox.save(str(path) + '.readback.json', readback)
            finally:
                raise
        sandbox.save(str(path) + '.result.json', dict(status='ACKNOWLEDGED', value=value))
        return value
    request('stage', generation='old')
    outcome['predecessor_before'] = controller.request('verify', generation='old')
    request('stage', generation='new', attempt=1)
    spec = json.loads((root / 'new.json').read_bytes())
    outcome['login']['binding'] = {name: spec[name] for name in
        ('operation', 'issued_at', 'expires_at', 'forward_expires_at', 'runtime_sha256', 'ports', 'paths')}
    original = None
    for attempt in (1, 2):
        opened = request('login-open', attempt=attempt)
        deadline = time.monotonic() + 20
        while True:
            require(time.monotonic() < deadline, 'LOGIN_AUTOSTART_DEADLINE')
            observed = controller.request('login-ready', _timeout=deadline - time.monotonic())
            sandbox.save(root / ('login-observation-' + str(time.monotonic_ns()) + '.json'), observed)
            if observed['status'] == 'PASS':
                break
            require(time.monotonic() < deadline, 'LOGIN_AUTOSTART_DEADLINE')
            time.sleep(.2)
        before = {node: guests[node.upper()].request('diagnostics')['requests'].splitlines() for node in core.NODES}
        verified = request('login-verify', attempt=attempt)
        verified['ssh_open'] = opened
        for node in core.NODES:
            after = guests[node.upper()].request('diagnostics')['requests'].splitlines()
            require(after[:len(before[node])] == before[node] and len(after) == len(before[node]) + 1
                    and json.loads(after[-1]) == verified['routes'][node]['record'], 'LOGIN_INDEPENDENT_RECEIVER')
            verified['routes'][node]['independent_receiver'] = json.loads(after[-1])
            verified['routes'][node]['receiver_delta'] = dict(before=before[node], after=after)
        process = verified['before']['observation']['process']
        if original is not None:
            require(process['invocation'] != original['invocation'] and
                    (process['pid'], process['starttime']) != (original['pid'], original['starttime']), 'LOGIN_SESSION_IDENTITY_REUSED')
            for name in ('operation', 'config_sha256', 'runtime_sha256', 'issued_at', 'expires_at', 'forward_expires_at'):
                require(process[name] == original[name], 'LOGIN_AUTHORITY_CHANGED')
            require(verified['before']['observation']['authority'] == outcome['login']['attempts'][0]['before']['observation']['authority'],
                    'LOGIN_AUTHORITY_BYTES_CHANGED')
            previous = outcome['login']['attempts'][0]['before']
            require(verified['before']['session']['Id'] != previous['session']['Id'] and
                    verified['before']['user_manager']['InvocationID'] != previous['user_manager']['InvocationID'],
                    'LOGIN_USER_MANAGER_SESSION_REUSED')
        else:
            original = process
        outcome['login']['repeated'].append(request('login-repeat', attempt=attempt))
        for node in core.NODES:
            records = guests[node.upper()].request('diagnostics')['requests'].splitlines()
            require(records == verified['routes'][node]['receiver_delta']['after'], 'LOGIN_REPEAT_RECEIVER_DISPATCH')
        outcome['login']['attempts'].append(verified)
        request('login-close', attempt=attempt, process=process, session=verified['before']['session'])
        deadline = time.monotonic() + 8
        while True:
            require(time.monotonic() < deadline, 'LOGIN_LOGOUT_DEADLINE')
            observed = controller.request('login-logout-observe', attempt=attempt, process=process,
                                          session=verified['before']['session'], _timeout=deadline - time.monotonic())
            sandbox.save(root / ('logout-observation-' + str(time.monotonic_ns()) + '.json'), observed)
            if observed['status'] == 'PASS':
                break
            require(time.monotonic() < deadline, 'LOGIN_LOGOUT_DEADLINE')
            time.sleep(.1)
        outcome['login']['ended'].append(request('login-ended', attempt=attempt, process=process,
                                                session=verified['before']['session']))
    outcome['predecessor_after'] = controller.request('verify', generation='old')
    outcome['login']['final_receivers'] = {node: [json.loads(line) for line in
        guests[node.upper()].request('diagnostics')['requests'].splitlines()] for node in core.NODES}
    outcome['login'].update(status='PASS', timer_qualification='NOT_RUN', scheduled_issuance='NOT_RUN')
    outcome['native_consumers']['login-recovery'] = 'PASS'
    outcome['status'] = 'TRANSPORT_QUALIFIED_LOGIN_RECOVERY_PASS'
    require(functional_acceptance(outcome) == 'PASS', 'LOGIN_FUNCTIONAL_EVIDENCE_INCOMPLETE')
    sandbox.save(root / 'login-functional.json', outcome['login'])


def functional_acceptance(outcome):
    try:
        report = outcome['login']
        require(report['status'] == 'PASS' and all(type(report[name]) is list and len(report[name]) == 2
                for name in ('attempts', 'ended', 'repeated')), 'LOGIN_REPORT_SHAPE')
        expected = report['binding']
        require(expected['operation'].startswith('preview-sandbox-') and expected['operation'].endswith('-new'), 'LOGIN_REPORT_SCOPE')
        require(all(type(expected[name]) is int for name in ('issued_at', 'expires_at', 'forward_expires_at'))
                and expected['expires_at'] - expected['issued_at'] == 604800
                and expected['forward_expires_at'] == expected['expires_at'] - 1, 'LOGIN_REPORT_EXPIRY')
        for name in ('predecessor_before', 'predecessor_after'):
            require(set(outcome[name]) == set(core.NODES), 'LOGIN_PREDECESSOR_MISSING')
            for node, record in outcome[name].items():
                validate_receiver(record, node, 'old')
        identities, sessions, managers, authorities, agents = [], [], [], [], []
        manager_processes = []
        prior_journal = {}
        seen_records = set()
        for number, attempt in enumerate(report['attempts'], 1):
            require(type(attempt['attempt']) is int and attempt['attempt'] == number and attempt['status'] == 'PASS'
                    and set(attempt['routes']) == set(core.NODES), 'LOGIN_ATTEMPT_SHAPE')
            before, after = attempt['before'], attempt['after']
            require(before['status'] == after['status'] == 'PASS' and before['acknowledged'] is True
                    and after['acknowledged'] is True and before == after, 'LOGIN_OBSERVATION_CHANGED')
            observed = before['observation']
            require(observed['status'] == 'PASS', 'LOGIN_PROCESS_OBSERVATION')
            process = observed['process']
            require(type(process['pid']) is int and process['pid'] > 1 and process['uid'] == UID
                    and str(process['starttime']).isdigit() and int(process['starttime']) > 0
                    and re.fullmatch('[a-f0-9-]{36}', process['boot_id'])
                    and re.fullmatch('[a-f0-9]{32}', process['invocation']), 'LOGIN_PROCESS_IDENTITY')
            for name in ('operation', 'issued_at', 'expires_at', 'forward_expires_at', 'runtime_sha256'):
                require(process[name] == expected[name], 'LOGIN_REPORT_BINDING')
            unit = process['unit']
            require(unit['MainPID'] == str(process['pid']) and unit['InvocationID'] == process['invocation']
                    and unit['ActiveState'] == 'active' and unit['SubState'] == 'running'
                    and unit['ControlGroup'] == process['cgroup'] and unit['Id'] == expected['paths']['owner_unit']
                    and process['cgroup'].startswith('/user.slice/user-993.slice/user@993.service/'), 'LOGIN_UNIT_REPORT')
            require(all(value in unit['ExecStart'] for value in (str(PACKAGE / 'owner-package/continuity_transport.py'),
                    str(PACKAGE / 'owner-package/owner.json'), process['config_sha256'])), 'LOGIN_RUNTIME_REPORT')
            require(process['namespace']['inode'] > 0 and process['namespace']['device'] >= 0, 'LOGIN_NAMESPACE_REPORT')
            require(observed['agent']['uid'] == UID and observed['agent']['signature_valid'] is True
                    and observed['agent']['inode'] > 0, 'LOGIN_AGENT_REPORT')
            authority = observed['authority']
            require(set(authority) == {'private', 'public', 'plan', 'config'}, 'LOGIN_AUTHORITY_REPORT')
            authority_paths = dict(private=str(HOME / 'authority'), public=str(HOME / 'identity.pub'),
                plan=str(PACKAGE / 'plan.json'), config=str(PACKAGE / 'owner-package/owner.json'))
            for name, value in authority.items():
                require(value['uid'] == UID and value['gid'] == UID and value['mode'] == 0o400
                        and value['path'] == authority_paths[name]
                        and re.fullmatch('[a-f0-9]{64}', value['sha256']), 'LOGIN_AUTHORITY_METADATA')
            require(authority['config']['sha256'] == process['config_sha256'], 'LOGIN_CONFIG_REPORT')
            require(observed['launcher']['ActiveState'] == 'active' and observed['launcher']['UnitFileState'] == 'enabled',
                    'LOGIN_LAUNCHER_REPORT')
            journal = before['journal']
            intent_names = [name for name in journal if name.endswith('.intent.json')]
            require(len(intent_names) == number and len(journal) == 3 * number
                    and all(journal.get(name) == value for name, value in prior_journal.items()), 'LOGIN_JOURNAL_INVENTORY')
            for name in intent_names:
                intent = journal[name]
                dispatch = journal[name.replace('.intent.json', '.dispatch.json')]
                terminal = journal[name.replace('.intent.json', '.result.json')]
                require(intent['operation'] == expected['operation'] and intent['replay'] == 'FORBIDDEN'
                        and intent['dispatched'] is False and dispatch == dict(intent, dispatched=True)
                        and terminal['status'] == 'PASS' and terminal['acknowledged'] is True and terminal['returncode'] == 0
                        and terminal['operation'] == expected['operation'] and terminal['invocation'] == intent['invocation'],
                        'LOGIN_JOURNAL_UNKNOWN_OR_REPLAY')
                require(all(intent[field] == expected[field] for field in ('issued_at', 'expires_at', 'forward_expires_at')),
                        'LOGIN_JOURNAL_EXPIRY')
            current_launch = 'launch-' + observed['launcher']['InvocationID'] + '.result.json'
            require(current_launch not in prior_journal and all(journal[current_launch]['process'][name] == process[name]
                for name in ('pid', 'starttime', 'boot_id', 'invocation', 'operation', 'config_sha256', 'runtime_sha256')),
                'LOGIN_JOURNAL_PROCESS')
            prior_journal = journal
            pam = before['pam']
            require(pam['status'] == 'PASS' and pam['result']['session'] == before['session'], 'LOGIN_PAM_REPORT')
            require(pam['manager_process']['pid'] == int(before['user_manager']['MainPID'])
                    and int(pam['manager_process']['starttime']) > 0
                    and pam['sshd']['ActiveState'] == 'active' and int(pam['sshd']['MainPID']) > 1, 'LOGIN_PAM_MANAGER_REPORT')
            all_sessions = [before['session'], *pam['result']['manager_sessions']]
            parsed = validate_sessions(pam['user'], {session['Id']: session for session in all_sessions},
                before['user_manager'], {}, bind=lambda session, manager, sshd: pam['result']['process_bindings'][session['Id']])
            for session in all_sessions:
                binding = parsed['process_bindings'][session['Id']]
                require(binding['pid'] == int(session['Leader']) and int(binding['starttime']) > 0
                        and bool(binding['cgroup']) and bool(binding['ancestors']), 'LOGIN_PAM_PROCESS_REPORT')
                require(len(binding['uids']) == 4 and len(set(binding['uids'])) == 1
                        and binding['uids'][0] in (0, UID), 'LOGIN_PAM_UID_REPORT')
                if session['Class'] == 'user':
                    require('/session-' + session['Id'] + '.scope' in binding['cgroup']
                            and int(pam['sshd']['MainPID']) in binding['ancestors'], 'LOGIN_PAM_SSH_REPORT')
                else:
                    require('/user@993.service' in binding['cgroup']
                            and pam['manager_process']['pid'] in binding['ancestors'], 'LOGIN_PAM_MANAGER_BINDING_REPORT')
            ended, repeated = report['ended'][number - 1], report['repeated'][number - 1]
            require(attempt['ssh_open']['status'] == 'DISPATCHED_NOT_YET_VERIFIED'
                    and type(attempt['ssh_open']['pid']) is int and attempt['ssh_open']['pid'] > 1
                    and int(attempt['ssh_open']['starttime']) > 0
                    and all(attempt['ssh_open'][name] == ended['ssh_close'][name] for name in ('pid', 'starttime')),
                    'LOGIN_SSH_LIFETIME_REPORT')
            require(type(ended['attempt']) is int and ended['attempt'] == number and ended['status'] == 'PASS'
                    and ended['process'] == process and ended['session'] == before['session']
                    and ended['ssh_close']['acknowledged'] is True and ended['ssh_close']['returncode'] == 0
                    and ended['list_returncode'] == 0 and ended['remaining_sessions'] == []
                    and all(ended[name] is True for name in ('session_absent', 'pidfd_exited', 'old_process_gone',
                        'cgroup_empty', 'manager_stopped', 'agent_socket_absent', 'listeners_absent')), 'LOGIN_ENDED_REPORT')
            require(ended['manager']['read_returncode'] == 0 and ended['manager']['MainPID'] == '0'
                    and ended['manager']['ActiveState'] == 'inactive', 'LOGIN_ENDED_MANAGER_REPORT')
            require(type(repeated['attempt']) is int and repeated['attempt'] == number and repeated['status'] == 'PASS'
                    and repeated['observation'] == before and len(repeated['replies']) == 2
                    and all(reply['status'] in ('PRESERVED', 'REFUSED') and reply['dispatched'] is False
                            for reply in repeated['replies']), 'LOGIN_REPLAY_REPORT')
            for node, route in attempt['routes'].items():
                record, chain, delta = route['record'], route['chain'], route['receiver_delta']
                validate_receiver(record, node, 'new')
                require(record == route['independent_receiver'], 'LOGIN_ROUTE_RECORD')
                require(delta['after'][:-1] == delta['before'] and len(delta['after']) == len(delta['before']) + 1
                        and json.loads(delta['after'][-1]) == record, 'LOGIN_CAUSAL_RECORD')
                fingerprint = core.digest(core.canonical(record))
                require(fingerprint not in seen_records, 'LOGIN_DUPLICATE_RECORD')
                seen_records.add(fingerprint)
                require(chain['gateway'] == node and chain['owner'] == process
                        and chain['socket']['inode'] > 0 and chain['socket']['device'] >= 0
                        and int(chain['listener_inode']) > 0 and chain['session']['expires_at'] == expected['forward_expires_at']
                        and int(chain['session']['start']) > 0
                        and 'socket:[' + chain['listener_inode'] + ']' in chain['session']['descriptors']
                        and int(chain['session']['pid']) in chain['forward']['ancestors']
                        and chain['forward']['operation'] == expected['operation'] and chain['forward']['generation'] == 'new'
                        and chain['forward']['watchdog_sha256'] == observed['watchdog_sha256']
                        and re.fullmatch('[a-f0-9]{64}', observed['watchdog_sha256'])
                        and chain['owner_client']['pid'] > 1 and int(chain['owner_client']['starttime']) > 0,
                        'LOGIN_ROUTE_CHAIN_REPORT')
                require(chain['socket_unit']['Id'] == expected['paths']['socket_units'][node]
                        and chain['socket_unit']['Listen'] == expected['paths']['sockets'][node] + ' (Stream)'
                        and chain['socket_unit']['ActiveState'] == 'active'
                        and re.findall(r'127\.0\.0\.1:[0-9]+', chain['proxy_unit']['ExecStart']) ==
                            ['127.0.0.1:' + str(expected['ports'][node])], 'LOGIN_ROUTE_UNITS_REPORT')
            identities.append((process['boot_id'], process['pid'], process['starttime'], process['invocation']))
            sessions.append(before['session']['Id'])
            managers.append(before['user_manager']['InvocationID'])
            manager_processes.append(pam['manager_process'])
            authorities.append(authority)
            agents.append(observed['agent']['uid'])
        require(identities[0][0] == identities[1][0] and identities[0][1:3] != identities[1][1:3]
                and identities[0][3] != identities[1][3] and sessions[0] != sessions[1] and managers[0] != managers[1]
                and manager_processes[0] != manager_processes[1] and authorities[0] == authorities[1]
                and agents == [UID, UID], 'LOGIN_RECOVERY_IDENTITY_REPORT')
        require(set(report['final_receivers']) == set(core.NODES), 'LOGIN_FINAL_RECEIVER_INVENTORY')
        for node in core.NODES:
            predecessor_before = {key: value for key, value in outcome['predecessor_before'][node].items() if key != 'chain'}
            predecessor_after = {key: value for key, value in outcome['predecessor_after'][node].items() if key != 'chain'}
            expected_records = [predecessor_before, report['attempts'][0]['routes'][node]['record'],
                                report['attempts'][1]['routes'][node]['record'], predecessor_after]
            require(report['final_receivers'][node] == expected_records, 'LOGIN_UNEXPLAINED_DISPATCH')
        return 'PASS'
    except (core.Rejected, KeyError, TypeError, AttributeError, ValueError, IndexError):
        return 'NOT_ACCEPTED'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--login-run')
    modes.add_argument('--observe')
    modes.add_argument('--native-agent-ready', action='store_true')
    arguments = parser.parse_args()
    if arguments.native_agent_ready:
        print(json.dumps(native_agent_ready()), flush=True)
        return 0
    guest_scope(user=True)
    raw = SETTINGS.read_bytes()
    require(core.digest(raw) == (arguments.login_run or arguments.observe), 'LOGIN_SETTINGS_HASH')
    settings = json.loads(raw)
    require(settings['uid'] == UID and settings['operation'].startswith('preview-sandbox-')
            and settings['accepted_pin'] == core.LOGIN_SOURCE_SHA256, 'LOGIN_SETTINGS_SCOPE')
    require(core.digest(Path(__file__).read_bytes()) == settings['launcher_runtime_sha256'], 'LOGIN_LAUNCHER_HASH')
    accepted = load_accepted(settings)
    plan, config = accepted.accepted_inputs()
    if arguments.observe:
        require(prior_attempts(JOURNAL, settings['operation']), 'LOGIN_NO_COMPLETED_LAUNCH')
        require(accepted.usable_agent(AGENT, config), 'LOGIN_AGENT_PROOF')
        launcher = user_state(settings['launcher_unit'])
        units = HOME / '.config/systemd/user'
        require(launcher.get('ActiveState') == 'active' and launcher.get('UnitFileState') == 'enabled'
                and launcher.get('FragmentPath') == str(units / settings['launcher_unit']), 'LOGIN_EFFECTIVE_LAUNCHER')
        require([path.name for path in (units / 'default.target.wants').glob('fc-mesh-owner-login-*')] == [settings['launcher_unit']],
                'LOGIN_COMPETING_AUTOSTART')
        for name, source in render_units(settings, core.digest(raw)).items():
            require((units / name).read_bytes() == source.encode(), 'LOGIN_INSTALLED_UNIT_CHANGED')
        agent = Path(AGENT).stat()
        result = dict(status='PASS', process=process_observation(settings),
            launcher=launcher, watchdog_sha256=config['guard_sha256'],
            agent=dict(uid=agent.st_uid, inode=agent.st_ino, device=agent.st_dev, signature_valid=True),
            authority={name: sandbox.binding(path) for name, path in [('private', HOME / 'authority'),
                ('public', HOME / 'identity.pub'), ('plan', PACKAGE / 'plan.json'), ('config', PACKAGE / 'owner-package/owner.json')]})
        require(accepted.accepted_inputs() == (plan, config), 'LOGIN_INPUTS_CHANGED_DURING_OBSERVATION')
    else:
        result = launch_once(settings, accepted)
    print(json.dumps(result), flush=True)
    return 0 if result['status'] in ('PASS', 'PRESERVED') else 1


if __name__ == '__main__':
    raise SystemExit(main())
