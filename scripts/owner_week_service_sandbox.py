"""One-shot, air-gapped KVM service qualification; never a production backend.

The immutable continuity runtime and socket renderer are reused. Test authority is
generated inside the networkless runner. Native consumer acceptance is deliberately
separate from transport qualification: a fixture response is not a service receipt.
"""

import argparse
import base64
import copy
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_successor as core
from scripts import mesh_kernel_resources as resources
from scripts.test_mesh_host_rpc_kernel import Guest, command


SOURCE = Path(__file__).resolve().parents[1]
BASE_IMAGE = 'fc-host-rpc-kernel-base:20261210'
RUNNER_IMAGE = 'family-connect-qemu-check:local'
MIN_DISK_BYTES = 12 * 1024**3
ROLES = ('RU', 'NL1', 'NL2')
FILES = ('scripts/owner_week_service_sandbox.py', 'scripts/owner_week_successor.py',
         'scripts/mesh_kernel_resources.py', 'scripts/test_mesh_host_rpc_kernel.py')
GATEWAYS = {'nl1': '185.10.158.212', 'nl2': '185.10.158.196'}
TRANSPORT_STAGES = ('STAGE_NEW_ROUTE', 'VERIFY_NEW_ROUTE')


def require(value, reason):
    if not value:
        raise ValueError(reason)


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = core.canonical(value)
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, 'wb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())


def fixture_spec(generation, overrides):
    require(generation['simulation_only'] is True and generation['production_apply_allowed'] is False,
            'PREVIEW_REQUIRED_NOT_PRODUCTION')
    require(generation['expires_at'] - generation['created_at'] == core.WEEK, 'EXACT_WEEK_WINDOW')
    require(generation['forward_expires_at'] == generation['expires_at'] - 1, 'FORWARD_DEADLINE')
    runtime = base64.b64decode(generation['runtime']['source_b64'], validate=True)
    require(core.digest(runtime) == generation['runtime']['sha256'], 'RUNTIME_HASH')
    components = core.render_components(generation)
    selected = {name: entry for name, entry in components.items()
                if entry.get('scope') == 'RU' and
                (entry['path'].startswith('/run/systemd/system/') or
                 entry['path'].startswith(generation['paths']['guard_package'] + '/'))}
    return copy.deepcopy(dict(schema='fc-owner-kvm-test-spec-v1', operation=generation['operation'],
        source_preview_sha256=core.digest(core.canonical(generation)),
        production_apply_allowed=False, authority='GENERATE_TEST_KEYS_INSIDE_NETWORKLESS_RUNNER',
        issued_at=generation['created_at'], expires_at=generation['expires_at'],
        forward_expires_at=generation['forward_expires_at'], paths=generation['paths'],
        ports=generation['ports'], components=selected, consumer_overrides=overrides,
        native_consumer_acceptance='NOT_RUN', runtime_sha256=generation['runtime']['sha256']))


def validate_spec(spec):
    require(spec['schema'] == 'fc-owner-kvm-test-spec-v1' and
            spec['production_apply_allowed'] is False and
            spec['authority'] == 'GENERATE_TEST_KEYS_INSIDE_NETWORKLESS_RUNNER', 'SANDBOX_SPEC')
    require(spec['operation'].startswith('preview-sandbox-'), 'SANDBOX_OPERATION')
    require(spec['expires_at'] - spec['issued_at'] == core.WEEK and
            spec['forward_expires_at'] == spec['expires_at'] - 1, 'EXACT_WEEK_WINDOW')
    require(set(spec['ports']) == set(GATEWAYS) and len(set(spec['ports'].values())) == 2 and
            all(type(port) is int and 1024 < port < 65536 for port in spec['ports'].values()), 'PORT_BINDING')
    require(spec['paths'] == core.paths_for(spec['operation'], spec['runtime_sha256']), 'GENERATION_PATH_BINDING')
    for entry in spec['components'].values():
        require(core.digest(base64.b64decode(entry['bytes_b64'], validate=True)) == entry['sha256'], 'COMPONENT_HASH')
        require(entry['path'].startswith(('/run/systemd/system/fc-mesh-preview-sandbox-',
                    spec['paths']['guard_package'] + '/')), 'COMPONENT_SCOPE')
        require('..' not in Path(entry['path']).parts, 'COMPONENT_SCOPE')


