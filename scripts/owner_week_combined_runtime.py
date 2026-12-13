"""Disposable, networkless KVM qualification; never a production controller."""

import base64
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import socket
import struct
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_combined_sandbox as combined
from scripts import owner_week_http_lifecycle_sandbox as life
from scripts import owner_week_load_sandbox as load
from scripts import owner_week_root_sandbox as root_native
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_successor as core

TEST = Path('/opt/fc-test')
STAGES = ('INITIAL', 'OLD_ACTIVE', 'OLD_QUIESCING', 'OLD_DRAINED', 'SWITCHING',
          'NEW_BOUND', 'NEW_ACTIVE', 'VERIFIED')
STATE = dict(stage='INITIAL', events=[], attempts=[], bindings={}, completed=[])


def read(path):
    return json.loads(Path(path).read_bytes())


def event(stage):
    core.require(STAGES.index(stage) == STAGES.index(STATE['stage']) + 1, 'COMBINED_EVENT_ORDER')
    sandbox.save(TEST / ('combined-event-' + stage + '.json'), dict(stage=stage, previous=STATE['stage']))
    STATE['events'].append(stage)
    STATE['stage'] = stage


def admission(generation, consumer, node):
    core.require(generation in combined.GENERATIONS and consumer in combined.CONSUMERS and node in combined.NODES,
                 'COMBINED_DISPATCH_SCOPE')
    core.require(STATE['stage'] == generation.upper() + '_ACTIVE' and not STATE.get('closed'), 'COMBINED_ADMISSION_CLOSED')


def output_dir(consumer):
    return Path(load.BASE + '/snapshot') if consumer == 'load' else Path(root_native.PRIVATE)


def output(consumer, generation, suffix):
    return output_dir(consumer) / ('combined-' + generation + '-' + consumer + '-' + suffix + '.json')


def spec_for(consumer, generation):
    return read(TEST / (('load' if consumer == 'load' else 'root') + '-' + generation + '.json'))


def unit_definition(consumer, generation, spec):
    properties = spec['properties'] if consumer == 'load' else spec['consumers'][consumer]['properties']
    transition = spec['transition'] if consumer == 'load' else spec['consumers'][consumer]['transition']
    lines = ['[Service]', 'Restart=no']
    for name, value in properties.items():
        if name in ('EnvironmentFiles', 'SystemCallFilter'):
            core.require(value in (None, '', '~'), 'COMBINED_UNSUPPORTED_PROPERTY')
        elif value is not None:
            lines.append(name + '=' + value)
    lines.append('ExecStart=/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_combined_runtime.py --client ' + consumer + ' ' + generation)
    return '\n'.join(lines) + '\n', base64.b64decode(transition['override_b64'])


def unit_name(consumer):
    return 'fc-native-' + consumer + '-qualification.service'


def wait_file(path):
    life.wait_for(path.exists, 16, 'COMBINED_CLIENT_READBACK_TIMEOUT:' + path.name)
    return read(path)


def client(consumer, generation):
    core.require(consumer in ('renewal', 'directory', 'load') and generation in combined.GENERATIONS,
                 'COMBINED_CLIENT_SCOPE')
    if consumer == 'load':
        core.require(os.getuid() == 994 and os.getgid() == 982 and os.getgroups() == [982], 'LOAD_PROCESS_IDENTITY')
        core.require(core.digest(Path(load.MONITOR).read_bytes()) == load.MONITOR_SHA, 'LOAD_EXECUTED_MONITOR')
        module = importlib.util.spec_from_file_location('pinned_monitor', load.MONITOR)
        monitor = importlib.util.module_from_spec(module)
        module.loader.exec_module(monitor)
        configs = read(load.CONFIG)
        client_sha = load.MONITOR_SHA
    else:
        root_native.client_identity(consumer)
        root_native.imports()
        from production_transport import SshNode
        from scheduled_evaluate import read_gateway, inspect_gateway
        from credential_renewal import Validator
        from control.friends.restricted import delegation
        filename, client_sha = root_native.CLIENTS[consumer]
        core.require(core.digest(Path(root_native.RUNTIME + '/' + filename).read_bytes()) == client_sha,
                     'ROOT_EXECUTED_CLIENT')
        fixtures = read(root_native.PRIVATE + '/fixtures.json')
        controller = read(root_native.BASE + '/controller-fleet.json')
        configs = dict(nl1=controller['ssh'], nl2=controller['secondary']['ssh'])
    sandbox.save(output(consumer, generation, 'ready'), dict(pid=os.getpid(), starttime=sandbox.process_start(os.getpid()),
        client=combined.CLIENTS[consumer], client_sha256=client_sha, uid=os.getuid(), gid=os.getgid(),
        generation=generation, wrapper=core.digest(Path('/usr/bin/ssh').read_bytes())))
    for node in combined.NODES:
        permit = wait_file(output(consumer, generation, node + '-permit'))
        core.require(permit['generation'] == generation and permit['consumer'] == consumer and permit['node'] == node,
                     'COMBINED_PERMIT_BINDING')
        if consumer == 'load':
            value = monitor.remote(configs[node], gateway_id='nl-amsterdam-' + node[-1])
        elif consumer == 'renewal':
            value = SshNode('NL', root_native.SOURCE_SHA, forced=configs[node]).call('inspect', permit['transport_operation'])
        else:
            route = configs[node]
            value = read_gateway(root_native.KEY, route['known_hosts'], route['target'])
            fixture = fixtures[node]
            participant = SimpleNamespace(validator=Validator(base64.b64decode(fixture['anchor']), delegation))
            inspect_gateway(participant, value, fixture['authority'], fixture['authority']['authority'],
                            fixture['gateway'], int(time.time()))
        sandbox.save(output(consumer, generation, node + '-result'), dict(status='PASS', value=value,
            client=combined.CLIENTS[consumer], client_sha256=client_sha, generation=generation, node=node,
            operation=permit['operation'], attempt=1))
    time.sleep(20)


