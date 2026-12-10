"""Disposable physical receiver qualification; signed fixture admission is not a transfer permit."""
import base64
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, '/opt/fc-rpc-source')
from control import capture_receiver, mesh_host_rpc as rpc
from control.capture_gate import Gate, initialize
from scripts import mesh_successor_host as successor
from scripts.mesh_host_rpc import Peer, wrapper

ROOT = Path('/var/lib/fc-physical-fixture')
INPUT = Path('/opt/fc-native-input')
CANONICAL = Path('/opt/apps/family_connect/friends-awg')
ROLE = Path('/etc/fc-fixture-role').read_text().strip()
ADDRESSES = dict(RU='10.87.0.2', NL1='10.87.0.1', NL2='10.87.0.6')
NODES = dict(RU='gateway-ru', NL1='nl-amsterdam-1', NL2='nl-amsterdam-2')
PYTHON = str(Path(sys.executable).resolve())
PLAN = ROOT/'plan.json'
UNIT = 'fc-mesh-physical-qualify.service'
RPC_UNIT = 'fc-mesh-physical-rpc-qualify.service'


def command(arguments, payload=None, *, check=True):
    result = subprocess.run(arguments, input=None if payload is None else rpc.canonical(payload),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35)
    if check and result.returncode:
        raise RuntimeError(str(arguments[0])+':'+str(result.returncode)+':'+result.stderr.decode(errors='replace')[-2048:])
    return result


def store(path, value, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else rpc.canonical(value)
    with path.open('xb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    path.chmod(mode)
    return successor.receiver.pin(path)


def load(name):
    return json.loads((ROOT/name).read_bytes())


def pin(path):
    path = Path(path).resolve()
    assert path.stat().st_size <= 64*1024**2
    binding = dict(path=str(path), sha256=rpc.digest(path.read_bytes()))
    rpc.pinned(binding)
    return binding


def key(name):
    command(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/name)])
    return (ROOT/(name+'.pub')).read_text().strip()


def configure():
    interfaces = sorted(entry.name for entry in Path('/sys/class/net').iterdir() if entry.name not in ('lo', 'fcopen31'))
    addresses = {'52:54:00:87:00:01': '10.87.0.1', '52:54:00:87:00:05': '10.87.0.5'} if ROLE == 'NL1' else {
        '52:54:00:87:00:'+('02' if ROLE == 'RU' else '06'): ADDRESSES[ROLE]}
    actual = {Path('/sys/class/net', interface, 'address').read_text().strip(): interface for interface in interfaces}
    assert set(actual) == set(addresses)
    for mac, interface in actual.items():
        address = addresses[mac]
        command(['ip', 'address', 'replace', address+'/30', 'dev', interface])
        command(['ip', 'link', 'set', interface, 'up'])
    if not ROOT.exists():
        ROOT.mkdir(mode=0o700)
        signing = rpc.Ed25519PrivateKey.generate()
        store(ROOT/'signing.key', signing.private_bytes_raw())
        identity = dict(machine_id=rpc.MACHINE.read_text().strip(), role=ROLE,
            public=signing.public_key().public_bytes_raw().hex(), ssh=key('ssh-key'))
        if ROLE == 'NL1':
            authority = rpc.Ed25519PrivateKey.generate()
            store(ROOT/'authority.key', authority.private_bytes_raw())
            identity['authority_public'] = authority.public_key().public_bytes_raw().hex()
            identity['business'] = {name: key('business-'+name) for name in ('RU', 'NL1', 'NL2', 'chat')}
            store(ROOT/'business-period.json', dict(paid_until=int(time.time())+3600))
        store(ROOT/'identity.json', identity)
    if (ROOT/'sshd.conf').exists():
        start_sshd()


def start_sshd():
    Path('/run/sshd').mkdir(exist_ok=True)
    command(['/usr/sbin/sshd', '-t', '-f', str(ROOT/'sshd.conf')])
    command(['/usr/sbin/sshd', '-f', str(ROOT/'sshd.conf'), '-E', str(ROOT/'sshd.log')])