def run(arguments, *, timeout=20, check=True, data=None, env=None):
    result = subprocess.run(arguments, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=timeout, env=env)
    if check and result.returncode:
        raise RuntimeError('COMMAND_FAILED:' + Path(arguments[0]).name + ':' +
                           str(result.returncode) + ':' + result.stderr.decode(errors='replace')[-2048:])
    return result


def put(path, raw, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
    path.chmod(mode)


def binding(path):
    path = Path(path)
    metadata = path.stat()
    return dict(path=str(path), sha256=core.digest(path.read_bytes()), uid=metadata.st_uid,
                gid=metadata.st_gid, mode=stat.S_IMODE(metadata.st_mode))


def guest_boundary():
    require(os.geteuid() == 0 and Path('/proc/1/comm').read_text().strip() == 'systemd', 'SYSTEMD_PID1')
    require(Path('/dev/virtio-ports/fc.fixture').exists() and
            Path('/etc/fc-owner-kvm-test').read_text().strip() == 'NO_PRODUCTION_AUTHORITY', 'KVM_BOUNDARY')
    require(not run(['ip', 'route', 'show', 'default']).stdout.strip(), 'DEFAULT_ROUTE_FORBIDDEN')
    return Path('/etc/fc-fixture-role').read_text().strip()


def guest_setup():
    role = guest_boundary()
    run(['ip', 'link', 'set', 'lo', 'up'])
    if role == 'RU':
        for index, node in enumerate(GATEWAYS):
            interface = 'eth' + str(index)
            run(['ip', 'link', 'set', interface, 'up'])
            run(['ip', 'addr', 'add', '10.87.' + str(index + 1) + '.1/32', 'dev', interface])
            run(['ip', 'route', 'add', GATEWAYS[node] + '/32', 'dev', interface])
    else:
        index = 1 if role == 'NL1' else 2
        run(['ip', 'link', 'set', 'eth0', 'up'])
        run(['ip', 'addr', 'add', GATEWAYS[role.lower()] + '/32', 'dev', 'eth0'])
        run(['ip', 'route', 'add', '10.87.' + str(index) + '.1/32', 'dev', 'eth0'])
    run(['groupadd', '-g', '982', 'fc-load'])
    Path('/run/sshd').mkdir(exist_ok=True)
    Path('/root/.ssh').mkdir(mode=0o700, exist_ok=True)
    put('/etc/ssh/sshd_config.fc-test', 'Port 22\nListenAddress 0.0.0.0\nHostKey /opt/fc-test/host\n'
        'PidFile /run/fc-test-sshd.pid\nAuthorizedKeysFile /opt/fc-test/authorized_keys\n'
        'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n'
        'UsePAM no\nStrictModes yes\nAllowTcpForwarding remote\nGatewayPorts no\nLogLevel VERBOSE\n')
    put('/run/systemd/system/fc-test-sshd.service', '[Service]\nExecStart=/usr/sbin/sshd -D -e -f '
        '/etc/ssh/sshd_config.fc-test\nRestart=no\n', 0o644)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', 'fc-test-sshd.service'])
    if role == 'RU':
        put('/run/systemd/system/fc-test-agent.service', '[Service]\nExecStart=/usr/bin/ssh-agent -D '
            '-a /run/fc-test-agent.sock\nRestart=no\n', 0o644)
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'start', 'fc-test-agent.service'])
        deadline = time.monotonic() + 5
        while not Path('/run/fc-test-agent.sock').exists() and time.monotonic() < deadline:
            time.sleep(.05)
        environment = dict(os.environ, SSH_AUTH_SOCK='/run/fc-test-agent.sock')
        for generation in ('old', 'new'):
            run(['ssh-add', '/opt/fc-test/' + generation], env=environment)
            run(['ssh-add', '-T', '/opt/fc-test/' + generation + '.pub'], env=environment)
        identities = run(['ssh-add', '-L'], env=environment).stdout.splitlines()
        require(len(identities) == 2 and len(set(identities)) == 2, 'TEST_AGENT_IDENTITIES')
    return dict(role=role, pid1='systemd', default_route=False,
                sshd=run(['systemctl', 'show', 'fc-test-sshd.service', '-p', 'MainPID,InvocationID']).stdout.decode())