def observe(consumer, generation):
    spec = spec_for(consumer, generation)
    properties = spec['properties'] if consumer == 'load' else spec['consumers'][consumer]['properties']
    actual = dict(line.split('=', 1) for line in root_native.qualification_unit_state(
        sandbox.run, unit_name(consumer), properties).splitlines() if '=' in line)
    actual.pop('Environment', None)
    observation = dict(unit=actual, generation=generation, consumer=consumer, status='UNKNOWN')
    sequence = len(list(TEST.glob('combined-observe-*.json')))
    sandbox.save(TEST / ('combined-observe-' + str(sequence) + '.initial.json'), observation)
    descriptor = namespace = None
    try:
        pid = int(actual['MainPID'])
        starttime = sandbox.process_start(pid)
        descriptor = os.pidfd_open(pid)
        namespace = os.open('/proc/' + str(pid) + '/ns/mnt', os.O_RDONLY)
        observation.update(pid=pid, starttime=starttime, namespace=life.namespace_identity(namespace),
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
        process_root = Path('/proc/' + str(pid) + '/root')
        observation['wrapper'] = core.digest((process_root / 'usr/bin/ssh').read_bytes())
        observation['interpreter'] = os.readlink('/proc/' + str(pid) + '/exe')
        transport = read(TEST / (generation + '.json'))
        core.require(spec['operation'] == transport['operation'], 'COMBINED_SPEC_GENERATION')
        observation['chains'] = {node: sandbox.route_chain(transport, node, generation) for node in combined.NODES}
        observation['sockets'] = {}
        for node, source in transport['paths']['sockets'].items():
            bound = (process_root / ('run/fc-mesh-owner-control-20261202/' + node + '.sock')).stat()
            expected = os.stat(source)
            core.require((bound.st_dev, bound.st_ino) == (expected.st_dev, expected.st_ino), 'COMBINED_SOCKET_BINDING')
            observation['sockets'][node] = dict(device=bound.st_dev, inode=bound.st_ino)
        members = Path('/sys/fs/cgroup' + actual['ControlGroup'] + '/cgroup.procs').read_text().split()
        core.require(actual['ActiveState'] == 'active' and actual['SubState'] == 'running' and str(pid) in members,
                     'COMBINED_UNIT_LIFETIME')
        core.require(observation['wrapper'] == spec['wrapper_sha256'] and
            observation['interpreter'] == '/usr/bin/python3.14', 'COMBINED_EXECUTABLE_BINDING')
        control_ns = os.stat('/proc/self/ns/mnt')
        observed_ns = os.fstat(namespace)
        core.require((control_ns.st_dev, control_ns.st_ino) != (observed_ns.st_dev, observed_ns.st_ino), 'COMBINED_NAMESPACE')
        for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'PrivateTmp', 'PrivateDevices',
                     'ProtectSystem', 'ProtectHome', 'PrivateNetwork', 'NoNewPrivileges', 'MemoryMax',
                     'TasksMax', 'UMask', 'RestrictAddressFamilies', 'CapabilityBoundingSet'):
            core.require(actual.get(name) == properties[name], 'COMBINED_EFFECTIVE_PROPERTY:' + name)
        environment = Path('/proc/' + str(pid) + '/environ').read_bytes().split(b'\0')
        invocation = next((entry.split(b'=', 1)[1].decode() for entry in environment if entry.startswith(b'INVOCATION_ID=')), None)
        core.require(invocation == actual['InvocationID'] and not any(entry.startswith(b'SSH_AUTH_SOCK=') for entry in environment),
                     'COMBINED_PROCESS_ENVIRONMENT')
        mounts = [line.split()[4] for line in Path('/proc/' + str(pid) + '/mountinfo').read_text().splitlines()]
        core.require('/usr/bin/ssh' in mounts and all('/run/fc-mesh-owner-control-20261202/' + node + '.sock' in mounts
            for node in combined.NODES), 'COMBINED_EFFECTIVE_MOUNTS')
        after = sandbox.unit_state(unit_name(consumer))
        current_namespace = os.stat('/proc/' + str(pid) + '/ns/mnt')
        core.require(not life.exited(descriptor) and sandbox.process_start(pid) == starttime and
            all(after[name] == actual[name] for name in ('MainPID', 'InvocationID', 'ControlGroup')) and
            (current_namespace.st_dev, current_namespace.st_ino) == (observed_ns.st_dev, observed_ns.st_ino) and
            core.digest((process_root / 'usr/bin/ssh').read_bytes()) == observation['wrapper'],
            'COMBINED_PROCESS_CHANGED')
        observation['status'] = 'PASS'
        return observation
    finally:
        for handle in (descriptor, namespace):
            if handle is not None:
                os.close(handle)
        sandbox.save(TEST / ('combined-observe-' + str(sequence) + '.json'), observation)