def setup(controller):
    identity = load('identity.json')
    endpoints, policies, files = {}, {}, []
    for role in sorted(successor.ROLES[ROLE]):
        location = ROOT/role
        location.mkdir(mode=0o700)
        native = store(location/'native.py', (INPUT/('chat.py' if role == 'chat' else ROLE+'.py')).read_bytes())
        paid = None if role == 'chat' else store(location/'paid.pyz', (INPUT/(ROLE+'.pyz')).read_bytes())
        gate = str(location/'gate')
        old = initialize(location/'old-gate')
        policy = store(location/'old-policy.json', dict(schema=1, generation='physical-old', capture_gate=str(old.directory)))
        policies[role] = policy
        old_entry = location/'old.py'
        entry = location/'entry.py'
        line = f'restrict,command="{PYTHON} -I -B {entry}" '+controller['business'][role]
        public = base64.b64decode(controller['business'][role].split()[1])
        binding_key = store(location/'authorized_keys', (line+'\n').encode())
        binding_key.update(line_sha256=rpc.digest(line.encode()), fingerprint='SHA256:'+base64.b64encode(
            __import__('hashlib').sha256(public).digest()).decode().rstrip('='))
        binding = dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=gate, native=native,
            python=pin(PYTHON), imports=[dict(path=str(successor.capture_mailbox.ROOT/'app'/name),
                sha256=checksum) for name, checksum in successor.capture_mailbox.IMPORTS]) if role == 'chat' else dict(
            schema=1, kind='awg-register', capture_gate=gate, entry_path=native['path'],
            entry_sha256=native['sha256'], libraries=[paid])
        old_binding = store(location/'old-binding.json', dict(binding, capture_gate=str(old.directory)))
        old_arguments = ['--binding', old_binding['path'], '--binding-sha256', old_binding['sha256'],
            '--admission-policy', policy['path'], '--admission-policy-sha256', policy['sha256']]
        module = 'capture_mailbox' if role == 'chat' else 'capture_receiver'
        files.append(store(old_entry, ('import sys\nsys.path.insert(0,"/opt/fc-rpc-source")\n'
            'from control.'+module+' import main\n'+f'raise SystemExit(main({old_arguments!r}))\n').encode()))
        endpoints[role] = dict(kind='chat-sync' if role == 'chat' else 'awg-register', entrypoint=str(entry),
            native=native, paid=paid, binding=store(location/'binding.json', binding),
            policy=store(location/'policy.json', dict(schema=1, generation='successor-'+role.lower(), capture_gate=gate)),
            gate=gate, old_gate=str(old.directory), old_entrypoint=str(old_entry), key=binding_key)
    old_unit = 'fc-mesh-physical-old.service'
    fragment = store(Path('/etc/systemd/system')/old_unit,
        ('[Service]\nType=oneshot\nEnvironment=SSH_ORIGINAL_COMMAND=register\nExecStart='+PYTHON+
         ' -I -B '+endpoints[ROLE]['old_entrypoint']+'\n').encode(), 0o644)
    plan = dict(schema=successor.SCHEMA, root=str(ROOT), source_sha256=successor.receiver.pin(successor.__file__)['sha256'],
        machine_id=identity['machine_id'], role=ROLE, python=pin(PYTHON),
        dependencies=successor.dependencies(), endpoints=endpoints, authority=dict(machine_id=controller['machine_id'],
            public=controller['public'], generation=1), operation='isolated-physical-receiver-qualification',
        manifest_sha256=rpc.digest(b'physical-receiver-fixture-not-a-production-capture'), old_policies=policies,
        boot_fences=dict(files=files, units={old_unit: dict(fragment=fragment, dropins=[])}),
        api_unit='fc-mesh-physical-api.service' if ROLE == 'NL1' else None)
    plan_pin = store(PLAN, plan)['sha256']
    command(['systemctl', 'daemon-reload'])
    successor.prepare(PLAN, plan_pin)
    store(Path('/etc/systemd/system')/UNIT, successor.boot_unit(PLAN, plan_pin).encode(), 0o644)
    command(['systemctl', 'daemon-reload'])
    command(['systemctl', 'enable', '--now', UNIT])
    for role, policy in policies.items():
        capture_receiver.close_admission(Gate(endpoints[role]['old_gate']), Path(policy['path']), policy['sha256'],
            plan['operation'], plan['manifest_sha256'])
    state = ROOT/'rpc'
    state.mkdir(mode=0o700)
    config = dict(schema=rpc.PURPOSE, root=str(state), machine_id=identity['machine_id'], role=ROLE, generation=1,
        controller=dict(machine_id=controller['machine_id'], public=controller['public']),
        receipt_key=str(ROOT/'signing.key'), receipt_public=identity['public'], **successor.rpc_bindings(PLAN, plan_pin))
    binding = store(ROOT/'rpc-config.json', config)
    rpc.Host(config, binding['sha256']).prepare()
    boot_binding = store(ROOT/'rpc-boot.json', dict(rpc=binding,
        local_unit=dict(name=UNIT, fragment=pin(Path('/etc/systemd/system')/UNIT))))
    store(Path('/etc/systemd/system')/RPC_UNIT, successor.rpc_boot_unit(PLAN, plan_pin,
        Path(boot_binding['path']), boot_binding['sha256']).encode(), 0o644)
    command(['systemctl', 'daemon-reload'])
    command(['systemctl', 'enable', '--now', RPC_UNIT])
    store(ROOT/'rpc-entry.py', wrapper(Path(binding['path']), binding['sha256']))
    lines = [f'restrict,command="{PYTHON} -I -B {ROOT}/rpc-entry.py" '+controller['ssh']]
    lines.extend(Path(item['key']['path']).read_text().strip() for item in endpoints.values())
    store(ROOT/'authorized_keys', ('\n'.join(lines)+'\n').encode())
    store(ROOT/'sshd.conf', ('Port 22\nListenAddress 0.0.0.0\nHostKey '+str(ROOT/'ssh-key')+'\n'
        'AuthorizedKeysFile '+str(ROOT/'authorized_keys')+'\nPidFile /run/physical-sshd.pid\n'
        'PermitRootLogin prohibit-password\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nUsePAM no\n'
        'AllowTcpForwarding no\nAllowAgentForwarding no\nX11Forwarding no\nPermitTunnel no\nPermitTTY no\n'
        'MaxSessions 1\nMaxStartups 2\nLoginGraceTime 10\n').encode())
    start_sshd()
    return dict(identity=identity, plan=plan, plan_sha256=plan_pin, config_sha256=binding['sha256'],
                observation=successor.observe(PLAN, plan_pin, closed=True))