def forced():
    guest_boundary()
    original = os.environ.get('SSH_ORIGINAL_COMMAND', '')
    generation = sys.argv[-1]
    require(generation in ('old', 'new'), 'TEST_GRANT')
    if original == 'fixture-read-only':
        record = dict(generation=generation, node=Path('/etc/fc-fixture-role').read_text().strip(),
                      action='fixture-read-only', connection=os.environ.get('SSH_CONNECTION'), at=time.time())
        with Path('/opt/fc-test/requests.jsonl').open('a') as output:
            output.write(json.dumps(record) + '\n')
        print(json.dumps(record))
        return
    import shlex
    arguments = shlex.split(original)
    spec = json.loads(Path('/opt/fc-test/' + generation + '.json').read_bytes())
    expected = ['exec', '/usr/bin/python3.14', '-I', '-S',
                spec['paths']['guard_package'] + '/continuity_transport.py', '--config',
                spec['paths']['guard_package'] + '/watchdog.json', '--sha256']
    require(arguments[:8] == expected and len(arguments) == 11 and arguments[9] == '--token', 'FORCED_COMMAND')
    watchdog = Path(expected[6])
    require(arguments[8] == core.digest(watchdog.read_bytes()), 'WATCHDOG_BINDING')
    os.execv(arguments[1], arguments[1:])


def guest_stage(generation):
    require(guest_boundary() == 'RU', 'RU_ONLY_WRITER')
    require(generation in ('old', 'new'), 'GENERATION_SCOPE')
    spec = json.loads(Path('/opt/fc-test/' + generation + '.json').read_bytes())
    validate_spec(spec)
    save('/opt/fc-test/' + generation + '.intent.json', dict(stage='STAGE_NEW_ROUTE',
        operation=spec['operation'], outcome='UNKNOWN', replay='FORBIDDEN'))
    for port in spec['ports'].values():
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))
    for entry in spec['components'].values():
        require(not Path(entry['path']).exists(), 'RESOURCE_EXISTS')
        put(entry['path'], base64.b64decode(entry['bytes_b64']), entry['mode'])
    sessions = Path(spec['paths']['audit']) / 'sessions'
    sessions.mkdir(parents=True, mode=0o700)
    socket_parent = Path(next(iter(spec['paths']['sockets'].values()))).parent
    socket_parent.mkdir(exist_ok=True)
    socket_parent.chmod(0o750)
    os.chown(socket_parent, 0, 982)
    config = dict(schema=1, role='owner', issued_at=spec['issued_at'], expires_at=spec['forward_expires_at'],
        ports=[spec['ports'][node] for node in core.NODES], ssh=binding('/usr/bin/ssh'),
        key=binding('/opt/fc-test/' + generation + '.pub'), pins=binding('/opt/fc-test/known_hosts'),
        host='root@127.0.0.1', ssh_port=22, targets=[GATEWAYS[node] + ':22' for node in core.NODES],
        guard=spec['paths']['guard_package'] + '/continuity_transport.py',
        guard_config=spec['paths']['guard_package'] + '/watchdog.json',
        guard_sha256=core.digest(Path(spec['paths']['guard_package'] + '/watchdog.json').read_bytes()),
        interpreter='/usr/bin/python3.14')
    config_path = '/opt/fc-test/' + generation + '-owner.json'
    put(config_path, core.canonical(config))
    put('/run/systemd/system/' + spec['paths']['owner_unit'], '[Service]\nEnvironment=SSH_AUTH_SOCK=/run/fc-test-agent.sock\n'
        'ExecStart=/usr/bin/python3.14 -I -S ' + config['guard'] + ' --config ' + config_path +
        ' --sha256 ' + core.digest(core.canonical(config)) + '\nRestart=no\n', 0o644)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', *spec['paths']['socket_units'].values(), spec['paths']['owner_unit']])
    deadline = time.monotonic() + 8
    while not list(sessions.glob('*-attached.json')) and time.monotonic() < deadline:
        time.sleep(.1)
    require(len(list(sessions.glob('*-attached.json'))) == 1, 'WATCHDOG_NOT_ATTACHED')
    result = dict(operation=spec['operation'], attached=[json.loads(path.read_bytes())
        for path in sessions.glob('*-attached.json')], owner=run(['systemctl', 'show',
        spec['paths']['owner_unit'], '-p', 'MainPID,InvocationID,ActiveState']).stdout.decode())
    save('/opt/fc-test/' + generation + '.result.json', result)
    return result


