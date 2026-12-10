"""Private physical-host fixture for actual legacy PID1/PAM receiver closure."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time

SOURCE = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(SOURCE), str(SOURCE/'tests/fixtures'), str(Path(__file__).resolve().parent)]
sys.dont_write_bytecode = True

import successor_agent as native
import mesh_transfer_retirement as retirement
from control import mesh_host_rpc as rpc
from scripts import mesh_closure_host as host
from scripts import mesh_closure_proof as closure
from scripts import mesh_closure_rpc as domain
from scripts import mesh_closure_step_rpc as remote
from scripts import mesh_receiver_retirement as receiver
from scripts import mesh_ssh_retirement as ssh
from scripts.mesh_host_rpc import Peer, wrapper

ROOT = Path('/var/lib/fc-physical-closure')
ROLE = native.ROLE
PYTHON = '/usr/bin/python3.14'
CLIENTS = {}
DESCRIPTORS = {}


def control_port():
    ports = [entry for entry in Path('/sys/class/virtio-ports').glob('*')
             if (entry/'name').read_text().strip() == 'fc.fixture']
    assert len(ports) == 1, 'EXACT_PRIVATE_VIRTIO_CHANNEL_REQUIRED'
    return Path('/dev')/ports[0].name


def guard():
    assert os.geteuid() == 0 and not Path('/.dockerenv').exists()
    assert Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert control_port().exists()
    assert native.command(['systemd-detect-virt', '--vm']).stdout.strip() == b'kvm'
    routes = json.loads(native.command(['ip', '-j', 'route']).stdout)
    assert not any(item.get('dst') == 'default' for item in routes)
    assert all(item.get('dst') in ('10.87.0.0/30', '10.87.0.4/30', '10.254.90.0/24') for item in routes)
    assert ROLE in ('RU', 'NL1', 'NL2')


def document(path, value):
    retirement.save(path, value)
    return host.pin(path)


def read(name):
    return json.loads((ROOT/name).read_bytes())


def setup(controller):
    guard()
    ROOT.mkdir(mode=0o700)
    native.native_setup()
    watch = Path('/etc/systemd/system/family-connect-paid-watch.service')
    native.store(watch, ('[Unit]\nAfter=family-connect-friends-awg.service family-connect-friends-tcp.service\n'
        '[Service]\nType=exec\nExecStart='+PYTHON+' '+str(native.CANONICAL/'awg-gateway.py')+' paid-watch\n'
        'Restart=no\nMemoryMax=128M\nTasksMax=48\n[Install]\nWantedBy=multi-user.target\n').encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    native.command(['systemctl', 'enable', '--now', watch.name])
    if ROLE == 'RU' and Path('/opt/fc-native-input/authority-sources.json').is_file():
        stage_http()
    anchor = ssh.clock_sample(closure.http.Budget(time.time()+30))
    document(ROOT/'clock.json', anchor)
    Path('/var/log/journal').mkdir(exist_ok=True)
    native.command(['journalctl', '--flush'])
    native.command(['systemctl', 'start', 'systemd-logind.service'])
    identity = native.load('identity.json')
    command = PYTHON+' '+str(native.CANONICAL/'awg-gateway.py')+' register'
    line = 'restrict,command="'+command+'" '+controller['business'][ROLE]
    native.store(ROOT/'business-keys', (line+'\n').encode())
    native.store(ROOT/'rpc-keys', b'')
    native.store(native.ROOT/'sshd.conf', ('Port 22\nListenAddress 0.0.0.0\nHostKey '+str(native.ROOT/'ssh-key')+'\n'
        'AuthorizedKeysFile '+str(ROOT/'business-keys')+' '+str(ROOT/'rpc-keys')+'\n'
        'PidFile /run/physical-sshd.pid\nPermitRootLogin prohibit-password\nPasswordAuthentication no\n'
        'KbdInteractiveAuthentication no\nUsePAM yes\nLogLevel VERBOSE\n'
        'AllowTcpForwarding no\nAllowAgentForwarding no\nX11Forwarding no\nPermitTunnel no\nPermitTTY no\n'
        'MaxSessions 2\nMaxStartups 4\nLoginGraceTime 15\n').encode())
    Path('/run/sshd').mkdir(exist_ok=True)
    native.command(['/usr/sbin/sshd', '-t', '-f', str(native.ROOT/'sshd.conf')])
    native.command(['/usr/sbin/sshd', '-f', str(native.ROOT/'sshd.conf')])
    fifo = ROOT/'legacy.fifo'
    os.mkfifo(fifo, 0o600)
    DESCRIPTORS['legacy'] = os.open(fifo, os.O_RDWR | os.O_CLOEXEC)
    unit = 'fc-mesh-legacy-physical.service'
    native.store(Path('/etc/systemd/system')/unit, ('[Service]\nType=exec\nExecStart='+command+'\n'
        'StandardInput=file:'+str(fifo)+'\nRestart=no\nProtectControlGroups=yes\nNoNewPrivileges=yes\n'
        'SendSIGKILL=no\nKillMode=control-group\nTimeoutStopSec=10\n').encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    native.command(['systemctl', 'start', unit])
    document(ROOT/'setup.json', dict(controller=controller, unit=unit, identity=identity))
    return dict(identity=identity, unit=receiver.unit_read(unit, closure.http.Budget(time.time()+20)))


def hold(hosts):
    assert ROLE == 'NL1' and not CLIENTS
    for role, value in hosts.items():
        known = ROOT/('hosts-'+role)
        native.store(known, (native.ADDRESSES[role]+' '+value['identity']['ssh']+'\n').encode())
        arguments = ['/usr/bin/ssh', '-F', '/dev/null', '-i', str(native.ROOT/('business-'+role)),
            '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'ConnectTimeout=5', '-o', 'UserKnownHostsFile='+str(known),
            'root@'+native.ADDRESSES[role], 'register']
        CLIENTS[role] = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=(ROOT/(role+'.out')).open('xb'),
            stderr=(ROOT/(role+'.err')).open('xb'), close_fds=True)
    return dict(held=list(CLIENTS))


def sessions():
    deadline = time.monotonic()+15
    while True:
        found = []
        for value in json.loads(native.command(['loginctl', 'list-sessions', '--json=short']).stdout):
            identifier = str(value['session'])
            result = native.command(['loginctl', 'show-session', identifier, '--all'], check=False)
            if result.returncode:
                continue
            properties = dict(line.split('=', 1) for line in result.stdout.decode().splitlines())
            if properties.get('Service') != 'sshd' or properties.get('Remote') != 'yes':
                continue
            group = Path('/sys/fs/cgroup/user.slice/user-0.slice')/properties['Scope']
            try:
                numbers = (group/'cgroup.procs').read_text().split()
            except FileNotFoundError:
                continue
            for number in numbers:
                path = Path('/proc', number)
                try:
                    arguments = (path/'cmdline').read_bytes().split(b'\0')[:-1]
                    if arguments == [PYTHON.encode(), str(native.CANONICAL/'awg-gateway.py').encode(), b'register']:
                        found.append(dict(session=identifier, receiver=receiver.process_read(int(number))))
                except FileNotFoundError:
                    continue
        if len(found) == 1:
            return found
        assert time.monotonic() < deadline, 'ONE_HELD_AUTHENTICATED_NATIVE_SESSION_REQUIRED'
        time.sleep(.1)


def stage_http():
    from authority_inputs import install
    interpreter = install(Path('/opt/fc-native-input'), native.store)
    access = closure.static.BASE/'friends-access'
    native.command([str(interpreter), '-I', '-B', '-c',
        'import sys;sys.path.insert(0,sys.argv[1]);from control.friends.access import Access;'
        'from control.friends.chat import ChatAccess;access=Access(sys.argv[2]);access.initialize();'
        'ChatAccess(access).initialize()', str(access/'app'), str(access/'access.db')])
    archive = closure.static.BASE/next(iter(closure.static.SOURCES))
    assert host.pin(archive)['sha256'] == closure.http.ARCHIVE_SHA256
    gate = ROOT/'http-gate'
    native.command([str(interpreter), '-I', '-B', '-c',
        'import sys;sys.path.insert(0,sys.argv[1]);from control.capture_gate import initialize,MARKER;'
        'gate=initialize(sys.argv[2]);(gate.directory/"pending"/"historical-unknown").write_bytes(MARKER)',
        str(archive), str(gate)])
    unit = 'fc-mesh-http-retirement-physical.service'
    native.store(Path('/etc/systemd/system')/unit, ('[Service]\nType=simple\nExecStart='+str(interpreter)+
        ' -I '+str(archive)+' --root '+str(access)+' --port 18219 --capture-gate '+str(gate)+
        '\nRestart=no\nKillMode=mixed\nKillSignal=SIGTERM\nSendSIGKILL=no\nTimeoutStopSec=infinity\n').encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    native.command(['systemctl', 'start', unit])
    retirement.wait(lambda: native.command(['/usr/bin/ss', '-ltnH', 'sport = :18219']).stdout)
    checksum = closure.http.prepare(ROOT/'http', unit, archive)
    document(ROOT/'http-binding.json', dict(root=str(ROOT/'http'), plan_sha256=checksum,
        retirement_sha256=host.pin(closure.http.__file__)['sha256']))


def proof_plan(common, components, entry):
    budget = closure.http.Budget(common['expires_at'])
    units = ['family-connect-friends-'+name+'.service' for name in ('awg', 'tcp')]
    directory = ROOT/'jobs'
    service = Path('/etc/systemd/system/fc-closure-jobs.service')
    arguments = [PYTHON, '-B', '-m', 'scripts.mesh_receiver_jobs', '--root', str(directory),
        '--operation', common['operation'], '--manifest-sha256', common['manifest_sha256'],
        '--expires-at', str(common['expires_at'])]
    for unit in units:
        arguments += ['--unit', unit]
    native.store(service, ('[Service]\nType=exec\nExecStart='+' '.join(arguments)+'\nWorkingDirectory='+str(SOURCE)+
        '\nRestart=no\nNoNewPrivileges=yes\nProtectControlGroups=yes\n').encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    native.command(['systemctl', 'start', service.name])
    retirement.wait(lambda: (directory/'ready.json').is_file())
    ready = json.loads((directory/'ready.json').read_bytes())
    witness = dict(root=str(directory), units=units, process=receiver.process_read(ready['pid']),
        runtime=[retirement.file_pin(Path(path)) for path in (PYTHON, closure.job_witness.__file__, service)],
        required_successful_units=[units[1]])
    retained = json.loads(Path(entry['path']).read_bytes())
    runtime = [Path(PYTHON), native.CANONICAL/'awg-gateway.py', Path(retained['native']['path']),
        native.CANONICAL/'paid-transport.pyz', native.CANONICAL/'transport-enforcement.json']
    public = base64.b64encode(bytes(range(1, 33))).decode()
    email = '1'*32+'@family.test'
    expected = dict(awg={public: '10.254.90.2/32'}, xray={email: dict(email=email,
        account=dict(id='11111111-1111-4111-8111-111111111111', flow='xtls-rprx-vision',
                     _TypedMessage_='xray.proxy.vless.Account'))})
    readbacks = {}
    for name, unit in zip(('awg', 'xray'), units):
        properties = receiver.unit_read(unit, budget)
        executable = native.CANONICAL/'awg' if name == 'awg' else native.CANONICAL.parent/'friends-tcp/xray'
        readbacks[name] = dict(unit=unit, properties=properties,
            process=receiver.process_read(int(properties['MainPID'])), executable=retirement.file_pin(executable),
            expected_sha256=rpc.digest(rpc.canonical(expected[name])), witnessed_restart=dict(
                profile=closure.engine_profile(unit, budget),
                files=[retirement.file_pin(path) for path in [*runtime, Path(properties['FragmentPath'])]]))
        if name == 'awg': readbacks[name]['interface'] = 'fcopen31'
    watch_unit = 'family-connect-paid-watch.service'
    properties = receiver.unit_read(watch_unit, budget)
    health = dict(line.split('=', 1) for line in closure.http.command('systemctl', 'show', watch_unit,
        '-p', 'Result,ExecMainStatus,NRestarts', budget=budget).splitlines())
    paid = dict(unit=watch_unit, properties=properties, process=receiver.process_read(int(properties['MainPID'])),
        health=health, runtime=[retirement.file_pin(path) for path in [*runtime, Path(properties['FragmentPath'])]])
    configuration = dict(role=ROLE, fence_id=common['operation']+':'+ROLE, components=list(components.values()),
        gates=[retirement.gate_binding(entry, common['operation'], common['manifest_sha256'])],
        witness=witness, readbacks=readbacks, paid_watch=paid, source_sha256=host.pin(closure.__file__)['sha256'])
    configuration['effective_bindings_sha256'] = rpc.digest(rpc.canonical(configuration))
    value = dict(common, schema=closure.cohort.SCHEMA, source_sha256=configuration['source_sha256'],
        steps=dict(closure=configuration))
    location = ROOT/'proof'
    location.mkdir(mode=0o700)
    binding = document(location/'plan.json', value)
    producer = dict(root=str(location), plan_sha256=binding['sha256'])
    sealed = dict(path=str(location/'proof.json'), sha256=None, source_sha256=configuration['source_sha256'],
        schema='fc-mesh-retirement-closure-v1', fence_id=configuration['fence_id'],
        effective_bindings_sha256=configuration['effective_bindings_sha256'])
    return producer, sealed


def plan(common):
    guard()
    held = sessions()
    entry = retirement.stage_entry(ROOT, ROLE, None, common['operation'])
    unit = read('setup.json')['unit']
    props = receiver.unit_read(unit, closure.http.Budget(common['expires_at']))
    group = receiver.group_read(props['ControlGroup'], closure.http.Budget(common['expires_at']))
    local = dict(schema='fc-mesh-legacy-local-plan-v1', operation=common['operation'], participant=ROLE,
        manifest_sha256=common['manifest_sha256'], source_sha256=host.pin(receiver.__file__)['sha256'],
        entrypoint_plan=entry, unit=unit, processes=group['processes'], expires_at=common['expires_at'],
        term_after=common['expires_at'], termination='wait-only')
    key = host.pin(ROOT/'business-keys')
    line = (ROOT/'business-keys').read_text().strip()
    public = base64.b64decode(line.split(' ssh-ed25519 ', 1)[1].split()[0])
    key.update(line_sha256=rpc.digest(line.encode()), fingerprint='SHA256:'+base64.b64encode(
        bytes.fromhex(rpc.digest(public))).decode().rstrip('='))
    authenticated = dict(schema='fc-mesh-ssh-retirement-plan-v1', operation=common['operation'], participant=ROLE,
        manifest_sha256=common['manifest_sha256'], source_sha256=host.pin(ssh.__file__)['sha256'],
        entrypoint_plan=entry, expires_at=common['expires_at'], principal='root', authorized_key=key,
        clock_anchor=host.pin(ROOT/'clock.json'), journal='/var/log/journal/'+rpc.MACHINE.read_text().strip()+'/system.journal',
        sshd=host.pin('/usr/lib/openssh/sshd-session'), sessions=held)
    components = {}
    for kind, value in [('receiver', local), ('ssh', authenticated)]:
        binding = document(ROOT/(kind+'-plan.json'), value)
        components[kind] = dict(kind=kind, root=str(ROOT/kind), plan_path=binding['path'], plan_sha256=binding['sha256'])
    producer, proof_binding = proof_plan(common, components, entry)
    sequence = [dict(kind='proof', action='prepare', **producer)]
    sequence += [dict(components[kind], action=action) for kind, action in
        [('receiver', 'fence'), ('receiver', 'prepare'), ('ssh', 'prepare'), ('receiver', 'retire'), ('ssh', 'retire')]]
    sequence.append(dict(kind='proof', action='attest', **producer))
    live, proofs = {ROLE: producer}, {ROLE: proof_binding}
    if (ROOT/'http-binding.json').exists():
        http = read('http-binding.json')
        live['http'] = http
        sequence.insert(-1, dict(kind='http', action='retire', root=http['root'], plan_sha256=http['plan_sha256']))
        sequence.append(dict(kind='http', action='attest', root=http['root'], plan_sha256=http['plan_sha256']))
        child = read('http/plan.json')
        proofs['http'] = dict(path=str(ROOT/'http/proof.json'), sha256=None,
            source_sha256=host.pin(closure.http_proof.__file__)['sha256'], schema='fc-mesh-http-retirement-proof-v1',
            retirement_plan_sha256=http['plan_sha256'], unit=child['unit'])
    context = dict(participant=ROLE, source_sha256=host.pin(closure.__file__)['sha256'],
        live=live, sequence=sequence)
    local_plan = dict(common, schema=closure.cohort.SCHEMA, source_sha256=context['source_sha256'], steps=dict(finalize=context))
    plan_binding = document(ROOT/'plan.json', local_plan)
    state = ROOT/'steps'
    state.mkdir(mode=0o700)
    controller = read('setup.json')['controller']
    config = dict(schema=host.SCHEMA, root=str(state), participant=ROLE, controller=controller['machine_id'], generation=1,
        plan=plan_binding, python=host.pin(sys.executable), source_sha256=host.pin(host.__file__)['sha256'], dependencies=host.dependencies())
    binding = document(ROOT/'host.json', config)
    journal = ROOT/'rpc'
    journal.mkdir(mode=0o700)
    identity = native.load('identity.json')
    endpoint = dict(schema=rpc.PURPOSE, root=str(journal), machine_id=identity['machine_id'], role=ROLE, generation=1,
        controller=dict(machine_id=controller['machine_id'], public=controller['authority_public']),
        receipt_key=str(native.ROOT/'signing.key'), receipt_public=identity['public'],
        **host.bindings(Path(binding['path']), binding['sha256']))
    rpc_binding = native.store(ROOT/'rpc.json', endpoint)
    endpoint_host = rpc.Host(endpoint, rpc_binding['sha256'])
    endpoint_host.prepare()
    endpoint_host.qualify_local()
    native.store(ROOT/'rpc-entry.py', wrapper(Path(rpc_binding['path']), rpc_binding['sha256']))
    (ROOT/'rpc-keys').write_text('restrict,command="'+str(Path(sys.executable).resolve())+' -I -B '+str(ROOT/'rpc-entry.py')+'" '+controller['ssh']+'\n')
    return dict(identity=identity, config_sha256=rpc_binding['sha256'], sequence=sequence,
        held_pam=held, held_local=group['processes'], plan=local_plan, proofs=proofs)


def connect(hosts):
    assert ROLE == 'NL1'
    (ROOT/'delivered-proofs').mkdir(mode=0o700)
    selected = []
    proofs = {}
    for role, value in hosts.items():
        journal = ROOT/('outbound-'+role)
        journal.mkdir(mode=0o700)
        peer = dict(target=value['identity']['machine_id'], role=role, generation=1,
            config_sha256=value['config_sha256'], receipt_public=value['identity']['public'],
            controller=native.load('identity.json')['machine_id'], controller_key=str(native.ROOT/'authority.key'), journal=str(journal),
            ssh=dict(host=native.ADDRESSES[role], port=22, key=host.pin(native.ROOT/'ssh-key'),
                known_hosts=host.pin(ROOT/('hosts-'+role)), executable=host.pin('/usr/bin/ssh')))
        binding = native.store(ROOT/('peer-'+role+'.json'), peer)
        for proof_role, proof_binding in value['proofs'].items():
            proofs[proof_role] = dict(proof_binding, path=str(ROOT/'delivered-proofs'/(proof_role+'.json')),
                rpc=dict(peer=binding, observation=host.proof_name(proof_role)))
        for item in value['sequence']:
            selected.append(dict(kind=item['kind'], action=item['action'], role='http' if item['kind'] == 'http' else role,
                step_sha256=rpc.digest(rpc.canonical(item)), rpc=dict(peer=binding, preflight='closure-step-check', execute='closure-step')))
    common = hosts['RU']['plan']
    document(ROOT/'controller-plan.json', common)
    document(ROOT/'sequence.json', selected)
    document(ROOT/'proof-bindings.json', proofs)
    for item in selected:
        remote.preflight(common, item, closure.http.Budget(common['expires_at']))
    return dict(preflight=len(selected))


def execute(phase):
    assert ROLE == 'NL1' and phase in ('witness', 'fence', 'retire', 'attest')
    common = read('controller-plan.json')
    answers = []
    for index, item in enumerate(read('sequence.json')):
        stage = ('witness' if item['action'] == 'prepare' else 'attest') if item['kind'] == 'proof' else (
            'attest' if item['kind'] == 'http' and item['action'] == 'attest' else
            'retire' if item['action'] == 'retire' else 'fence')
        if stage != phase:
            continue
        prefix = ROOT/('remote-'+str(index))
        answers.append(remote.execute(common, item, prefix, closure.http.Budget(common['expires_at'])))
    return dict(result='ACTUAL_TYPED_CLOSURE_STEPS', answers=answers)


def deliver_proofs():
    assert ROLE == 'NL1'
    common = read('controller-plan.json')
    results = {}
    for role, binding in read('proof-bindings.json').items():
        checksum, current = domain.deliver(common, role, binding, closure.http.Budget(common['expires_at']))
        if role == 'http':
            assert current['result'] == 'LOCAL_RETIRED' and current['pending_count'] == 1
            assert current['history'] == 'PRESERVED_NOT_SETTLED'
            results[role] = dict(sha256=checksum, result=current['result'], pending_count=current['pending_count'])
        else:
            assert current['result'] == 'CLOSED' and current['paid_watch_preserved'] is True
            results[role] = dict(sha256=checksum, result=current['result'], witness_sha256=current['witness_sha256'])
    return dict(result='ACTUAL_PHYSICAL_DOMAIN_PROOFS_DELIVERED', proofs=results)


def payload():
    now = int(time.time())
    public = base64.b64encode(bytes(range(1, 33))).decode()
    decision = dict(device='1'*32, public_key=public, tcp_id='11111111-1111-4111-8111-111111111111', cohort=True,
        revision=1, state='active', identity_allowed=True, allowed=True,
        paid_until=read('plan.json')['expires_at']+3600, grace_until=None,
        observed_at=now, valid_until=now+120)
    return dict(public_key=public, tcp_id=decision['tcp_id'], device=decision['device'],
        paid=dict(schema=1, profile='paid-transports-v2', node=native.NODES[ROLE], observed_at=now, decisions=[decision]))


def release(value):
    assert 'legacy' in DESCRIPTORS
    value['paid']['node'] = native.NODES[ROLE]
    document(ROOT/'released-payload.json', value)
    os.write(DESCRIPTORS['legacy'], rpc.canonical(value)+b'\n')
    os.close(DESCRIPTORS.pop('legacy'))
    if ROLE == 'NL1':
        for role, process in CLIENTS.items():
            request = json.loads(rpc.canonical(value))
            request['paid']['node'] = native.NODES[role]
            process.stdin.write(rpc.canonical(request)+b'\n')
            process.stdin.close()
        for role, process in CLIENTS.items():
            assert process.wait(timeout=30) == 0, 'HELD_NATIVE_BUSINESS_FAILED:'+role
            answer = json.loads((ROOT/(role+'.out')).read_bytes())
            assert answer['public_key'] == value['public_key'] and answer['address'] == '10.254.90.2/32'
    return dict(released=True)


def inspect():
    state = native.native_state()
    assert state['peer_count'] == state['paid_records'] == 1, 'RETAINED_NATIVE_REGISTRY'
    original_boot = read('plan.json')['participants'][ROLE]['boot_id']
    rebooted = original_boot != rpc.BOOT.read_text().strip()
    records = json.loads((native.CANONICAL/'transport-state.json').read_bytes())['records']
    assert {record['boot'] for record in records.values()} == {original_boot}, 'OLD_PAID_LEASE_CHANGED'
    assert state['engine_peers'] == (0 if rebooted else 1), 'ACTUAL_NATIVE_LEASE_BOOT_ENFORCEMENT'
    if rebooted:
        tcp = json.loads(native.command([str(native.CANONICAL.parent/'friends-tcp/xray'), 'api', 'inbounduser',
            '--server=127.0.0.1:18085', '-tag=friends']).stdout)
        assert not tcp.get('users'), 'OLD_TCP_LEASE_MUST_NOT_SURVIVE_REBOOT'
    unit = read('setup.json')['unit']
    attempt = native.command(['systemctl', 'start', unit], check=False)
    assert attempt.returncode != 0, 'OLD_PID1_WRITER_MUST_REMAIN_FENCED'
    attempt = native.command([PYTHON, str(native.CANONICAL/'awg-gateway.py'), 'register'], payload(), check=False)
    assert attempt.returncode == 75, 'OLD_ENTRYPOINT_MUST_REMAIN_CLOSED'
    http_state = None
    if (ROOT/'http-binding.json').exists():
        binding = read('http-binding.json')
        child = read('http/plan.json')
        native.command(['systemctl', 'start', child['unit']])
        current = closure.http.observed(child['unit'])
        assert current['ActiveState'] == 'inactive' and current['MainPID'] == '0', 'OLD_HTTP_UNIT_REOPENED'
        assert native.command(['systemctl', 'show', child['unit'], '-p', 'ConditionResult', '--value']).stdout.strip() == b'no'
        terminal = closure.http.retire_bounded(Path(binding['root']), binding['plan_sha256'], child,
            Path(binding['root'])/'local-retired.json', closure.http.Budget(time.time()+30), read_only=True)
        assert terminal['pending_count'] == 1 and terminal['historical_pending'] == 'PRESERVED_NOT_SETTLED'
        http_state = dict(unit_fenced=True, historical_pending='PRESERVED_NOT_SETTLED', pending_count=1)
    return dict(result='ACTUAL_NATIVE_CLOSED', native=state, old_unit_refused=True, old_entry_refused=True,
        old_lease_boot_fenced=rebooted, http=http_state,
        terminal={name: read(name+'/'+filename)['result'] for name, filename in
            [('receiver', 'local-quiescent.json'), ('ssh', 'sessions-quiescent.json')]})


def lose_response():
    assert ROLE == 'NL1'
    sequence = read('sequence.json')
    index = next(index for index, item in enumerate(sequence) if item['action'] == 'retire')
    path = ROOT/('remote-'+str(index)+'-rpc-response.json')
    retained = path.with_suffix('.lost-response.json')
    assert path.is_file() and not retained.exists()
    checksum = host.pin(path)['sha256']
    os.rename(path, retained)
    closure.http.sync_directory(ROOT)
    return dict(response_retained_sha256=checksum)


def handle(request):
    action = request['action']
    if action in ('hello', 'flush', 'network'):
        return native.handle(request)
    if action == 'setup': return setup(request['controller'])
    if action == 'hold': return hold(request['hosts'])
    if action == 'plan': return plan(request['common'])
    if action == 'connect': return connect(request['hosts'])
    if action == 'execute': return execute(request['phase'])
    if action == 'payload':
        assert ROLE == 'NL1'
        return payload()
    if action == 'release': return release(request['payload'])
    if action == 'inspect': return inspect()
    if action == 'lose-response': return lose_response()
    if action == 'deliver-proofs': return deliver_proofs()
    raise ValueError('PRIVATE_CLOSURE_FIXTURE_ACTION')


def main():
    os.umask(0o077)
    native.configure()
    native.command(['modprobe', 'virtio_console'])
    deadline = time.monotonic()+15
    while True:
        try:
            port = control_port()
            if port.exists():
                break
        except AssertionError:
            pass
        assert time.monotonic() < deadline
        time.sleep(.1)
    with port.open('r+b', buffering=0) as channel:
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