def connect(observed):
    assert ROLE == 'NL1'
    for role, value in observed.items():
        directory = ROOT/('peer-'+role)
        directory.mkdir(mode=0o700)
        known = store(directory/'hosts', (ADDRESSES[role]+' '+value['identity']['ssh']+'\n').encode())
        journal = directory/'journal'
        journal.mkdir(mode=0o700)
        peer = dict(target=value['identity']['machine_id'], role=role, generation=1,
            config_sha256=value['config_sha256'], receipt_public=value['identity']['public'],
            controller=load('identity.json')['machine_id'], controller_key=str(ROOT/'authority.key'), journal=str(journal),
            ssh=dict(host=ADDRESSES[role], port=22, key=successor.receiver.pin(ROOT/'ssh-key'), known_hosts=known,
                     executable=successor.receiver.pin('/usr/bin/ssh')))
        store(ROOT/('peer-'+role+'.json'), peer)
    store(ROOT/'observed.json', observed)
    return dict(connected=True)


def invoke(role, action, payload=None):
    peer = Peer(load('peer-'+role+'.json'))
    try:
        status = peer.call('status', None, None)
        return peer.call(action, payload, status['body']['identity']['boot_id'])['body']['result']
    except subprocess.CalledProcessError as error:
        raise RuntimeError(role+':'+action+':'+error.stderr.decode(errors='replace')[-2048:]) from error


def activate():
    assert ROLE == 'NL1'
    result = {}
    for role, observed in load('observed.json').items():
        current = invoke(role, 'observe', dict(name='successor-closed', value=None))
        assert current['result'] == 'INACTIVE' and current['boot_qualified']
        plan = observed['plan']
        snapshot = {name: plan['authority']['machine_id'] if name == 'machine_id' else rpc.digest(('fixture-'+name).encode())
                    for name in successor.receiver.SNAPSHOT}
        value = dict(purpose=successor.ADMISSION, issuer=plan['authority']['machine_id'], generation=1,
            target=plan['machine_id'], role=role, host_plan_sha256=observed['plan_sha256'],
            contract_sha256=rpc.digest(b'fixture-contract'), operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
            effect_id=rpc.digest(b'fixture-effect'), admission_sha256=rpc.digest(b'fixture-admission'),
            runtime_plan_sha256=rpc.digest(b'fixture-runtime'), snapshot=snapshot, issued_at=int(time.time()),
            expires_at=int(time.time())+300, boot_fences_sha256=current['fences_sha256'])
        certificate = rpc.signed(value, rpc.Ed25519PrivateKey.from_private_bytes((ROOT/'authority.key').read_bytes()))
        store(ROOT/('certificate-'+role+'.json'), certificate)
        if role == 'NL2':
            peer = Peer(load('peer-'+role+'.json'))
            envelope = peer.request('successor-activate', certificate, current['boot_id'])
            store(ROOT/'uncertain-request.json', envelope)
            result[role] = dict(result='INJECT_AFTER_REAL_LOCAL_EFFECT', envelope=envelope)
            continue
        result[role] = invoke(role, 'successor-activate', certificate)
        assert result[role]['result'] == 'ACTIVE'
    return result