def guest_verify(generation, *, wrong_key=False):
    require(guest_boundary() == 'RU', 'RU_ONLY_WRITER')
    spec = json.loads(Path('/opt/fc-test/' + generation + '.json').read_bytes())
    result = {}
    for node in core.NODES:
        path = spec['paths']['sockets'][node]
        metadata = Path(path).stat()
        require(stat.S_ISSOCK(metadata.st_mode) and metadata.st_uid == 0 and metadata.st_gid == 982 and
                stat.S_IMODE(metadata.st_mode) == 0o660, 'SOCKET_OWNERSHIP')
        key = '/opt/fc-test/' + ('wrong' if wrong_key else generation)
        proxy = '/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_service_sandbox.py --proxy ' + path
        response = run(['ssh', '-F', '/dev/null', '-i', key, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile=/opt/fc-test/known_hosts',
            '-o', 'ConnectTimeout=3', '-o', 'ConnectionAttempts=1', '-o', 'ProxyCommand=' + proxy,
            'root@' + GATEWAYS[node], 'fixture-read-only'], check=not wrong_key,
            env=dict(os.environ, SSH_AUTH_SOCK='/run/fc-test-agent.sock'))
        if wrong_key:
            require(response.returncode == 255 and b'Permission denied' in response.stderr, 'WRONG_KEY_ACCEPTED')
            result[node] = dict(rejected=True)
        else:
            readback = json.loads(response.stdout)
            require(readback['node'] == node.upper() and readback['generation'] == generation and
                    readback['action'] == 'fixture-read-only', 'ROUTE_BINDING')
            result[node] = readback
    return result


def proxy(path):
    import select
    require(path.startswith('/run/fc-mesh-owner-control-20261202/') and 'preview-sandbox-' in path, 'PROXY_SCOPE')
    guest_boundary()
    with socket.socket(socket.AF_UNIX) as channel:
        channel.connect(path)
        while True:
            ready, unused_write, unused_error = select.select([0, channel], [], [], 10)
            require(ready, 'PROXY_TIMEOUT')
            for source in ready:
                chunk = os.read(0, 65536) if source == 0 else channel.recv(65536)
                if not chunk:
                    return
                if source == 0:
                    channel.sendall(chunk)
                else:
                    sys.stdout.buffer.write(chunk)
                    sys.stdout.buffer.flush()


def guest_agent():
    with open('/dev/virtio-ports/fc.fixture', 'r+b', buffering=0) as channel:
        while raw := channel.readline(2 * 1024**2):
            try:
                request = json.loads(raw)
                action = request['action']
                if action == 'hello':
                    result = dict(role=guest_boundary())
                elif action == 'setup':
                    result = guest_setup()
                elif action == 'stage':
                    result = guest_stage(request['generation'])
                elif action == 'verify':
                    result = guest_verify(request['generation'], wrong_key=request.get('wrong_key', False))
                elif action == 'diagnostics':
                    result = dict(journal=run(['journalctl', '--all', '-b', '-n', '160', '--no-pager'], check=False).stdout.decode(errors='replace'),
                        requests=Path('/opt/fc-test/requests.jsonl').read_text() if Path('/opt/fc-test/requests.jsonl').exists() else '',
                        sockets=run(['ss', '-lntp'], check=False).stdout.decode(errors='replace'),
                        intents={path.name: json.loads(path.read_bytes()) for path in
                                 Path('/opt/fc-test').glob('*.intent.json')},
                        results={path.name: json.loads(path.read_bytes()) for path in
                                 Path('/opt/fc-test').glob('*.result.json')})
                elif action == 'flush':
                    os.sync()
                    result = dict(flushed=True)
                else:
                    raise ValueError('ACTION_NOT_ALLOWED')
                response = dict(ok=True, result=result)
            except Exception as error:
                response = dict(ok=False, error_type=type(error).__name__, reason=str(error)[:4096])
            channel.write(json.dumps(response).encode() + b'\n')