def bind(generation):
    core.require(STATE['stage'] == ('INITIAL' if generation == 'old' else 'SWITCHING'), 'COMBINED_BINDING_BARRIER')
    if generation == 'old':
        sandbox.run(['useradd', '-u', '994', '-g', '982', '-M', '-s', '/usr/sbin/nologin', 'fc-load'])
    for consumer in ('renewal', 'directory', 'load'):
        spec = spec_for(consumer, generation)
        definition, override = unit_definition(consumer, generation, spec)
        sandbox.put('/run/systemd/system/' + unit_name(consumer), definition, 0o644)
        sandbox.put('/run/systemd/system/' + unit_name(consumer) + '.d/route.conf', override, 0o644)
    sandbox.run(['systemctl', 'daemon-reload'])
    bindings = STATE['bindings'].setdefault(generation, {})
    for consumer in ('renewal', 'directory', 'load'):
        sandbox.run(['systemctl', 'start', unit_name(consumer)])
        ready = wait_file(output(consumer, generation, 'ready'))
        bindings[consumer] = observe(consumer, generation)
        identity = spec_for(consumer, generation)['identity']
        expected_sha = load.MONITOR_SHA if consumer == 'load' else root_native.CLIENTS[consumer][1]
        core.require(ready['pid'] == bindings[consumer]['pid'] and ready['starttime'] == bindings[consumer]['starttime']
            and ready['client'] == combined.CLIENTS[consumer] and ready['client_sha256'] == expected_sha
            and ready['uid'] == identity['uid'] and ready['gid'] == identity['gid']
            and ready['wrapper'] == bindings[consumer]['wrapper'],
                     'COMBINED_READY_PROCESS')
    bindings['http'] = life.guest_action('life-start', dict(generation=generation))
    core.require(set(bindings) == set(combined.CONSUMERS), 'COMBINED_INCOMPLETE_BINDINGS')
    event('OLD_ACTIVE' if generation == 'old' else 'NEW_BOUND')
    return bindings


def trace_dispatch(generation, node, operation):
    transport = read(TEST / (generation + '.json'))
    before = sandbox.route_chain(transport, node, generation)
    dispatch = dict(before=before, flows=[], status='UNKNOWN')
    owner = before['owner_client']
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(operation)
        while not future.done():
            core.require(sandbox.process_start(owner['pid']) == owner['starttime'], 'COMBINED_OWNER_REUSED')
            descriptors = sandbox.process_fds(owner['pid'])
            for fields in (line.split() for line in Path('/proc/net/tcp').read_text().splitlines()[1:]):
                remote_address, remote_port = fields[2].split(':')
                remote_address = socket.inet_ntoa(struct.pack('<I', int(remote_address, 16)))
                if fields[3] != '01' or remote_address != sandbox.GATEWAYS[node] or int(remote_port, 16) != 22 or 'socket:[' + fields[9] + ']' not in descriptors:
                    continue
                address, port = fields[1].split(':')
                connection = ' '.join((socket.inet_ntoa(struct.pack('<I', int(address, 16))), str(int(port, 16)), remote_address, '22'))
                flow = dict(connection=connection, inode=fields[9], owner_client=owner)
                if flow not in dispatch['flows']:
                    dispatch['flows'].append(flow)
            time.sleep(.005)
        value = future.result()
    dispatch['after'] = sandbox.route_chain(transport, node, generation)
    core.require(dispatch['flows'] and all(before[name] == dispatch['after'][name] for name in
        ('port', 'listener_inode', 'session', 'owner', 'forward', 'gateway', 'owner_client')), 'COMBINED_CHAIN_UNKNOWN')
    dispatch['status'] = 'PASS'
    return dict(result=value, dispatch=dispatch)