def crash_activation(envelope):
    assert ROLE == 'NL2'
    config = load('rpc-config.json')
    program = '''import json,os,signal,sys
sys.path.insert(0,'/opt/fc-rpc-source')
from control.mesh_host_rpc import Host
node=Host(json.loads(sys.argv[1]),sys.argv[2])
original=node.invoke
def invoke(action,payload):
    result=original(action,payload)
    if action is node.config['actions']['successor-activate']:
        os.kill(os.getpid(),signal.SIGKILL)
    return result
node.invoke=invoke
node.dispatch(json.loads(sys.argv[3]))
'''
    child = subprocess.run([PYTHON, '-I', '-B', '-c', program, json.dumps(config),
        rpc.digest(rpc.canonical(config)), json.dumps(envelope)], timeout=45)
    assert child.returncode == -9
    store(ROOT/'uncertain-request.json', envelope)
    return pending()


def pending():
    config = load('rpc-config.json')
    node = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    with node.connection() as connection:
        identifier = connection.execute('SELECT pending FROM checkpoint').fetchone()[0]
        recorded = node.recorded(connection, load('uncertain-request.json')['body']['id'])
    return dict(pending=identifier, state=recorded[0],
        active=successor.observe(PLAN, successor.receiver.pin(PLAN)['sha256'], closed=True),
        unit=command(['systemctl', 'show', RPC_UNIT, '-p', 'ActiveState,Result,ExecMainStatus']).stdout.decode())


def reconcile_activation():
    assert ROLE == 'NL1'
    peer = Peer(load('peer-NL2.json'))
    status = peer.call('status', None, None)['body']
    original = load('uncertain-request.json')
    assert status['result']['pending'] == original['body']['id'] and status['result']['unresolved'] == 1
    boot = status['identity']['boot_id']
    result = peer.call('reconcile', original['body']['id'], boot)['body']['result']
    response = rpc.verified(result['response'], peer.config['receipt_public'])
    assert result['state'] == 'COMPLETED' and response['identity']['boot_id'] == boot
    assert response['reconciliation']['proof']['value']['certificate'] == original['body']['payload']
    assert response['reconciliation']['proof']['request_sha256'] == rpc.digest(rpc.canonical(original['body']))
    peer.call('qualify', None, boot)
    assert peer.call('status', None, None)['body']['result']['unresolved'] == 0
    return dict(result='PROVEN_COMPLETED_WITHOUT_REEXECUTION', original_boot=original['body']['boot_id'], boot_id=boot)


def outbound_history():
    from scripts.mesh_rpc_outbound import Outbound
    assert ROLE == 'NL1'
    peer = Peer(load('peer-NL2.json'))
    for index in range(80):
        assert peer.call('status', None, None)['body']['result']['unresolved'] == 0
    value = Outbound(peer).verify()
    assert value['generation'] >= 2
    active = len(list((peer.root/'records/publications/rpc').iterdir()))
    assert active <= 32
    return dict(result='ACTUAL_RPC_OUTBOUND_ROLLOVER', generation=value['generation'], active=active)


def inspect():
    expected = successor.receiver.pin(PLAN)['sha256']
    value = successor.observe(PLAN, expected, closed=True)
    props = command(['systemctl', 'show', UNIT, '-p', 'ActiveState,Result,ExecMainStatus']).stdout.decode()
    rpc_props = command(['systemctl', 'show', RPC_UNIT, '-p', 'ActiveState,Result,ExecMainStatus']).stdout.decode()
    qualified = json.loads((ROOT/'rpc/qualified.json').read_bytes())
    assert qualified['identity']['boot_id'] == rpc.BOOT.read_text().strip()
    old = command(['systemctl', 'start', 'fc-mesh-physical-old.service'], check=False)
    assert old.returncode != 0
    status = command(['systemctl', 'show', 'fc-mesh-physical-old.service', '-p', 'ExecMainStatus']).stdout.decode()
    assert status.strip() == 'ExecMainStatus=75'
    return dict(observation=value, unit=props, rpc_unit=rpc_props, old_writer_refused=True)