def prepare_images(root):
    tree = root / 'rootfs'
    tree.mkdir()
    command(['tar', '-xf', str(root / 'rootfs.tar'), '-C', str(tree)], timeout=120)
    (tree / '.dockerenv').unlink(missing_ok=True)
    (tree / 'var/lib/dbus/machine-id').unlink(missing_ok=True)
    put(tree / 'etc/fstab', '/dev/vda / ext4 defaults 0 1\n', 0o644)
    put(tree / 'etc/fc-owner-kvm-test', 'NO_PRODUCTION_AUTHORITY\n')
    for name in FILES:
        put(tree / 'opt/fc-source' / name, (SOURCE / name).read_bytes(), 0o644)
    test = tree / 'opt/fc-test'
    test.mkdir(mode=0o700, parents=True)
    for name in ('host', 'old', 'new', 'wrong'):
        run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'sandbox-only', '-f', str(test / name)])
        (test / (name + '.pub')).chmod(0o600)
    public = (test / 'host.pub').read_text().split()
    put(test / 'known_hosts', '\n'.join(host + ' ' + ' '.join(public[:2]) for host in
        ('127.0.0.1', *GATEWAYS.values())) + '\n')
    grant_lines = {}
    for generation in ('old', 'new'):
        spec = json.loads((root / (generation + '.json')).read_bytes())
        validate_spec(spec)
        put(test / (generation + '.json'), core.canonical(spec))
        grant_lines[generation] = ('restrict,command="/usr/bin/python3.14 /opt/fc-source/scripts/'
            'owner_week_service_sandbox.py --forced ' + generation + '",expiry-time="' +
            time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['expires_at'])) + '" ' +
            (test / (generation + '.pub')).read_text().strip())
    unit = 'fc-kernel-fixture.service'
    put(tree / 'etc/systemd/system' / unit, '[Unit]\nAfter=local-fs.target\n[Service]\n'
        'ExecStart=/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_service_sandbox.py --guest\n'
        'Restart=no\nUMask=0077\n[Install]\nWantedBy=multi-user.target\n', 0o644)
    wants = tree / 'etc/systemd/system/multi-user.target.wants'
    wants.mkdir(exist_ok=True)
    (wants / unit).unlink(missing_ok=True)
    (wants / unit).symlink_to('../' + unit)
    for role in ROLES:
        grants = []
        for generation, line in grant_lines.items():
            spec = json.loads((root / (generation + '.json')).read_bytes())
            if role == 'RU':
                restrictions = ','.join('permitlisten="127.0.0.1:' + str(spec['ports'][node]) + '"'
                                        for node in core.NODES)
                line = line.replace('restrict,', 'restrict,port-forwarding,' + restrictions + ',', 1)
                line = line.replace(time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['expires_at'])),
                                    time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['forward_expires_at'])))
            grants.append(line)
        put(test / 'authorized_keys', '\n'.join(grants) + '\n')
        put(tree / 'etc/fc-fixture-role', role)
        put(tree / 'etc/hostname', 'fc-owner-test-' + role.lower())
        with (root / (role + '.img')).open('wb') as output:
            output.truncate(2 * 1024**3)
        command(['mkfs.ext4', '-q', '-F', '-d', str(tree), str(root / (role + '.img'))], timeout=120)
    return next((tree / 'boot').glob('vmlinuz-*')), next((tree / 'boot').glob('initrd.img-*'))