def stop_clients():
    for consumer in ('renewal', 'directory', 'load'):
        before = sandbox.unit_state(unit_name(consumer))
        pid = int(before['MainPID'])
        descriptor = os.pidfd_open(pid) if pid else None
        try:
            sandbox.run(['systemctl', 'stop', unit_name(consumer)])
            value = sandbox.unit_state(unit_name(consumer))
            core.require(value['ActiveState'] == 'inactive' and value['MainPID'] == '0' and
                (descriptor is None or life.exited(descriptor)), 'COMBINED_CLIENT_STOP')
            path = Path('/sys/fs/cgroup' + before['ControlGroup'] + '/cgroup.procs') if before['ControlGroup'] else None
            core.require(path is None or not path.exists() or not path.read_text().strip(), 'COMBINED_CGROUP_NOT_EMPTY')
        finally:
            if descriptor is not None:
                os.close(descriptor)


def http_current(generation):
    proof = STATE['bindings'][generation]['http']
    actual = life.unit()
    identity = proof['identity']
    pid = identity['pid']
    core.require(actual['ActiveState'] == 'active' and actual['SubState'] == 'running' and
        all(actual[name] == proof['unit'][name] for name in ('MainPID', 'InvocationID', 'ControlGroup')) and
        sandbox.process_start(pid) == identity['starttime'] and not life.exited(life.HANDLES[generation]['pidfd']),
        'COMBINED_HTTP_CHANGED')
    prefix = Path('/proc/' + str(pid) + '/root')
    core.require(core.digest((prefix / 'usr/bin/ssh').read_bytes()) == identity['parent_wrapper_sha256'], 'COMBINED_HTTP_WRAPPER')
    for node in combined.NODES:
        bound = (prefix / ('run/fc-mesh-owner-control-20261202/' + node + '.sock')).stat()
        core.require(dict(inode=bound.st_ino, device=bound.st_dev) == identity['effective_sockets'][node], 'COMBINED_HTTP_SOCKET')
        chain = sandbox.route_chain(read(TEST / (generation + '.json')), node, generation)
        core.require(all(chain[name] == proof['chains'][node][name] for name in
            ('port', 'listener_inode', 'session', 'owner', 'forward', 'gateway', 'owner_client')), 'COMBINED_HTTP_ROUTE')
    return proof


def effective_readback():
    values = {}
    for consumer in combined.CONSUMERS:
        value = values[consumer] = dict(status='UNKNOWN')
        try:
            actual = sandbox.unit_state(unit_name(consumer), allow_missing=True)
            value['unit'] = actual
            pid = int(actual.get('MainPID', '0'))
            if pid:
                beginning = sandbox.process_start(pid)
                prefix = Path('/proc/' + str(pid))
                value['wrapper_sha256'] = core.digest((prefix / 'root/usr/bin/ssh').read_bytes())
                value['sockets'] = {node: dict(inode=path.stat().st_ino, device=path.stat().st_dev)
                    for node in combined.NODES for path in [prefix / 'root/run/fc-mesh-owner-control-20261202' / (node + '.sock')]}
                with open(prefix / 'ns/mnt', 'rb') as descriptor:
                    value['namespace'] = life.namespace_identity(descriptor.fileno())
                value.update(starttime=beginning, stable=beginning == sandbox.process_start(pid))
        except Exception as error:
            value['first_failure'] = type(error).__name__ + ':' + str(error)
    return values


