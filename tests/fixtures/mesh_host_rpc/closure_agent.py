"""Private physical-host fixture for actual legacy PID1/PAM receiver closure."""
import base64
from concurrent.futures import ThreadPoolExecutor, wait
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Lock
import time

SOURCE = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(SOURCE), str(SOURCE/'tests/fixtures'), str(Path(__file__).resolve().parent)]
sys.dont_write_bytecode = True

import successor_agent as native
import mesh_transfer_retirement as retirement
from control import capture_mailbox, mesh_host_rpc as rpc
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
    if ROLE == 'RU':
        native.command(['ip', 'route', 'replace', '10.87.0.4/30', 'via', '10.87.0.1'])
    elif ROLE == 'NL2':
        native.command(['ip', 'route', 'replace', '10.87.0.0/30', 'via', '10.87.0.5'])
    watch = Path('/etc/systemd/system/family-connect-paid-watch.service')
    native.store(watch, ('[Unit]\nAfter=family-connect-friends-awg.service family-connect-friends-tcp.service\n'
        '[Service]\nType=exec\nExecStart='+PYTHON+' '+str(native.CANONICAL/'awg-gateway.py')+' paid-watch\n'
        'Restart=no\nMemoryMax=128M\nTasksMax=48\n[Install]\nWantedBy=multi-user.target\n').encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    native.command(['systemctl', 'enable', '--now', watch.name])
    if ROLE == 'RU' and Path('/opt/fc-native-input/authority-sources.json').is_file():
        stage_http()
        from cohort_inputs import stage
        stage(SOURCE, native.store, native.command)
    if ROLE == 'NL1' and Path('/opt/fc-native-input/mailbox-code.tar.gz').is_file():
        from mailbox_inputs import start
        document(ROOT/'mailbox-runtime.json', start(Path('/opt/fc-native-input'), ROOT, native.store, native.command))
    anchor = ssh.clock_sample(closure.http.Budget(time.time()+30))
    document(ROOT/'clock.json', anchor)
    Path('/var/log/journal').mkdir(exist_ok=True)
    native.command(['journalctl', '--flush'])
    native.command(['systemctl', 'start', 'systemd-logind.service'])
    identity = native.load('identity.json')
    command = PYTHON+' '+str(native.CANONICAL/'awg-gateway.py')+' register'
    line = 'restrict,command="'+command+'" '+controller['business'][ROLE]
    native.store(ROOT/'business-keys', (line+'\n').encode())
    chat_line = ('restrict,command="'+PYTHON+' -B '+str(capture_mailbox.ROOT/'accept_membership.py')+'" '+
                 controller['business']['chat']+'\n') if (ROOT/'mailbox-runtime.json').exists() else ''
    native.store(ROOT/'chat-keys', chat_line.encode())
    native.store(ROOT/'rpc-keys', b'')
    native.store(ROOT/'successor-keys', b'')
    native.store(native.ROOT/'sshd.conf', ('Port 22\nListenAddress 0.0.0.0\nHostKey '+str(native.ROOT/'ssh-key')+'\n'
        'AuthorizedKeysFile '+str(ROOT/'business-keys')+' '+str(ROOT/'chat-keys')+' '+str(ROOT/'rpc-keys')+' '+str(ROOT/'successor-keys')+'\n'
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


def prepare_reader():
    guard()
    assert ROLE == 'RU' and not (ROOT/'proof-reader.key').exists()
    key = rpc.Ed25519PrivateKey.generate()
    native.store(ROOT/'proof-reader.key', key.private_bytes_raw())
    value = dict(machine_id=native.load('identity.json')['machine_id'],
        public=key.public_key().public_bytes_raw().hex(), ssh=native.key('proof-reader-ssh'))
    document(ROOT/'proof-reader.json', value)
    return value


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
    if (ROOT/'mailbox-runtime.json').exists():
        arguments = ['/usr/bin/ssh', '-F', '/dev/null', '-i', str(native.ROOT/'business-chat'),
            '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'ConnectTimeout=5', '-o', 'UserKnownHostsFile='+str(ROOT/'hosts-NL1'),
            'root@'+native.ADDRESSES['NL1'], 'chat-sync']
        CLIENTS['chat'] = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=(ROOT/'chat.out').open('xb'),
            stderr=(ROOT/'chat.err').open('xb'), close_fds=True)
    return dict(held=list(CLIENTS))


def sessions(role='native'):
    assert role in ('native', 'chat')
    expected = ([PYTHON.encode(), b'-B', str(capture_mailbox.ROOT/'accept_membership.py').encode()] if role == 'chat' else
                [PYTHON.encode(), str(native.CANONICAL/'awg-gateway.py').encode(), b'register'])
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
                    if arguments == expected:
                        found.append(dict(session=identifier, receiver=receiver.process_read(int(number))))
                except FileNotFoundError:
                    continue
        if len(found) == 1:
            return found
        assert time.monotonic() < deadline, 'ONE_HELD_AUTHENTICATED_NATIVE_SESSION_REQUIRED'
        time.sleep(.1)


def stage_http():
    from authority_inputs import complete_runtime, install
    interpreter = install(Path('/opt/fc-native-input'), native.store)
    complete_runtime(Path('/opt/fc-native-input'), native.store)
    access = closure.static.BASE/'friends-access'
    native.command([str(interpreter), '-I', '-B', '-c',
        'import sys;sys.path.insert(0,sys.argv[1]);from control.friends.access import Access;'
        'from control.friends.chat import ChatAccess;access=Access(sys.argv[2]);access.initialize();'
        'ChatAccess(access).initialize()', str(access/'app'), str(access/'access.db')])
    native.command([str(interpreter), '-I', '-B', str(Path(__file__).with_name('capture_inputs.py')), 'seed'])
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
    expected = expected_transports(identity_bindings())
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


def chat_plan(common, snapshot):
    assert ROLE == 'NL1'
    held = sessions('chat')
    entry = retirement.stage_entry(ROOT, 'chat', None, common['operation'])
    key = host.pin(ROOT/'chat-keys')
    line = (ROOT/'chat-keys').read_text().strip()
    public = base64.b64decode(line.split(' ssh-ed25519 ', 1)[1].split()[0])
    key.update(line_sha256=rpc.digest(line.encode()), fingerprint='SHA256:'+base64.b64encode(
        bytes.fromhex(rpc.digest(public))).decode().rstrip('='))
    value = dict(schema=ssh.MAILBOX_SCHEMA, operation=common['operation'], participant='NL1',
        manifest_sha256=common['manifest_sha256'], source_sha256=host.pin(ssh.__file__)['sha256'],
        entrypoint_plan=entry, expires_at=common['expires_at'], principal='root', authorized_key=key,
        clock_anchor=host.pin(ROOT/'clock.json'), journal='/var/log/journal/'+rpc.MACHINE.read_text().strip()+'/system.journal',
        sshd=host.pin('/usr/lib/openssh/sshd-session'), sessions=held)
    binding = document(ROOT/'mailbox-plan.json', value)
    item = dict(kind='mailbox', root=str(ROOT/'mailbox'), plan_path=binding['path'], plan_sha256=binding['sha256'])
    settings = json.loads((capture_mailbox.ROOT/'settings.json').read_bytes())
    from messenger.membership import validate
    validate(snapshot)
    document(ROOT/'chat-snapshot.json', snapshot)
    expected = dict(zip(('members.json', 'settings.json', 'bootstrap.json'),
        (snapshot, settings, json.loads((capture_mailbox.ROOT/'bootstrap.json').read_bytes()))))
    lock = (capture_mailbox.ROOT/'.members.lock').stat()
    config = dict(role='chat', fence_id=common['operation']+':chat', components=[item],
        gates=[retirement.gate_binding(entry, common['operation'], common['manifest_sha256'])], witness=None,
        readbacks=dict(mailbox=dict(root=str(capture_mailbox.ROOT), lock=[lock.st_dev, lock.st_ino],
            expected_sha256=rpc.digest(rpc.canonical(expected)))), paid_watch=None,
        source_sha256=host.pin(closure.__file__)['sha256'])
    config['effective_bindings_sha256'] = rpc.digest(rpc.canonical(config))
    location = ROOT/'proof-chat'
    location.mkdir(mode=0o700)
    binding = document(location/'plan.json', dict(common, schema=closure.cohort.SCHEMA,
        source_sha256=config['source_sha256'], steps=dict(closure=config)))
    producer = dict(root=str(location), plan_sha256=binding['sha256'])
    proof = dict(path=str(location/'proof.json'), sha256=None, source_sha256=config['source_sha256'],
        schema='fc-mesh-retirement-closure-v1', fence_id=config['fence_id'],
        effective_bindings_sha256=config['effective_bindings_sha256'])
    return producer, proof, item


def plan(common, reader, peers, chat_snapshot=None):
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
    if (ROOT/'mailbox-runtime.json').exists():
        chat, chat_proof, mailbox = chat_plan(common, chat_snapshot)
        live['chat'], proofs['chat'] = chat, chat_proof
        sequence.insert(1, dict(kind='proof', action='prepare', **chat))
        index = next(index for index, item in enumerate(sequence) if item['action'] == 'retire')
        sequence[index:index] = [dict(mailbox, action=action) for action in ('fence', 'prepare')]
        sequence.insert(-1, dict(mailbox, action='retire'))
        sequence.append(dict(kind='proof', action='attest', **chat))
    if (ROOT/'http-binding.json').exists():
        http = read('http-binding.json')
        live['http'] = http
        sequence.insert(-1, dict(kind='http', action='retire', root=http['root'], plan_sha256=http['plan_sha256']))
        sequence.append(dict(kind='http', action='attest', root=http['root'], plan_sha256=http['plan_sha256']))
        child = read('http/plan.json')
        proofs['http'] = dict(path=str(ROOT/'http/proof.json'), sha256=None,
            source_sha256=host.pin(closure.http_proof.__file__)['sha256'], schema='fc-mesh-http-retirement-proof-v1',
            retirement_plan_sha256=http['plan_sha256'], unit=child['unit'])
    if (ROOT/'cohort-inputs.json').exists():
        from cohort_inputs import prepare
        components = prepare(common)
        downstream = {'RU': dict(proofs['RU'], producer=live['RU'])}
        for role, value in peers.items():
            binding = reader_peer(role, value)
            for name in ('NL1', 'NL2', 'chat'):
                if name in value['proofs']:
                    downstream[name] = dict(value['proofs'][name], path=str(ROOT/'cohort-delivered'/(name+'.json')),
                        rpc=dict(peer=binding, observation=host.proof_name(name)))
        (ROOT/'cohort-delivered').mkdir(mode=0o700)
        assert set(downstream) == {'RU', 'NL1', 'NL2', 'chat'}
        configuration = dict(role='cohort', fence_id=common['operation']+':cohort', components=components,
            gates=[], witness=None, readbacks={}, paid_watch=None, downstream=downstream,
            source_sha256=host.pin(closure.__file__)['sha256'])
        configuration['effective_bindings_sha256'] = rpc.digest(rpc.canonical(configuration))
        location = ROOT/'proof-cohort'
        location.mkdir(mode=0o700)
        value = dict(common, schema=closure.cohort.SCHEMA, source_sha256=configuration['source_sha256'],
            steps=dict(closure=configuration))
        binding = document(location/'plan.json', value)
        live['cohort'] = dict(root=str(location), plan_sha256=binding['sha256'])
        proofs['cohort'] = dict(path=str(location/'proof.json'), sha256=None, source_sha256=configuration['source_sha256'],
            schema='fc-mesh-retirement-closure-v1', fence_id=configuration['fence_id'],
            effective_bindings_sha256=configuration['effective_bindings_sha256'])
        live['http']['static_close'] = {key: components[0][key] for key in ('root', 'plan_sha256')}
        sequence.insert(0, dict(kind='proof', action='prepare', **live['cohort']))
        sequence[1:1] = [dict(components[2], action='prepare'), dict(components[2], action='fence'),
                         dict(components[1], action='fence')]
        sequence += [dict(components[0], action='close'), dict(components[1], action='settle'),
                     dict(components[2], action='settle'), dict(kind='proof', action='attest', **live['cohort'])]
    sequence.sort(key=step_order)
    context = dict(participant=ROLE, source_sha256=host.pin(closure.__file__)['sha256'],
        live=live, sequence=sequence)
    local_plan = dict(common, schema=closure.cohort.SCHEMA, source_sha256=context['source_sha256'], steps=dict(finalize=context))
    plan_binding = document(ROOT/'plan.json', local_plan)
    state = ROOT/'steps'
    state.mkdir(mode=0o700)
    controller = read('setup.json')['controller']
    config = dict(schema=host.SCHEMA, root=str(state), participant=ROLE, controller=controller['machine_id'], generation=1,
        plan=plan_binding, python=host.pin(sys.executable), source_sha256=host.pin(host.__file__)['sha256'], dependencies=host.dependencies())
    assert reader['machine_id'] == common['participants']['RU']['machine_id']
    config['proof_observers'] = {reader['machine_id']: [role for role in proofs if role != 'http']}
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
    reader_root = ROOT/'proof-rpc'
    reader_root.mkdir(mode=0o700)
    reader_endpoint = dict(endpoint, root=str(reader_root),
        controller=dict(machine_id=reader['machine_id'], public=reader['public']),
        **host.bindings(Path(binding['path']), binding['sha256'], observer=reader['machine_id']))
    reader_binding = native.store(ROOT/'proof-rpc.json', reader_endpoint)
    reader_host = rpc.Host(reader_endpoint, reader_binding['sha256'])
    reader_host.prepare()
    reader_host.qualify_local()
    native.store(ROOT/'proof-rpc-entry.py', wrapper(Path(reader_binding['path']), reader_binding['sha256']))
    with (ROOT/'rpc-keys').open('a') as keys:
        keys.write('restrict,command="'+str(Path(sys.executable).resolve())+' -I -B '+str(ROOT/'proof-rpc-entry.py')+'" '+reader['ssh']+'\n')
        keys.flush(); os.fsync(keys.fileno())
    step_roles = {rpc.digest(rpc.canonical(item)): host.selected(config, local_plan, context,
        closure.http.Budget(common['expires_at']), rpc.digest(rpc.canonical(item)))[1] for item in sequence}
    return dict(identity=identity, config_sha256=rpc_binding['sha256'], reader_config_sha256=reader_binding['sha256'], sequence=sequence, step_roles=step_roles,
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
            checksum = rpc.digest(rpc.canonical(item))
            selected.append(dict(kind=item['kind'], action=item['action'], role=value['step_roles'][checksum],
                step_sha256=checksum, rpc=dict(peer=binding, preflight='closure-step-check', execute='closure-step')))
    common = hosts['RU']['plan']
    selected.sort(key=step_order)
    document(ROOT/'controller-plan.json', common)
    document(ROOT/'sequence.json', selected)
    document(ROOT/'proof-bindings.json', proofs)
    if (Path('/opt/fc-native-input')/'normal-api.pyz').exists():
        assert set(proofs) == {'http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'}
        return dict(preflight=None, sequence_steps=len(selected), result='ROUTES_READY_PREFLIGHT_PENDING')
    if set(proofs) == {'http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'}:
        closure.sequence_preflight(common, dict(sequence=selected), closure.http.Budget(common['expires_at']))
    else:
        for item in selected:
            remote.preflight(common, item, closure.http.Budget(common['expires_at']))
    return dict(preflight=len(selected))


def reader_peer(role, value):
    assert ROLE == 'RU' and not (native.ROOT/'authority.key').exists()
    reader = read('proof-reader.json')
    path = ROOT/('reader-peer-'+role+'.json')
    if path.exists():
        peer = json.loads(path.read_bytes())
        assert peer['target'] == value['identity']['machine_id'] and peer['config_sha256'] == value['reader_config_sha256']
        return host.pin(path)
    journal = ROOT/('reader-outbound-'+role)
    journal.mkdir(mode=0o700)
    known = native.store(ROOT/('reader-hosts-'+role), (native.ADDRESSES[role]+' '+value['identity']['ssh']+'\n').encode())
    peer = dict(target=value['identity']['machine_id'], role=role, generation=1,
        config_sha256=value['reader_config_sha256'], receipt_public=value['identity']['public'],
        controller=reader['machine_id'], controller_key=str(ROOT/'proof-reader.key'), journal=str(journal),
        ssh=dict(host=native.ADDRESSES[role], port=22, key=host.pin(native.ROOT/'proof-reader-ssh'),
            known_hosts=known, executable=host.pin('/usr/bin/ssh')))
    return native.store(path, peer)


def reader_proofs(hosts):
    guard()
    assert ROLE == 'RU'
    assert not (native.ROOT/'authority.key').exists(), 'READER_MUST_NOT_HAVE_NL1_CONTROLLER_KEY'
    delivered = ROOT/'reader-delivered'
    delivered.mkdir(mode=0o700)
    results, bindings, denials = {}, {}, []
    common = next(iter(hosts.values()))['plan']
    for role, value in hosts.items():
        binding = reader_peer(role, value)
        peer = json.loads(Path(binding['path']).read_bytes())
        assert all(common[name] == value['plan'][name] for name in
                   ('operation', 'manifest_sha256', 'expires_at', 'participants', 'retirement_sha256'))
        for selected, sealed in value['proofs'].items():
            if selected == 'http':
                continue
            assert selected not in bindings
            bindings[selected] = dict(sealed, path=str(delivered/(selected+'.json')),
                rpc=dict(peer=binding, observation=host.proof_name(selected)))
        denials.append((role, Peer(peer), value['sequence'][0]))
    assert set(bindings) == {'RU', 'NL1', 'NL2', 'chat', 'cohort'}
    budget = closure.http.Budget(common['expires_at'])
    observed = domain.batch(common, {role: binding for role, binding in bindings.items() if role != 'cohort'},
                            budget, delivery=True)
    observed.update(domain.batch(common, {'cohort': bindings['cohort']}, budget, delivery=True))
    assert set(observed) == set(bindings)
    for selected in bindings:
        checksum, current = observed[selected]
        assert bindings[selected]['sha256'] in (None, checksum)
        assert current['result'] == 'CLOSED'
        results[selected] = checksum
    budget.remaining()
    for role, endpoint, item in denials:
        try:
            endpoint.call('closure-step', rpc.digest(rpc.canonical(item)),
                common['participants'][role]['boot_id'])
        except subprocess.CalledProcessError:
            pass
        else:
            raise AssertionError('PROOF_READER_EXECUTED_BUSINESS')
    return dict(result='INDEPENDENT_RU_PROOF_READS_PASS', proofs=results, business_denied=True, controller_key_shared=False)


def phase_for(item):
    if item['kind'] == 'proof':
        return 'witness' if item['action'] == 'prepare' else 'attest'
    if item['kind'] == 'http' and item['action'] == 'attest':
        return 'attest'
    if item['action'] in ('close', 'settle'):
        return 'settle'
    return 'retire' if item['action'] == 'retire' else 'fence'


def step_order(item):
    phase = phase_for(item)
    return (('witness', 'fence', 'retire', 'settle', 'attest').index(phase),
        0 if item['kind'] in ('cohort', 'sender') and phase == 'fence' else 1)


def execution_waves(phase, selected):
    if phase not in ('retire', 'attest'):
        return [[selected]]
    for index, item in selected:
        role, kind = item['role'], item['kind']
        if role not in domain.ROLES:
            return [[selected]]
        allowed = (kind in ('receiver', 'ssh') and role in ('RU', 'NL1', 'NL2') or
                   kind == 'mailbox' and role == 'chat' or kind == 'http' and role == 'http')
        if phase == 'attest':
            allowed = kind == 'proof' and role in closure.REQUIRED or kind == 'http' and role == 'http'
        if not allowed:
            return [[selected]]
    cohort = [entry for entry in selected if entry[1]['role'] == 'cohort']
    if cohort and (len(cohort) != 1 or cohort != selected[-1:] or
                   not {'RU', 'NL1', 'NL2', 'chat'} <= {item['role'] for index, item in selected[:-1]}):
        return [[selected]]
    groups = {}
    for entry in selected:
        if entry not in cohort:
            groups.setdefault(domain.ROLES[entry[1]['role']], []).append(entry)
    return [list(groups.values())] + ([[cohort]] if cohort else [])


def execute(phase):
    assert ROLE == 'NL1' and phase in ('witness', 'fence', 'retire', 'settle', 'attest')
    common = read('controller-plan.json')
    if (Path('/opt/fc-native-input')/'normal-api.pyz').exists():
        from normal_composition import require_closure_preflight
        require_closure_preflight(common)
    selected = [(index, item) for index, item in enumerate(read('sequence.json')) if phase_for(item) == phase]
    budget = closure.http.Budget(common['expires_at'])
    stopped, dispatch = Event(), Lock()
    answers, failures = {}, []

    def run_host(entries):
        try:
            for index, item in entries:
                with dispatch:
                    if stopped.is_set():
                        return
                    budget.remaining()
                answer = remote.execute(common, item, ROOT/('remote-'+str(index)), budget)
                with dispatch:
                    answers[index] = answer
        except BaseException as error:
            with dispatch:
                if not stopped.is_set():
                    failures.append(error)
                stopped.set()
            raise

    for groups in execution_waves(phase, selected):
        if len(groups) == 1:
            run_host(groups[0])
        else:
            with ThreadPoolExecutor(max_workers=3) as executor:
                futures = [executor.submit(run_host, entries) for entries in groups]
                wait(futures)
                if failures:
                    raise failures[0]
                for future in futures:
                    future.result()
        budget.remaining()
    return dict(result='ACTUAL_TYPED_CLOSURE_STEPS', answers=[answers[index] for index, item in selected])


def deliver_proofs():
    assert ROLE == 'NL1'
    common = read('controller-plan.json')
    results = {}
    for role, (checksum, current) in domain.batch(common, read('proof-bindings.json'),
            closure.http.Budget(common['expires_at']), delivery=True).items():
        if role == 'http':
            assert current['result'] == 'LOCAL_RETIRED' and current['pending_count'] == 1
            assert current['history'] == 'PRESERVED_NOT_SETTLED'
            results[role] = dict(sha256=checksum, result=current['result'], pending_count=current['pending_count'])
        else:
            assert current['result'] == 'CLOSED'
            if role not in ('chat', 'cohort'):
                assert current['paid_watch_preserved'] is True
            results[role] = dict(sha256=checksum, result=current['result'], witness_sha256=current['witness_sha256'])
    return dict(result='ACTUAL_PHYSICAL_DOMAIN_PROOFS_DELIVERED', proofs=results)


def expected_transports(identity):
    email = identity['device']+'@family.test'
    return dict(awg={identity['public_key']: '10.254.90.2/32'}, xray={email: dict(email=email,
        account=dict(id=identity['tcp_id'], flow='xtls-rprx-vision',
                     _TypedMessage_='xray.proxy.vless.Account'))})


def identity_bindings():
    if Path('/opt/fc-native-input/normal-api.pyz').is_file():
        identity = read('paid-fixture.json')
        assert set(identity) == {'device', 'public_key', 'tcp_id'}, 'PUBLIC_FIXTURE_BINDINGS_ONLY'
        return identity
    return dict(device='1'*32, public_key=base64.b64encode(bytes(range(1, 33))).decode(),
                tcp_id='11111111-1111-4111-8111-111111111111')


def payload():
    identity = identity_bindings()
    if Path('/opt/fc-native-input/normal-api.pyz').is_file():
        assert ROLE == 'RU', 'CANONICAL_SOURCE_SNAPSHOT_REQUIRED'
        archive = closure.static.BASE/closure.static.LEGACY_PAID
        assert host.pin(archive)['sha256'] == closure.static.SOURCES[closure.static.LEGACY_PAID]
        access = closure.static.BASE/'friends-access'
        result = native.command([str(access/'venv/bin/python'), '-I', '-B', '-c',
            'import sys,json;sys.path.insert(0,sys.argv[1]);'
            'from control.friends.transport_policy import snapshot;'
            'print(json.dumps(snapshot(sys.argv[2],sys.argv[3])))',
            str(archive), str(access/'access.db'), native.NODES[ROLE]])
        envelope = json.loads(result.stdout)
        assert len(envelope['decisions']) == 1, 'ONE_CANONICAL_PAID_DEVICE_REQUIRED'
        decision = envelope['decisions'][0]
        assert all(decision[name] == value for name, value in identity.items()), 'IDENTITY_MISMATCH'
        assert decision['cohort'] and decision['allowed'] and decision['state'] == 'active'
        return dict(identity, paid=envelope)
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
    if (ROOT/'cohort-inputs.json').exists():
        from cohort_inputs import release as release_cohort
        release_cohort(read('plan.json'))
    if ROLE == 'NL1':
        for role, process in CLIENTS.items():
            request = read('chat-snapshot.json') if role == 'chat' else json.loads(rpc.canonical(value))
            if role != 'chat':
                request['paid']['node'] = native.NODES[role]
            process.stdin.write(rpc.canonical(request)+b'\n')
            process.stdin.close()
        for role, process in CLIENTS.items():
            assert process.wait(timeout=30) == 0, 'HELD_NATIVE_BUSINESS_FAILED:'+role
            answer = json.loads((ROOT/(role+'.out')).read_bytes())
            if role == 'chat':
                snapshot = read('chat-snapshot.json')
                bootstrap = json.loads((capture_mailbox.ROOT/'bootstrap.json').read_bytes())
                assert answer == dict(sequence=snapshot['sequence'], expires_at=snapshot['expires_at'],
                    host=bootstrap['server'], port=bootstrap['port'], public_key=bootstrap['public_key'])
            else:
                assert answer['public_key'] == value['public_key'] and answer['address'] == '10.254.90.2/32'
    return dict(released=True)


def pending_input_preflight():
    from normal_composition import pending_input
    guard()
    assert ROLE == 'NL1'
    path = ROOT/'chat-snapshot.json'
    if not path.exists():
        return dict(result='NO_PENDING_CHAT_INPUT')
    return pending_input(path, time.time())


def http_readback():
    binding = read('plan.json')['steps']['finalize']['live']['http']
    child = read('http/plan.json')
    closed = binding.get('static_close')
    return closure.http.retire_bounded(Path(binding['root']), binding['plan_sha256'], child,
        Path(binding['root'])/'local-retired.json', closure.http.Budget(time.time()+30), read_only=True,
        static_close=None if closed is None else (Path(closed['root']), closed['plan_sha256']))


def inspect():
    state = native.native_state()
    assert state['peer_count'] == state['paid_records'] == 1, 'RETAINED_NATIVE_REGISTRY'
    original_boot = read('plan.json')['participants'][ROLE]['boot_id']
    rebooted = original_boot != rpc.BOOT.read_text().strip()
    records = json.loads((native.CANONICAL/'transport-state.json').read_bytes())['records']
    assert {record['boot'] for record in records.values()} == {original_boot}, 'OLD_PAID_LEASE_CHANGED'
    check_lease(records, identity_bindings(), original_boot, rebooted,
        read('reboot-lease.json') if rebooted else None)
    assert state['engine_peers'] == (0 if rebooted else 1), 'ACTUAL_NATIVE_LEASE_BOOT_ENFORCEMENT'
    tcp = json.loads(native.command([str(native.CANONICAL.parent/'friends-tcp/xray'), 'api', 'inbounduser',
        '--server=127.0.0.1:18085', '-tag=friends']).stdout)
    if rebooted:
        assert not tcp.get('users'), 'OLD_TCP_LEASE_MUST_NOT_SURVIVE_REBOOT'
    else:
        identity = identity_bindings()
        assert [(user['email'], user['account']['id']) for user in tcp.get('users', [])] == [
            (identity['device']+'@family.test', identity['tcp_id'])], 'LIVE_TCP_IDENTITY_REQUIRED'
    check_lease(records, identity_bindings(), original_boot, rebooted,
        read('reboot-lease.json') if rebooted else None)
    unit = read('setup.json')['unit']
    attempt = native.command(['systemctl', 'start', unit], check=False)
    assert attempt.returncode != 0, 'OLD_PID1_WRITER_MUST_REMAIN_FENCED'
    attempt = native.command([PYTHON, str(native.CANONICAL/'awg-gateway.py'), 'register'], read('released-payload.json'), check=False)
    assert attempt.returncode == 75, 'OLD_ENTRYPOINT_MUST_REMAIN_CLOSED'
    http_state = None
    if (ROOT/'http-binding.json').exists():
        child = read('http/plan.json')
        native.command(['systemctl', 'start', child['unit']])
        current = closure.http.observed(child['unit'])
        assert current['ActiveState'] == 'inactive' and current['MainPID'] == '0', 'OLD_HTTP_UNIT_REOPENED'
        assert native.command(['systemctl', 'show', child['unit'], '-p', 'ConditionResult', '--value']).stdout.strip() == b'no'
        terminal = http_readback()
        assert terminal['pending_count'] == 1 and terminal['historical_pending'] == 'PRESERVED_NOT_SETTLED'
        http_state = dict(unit_fenced=True, historical_pending='PRESERVED_NOT_SETTLED', pending_count=1)
    chat_state = None
    if (ROOT/'mailbox-runtime.json').exists():
        mailbox = read('mailbox-runtime.json')
        native.command(['systemctl', 'is-active', '--quiet', mailbox['unit'], mailbox['mount']])
        retirement.wait(lambda: native.command(['/usr/bin/ss', '-ltnH', 'sport = :4242']).stdout)
        assert (capture_mailbox.ROOT/'state/.volume-id').read_text().strip() == mailbox['volume_id']
        members = (capture_mailbox.ROOT/'members.json').read_bytes()
        assert json.loads(members) == read('chat-snapshot.json')
        attempt = native.command(['/usr/bin/env', 'SSH_ORIGINAL_COMMAND=chat-sync', PYTHON, '-B',
            str(capture_mailbox.ROOT/'accept_membership.py')], read('chat-snapshot.json'), check=False)
        assert attempt.returncode == 75 and (capture_mailbox.ROOT/'members.json').read_bytes() == members
        chat_state = dict(entry_fenced=True, consumer_active=True, volume_id=mailbox['volume_id'],
            members_sha256=rpc.digest(members), closure_sha256=host.pin(ROOT/'proof-chat/proof.json')['sha256'])
    cohort_state = None
    if (ROOT/'cohort-inputs.json').exists():
        from cohort_inputs import inspect as inspect_cohort
        cohort_state = inspect_cohort(native.command)
    return dict(result='ACTUAL_NATIVE_CLOSED', native=state, old_unit_refused=True, old_entry_refused=True,
        old_lease_boot_fenced=rebooted, http=http_state, chat=chat_state,
        cohort=cohort_state,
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


def check_lease(records, identity, original_boot, rebooted, preflight=None):
    assert set(records) == {identity['device']}, 'IDENTITY_MISMATCH'
    cached = records[identity['device']]
    decision = cached['decision']
    assert all(decision[name] == value for name, value in identity.items()), 'IDENTITY_MISMATCH'
    assert decision['cohort'] and decision['allowed'] and decision['identity_allowed'], 'PAID_LEASE_REQUIRED'
    assert cached['boot'] == original_boot, 'OLD_PAID_LEASE_CHANGED'
    assert time.time() < decision['valid_until'], 'REBOOT_LEASE_EXPIRED_INCONCLUSIVE'
    evidence = {name: cached[name] for name in ('decision', 'boot', 'deadline', 'prepared')}
    if rebooted:
        assert preflight == evidence, 'PREBOOT_LIVE_LEASE_EVIDENCE_REQUIRED'
    else:
        assert time.monotonic() < cached['deadline'], 'PREBOOT_LEASE_EXPIRED'
    return evidence


def source_chat_snapshot():
    guard()
    assert ROLE == 'RU'
    result = native.command([str(closure.static.BASE/'friends-access/venv/bin/python'), '-I', '-B',
                             str(Path(__file__).with_name('capture_inputs.py')), 'chat-snapshot'])
    return json.loads(result.stdout)


def handle(request):
    action = request['action']
    if action in ('hello', 'flush', 'network'):
        return native.handle(request)
    if action == 'setup': return setup(request['controller'])
    if action == 'prepare-reader': return prepare_reader()
    if action == 'hold': return hold(request['hosts'])
    if action == 'plan': return plan(request['common'], request['reader'], request['peers'], request.get('chat_snapshot'))
    if action == 'chat-snapshot':
        return source_chat_snapshot()
    if action == 'connect': return connect(request['hosts'])
    if action == 'execute': return execute(request['phase'])
    if action == 'payload':
        assert ROLE == ('RU' if Path('/opt/fc-native-input/normal-api.pyz').is_file() else 'NL1')
        return payload()
    if action == 'paid-fixture':
        guard()
        assert Path('/opt/fc-native-input/normal-api.pyz').is_file()
        if ROLE != 'RU':
            assert not (ROOT/'paid-fixture.json').exists(), 'FIXTURE_ALREADY_BOUND_NO_REPLAY'
            assert set(request['identity']) == {'device', 'public_key', 'tcp_id'}
            document(ROOT/'paid-fixture.json', request['identity'])
        return identity_bindings()
    if action == 'release': return release(request['payload'])
    if action == 'inspect': return inspect()
    if action == 'reboot-preflight':
        result = inspect()
        assert not result['old_lease_boot_fenced'], 'ORIGINAL_BOOT_REQUIRED'
        records = json.loads((native.CANONICAL/'transport-state.json').read_bytes())['records']
        cached = check_lease(records, identity_bindings(), read('plan.json')['participants'][ROLE]['boot_id'], False)
        document(ROOT/'reboot-lease.json', cached)
        return result
    if action == 'lose-response': return lose_response()
    if action == 'deliver-proofs': return deliver_proofs()
    if action == 'reader-proofs': return reader_proofs(request['hosts'])
    if action == 'successor-identity':
        from successor_inputs import identity
        return identity()
    if action == 'prepare-successor':
        from successor_inputs import prepare as prepare_successor
        return prepare_successor(request['controller'])
    if action == 'connect-successor':
        from successor_inputs import connect as connect_successor
        return connect_successor(request['hosts'], request.get('gateways'))
    if action == 'maintenance-preflight':
        from successor_inputs import maintenance_preflight
        return maintenance_preflight()
    if action == 'gateway-material':
        from normal_crypto import export_gateway
        return export_gateway(request['role'])
    if action == 'prepare-gateway':
        from normal_gateway import stage as stage_gateway
        return stage_gateway(request['material'])
    if action == 'bind-gateway':
        from normal_gateway import bind as bind_gateway
        return bind_gateway()
    if action == 'pending-input-preflight':
        return pending_input_preflight()
    if action == 'gateway-maintenance-key':
        from normal_gateway import authorize as authorize_maintenance
        return authorize_maintenance(request['public'])
    if action == 'prepare-load':
        from normal_load import prepare as prepare_load
        return prepare_load()
    if action == 'install-load':
        from normal_load import install as install_load
        return install_load(request['public'])
    if action == 'finish-load':
        from normal_load import finish as finish_load
        return finish_load()
    if action == 'prepare-normal-runtime':
        from normal_gateway import executable_runtime
        interpreter = executable_runtime()
        result = native.command([str(interpreter), '-I', '-B', str(Path(__file__).with_name('normal_runtime.py')), 'prepare'])
        return json.loads(result.stdout)
    if action == 'prepare-composition':
        from normal_composition import prepare as prepare_composition
        return prepare_composition()
    if action == 'normal-acceptance':
        interpreter = Path('/opt/apps/family_connect/friends-access/venv/bin')/('python' if ROLE == 'RU' else 'python-physical')
        assert interpreter.is_file()
        arguments = [str(interpreter), '-I', '-B', str(Path(__file__).with_name('normal_acceptance.py')), request['phase']]
        assert request['phase'] in ('scheduled', 'gateway', 'api-material', 'existing-identity')
        if request['phase'] == 'gateway':
            arguments.append(request['operation'])
        value = request.get('material')
        result = subprocess.run(arguments, input=None if value is None else rpc.canonical(value),
            capture_output=True, timeout=130)
        assert result.returncode == 0, result.stderr.decode(errors='replace')[-2048:]
        return json.loads(result.stdout)
    if action == 'canonical':
        from normal_composition import execute as execute_composition
        return execute_composition(request['phase'])
    if action == 'prepare-delivery':
        from capture_inputs import prepare_delivery
        return prepare_delivery(request['exported'])
    if action == 'prepare-capture':
        guard()
        assert ROLE == 'NL1'
        native.command(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/'export-ssh')])
        native.command(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/'capture-ssh')])
        return dict(native.load('identity.json'), export_ssh=(ROOT/'export-ssh.pub').read_text().strip(),
                    capture_ssh=(ROOT/'capture-ssh.pub').read_text().strip())
    if action == 'prepare-source-capture':
        from capture_inputs import prepare
        return prepare(request['hosts'], request['recipient'])
    if action == 'execute-capture':
        from capture_inputs import execute as execute_capture
        return execute_capture(request['proofs'])
    if action == 'prepare-capture-client':
        from capture_inputs import prepare_client
        return prepare_client(request['prepared'])
    if action == 'export-captured':
        from capture_inputs import export
        return export(request['recipient'])
    if action == 'state-preflight':
        guard()
        assert ROLE == 'RU'
        from capture_inputs import project
        roots, tables, schemas, mapping = project(request['common'], request['recipient'])
        return dict(result='ACTUAL_STATE_LAYOUT_PREFLIGHT_PASS', databases=len(tables),
                    registry_tables=len(tables['access/access.db']), activation_permitted=False)
    if action == 'receive-state':
        from capture_inputs import receive
        return receive(request['exported'])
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
                if isinstance(error, subprocess.CalledProcessError) and error.stderr:
                    sys.stderr.write(error.stderr[-4096:].decode(errors='replace'))
                    native.store(ROOT/('failure-'+os.urandom(8).hex()+'.stderr'), error.stderr[-4096:])
                answer = dict(ok=False, error=type(error).__name__+':'+str(error))
            channel.write(rpc.canonical(answer)+b'\n')


if __name__ == '__main__':
    main()