def inside(root):
    require(not run(['ip', 'route', 'show', 'default']).stdout.strip(), 'RUNNER_NETWORK')
    for executable in ('qemu-system-x86_64', 'ssh-keygen', 'mkfs.ext4', 'tar', 'ip'):
        require(shutil.which(executable) is not None, 'RUNNER_EXECUTABLE_MISSING:' + executable)
    save(root / 'run.intent.json', dict(at=time.time(), replay='FORBIDDEN', production_connections=0))
    started = time.monotonic()
    guests = {}
    result = dict(status='FAIL', production_connections=0, production_mutations=0, stages={},
                  potential_guest_effects=False,
                  native_consumers={name: 'NOT_RUN' for name in ('renewal', 'directory', 'load', 'http')})
    try:
        result['resource_limit'] = resources.container_limit_check(resources.resource_profile())
        kernel, initrd = prepare_images(root)
        result['boot_hashes'] = {path.name: core.digest(path.read_bytes()) for path in (kernel, initrd)}
        guests['RU'] = Guest(root, 'RU', kernel, initrd, networks=[
            ('nl1', 'listen=:23456', '52:54:00:87:01:01'), ('nl2', 'listen=:23457', '52:54:00:87:02:01')])
        for index, role in enumerate(('NL1', 'NL2')):
            guests[role] = Guest(root, role, kernel, initrd, networks=[
                ('ru', 'connect=127.0.0.1:' + str(23456 + index), '52:54:00:87:0' + str(index + 1) + ':02')])
        result['isolation'] = {role: guest.ready() for role, guest in guests.items()}
        result['potential_guest_effects'] = True
        result['setup'] = {role: guest.request('setup') for role, guest in guests.items()}
        controller = guests['RU']
        for generation in ('old', 'new'):
            result['stages'][generation] = controller.request('stage', generation=generation)
            result['stages'][generation + '_verified'] = controller.request('verify', generation=generation)
        result['negative_wrong_key'] = controller.request('verify', generation='new', wrong_key=True)
        result['predecessor_after'] = controller.request('verify', generation='old')
        result['status'] = 'TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN'
    except Exception as error:
        result['first_failure'] = dict(error_type=type(error).__name__, reason=str(error)[:4096])
    finally:
        for role, guest in guests.items():
            try:
                save(root / (role + '-diagnostics.json'), guest.request('diagnostics', _timeout=10))
            except Exception as error:
                result.setdefault('diagnostic_errors', {})[role] = type(error).__name__
            result.setdefault('flush', {})[role] = guest.flush_confirmed()
            try:
                guest.monitor('system_powerdown')
                guest.process.wait(timeout=15)
            except (OSError, subprocess.TimeoutExpired):
                result.setdefault('forced_shutdown', []).append(role)
            finally:
                guest.stop()
        result['process_cleanup'] = all(guest.process.poll() is not None for guest in guests.values())
        result['duration_seconds'] = round(time.monotonic() - started, 3)
        save(root / 'result.json', result)
    return 0 if result['status'].startswith('TRANSPORT_QUALIFIED') else 1


def preserve_unknown_images(result):
    return result is None or bool(result.get('potential_guest_effects') and result.get('diagnostic_errors'))


def resource_admission(root):
    from scripts.test_mesh_successor_kernel import host_capacity
    require(root.is_relative_to(Path('/mnt/data/family-connect-work')) and
            root.parent.resolve() == root.parent and os.path.ismount('/mnt/data'), 'LINUXDATA_SCOPE')
    require(Path('/dev/kvm').exists(), 'KVM_REQUIRED_NO_SOFTWARE_FALLBACK')
    capacity = host_capacity()
    available = shutil.disk_usage(root.parent).free
    require(available > MIN_DISK_BYTES, 'ISOLATED_DISK_HEADROOM_12_GIB')
    return dict(capacity, disk_available_bytes=available, disk_required_bytes=MIN_DISK_BYTES)