def guest_action(action, request):
    core.require(sandbox.guest_boundary() == 'RU' and read(TEST / 'combined.json')['mode'] == 'combined-runtime', 'COMBINED_RUNTIME_SCOPE')
    if action == 'combined-readback':
        return dict(state=STATE, http=life.guest_action('life-readback', {}),
                    effective_units=effective_readback(),
                    receipts={path.name: read(path) for path in TEST.glob('combined-rpc-*.json')})
    generation, consumer, node = (request.get(name, '') for name in ('generation', 'consumer', 'node'))
    key = '-'.join((action, generation, consumer, node))
    core.require(key not in STATE['attempts'], 'COMBINED_NO_REPLAY')
    STATE['attempts'].append(key)
    sandbox.save(TEST / ('combined-rpc-' + key + '.intent.json'), dict(outcome='UNKNOWN', request=request,
        attempt=1, dispatched=False, acknowledged=False))
    sandbox.save(TEST / ('combined-rpc-' + key + '.dispatched.json'), dict(outcome='UNKNOWN', attempt=1,
        dispatched=True, acknowledged=False))
    if action == 'combined-bind':
        result = bind(generation)
    elif action == 'combined-dispatch':
        admission(generation, consumer, node)
        if consumer == 'http':
            http_current(generation)
            result = life.guest_action('life-register', request)
        else:
            binding = observe(consumer, generation)
            def execute():
                permit = dict(generation=generation, consumer=consumer, node=node, operation=read(TEST / 'combined.json')['operation'],
                    transport_operation=read(TEST / (generation + '.json'))['operation'])
                path = output(consumer, generation, node + '-permit')
                sandbox.save(path, permit, mode=0o644 if consumer == 'load' else 0o600)
                return wait_file(output(consumer, generation, node + '-result'))
            sandbox.save(TEST / ('combined-' + generation + '-' + consumer + '-' + node + '-dispatch.intent.json'),
                dict(binding=binding, outcome='UNKNOWN'))
            result = trace_dispatch(generation, node, execute)
            result['binding'] = binding
        STATE['completed'].append([generation, consumer, node])
    elif action == 'combined-admission':
        core.require(STATE['stage'] == 'OLD_ACTIVE', 'COMBINED_ADMISSION_STAGE')
        result = life.guest_action('life-admission', dict(combined_positive=True))
    elif action == 'combined-flight':
        admission('old', 'http', 'nl1')
        core.require(len(STATE['completed']) == 7, 'COMBINED_OLD_SEVEN_REQUIRED')
        result = life.guest_action('life-flight', {})
    elif action == 'combined-quiesce':
        event('OLD_QUIESCING')
        result = life.guest_action('life-stop', {})
    elif action == 'combined-drained':
        core.require(STATE['stage'] == 'OLD_QUIESCING', 'COMBINED_DRAIN_STAGE')
        result = life.guest_action('life-complete', {})
        core.require(not life.pending() and life.drain_reason() == 'PASS', 'COMBINED_OLD_PENDING')
        stop_clients()
        STATE['completed'].append(['old', 'http', 'nl1'])
        event('OLD_DRAINED')
    elif action == 'combined-switch':
        core.require(combined.evaluate_matrix(request['matrix'], read(TEST / 'combined.json')['operation'], generations=('old',))['status'] == 'PASS', 'COMBINED_OLD_MATRIX')
        event('SWITCHING')
        result = dict(stage=STATE['stage'])
    elif action == 'combined-open':
        core.require(STATE['stage'] == 'NEW_BOUND' and set(STATE['bindings'].get('new', {})) == set(combined.CONSUMERS), 'COMBINED_BINDINGS_REQUIRED')
        for name in ('renewal', 'directory', 'load'):
            observe(name, 'new')
        http_current('new')
        event('NEW_ACTIVE')
        result = dict(stage=STATE['stage'])
    elif action == 'combined-finish':
        core.require(STATE['stage'] == 'NEW_ACTIVE', 'COMBINED_FINISH_STAGE')
        STATE['closed'] = True
        result = life.guest_action('life-finish', {})
        stop_clients()
        core.require(not result['pending_final'] and result['strict_drain_final'] == 'PASS', 'COMBINED_FINAL_PENDING')
        core.require(combined.evaluate_matrix(request['matrix'], read(TEST / 'combined.json')['operation'])['status'] == 'PASS', 'COMBINED_FINAL_MATRIX')
        STATE['finished'] = True
    elif action == 'combined-verify':
        core.require(STATE.get('closed') is True and STATE.get('finished') is True, 'COMBINED_FINISH_REQUIRED')
        event('VERIFIED')
        result = dict(stage=STATE['stage'])
    else:
        raise ValueError('COMBINED_ACTION')
    sandbox.save(TEST / ('combined-rpc-' + key + '.result.json'), result)
    sandbox.save(TEST / ('combined-rpc-' + key + '.acknowledged.json'), dict(attempt=1, dispatched=True,
        acknowledged=True, outcome='ACKNOWLEDGED'))
    return result


def causal_acceptance(events):
    return 'PASS' if events == list(STAGES[1:]) else 'NOT_ACCEPTED'


