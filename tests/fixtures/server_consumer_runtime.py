"""Real SSH/serializer/native storage fixture, with explicit single-host limitations."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import sqlite3
import subprocess
import sys
import time

sys.path[:0] = ['/lab', '/code']
if sys.argv[1:] != ['--load']:
    import lab
from scripts import server_consumer_transport_v1 as adapter
from scripts import server_relay_service as relay

ROOT = Path('/transport')
PYTHON = str(Path('/opt/build-venv/bin/python').resolve())
ROLES = {'NL1': ('NL', '185.10.158.212', 45012), 'NL2': ('NL2', '185.10.158.196', 45096)}


def run(argv, **kwargs):
    result = subprocess.run(argv, capture_output=True, timeout=120, **kwargs)
    if result.returncode:
        raise RuntimeError((argv, result.returncode, result.stderr.decode(errors='replace')[-2500:]))
    return result.stdout


def put(path, raw, mode=0o644, gid=0):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
    os.chown(path, 0, gid)
    path.chmod(mode)


def binding(path):
    path = Path(path).resolve()
    info = path.stat()
    return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), uid=info.st_uid,
                gid=info.st_gid, mode=info.st_mode & 0o777)


def save(name, value):
    put('/lab/evidence/'+name+'.json', json.dumps(value, sort_keys=True), 0o600)


def key(path, gid=0):
    run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(path)])
    os.chown(path, 0, gid)
    path.chmod(0o440 if gid else 0o600)


def receive(node, action):
    assert os.environ.get('SSH_ORIGINAL_COMMAND') == action
    native, address, port = ROLES[node]
    if action == 'restricted-sync':
        sys.path[:0] = ['/lab/api.pyz', '/lab/baseline']
        from control.friends import profile_store
        module_spec = importlib.util.spec_from_file_location('control.friends.profile_snapshot', '/code/control/friends/profile_snapshot.py')
        profile_snapshot = importlib.util.module_from_spec(module_spec)
        sys.modules[module_spec.name] = profile_snapshot
        module_spec.loader.exec_module(profile_snapshot)
        raw = sys.stdin.buffer.read(1048577)
        request = json.loads(raw)
        if request == profile_snapshot.SNAPSHOT_REQUEST:
            locator = profile_store.Locator.load(Path('/lab/profile-'+native+'/locator.json'))
            sys.stdout.buffer.write(profile_snapshot.snapshot(locator, raw))
            return
        assert request['schema'] == 1 and request['operation'] == 'CREDENTIAL_RENEWAL_RPC'
        response = subprocess.run(['/opt/build-venv/bin/python', '-E', '-s', '-B', '/lab/baseline/node.py',
            '--config', '/lab/'+native+'.json'], input=json.dumps(request['request'], sort_keys=True,
            separators=(',', ':')).encode(), capture_output=True, timeout=120)
        with Path('/lab/evidence/native-rpc.jsonl').open('ab') as stream:
            stream.write(json.dumps(dict(node=node, action=request['request']['action'],
                operation=request['request']['operation_id'], exit=response.returncode,
                response=response.stdout.decode(errors='replace')[:16384],
                stderr=response.stderr.decode(errors='replace')[:2048])).encode()+b'\n')
            stream.flush()
            os.fsync(stream.fileno())
        sys.stdout.buffer.write(response.stdout)
        sys.stderr.buffer.write(response.stderr)
        raise SystemExit(response.returncode)
    if action == 'load':
        os.execv('/usr/bin/cat',['/usr/bin/cat',str(ROOT/('snapshot-'+node+'.json'))])
    assert action == 'register' and node == 'NL1'
    raw = sys.stdin.buffer.read(8000001)
    save('http-register-intent', dict(outcome='UNKNOWN', replay='FORBIDDEN', request_sha256=hashlib.sha256(raw).hexdigest()))
    with (ROOT/'registration-attempts.jsonl').open('ab') as stream:
        stream.write(json.dumps(dict(node=node,request_sha256=hashlib.sha256(raw).hexdigest(),at=time.time_ns())).encode()+b'\n')
        stream.flush()
        os.fsync(stream.fileno())
    response = subprocess.run(['/opt/build-venv/bin/python', '/opt/apps/family_connect/friends-awg/awg-gateway.py',
        'register'], input=raw, capture_output=True, timeout=30)
    save('http-register-result', dict(exit=response.returncode, stderr=response.stderr.decode(errors='replace')[:4096],
        stdout=response.stdout.decode(errors='replace')[:4096]))
    if (ROOT/'drop-register-response').exists():
        raise SystemExit(255)
    sys.stdout.buffer.write(response.stdout)
    sys.stderr.buffer.write(response.stderr)
    raise SystemExit(response.returncode)


def native_setup():
    assert os.geteuid() == 0 and Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert len(json.loads(run(['ip', '-j', 'link']))) == 1
    for _, address, _ in ROLES.values():
        run(['ip', 'address', 'add', address+'/32', 'dev', 'lo'])
    ROOT.mkdir(mode=0o755)
    ROOT.chmod(0o755)
    put('/usr/bin/sudo', Path('/transport-inputs/sudo').read_bytes(), 0o4755)
    put('/etc/pam.d/sudo', Path('/transport-inputs/sudo.pam').read_bytes())
    put('/etc/sudoers', 'root ALL=(ALL) ALL\n@includedir /etc/sudoers.d\n', 0o440)
    run(['/usr/bin/sudo', '-V'])
    Path('/lab').chmod(0o700)
    lab.CANDIDATE.chmod(0o700)
    Path('/opt/apps/family_connect/friends-access').mkdir(parents=True)
    Path('/opt/apps/family_connect/friends-access/venv').symlink_to('/opt/build-venv')
    lab.load_runtime()
    from test_multi_gateway_renewal import make_fleet
    Path('/lab/state').mkdir(mode=0o700)
    Path('/lab/evidence').mkdir(mode=0o700)
    cluster = make_fleet(Path('/lab/state'), now=int(time.time())-12000)
    cluster.now = int(time.time())
    configs = lab.config_cluster(cluster)
    lab.ssh_setup()
    lab.service_setup(configs)
    run(['groupadd', '-g', '982', 'fc-load'])
    run(['useradd', '-M', '-u', '994', '-g', '982', '-s', '/usr/sbin/nologin', 'fc-load'])
    run(['groupadd', '-g', '41003', 'fc-profile-reader'])
    run(['useradd', '-M', '-u', '61022', '-g', '41003', '-s', '/bin/sh', 'family-restricted'])
    run(['usermod', '-p', '*', 'family-restricted'])
    put('/etc/sudoers.d/fc-relay-environment', 'Defaults:family-restricted env_keep += "SSH_ORIGINAL_COMMAND"\n', 0o440)
    for role, (native, address, port) in ROLES.items():
        command = '/opt/build-venv/bin/python /code/tests/fixtures/server_consumer_runtime.py --receive '+role
        wrapper = ROOT/('receive-'+role)
        put(wrapper, '#!/bin/sh\nexec '+command+' restricted-sync\n', 0o755)
        put('/etc/sudoers.d/fc-relay-'+role, 'family-restricted ALL=(root) NOPASSWD: '+str(wrapper)+'\n', 0o440)
        original = (Path('/lab/ssh')/('client-'+native+'.pub')).read_text().strip()
        entries = ['restrict,command="sudo -n '+str(wrapper)+'" '+original]
        for consumer, action in [('load', 'load'), ('http', 'register')]:
            path = ROOT/(consumer+'-'+role)
            key(path, 982 if consumer == 'load' else 0)
            entries.append('restrict,command="'+command+' '+action+'" '+Path(str(path)+'.pub').read_text().strip())
        put(ROOT/('authorized-'+native), '\n'.join(entries)+'\n')
        config = Path('/lab/ssh/sshd-'+native)
        raw = config.read_text().replace('AllowUsers root', 'AllowUsers root family-restricted')
        raw = raw.replace('/lab/ssh/authorized-'+native, str(ROOT/('authorized-'+native)))
        previous = '127.0.0.2' if role == 'NL1' else '127.0.0.3'
        raw = raw.replace(previous, address)
        pins = Path('/lab/ssh/pins-'+native)
        put(pins, pins.read_text().replace(previous, address))
        put(config, raw)
        run(['/usr/sbin/sshd', '-t', '-f', str(config)])
        run(['systemctl', 'restart', 'fc-sshd-'+native.lower()+'.service'])
    controller_path = lab.CANDIDATE/'controller-fleet.json'
    controller = json.loads(controller_path.read_bytes())
    controller['ssh']['target'] = 'family-restricted@'+ROLES['NL1'][1]
    controller['secondary']['ssh']['target'] = 'family-restricted@'+ROLES['NL2'][1]
    lab.put(controller_path, lab.encoded(controller))
    lab.put('/lab/baseline-controller.json', lab.encoded(dict(controller, node_config='/lab/baseline-node.json')))
    return configs


def transport_setup():
    run(['groupadd', '-g', '61020', 'fc-relay-source'])
    run(['useradd', '-M', '-u', '61020', '-g', '61020', '-s', '/usr/sbin/nologin', 'fc-relay-source'])
    run(['useradd', '-M', '-u', '61021', '-U', '-s', '/usr/sbin/nologin', 'fc-relay-test'])
    for name in ('relay-key', 'relay-host'):
        key(ROOT/name, 61020 if name == 'relay-key' else 0)
    put(ROOT/'relay-pins', '[127.0.0.1]:2222 '+(ROOT/'relay-host.pub').read_text())
    put(ROOT/'relay.py', Path('/code/scripts/server_relay_service.py').read_bytes())
    put(ROOT/'adapter.py', Path('/code/scripts/server_consumer_transport_v1.py').read_bytes())
    put(ROOT/'original-ssh', Path('/usr/bin/ssh').read_bytes(), 0o755)
    now = int(time.time())
    value = dict(schema=relay.SCHEMA, operation='server-consumer-integration-'+str(now), issued_at=now,
        expires_at=now+1200, uid=61020, gid=61020, ru=dict(address='127.0.0.1', port=2222, account='fc-relay-test'),
        routes={role: dict(address=address, port=22, listen_port=port) for role, (_, address, port) in ROLES.items()},
        files=dict(ssh=binding(ROOT/'original-ssh'), key=binding(ROOT/'relay-key'), known_hosts=binding(ROOT/'relay-pins'),
                   python=binding(PYTHON), launcher=binding(ROOT/'relay.py')),
        lifecycle=dict(rotation_owner='isolated-operator', alert_route='isolated-endpoint',
                       alert_at=now+1200-7*86400, overlap_seconds=0))
    policy = relay.ru_policy(value, '127.0.0.1', ' '.join((ROOT/'relay-key.pub').read_text().split()[:2]), str(ROOT/'relay-grant'))
    put(ROOT/'relay-grant', policy['authorized_key'])
    put(ROOT/'relay-sshd', '\n'.join(['Port 2222', 'ListenAddress 127.0.0.1', 'HostKey '+str(ROOT/'relay-host'),
        'PidFile /run/relay-sshd.pid', 'AuthorizedKeysFile '+str(ROOT/'relay-grant'), 'UsePAM yes',
        'PasswordAuthentication no', 'KbdInteractiveAuthentication no', policy['sshd_match'], '']))
    run(['/usr/sbin/sshd', '-t', '-f', str(ROOT/'relay-sshd')])
    lab.write_unit('fc-relay-entry.service', '[Service]\nExecStart=/usr/sbin/sshd -D -e -f '+str(ROOT/'relay-sshd')+'\n')
    raw = json.dumps(value, sort_keys=True)
    put(ROOT/'relay.json', raw)
    lab.write_unit('fc-relay.service', relay.unit(value, str(ROOT/'relay.json'), hashlib.sha256(raw.encode()).hexdigest()))
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', 'fc-relay-entry.service', 'fc-relay.service'])
    deadline = time.monotonic()+8
    for _, _, port in ROLES.values():
        while True:
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=0.3) as connection:
                    connection.settimeout(1)
                    assert connection.recv(256).startswith(b'SSH-2.0-')
                break
            except OSError:
                assert time.monotonic() < deadline, 'RELAY_LISTENER_NOT_READY'
                time.sleep(0.1)
    profile = dict(schema=adapter.SCHEMA, operation=value['operation'], provenance='ISOLATED_NOT_PRODUCTION_ADMISSION',
        issued_at=now, expires_at=value['expires_at'], sources={'RU-renewal': adapter.CANDIDATE,
            'RU-directory': adapter.BASELINE, 'NL1': adapter.BASELINE, 'NL2': adapter.BASELINE},
        files=dict(python=binding(PYTHON), adapter=binding(ROOT/'adapter.py')),
        endpoints={role: dict(address=address, listen_port=port) for role, (_, address, port) in ROLES.items()}, consumers={})
    for consumer in adapter.CONSUMERS:
        routes = {}
        for role, (native, address, port) in ROLES.items():
            native_key = Path('/lab/ssh')/('client-'+native)
            source = native_key if consumer in ('renewal', 'directory') else ROOT/(consumer+'-'+role)
            key_path = ROOT/(consumer+'-key-'+role)
            put(key_path, source.read_bytes(), 0o440 if consumer == 'load' else 0o600, 982 if consumer == 'load' else 0)
            pins = ROOT/(consumer+'-pins-'+role)
            put(pins, Path('/lab/ssh/pins-'+native).read_bytes())
            if consumer == 'load':
                for path in (key_path, pins):
                    os.chown(path, 994, 982)
                    path.chmod(0o600)
            routes[role] = dict(address=address, account='family-restricted' if consumer in ('renewal','directory') else 'root',
                key=binding(key_path), pins=binding(pins))
        profile['consumers'][consumer] = dict(uid=994 if consumer == 'load' else 0, gid=982 if consumer == 'load' else 0,
            ssh=binding(ROOT/'original-ssh'), routes=routes, dependencies=[binding('/lab/api.pyz')] if consumer != 'load' else [])
    controller = json.loads((lab.CANDIDATE/'controller-fleet.json').read_bytes())
    for role, entry in [('NL1', controller['ssh']), ('NL2', controller['secondary']['ssh'])]:
        route = profile['consumers']['renewal']['routes'][role]
        entry.update(key=route['key']['path'], known_hosts=route['pins']['path'])
    lab.put(lab.CANDIDATE/'controller-fleet.json', lab.encoded(controller))
    write_profile(profile)
    return profile


def write_profile(profile):
    raw = json.dumps(profile, sort_keys=True).encode()
    put(ROOT/'profile.json', raw)
    for consumer in adapter.CONSUMERS:
        argv = [PYTHON, '-I', '-S', str(ROOT/'adapter.py'), '--config', str(ROOT/'profile.json'),
            '--sha256', hashlib.sha256(raw).hexdigest(), '--consumer', consumer, '--']
        put(ROOT/('ssh-'+consumer), '#!/bin/sh\nexec '+shlex.join(argv)+' "$@"\n', 0o755)


def consumer_unit(name, consumer, command, *, writable='/lab'):
    lab.write_unit(name, '[Service]\nType=oneshot\nUser='+('994' if consumer == 'load' else '0')+
        '\nGroup='+('982' if consumer == 'load' else '0')+'\nUMask=0077\nNoNewPrivileges=yes\nProtectSystem=strict\n'
        'ProtectHome=yes\nPrivateTmp=yes\nBindReadOnlyPaths='+str(ROOT/('ssh-'+consumer))+':/usr/bin/ssh\n'
        'ReadWritePaths='+writable+'\nExecStart='+shlex.join(command)+'\n')
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', name])
    state = lab.unit(name)
    assert state['ExecMainStatus'] == '0'
    save(name, state)


def native_consumers(profile):
    route = profile['consumers']['renewal']['routes']['NL1']
    observed = subprocess.run([str(ROOT/'ssh-renewal'), *adapter.caller_argv('renewal', route)],
        input=b'{"schema":1,"operation":"READ_ONLY_SECURITY_SNAPSHOT"}', capture_output=True, timeout=20)
    save('pre-issuance-readonly', dict(exit=observed.returncode, stderr=observed.stderr.decode(errors='replace')[:4096],
        stdout_length=len(observed.stdout), stdout_sha256=hashlib.sha256(observed.stdout).hexdigest()))
    assert observed.returncode == 0, 'READONLY_TRANSPORT_SETUP_REFUSED'
    dropin = Path('/etc/systemd/system')/(lab.RENEWAL+'.d')/'zzzzzzz-runtime14-preacquire.conf'
    lab.put(dropin, Path('/lab/review-dropin.conf').read_bytes(), 0o644)
    override = dropin.parent/'zzzzzzzz-relay.conf'
    lab.put(override, '[Service]\nBindReadOnlyPaths=\nBindReadOnlyPaths='+str(ROOT/'ssh-renewal')+':/usr/bin/ssh\n', 0o644)
    run(['systemctl', 'daemon-reload'])
    state = lab.timer_run('server-relay')
    assert state['ExecMainStatus'] == '0', 'NATIVE_RENEWAL_REFUSED'
    consumer_unit('fc-relay-independent.service', 'renewal', ['/opt/build-venv/bin/python',
        '/code/tests/fixtures/server_consumer_runtime.py', '--verify'])
    for role, (native, address, port) in ROLES.items():
        route = profile['consumers']['directory']['routes'][role]
        command = [str(ROOT/'ssh-directory'), *adapter.caller_argv('directory', route)]
        raw = run(command, input=b'{"schema":1,"operation":"READ_ONLY_SECURITY_SNAPSHOT"}')
        value = json.loads(raw)
        assert value['schema'] == 1 and set(value) == {'schema','profile','directory'}
        assert base64.b64decode(value['directory']) == Path('/lab/publisher-'+native+'/directory.json').read_bytes()
        save('directory-'+role, dict(result='INDEPENDENT_NATIVE_SNAPSHOT', sha256=hashlib.sha256(raw).hexdigest()))
    primary = profile['consumers']['directory']['routes']['NL1']
    node = json.loads(Path('/lab/baseline-node.json').read_bytes())
    node['snapshot_target'] = primary['account']+'@'+primary['address']
    lab.put('/lab/baseline-node.json', lab.encoded(node))
    routes = {}
    for role, (native, address, port) in ROLES.items():
        route = profile['consumers']['directory']['routes'][role]
        routes['nl-amsterdam-'+role[-1]] = dict(gateway=node['gateway_ids'][native],
            ssh=dict(key=route['key']['path'], known_hosts=route['pins']['path'], target=route['account']+'@'+address))
    lab.put('/lab/gateway-routes.json', lab.encoded(dict(schema=1, gateways=routes)))
    consumer_unit(lab.DIRECTORY, 'directory', ['/opt/build-venv/bin/python', '-E', '-s', '-B',
        '/lab/baseline/scheduled_evaluate.py', '--config', '/lab/baseline-node.json',
        '--ssh-key', primary['key']['path'], '--known-hosts', primary['pins']['path'],
        '--directory-only', '--gateway-routes', '/lab/gateway-routes.json'])
    consumer_unit('fc-relay-directory-verified.service', 'renewal', ['/opt/build-venv/bin/python',
        '/code/tests/fixtures/server_consumer_runtime.py', '--verify'])
    spec = importlib.util.spec_from_file_location('monitor', '/code/deploy/server-load/monitor.py')
    monitor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(monitor)
    before = monitor.sample('lo')
    time.sleep(0.1)
    value = monitor.utilization(before,monitor.sample('lo'),'nl',1000,time.time())
    for role in ROLES:
        put(ROOT/('snapshot-'+role+'.json'),json.dumps(dict(value,gateway_id='nl-amsterdam-'+role[-1])))
    consumer_unit('fc-relay-load.service', 'load', ['/opt/build-venv/bin/python',
        '/code/tests/fixtures/server_consumer_runtime.py', '--load'], writable='/transport/load-output')


def load_client():
    assert os.geteuid() == 994 and os.getegid() == 982
    spec = importlib.util.spec_from_file_location('monitor', '/code/deploy/server-load/monitor.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    profile = json.loads((ROOT/'profile.json').read_bytes())
    readings = {}
    for role, route in profile['consumers']['load']['routes'].items():
        readings[role] = module.remote(dict(remote_host=route['address'], key=route['key']['path'],
            known_hosts=route['pins']['path']), 'nl-amsterdam-'+role[-1])
    Path('/transport/load-output/result.json').write_text(json.dumps(readings))


def http_setup():
    from scripts import owner_week_http_sandbox as native
    native.PUBLIC.mkdir(parents=True, exist_ok=True)
    for source in Path('/http-inputs').rglob('*'):
        if source.is_file():
            relative = source.relative_to('/http-inputs')
            destination = native.PUBLIC/relative
            put(destination, source.read_bytes(), 0o755 if relative.parts[0] == 'native' else 0o644)
    put(native.ARCHIVE, Path('/http-inputs/friends-http.pyz').read_bytes())
    for source, target in [('gateway.py', native.AWG/'awg-gateway.py'),
        ('paid-transport.pyz', native.AWG/'paid-transport.pyz'), ('native/awg', native.AWG/'awg'),
        ('native/amneziawg-go', native.AWG/'amneziawg-go'), ('native/xray', native.TCP/'xray')]:
        put(target, (Path('/http-inputs')/source).read_bytes(), 0o755 if source.startswith('native/') else 0o644)
    native.materials()
    put(native.AWG/'settings.json', json.dumps(dict(network='10.91.1.0/24')))
    put(native.AWG/'transport-enforcement.json', json.dumps(dict(schema=1, profile='paid-transports-v2',
        node='nl-amsterdam-1', enabled=True)), 0o600)
    native.initialize_paid_state(native.AWG, 'nl-amsterdam-1')
    with sqlite3.connect(native.AWG/'peers.db') as database:
        database.execute('CREATE TABLE peers (id INTEGER PRIMARY KEY AUTOINCREMENT, public TEXT UNIQUE NOT NULL)')
    (native.AWG/'peers.db').chmod(0o600)
    Path('/dev/net').mkdir(exist_ok=True)
    if not Path('/dev/net/tun').exists():
        run(['mknod', '/dev/net/tun', 'c', '10', '200'])
    lab.write_unit('family-connect-friends-awg.service', '[Service]\nEnvironment=WG_I_PREFER_BUGGY_USERSPACE_TO_POLISHED_KMOD=1\n'
        'ExecStart='+str(native.AWG/'amneziawg-go')+' -f fcopen31\nRestart=no\n')
    config = dict(log=dict(loglevel='warning'), api=dict(tag='api', services=['HandlerService']),
        inbounds=[dict(tag='friends', listen='127.0.0.1', port=18443, protocol='vless',
            settings=dict(clients=[], decryption='none')),
            dict(tag='api', listen='127.0.0.1', port=18085, protocol='dokodemo-door', settings=dict(address='127.0.0.1'))],
        outbounds=[dict(protocol='freedom', tag='direct')],
        routing=dict(rules=[dict(type='field', inboundTag=['api'], outboundTag='api')]))
    put(native.TCP/'server.json', json.dumps(config), 0o640)
    lab.write_unit('family-connect-friends-tcp.service', '[Service]\nExecStart='+str(native.TCP/'xray')+
        ' run -config '+str(native.TCP/'server.json')+'\nRestart=no\n')
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', 'family-connect-friends-awg.service', 'family-connect-friends-tcp.service'])
    deadline = time.monotonic()+8
    while not Path('/sys/class/net/fcopen31').exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    run(['ip', 'link', 'set', 'fcopen31', 'up'])


def http_qualification(profile):
    from scripts import owner_week_http_sandbox as native
    run(['/opt/build-venv/bin/python', '/code/tests/fixtures/server_consumer_runtime.py', '--http-setup'])
    put(native.KEY, (ROOT/'http-key-NL1').read_bytes(), 0o600)
    put(native.HOSTS, b''.join(Path('/lab/ssh/pins-'+role).read_bytes() for role in ('NL','NL2')))
    for node in ROLES:
        profile['consumers']['http']['routes'][node].update(key=binding(native.KEY), pins=binding(native.HOSTS))
    write_profile(profile)
    name = 'fc-server-relay-http.service'
    lab.write_unit(name, '[Service]\nUser=0\nGroup=0\nNoNewPrivileges=yes\nProtectSystem=strict\n'
        'ProtectHome=yes\nPrivateTmp=yes\nBindReadOnlyPaths='+str(ROOT/'ssh-http')+':/usr/bin/ssh\n'
        'ReadWritePaths=/opt/apps/family_connect /run\nExecStart=/opt/build-venv/bin/python -I '+str(native.ARCHIVE)+
        ' --port 18086 --capture-gate '+str(native.ARCHIVE.parent/'gate')+'\n')
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', name])
    run(['/opt/build-venv/bin/python', '/code/tests/fixtures/server_consumer_runtime.py', '--http-client'])
    save('http-unit', lab.unit(name))
    run(['systemctl', 'stop', name])
    assert lab.unit(name)['MainPID'] == '0'


def http_client():
    from scripts import owner_week_http_sandbox as native
    native.imports()
    from device_identity.device import DeviceIdentity
    identity = DeviceIdentity.generate()
    invites = json.loads((native.ROOT/'invites.json').read_bytes())
    deadline = time.monotonic()+8
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(('127.0.0.1',18086), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    def proof(purpose, invitation=''):
        challenge = native.post('/friends/challenge', dict(public_identity=identity.public_identity,
            wireguard_public_key=identity.wireguard_public_key, purpose=purpose, invitation=invitation))
        assert challenge['status'] == 200, challenge
        return identity.prove_transport_key(challenge['body']['challenge'])
    activated = native.post('/friends/activate', proof('activate', invites['nl1']))
    assert activated['status'] == 200, activated
    response = native.post('/friends/gateway-configuration/nl-amsterdam-1', proof('gateway:nl-amsterdam-1'))
    lost = (ROOT/'drop-register-response').exists()
    assert (response['status'] != 200 if lost else response['status'] == 200), response
    assert len((ROOT/'registration-attempts.jsonl').read_text().splitlines()) == 1
    with sqlite3.connect(native.AWG/'peers.db') as database:
        peers = database.execute('SELECT public FROM peers').fetchall()
    assert peers == [(identity.wireguard_public_key,)]
    observed = run([str(native.AWG/'awg'), 'show', 'fcopen31', 'peers']).decode()
    assert identity.wireguard_public_key in observed
    with sqlite3.connect(native.ROOT/'access.db') as database:
        device = database.execute('SELECT device,tcp FROM devices WHERE device=?', (identity.reference,)).fetchone()
    assert device is not None
    tcp = run([str(native.TCP/'xray'), 'api', 'inbounduser', '--server=127.0.0.1:18085', '-tag=friends',
        '-email='+identity.reference+'@family.test']).decode()
    assert device[1] in tcp
    save('http-client', dict(status=response['status'],lost_response=lost,real_registration_attempts=1,
        test_identity=identity.reference, peers=1, native_awg=True,
        native_xray=True, http_archive=native.HTTP_SHA, receiver=native.RECEIVER_SHA, paid=native.PAID_SHA,
        scope='NL1_REAL_HTTP_AND_REGISTRATION_ONLY_NL2_REGISTER_NOT_RUN'))


def main():
    os.umask(0o077)
    if sys.argv[1:2] == ['--receive']:
        return receive(sys.argv[2], sys.argv[3])
    if sys.argv[1:] == ['--verify']:
        lab.load_runtime()
        lab.terminal_check('server-relay')
        return
    if sys.argv[1:] == ['--load']:
        return load_client()
    if sys.argv[1:] == ['--http-setup']:
        return http_setup()
    if sys.argv[1:] == ['--http-client']:
        return http_client()
    native_setup()
    if sys.argv[1:] == ['--lost-response']:
        put(ROOT/'drop-register-response',b'TEST_FAULT_AFTER_REAL_REGISTER')
    profile = transport_setup()
    (ROOT/'load-output').mkdir(mode=0o700)
    os.chown(ROOT/'load-output', 994, 982)
    native_consumers(profile)
    http_qualification(profile)
    save('integration', dict(renewal='COMMITTED_CLEANED_3_3', directory='NATIVE_SCHEDULED_EVALUATE_AND_SNAPSHOTS', load='REAL_MONITOR_SSH',
        http='REAL_HTTP_NL1_REGISTRATION_AWG_XRAY', lost_response=(ROOT/'drop-register-response').exists(),
        production_connections=0, production_mutations=0,
        limitations=['one system manager/shared kernel', 'loopback roles', 'fixture root sudo envelope',
                    'fixture publisher', 'no production grant or host reboot']))
    run(['systemctl', 'stop', 'fc-relay.service'])
    assert lab.unit('fc-relay.service')['MainPID'] == '0'


if __name__ == '__main__':
    main()