def launch(root, trust_path, tools, inventory_path):
    from scripts import owner_week_adapter as adapter
    require(not root.exists(), 'NEW_PRIVATE_ROOT_REQUIRED')
    capacity = resource_admission(root)
    image = command(['docker', 'image', 'inspect', BASE_IMAGE, '--format', '{{.Id}}']).decode().strip()
    runner = command(['docker', 'image', 'inspect', RUNNER_IMAGE, '--format', '{{.Id}}']).decode().strip()
    command(['docker', 'run', '--rm', '--network', 'none', '--read-only', '--entrypoint', '/bin/sh', runner,
        '-ec', 'for tool in python3 qemu-system-x86_64 ssh-keygen mkfs.ext4 tar ip; do command -v "$tool"; done'])
    root.mkdir(mode=0o700)
    save(root / 'launch.intent.json', dict(at=time.time(), capacity=capacity, replay='FORBIDDEN'))
    trust = json.loads(Path(trust_path).read_bytes())
    now = int(time.time())
    previous = core.load_predecessor(trust['root'], tools, trust, now)
    before = core.digest(core.canonical(previous))
    inventory = json.loads(Path(inventory_path).read_bytes())
    old = core.prepare_generation(previous, now, 'preview-sandbox-old', dict(nl1=51212, nl2=51196))
    new = core.prepare_generation(old, now + 1, 'preview-sandbox-new', dict(nl1=52212, nl2=52196))
    for generation, value in (('old', old), ('new', new)):
        transition = adapter.prepare_consumer_transition(previous, value, inventory, tools, trust['root'])
        overrides = {name: {key: entry[key] for key in ('override_b64', 'sha256')}
                     for name, entry in transition['units'].items()}
        save(root / (generation + '.json'), fixture_spec(value, overrides))
    capsule = root / 'source'
    for name in FILES:
        put(capsule / name, (SOURCE / name).read_bytes(), 0o644)
    save(root / 'sources.json', {name: core.digest((SOURCE / name).read_bytes()) for name in FILES})
    name = 'fc-owner-week-sandbox-' + uuid.uuid4().hex
    save(root / 'image.json', dict(image=image, tag=BASE_IMAGE, runner=runner, runner_tag=RUNNER_IMAGE))
    try:
        command(['docker', 'create', '--name', name + '-export', '--network', 'none', image])
        try:
            command(['docker', 'export', '-o', str(root / 'rootfs.tar'), name + '-export'], timeout=90)
        finally:
            command(['docker', 'rm', name + '-export'])
        result = subprocess.run(['docker', 'run', '--rm', '--name', name, '--network', 'none',
            '--device', '/dev/kvm', *resources.docker_resources(resources.resource_profile()),
            '--read-only', '--tmpfs', '/tmp:exec,mode=1777', '--tmpfs', '/run:mode=755',
            '-v', str(capsule) + ':/src:ro', '-v', str(root) + ':/work', '--workdir', '/src',
            '--entrypoint', 'python3', runner,
            '/src/scripts/owner_week_service_sandbox.py', '--inside', '/work'], timeout=420)
        return result.returncode
    finally:
        run(['docker', 'rm', '-f', name], check=False)
        saved = core.load_predecessor(trust['root'], tools, trust, now)
        save(root / 'preservation.json', dict(pinned_inputs_unchanged=core.digest(core.canonical(saved)) == before,
            pinned_count=len(trust['files']) if 'files' in trust else None,
            production_connections=0, production_mutations=0))
        retained = run(['docker', 'run', '--rm', '--network', 'none', '--read-only',
            '-v', str(root) + ':/work:ro', '--entrypoint', '/bin/cat', image, '/work/result.json'], check=False)
        outcome = json.loads(retained.stdout) if retained.returncode == 0 else None
        preserve_images = preserve_unknown_images(outcome)
        for path in (root / 'rootfs', root / 'rootfs.tar', *(root / (role + '.img') for role in ROLES)):
            if preserve_images and path.suffix == '.img':
                continue
            if path.is_dir():
                run(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work', image,
                     '/bin/rm', '-rf', '/work/' + path.name], timeout=30)
            else:
                path.unlink(missing_ok=True)
        for suffix in ('*.sock', '*.pcap'):
            for path in root.glob(suffix):
                path.unlink(missing_ok=True)
        command(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
                 '--entrypoint', '/bin/chown', image, '-R', str(os.getuid()) + ':' + str(os.getgid()), '/work'])
        save(root / 'cleanup.json', dict(container_absent=not run(['docker', 'ps', '-aq', '--filter',
            'name=^/' + name + '$']).stdout.strip(), disks_removed=not any(root.glob('*.img')),
            authority_removed=not (root / 'rootfs').exists() and not any(root.glob('*.img')),
            unknown_images_retained=preserve_images, sockets_removed=not any(root.glob('*.sock'))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--guest', action='store_true')
    modes.add_argument('--forced', choices=('old', 'new'))
    modes.add_argument('--proxy')
    modes.add_argument('--inside', type=Path)
    modes.add_argument('--run', type=Path)
    parser.add_argument('--trust')
    parser.add_argument('--tools')
    parser.add_argument('--inventory')
    arguments = parser.parse_args()
    if arguments.guest:
        guest_agent()
    elif arguments.forced:
        forced()
    elif arguments.proxy:
        proxy(arguments.proxy)
    elif arguments.inside:
        return inside(arguments.inside)
    else:
        require(all((arguments.trust, arguments.tools, arguments.inventory)), 'RETAINED_INPUTS_REQUIRED')
        return launch(arguments.run.absolute(), arguments.trust, arguments.tools, arguments.inventory)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