def functional_acceptance(result):
    report = result.get('combined', {})
    if not isinstance(report, dict):
        return 'NOT_ACCEPTED'
    return 'PASS' if (combined.evaluate_matrix(result.get('matrix', []), result.get('operation'))['status'] == 'PASS'
        and causal_acceptance(report.get('events')) == 'PASS'
        and all(report.get(name) == 'PASS' for name in ('status', 'http_drain', 'identity', 'independent_readbacks', 'predecessor'))
        and report.get('pending_final') == {} and report.get('unknown_attempts') == []) else 'NOT_ACCEPTED'


def audit_tree(directory):
    tree = directory / 'rootfs'
    expected = read(directory / 'combined-tree.json')['shared_fingerprint']
    core.require(combined.shared_fingerprint(tree) == expected, 'COMBINED_SHARED_TREE_CHANGED')
    for name in sandbox.FILES:
        sandbox.put(tree / 'opt/fc-source' / name, (sandbox.SOURCE / name).read_bytes(), 0o644)
    observed = {}
    for generation in combined.GENERATIONS:
        for consumer in ('renewal', 'directory', 'load'):
            spec = read(tree / ('opt/fc-test/' + ('load' if consumer == 'load' else 'root') + '-' + generation + '.json'))
            definition, override = unit_definition(consumer, generation, spec)
            core.require('--client ' + consumer + ' ' + generation in definition and spec['carrier_root'].encode() in override,
                         'COMBINED_OFFLINE_UNIT_GENERATION')
            code = "import sys,os,json; sys.path.insert(0,'/opt/fc-source'); from scripts import owner_week_combined_runtime as runtime; "
            if consumer == 'load':
                code += ("os.setgroups([982]); os.setgid(982); os.setuid(994); "
                    "spec=runtime.importlib.util.spec_from_file_location('pinned_monitor',runtime.load.MONITOR); "
                    "module=runtime.importlib.util.module_from_spec(spec); spec.loader.exec_module(module); "
                    "assert runtime.core.digest(runtime.Path(runtime.load.MONITOR).read_bytes()) == runtime.load.MONITOR_SHA; "
                    "assert callable(module.remote); origin=module.__file__; ")
            else:
                code += ("runtime.root_native.imports(); import production_transport,scheduled_evaluate; "
                    "assert callable(production_transport.SshNode.call) and callable(scheduled_evaluate.read_gateway); "
                    "origin=" + ('production_transport' if consumer == 'renewal' else 'scheduled_evaluate') + ".__file__; ")
            code += ("assert os.access(str(runtime.output_dir(" + repr(consumer) + ")),os.W_OK); "
                     "print(json.dumps(dict(origin=origin,uid=os.getuid(),gid=os.getgid(),native_dispatch='NOT_RUN')))")
            result = sandbox.run(['chroot', str(tree), '/usr/bin/python3.14', '-I', '-c', code])
            observed[generation + '-' + consumer] = json.loads(result.stdout)
    pending_path = tree / str(life.native.ARCHIVE.parent / 'gate/pending').lstrip('/')
    core.require(not list(pending_path.iterdir()), 'COMBINED_OFFLINE_PENDING')
    code = ('import sys; sys.path.insert(0,' + repr(str(life.native.ARCHIVE)) + '); from control.capture_gate import Gate; '
        'gate=Gate(' + repr(str(life.native.ARCHIVE.parent / 'gate')) + '); manager=gate.drain(.1); manager.__enter__(); manager.__exit__(None,None,None); print("PASS")')
    core.require(sandbox.run(['chroot', str(tree), '/usr/bin/python3.14', '-I', '-c', code]).stdout.strip() == b'PASS', 'COMBINED_OFFLINE_DRAIN')
    core.require(combined.shared_fingerprint(tree) == expected, 'COMBINED_AUDIT_CHANGED_SHARED_STATE')
    value = dict(status='PASS', clients=observed, permissions=combined.permissions(tree), pending=[], strict_drain='PASS',
                 physical_dispatch='NOT_RUN', production_connections=0, production_mutations=0)
    sandbox.save(directory.parent / 'runtime-tree-audit.json', value)
    return value