def native_setup():
    assert not CANONICAL.exists(), 'DISPOSABLE_NATIVE_PRESTATE'
    CANONICAL.mkdir(parents=True, mode=0o700)
    tcp = CANONICAL.parent/'friends-tcp'
    tcp.mkdir(mode=0o700)
    for source, target in [(ROLE+'.py', CANONICAL/'awg-gateway.py'), (ROLE+'.pyz', CANONICAL/'paid-transport.pyz'),
                           ('awg', CANONICAL/'awg'), ('amneziawg-go', CANONICAL/'amneziawg-go'), ('xray', tcp/'xray')]:
        shutil.copyfile(INPUT/source, target)
        target.chmod(0o700 if source in ('awg', 'amneziawg-go', 'xray') else 0o600)
    private = command([str(CANONICAL/'awg'), 'genkey']).stdout.decode().strip()
    store(CANONICAL/'server.conf', ('[Interface]\nPrivateKey = '+private+'\nListenPort = 51820\n').encode())
    store(CANONICAL/'settings.json', dict(network='10.254.90.0/24', address='10.254.90.1/24', external='lo'))
    store(CANONICAL/'transport-enforcement.json', dict(schema=1, profile='paid-transports-v2', node=NODES[ROLE], enabled=True))
    store(CANONICAL/'transport-state.json', dict(schema=1, node=NODES[ROLE], records={}, observed_at=int(time.time())))
    with sqlite3.connect(CANONICAL/'peers.db') as database:
        database.execute('CREATE TABLE peers(id INTEGER PRIMARY KEY AUTOINCREMENT,public TEXT UNIQUE NOT NULL)')
    command(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(tcp/'tls.key'),
             '-out', str(tcp/'tls.pem'), '-subj', '/CN=isolated.invalid', '-days', '1'])
    store(tcp/'server.json', dict(log=dict(loglevel='warning'), api=dict(tag='api', services=['HandlerService']),
        inbounds=[dict(tag='friends', listen='127.0.0.1', port=24443, protocol='vless',
                       settings=dict(clients=[], decryption='none'), streamSettings=dict(network='tcp', security='tls',
                           tlsSettings=dict(certificates=[dict(certificateFile=str(tcp/'tls.pem'), keyFile=str(tcp/'tls.key'))]))),
                  dict(tag='api', listen='127.0.0.1', port=18085, protocol='dokodemo-door', settings=dict(address='127.0.0.1'))],
        outbounds=[dict(protocol='freedom', tag='direct')],
        routing=dict(rules=[dict(type='field', inboundTag=['api'], outboundTag='api')])) )
    store(Path('/etc/sysctl.d/90-fc-fixture.conf'), b'net.ipv4.ip_forward=1\n', 0o644)
    Path('/proc/sys/net/ipv4/ip_forward').write_text('1\n')
    for name, executable in [('awg', PYTHON+' '+str(CANONICAL/'awg-gateway.py')+' run'),
                             ('tcp', str(tcp/'xray')+' run -config '+str(tcp/'server.json'))]:
        unit = 'family-connect-friends-'+name+'.service'
        preflight = 'ExecStartPre='+PYTHON+' '+str(CANONICAL/'awg-gateway.py')+' paid-preflight\n' if name == 'tcp' else ''
        store(Path('/etc/systemd/system')/unit, ('[Unit]\nAfter=systemd-sysctl.service\n[Service]\nType=simple\n'
            +preflight+'ExecStart='+executable+'\nRestart=no\nMemoryMax=128M\nTasksMax=48\nEnvironment=GOMAXPROCS=1\n'
            '[Install]\nWantedBy=multi-user.target\n').encode(), 0o644)
    command(['systemctl', 'daemon-reload'])
    command(['systemctl', 'enable', '--now', 'family-connect-friends-awg.service', 'family-connect-friends-tcp.service'])
    return native_state()


def native_state():
    deadline = time.monotonic()+15
    while True:
        state = command([str(CANONICAL/'awg'), 'show', 'fcopen31', 'allowed-ips'], check=False)
        tcp = command([str(CANONICAL.parent/'friends-tcp/xray'), 'api', 'inbounduser',
                       '--server=127.0.0.1:18085', '-tag=friends'], check=False)
        if state.returncode == tcp.returncode == 0:
            break
        assert time.monotonic() < deadline, 'NATIVE_ENGINES_NOT_READY'
        time.sleep(.2)
    with sqlite3.connect(CANONICAL/'peers.db') as database:
        count = database.execute('SELECT count(*) FROM peers').fetchone()[0]
    records = json.loads((CANONICAL/'transport-state.json').read_bytes())['records']
    return dict(peer_count=count, paid_records=len(records), engine_peers=len(state.stdout.splitlines()),
                transport_states={name: value['decision']['state'] for name, value in records.items()})