class Rpc:
    def __init__(self, directory):
        self.directory, self.attempts = directory, {}

    def call(self, endpoint, action, **arguments):
        key = '-'.join((action, *(str(arguments.get(name, '')) for name in ('generation', 'consumer', 'node'))))
        core.require(key not in self.attempts, 'COMBINED_HOST_NO_REPLAY')
        receipt = self.attempts[key] = dict(dispatched=False, acknowledged=False, outcome='UNKNOWN')
        sandbox.save(self.directory / ('combined-host-' + key + '.intent.json'), receipt)
        receipt['dispatched'] = True
        sandbox.save(self.directory / ('combined-host-' + key + '.dispatched.json'), receipt)
        try:
            value = endpoint.request(action, **arguments)
        except sandbox.GuestRefusal as error:
            receipt.update(outcome='REFUSED', acknowledged=True, first_failure=str(error))
            sandbox.save(self.directory / ('combined-host-' + key + '.result.json'), receipt)
            raise
        except Exception as error:
            try:
                readback = 'timer-reconcile' if action.startswith('timer-') else (
                    'combined-readback' if action.startswith('combined-') else 'life-readback')
                receipt['readback'] = endpoint.request(readback)
            except Exception as read_error:
                receipt['readback'] = 'UNKNOWN:' + type(read_error).__name__
            receipt['first_failure'] = str(error)
            sandbox.save(self.directory / ('combined-host-' + key + '.result.json'), receipt)
            raise RuntimeError('COMBINED_ACK_UNKNOWN_NO_REPLAY:' + key + ':' + str(error)) from error
        receipt.update(acknowledged=True, outcome='ACKNOWLEDGED')
        sandbox.save(self.directory / ('combined-host-' + key + '.result.json'), receipt)
        return value


def receipt(operation, consumer, generation, node):
    return dict(operation=operation, consumer=consumer, generation=generation, node=node, status='PASS',
        proof=dict(operation=operation, consumer=consumer, generation=generation, node=node, attempt=1,
            client=combined.CLIENTS[consumer], **{name: 'PASS' for name in
                ('wrapper', 'socket', 'route_chain', 'receiver', 'response', 'causal_readback')}))


def rehearse(controller, guests, directory, result):
    operation = read(directory / 'combined.json')['operation']
    result.update(selected_native_consumer='combined', operation=operation, matrix=[])
    report = result['combined'] = dict(status='UNKNOWN', timer_qualification='NOT_RUN', login_launcher='NOT_RUN', unknown_attempts=[])
    rpc = Rpc(directory)
    observations = {}
    def records(consumer):
        action = 'http-readback' if consumer == 'http' else 'load-records' if consumer == 'load' else 'root-records'
        return {node: guests[node.upper()].request(action) for node in combined.NODES}
    def record_list(value, consumer):
        return value['records'] if consumer == 'http' else value
    def accept(consumer, generation, node, before, answer, binding):
        after = records(consumer)
        previous, current = record_list(before[node], consumer), record_list(after[node], consumer)
        core.require(len(current) == len(previous) + 1 and current[:-1] == previous and
            all(after[other] == before[other] for other in combined.NODES if other != node), 'COMBINED_RECEIVER_CAUSALITY')
        receiver = dict(current[-1])
        receiver['node'] = node if consumer == 'load' and receiver.get('role') == node.upper() else receiver.get('node')
        if consumer == 'http':
            state = controller.request('combined-readback')['http']['state']
            dispatch = state['dispatches'][generation + '-' + node]
            core.require(answer['status'] == 200 and receiver['returncode'] == 0, 'COMBINED_HTTP_RESPONSE')
            expected = dict(device=state['identity']['device'], country='nl', address='10.91.' + node[-1] + '.2/32',
                tcp_id=receiver['request']['tcp_id'], gateway_id='nl-amsterdam-' + node[-1],
                catalog=read(directory / ('http-' + generation + '-bindings.json'))['catalog'])
            core.require(answer == dict(status=200, body=expected), 'COMBINED_HTTP_RESPONSE_BINDING')
        else:
            dispatch = answer['dispatch']
            core.require(answer['result']['status'] == 'PASS' and answer['result']['generation'] == generation
                and answer['result']['node'] == node and answer['result']['operation'] == operation
                and answer['result']['client'] == combined.CLIENTS[consumer]
                and answer['result']['client_sha256'] == (load.MONITOR_SHA if consumer == 'load' else root_native.CLIENTS[consumer][1]),
                'COMBINED_NATIVE_RESPONSE')
            if consumer == 'load':
                core.require(answer['result']['value'] == observations[generation][node] and
                    receiver['snapshot_sha256'] == core.digest(core.canonical(observations[generation][node])), 'COMBINED_FRESH_LOAD')
                core.require(receiver['command'] == 'load' and receiver['executable'] == '/usr/bin/cat'
                    and receiver['argv'] == ['/usr/bin/cat', load.BASE + '/snapshot/snapshot.json']
                    and len(receiver['executable_sha256']) == 64, 'COMBINED_LOAD_RECEIVER')
            else:
                expected = guests[node.upper()].request('root-readback')
                core.require(receiver['returncode'] == 0 and receiver['receiver_sha256'] == root_native.RECEIVER_SHA and
                    answer['result']['value'] == expected['inspect' if consumer == 'renewal' else 'snapshot'], 'COMBINED_ROOT_READBACK')
                core.require(receiver['request']['operation'] == ('CREDENTIAL_RENEWAL_RPC' if consumer == 'renewal' else
                    'READ_ONLY_SECURITY_SNAPSHOT'), 'COMBINED_ROOT_NATIVE_ACTION')
                if consumer == 'renewal':
                    core.require(receiver['response'] == dict(schema=1, role='NL',
                        operation_id=read(directory / (generation + '.json'))['operation'], action='inspect',
                        source_sha256=root_native.SOURCE_SHA, result='PASS', payload=expected['inspect']), 'COMBINED_ROOT_ENVELOPE')
        transport_operation = read(directory / (generation + '.json'))['operation']
        life.verify_dispatch(receiver, dispatch, binding, transport_operation, node, generation)
        sandbox.save(directory / ('combined-' + generation + '-' + consumer + '-' + node + '-evidence.json'),
            dict(before=before, after=after, answer=answer, binding=binding, dispatch=dispatch))
        result['matrix'].append(receipt(operation, consumer, generation, node))
    try:
        for generation in combined.GENERATIONS:
            bindings = rpc.call(controller, 'combined-bind', generation=generation)
            if generation == 'old':
                rpc.call(controller, 'combined-admission')
            else:
                rpc.call(controller, 'combined-open')
            observations[generation] = {node: guests[node.upper()].request('load-snapshot') for node in combined.NODES}
            sandbox.save(directory / ('combined-' + generation + '-snapshots.json'), observations[generation])
            for consumer in ('renewal', 'directory', 'load'):
                for node in combined.NODES:
                    before = records(consumer)
                    answer = rpc.call(controller, 'combined-dispatch', generation=generation, consumer=consumer, node=node)
                    accept(consumer, generation, node, before, answer, answer['binding'])
            for node in (('nl2',) if generation == 'old' else combined.NODES):
                before = records('http')
                answer = rpc.call(controller, 'combined-dispatch', generation=generation, consumer='http', node=node)
                accept('http', generation, node, before, answer, bindings['http'])
            if generation == 'old':
                before = records('http')
                rpc.call(controller, 'combined-flight')
                barrier = guests['NL1'].request('life-barrier', _timeout=5)
                rpc.call(controller, 'combined-quiesce', _timeout=3)
                rpc.call(guests['NL1'], 'life-release', token=barrier['token'], _timeout=2)
                completed = rpc.call(controller, 'combined-drained', _timeout=8)
                core.require(guests['NL1'].request('life-child-exit', _timeout=3)['exited'], 'COMBINED_ADMITTED_CHILD')
                accept('http', 'old', 'nl1', before, completed['response'], bindings['http'])
                report['old_matrix'] = combined.evaluate_matrix(result['matrix'], operation, generations=('old',))
                core.require(report['old_matrix']['status'] == 'PASS', 'COMBINED_OLD_MATRIX')
                rpc.call(controller, 'combined-switch', matrix=result['matrix'])
        final = rpc.call(controller, 'combined-finish', matrix=result['matrix'])
        core.require(len(final['api_devices']) == 1, 'COMBINED_IDENTITY_DUPLICATE')
        row = final['api_devices'][0]
        identity = dict(final['identity'], tcp_id=row[3])
        core.require(row == [identity['device'], identity['public_identity'], identity['public_key'], identity['tcp_id'], 0], 'COMBINED_IDENTITY')
        readbacks = records('http')
        for node in combined.NODES:
            life.verify_gateway(readbacks[node], identity, node, 2)
        report['predecessor_readback'] = controller.request('verify', generation='old')
        rpc.call(controller, 'combined-verify')
        report.update(status='PASS', http_drain='PASS', identity='PASS', independent_readbacks='PASS',
            predecessor='PASS', pending_final=final['pending_final'], final=final,
            events=controller.request('combined-readback')['state']['events'])
        core.require(functional_acceptance(result) == 'PASS', 'COMBINED_FUNCTIONAL_ACCEPTANCE')
    except Exception as error:
        report.update(status='UNKNOWN' if 'ACK_UNKNOWN' in str(error) else 'FAIL', first_failure=str(error))
    finally:
        report['unknown_attempts'] = [key for key, value in rpc.attempts.items() if not value['acknowledged']]
        try:
            report['reconciliation'] = controller.request('combined-readback')
        except Exception as error:
            report['reconciliation'] = 'UNKNOWN:' + type(error).__name__
        sandbox.save(directory / 'combined-runtime.json', report)
    return report


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--client':
        client(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit('COMBINED_MODE_REQUIRED')