def business(revoke=False):
    assert ROLE == 'NL1'
    public = base64.b64encode(bytes(range(1, 33))).decode()
    replies = {}
    for role in ('RU', 'NL1', 'NL2'):
        now = int(time.time())
        decision = dict(device='1'*32, public_key=public, tcp_id='11111111-1111-4111-8111-111111111111',
            cohort=True, revision=2 if revoke else 1, state='revoked' if revoke else 'active',
            identity_allowed=not revoke, allowed=not revoke, paid_until=load('business-period.json')['paid_until'], grace_until=None,
            observed_at=now, valid_until=now+120)
        paid = dict(schema=1, profile='paid-transports-v2', node=NODES[role], observed_at=now, decisions=[decision])
        payload = dict(operation='reconcile', paid=paid) if revoke else dict(public_key=public,
            tcp_id=decision['tcp_id'], device=decision['device'], paid=paid)
        peer = load('peer-'+role+'.json')
        arguments = ['/usr/bin/ssh', '-F', '/dev/null', '-i', str(ROOT/('business-'+role)), '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=5',
            '-o', 'UserKnownHostsFile='+peer['ssh']['known_hosts']['path'], 'root@'+ADDRESSES[role], 'register']
        replies[role] = json.loads(command(arguments, payload).stdout)
        assert replies[role] == (dict(schema=1, node=NODES[role], result='applied') if revoke else
            dict(public_key=public, address='10.254.90.2/32', transport='amneziawg-3.1'))
    return dict(result='REVOKED' if revoke else 'REGISTERED', hosts=sorted(replies))


def handle(request):
    action = request['action']
    if action == 'hello':
        return dict(identity=load('identity.json'), boot_id=rpc.BOOT.read_text().strip(),
                    kernel=os.uname().release, pid1=Path('/proc/1/comm').read_text().strip(),
                    network=json.loads(command(['ip', '-j', 'address']).stdout),
                    routes=json.loads(command(['ip', '-j', 'route']).stdout))
    if action == 'setup':
        return setup(request['controller'])
    if action == 'connect':
        return connect(request['hosts'])
    if action == 'activate':
        return activate()
    if action == 'crash-activation':
        return crash_activation(request['envelope'])
    if action == 'pending':
        return pending()
    if action == 'reconcile-activation':
        return reconcile_activation()
    if action == 'outbound-history':
        return outbound_history()
    if action == 'inspect':
        return inspect()
    if action == 'native-setup':
        return native_setup()
    if action == 'native-state':
        return native_state()
    if action == 'business':
        return business(request.get('revoke', False))
    if action == 'readback':
        return {role: invoke(role, 'observe', dict(name='successor-closed', value=None)) for role in ('RU', 'NL1', 'NL2')}
    if action == 'flush':
        os.sync()
        return dict(flushed=True)
    if action == 'network':
        return dict(neighbors=json.loads(command(['ip', '-j', 'neighbor']).stdout),
                    routes=json.loads(command(['ip', '-j', 'route']).stdout),
                    rules=command(['iptables-save'], check=False).stdout.decode())
    raise ValueError('PRIVATE_FIXTURE_ACTION')


def main():
    os.umask(0o077)
    configure()
    command(['modprobe', 'virtio_console'])
    deadline = time.monotonic()+15
    while True:
        ports = [entry for entry in Path('/sys/class/virtio-ports').glob('*')
                 if (entry/'name').read_text().strip() == 'fc.fixture']
        if len(ports) == 1:
            break
        assert time.monotonic() < deadline
        time.sleep(.1)
    with open('/dev/'+ports[0].name, 'r+b', buffering=0) as channel:
        while True:
            raw = channel.readline(2*1024*1024)
            if not raw:
                time.sleep(.1)
                continue
            try:
                answer = dict(ok=True, result=handle(json.loads(raw)))
            except BaseException as error:
                import traceback
                traceback.print_exc()
                answer = dict(ok=False, error=type(error).__name__+':'+str(error))
            channel.write(rpc.canonical(answer)+b'\n')


if __name__ == '__main__':
    main()
