"""One-shot pinned HTTP drain/rebind rehearsal; isolated guest boundary only."""

import base64
import errno
import fcntl
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
import select
import struct
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_http_sandbox as native
from scripts import owner_week_successor as core

TEST = Path('/opt/fc-test')
STOP = dict(KillMode='mixed', KillSignal='15', SendSIGKILL='no', TimeoutStopUSec='infinity')
STATE = dict(proofs={}, requests={}, stage='INITIAL')
IDENTITY = None
FLIGHT = None
POOL = None
HANDLES = {}


def exited(descriptor):
    poller = select.poll()
    poller.register(descriptor, select.POLLIN)
    return bool(poller.poll(0))


def namespace_identity(descriptor):
    metadata = os.fstat(descriptor)
    value = dict(device=metadata.st_dev, inode=metadata.st_ino,
                 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    try:
        value.update(method='NS_GET_MNTNS_ID', identifier=struct.unpack('=Q', fcntl.ioctl(descriptor, 0x8008b705, bytes(8)))[0])
    except OSError as error:
        if error.errno not in (errno.ENOTTY, errno.EINVAL, errno.ENOSYS):
            raise
        value.update(method='held-fstat', identifier=[metadata.st_dev, metadata.st_ino])
    return value


def close_handles():
    for handles in HANDLES.values():
        for descriptor in handles.values():
            os.close(descriptor)
    HANDLES.clear()


def observe_process(generation, spec, transport):
    from scripts.owner_week_service_sandbox import process_start, route_chain, save
    observation = dict(status='UNKNOWN', identity={name: 'UNKNOWN' for name in
        ('pid', 'starttime', 'boot_id', 'invocation_id', 'namespace', 'cgroup', 'parent_wrapper_sha256', 'effective_sockets')},
        unit='UNKNOWN', sockets='UNKNOWN', chains='UNKNOWN')
    target = TEST / ('life-' + generation + '-observation.json')
    save(target.with_suffix('.initial.json'), observation)
    try:
        actual = observation['identity']
        actual.update(json.loads((native.ROOT / ('actual-identity-' + generation + '.json')).read_bytes()))
        properties = unit()
        observation['unit'] = {name: value for name, value in properties.items() if name != 'Environment'}
        pid = actual['pid']
        beginning = process_start(pid)
        handles = HANDLES.setdefault(generation, {})
        handles['pidfd'] = os.pidfd_open(pid)
        handles['namespace'] = os.open('/proc/' + str(pid) + '/ns/mnt', os.O_RDONLY | os.O_CLOEXEC)
        actual['namespace'] = namespace_identity(handles['namespace'])
        with open('/proc/self/ns/mnt', 'rb') as controller_namespace:
            actual['controller_namespace'] = namespace_identity(controller_namespace.fileno())
        prefix = Path('/proc/' + str(pid))
        actual['parent_wrapper_sha256'] = core.digest((prefix / 'root/usr/bin/ssh').read_bytes())
        actual['effective_interpreter_sha256'] = core.digest((prefix / 'exe').read_bytes())
        actual['effective_archive_sha256'] = core.digest((prefix / 'root' / str(native.ARCHIVE).lstrip('/')).read_bytes())
        actual['archive_executed'] = str(native.ARCHIVE).encode() in (prefix / 'cmdline').read_bytes().split(b'\0')
        environment = (prefix / 'environ').read_bytes().split(b'\0')
        actual['effective_invocation'] = next((entry.split(b'=', 1)[1].decode() for entry in environment if entry.startswith(b'INVOCATION_ID=')), 'UNKNOWN')
        actual['cgroup'] = (prefix / 'cgroup').read_text().splitlines()
        actual['mounts'] = [line.split()[4] for line in (prefix / 'mountinfo').read_text().splitlines()]
        actual['effective_sockets'] = {node: dict(inode=path.stat().st_ino, device=path.stat().st_dev)
            for node in native.NODES for path in [prefix / 'root/run/fc-mesh-owner-control-20261202' / (node + '.sock')]}
        sockets = {node: dict(inode=Path(path).stat().st_ino, device=Path(path).stat().st_dev)
                   for node, path in transport['paths']['sockets'].items()}
        observation['sockets'] = sockets
        save(target.with_suffix('.bindings.json'), observation)
        observation['chains'] = {node: route_chain(transport, node, generation) for node in native.NODES}
        ending = process_start(pid)
        core.require(actual['parent_wrapper_sha256'] == core.digest((prefix / 'root/usr/bin/ssh').read_bytes())
            and actual['effective_sockets'] == {node: dict(inode=path.stat().st_ino, device=path.stat().st_dev)
                for node in native.NODES for path in [prefix / 'root/run/fc-mesh-owner-control-20261202' / (node + '.sock')]}, 'HTTP_BINDING_READBACK_RACE')
        with open(prefix / 'ns/mnt', 'rb') as current_namespace:
            core.require(namespace_identity(current_namespace.fileno()) == actual['namespace'], 'HTTP_NAMESPACE_READBACK_RACE')
        final_unit = unit()
        actual.update(read_starttime=beginning, final_starttime=ending, alive=not exited(handles['pidfd']),
            stable_unit=all(properties.get(name) == final_unit.get(name) for name in ('MainPID', 'InvocationID', 'ControlGroup', 'ActiveState', 'SubState', 'members')))
        save(target.with_suffix('.pre-guard.json'), observation)
        verify_process(actual, spec, transport, properties, sockets, STATE['proofs'].get('old') if generation == 'new' else None)
        observation['status'] = 'OBSERVED_VALID'
        return dict(identity=actual, unit=observation['unit'], chains=observation['chains'])
    except Exception as error:
        observation['first_failure'] = str(error)
        raise
    finally:
        save(target, observation)
        namespace = observation['identity'].get('namespace')
        if (isinstance(namespace, dict) and namespace.get('method') == 'NS_GET_MNTNS_ID') or generation == 'new':
            descriptor = HANDLES.get(generation, {}).pop('namespace', None)
            if descriptor is not None:
                os.close(descriptor)
        if generation == 'new':
            descriptor = HANDLES.get('old', {}).pop('namespace', None)
            if descriptor is not None:
                os.close(descriptor)


def prepare_old(tree, root, new):
    from scripts.owner_week_service_sandbox import put, save
    old = json.loads((root / 'http-old.json').read_bytes())
    core.require(old['installed_metadata'].get('http_graceful_stop') == STOP, 'HTTP_STOP_CONTRACT_UNKNOWN')
    for path, entry in {**old['files'], **old['helpers']}.items():
        put(tree / path.lstrip('/'), base64.b64decode(entry['bytes_b64']), entry['mode'])
    replacements = {str(path): native.file_binding(str(path), tree / str(path).lstrip('/')) for path in (native.KEY, native.HOSTS)}
    def replace(value):
        if isinstance(value, dict):
            if set(value) == {'path', 'sha256', 'uid', 'gid', 'mode'}:
                actual = native.file_binding(value['path'], tree / value['path'].lstrip('/'))
                core.require(actual == replacements.get(value['path'], value), 'HTTP_OLD_NESTED_BINDING')
                return actual
            return {key: replace(item) for key, item in value.items()}
        return [replace(item) for item in value] if isinstance(value, list) else value
    config = replace(old['config'])
    carrier = tree / old['carrier_root'].lstrip('/')
    previous = core.digest((carrier / 'route.json').read_bytes())
    wrapper = (carrier / 'ssh').read_text()
    core.require(wrapper.count(previous) == 1, 'HTTP_OLD_WRAPPER_REFERENCE')
    put(carrier / 'route.json', core.canonical(config), 0o644)
    put(carrier / 'ssh', wrapper.replace(previous, core.digest(core.canonical(config))), 0o755)
    old.update(wrapper_sha256=core.digest((carrier / 'ssh').read_bytes()),
               interpreter_sha256=new['interpreter_sha256'], catalog=new['catalog'])
    core.require(old['carrier_root'] != new['carrier_root'] and old['wrapper_sha256'] != new['wrapper_sha256'], 'HTTP_GENERATIONS_IDENTICAL')
    for generation, spec in [('old', old), ('new', new)]:
        put(tree / 'opt/fc-test' / ('http-' + generation + '.json'), core.canonical(spec))
        save(root / ('http-' + generation + '-bindings.json'), spec)
    put(tree / 'opt/fc-test/http-lifecycle.json', core.canonical(dict(operation=new['operation'], barrier_seconds=8)))


def receiver_barrier(node, attempt, record):
    from scripts.owner_week_service_sandbox import save
    if node != 'nl1' or attempt != 1:
        return
    core.require(record['returncode'] == 0, 'HTTP_REGISTER_FAILED_BEFORE_BARRIER')
    token = core.digest(core.canonical(record))
    save(TEST / 'http-barrier-ready.json', dict(token=token, pid=os.getpid(), parent=os.getppid(),
        operation=record['operation'], request_sha256=core.digest(core.canonical(record['request'])), at=time.time()))
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        path = TEST / 'http-barrier-release.json'
        if path.exists():
            core.require(json.loads(path.read_bytes())['token'] == token, 'HTTP_BARRIER_TOKEN')
            save(TEST / 'http-barrier-released.json', dict(token=token, at=time.time()))
            return
        time.sleep(.01)
    raise TimeoutError('HTTP_POST_REGISTER_ACK_UNKNOWN_NO_REPLAY')


def unit():
    from scripts.owner_week_service_sandbox import run
    names = ['MainPID', 'InvocationID', 'ControlGroup', 'ActiveState', 'SubState', 'Result', 'ExecMainStatus',
             'User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'Environment', 'WorkingDirectory',
             'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'NoNewPrivileges', 'MemoryMax', 'TasksMax',
             'BindPaths', 'BindReadOnlyPaths', *STOP]
    output = run(['systemctl', 'show', native.UNIT, '-p', ','.join(names)]).stdout.decode()
    value = dict(line.split('=', 1) for line in output.splitlines() if '=' in line)
    if value.get('ControlGroup'):
        STATE['control_group'] = value['ControlGroup']
    group = Path('/sys/fs/cgroup' + (value.get('ControlGroup') or STATE.get('control_group', '/missing'))) / 'cgroup.procs'
    value['members'] = [int(pid) for pid in group.read_text().split()] if group.exists() else []
    return value


def pending():
    directory = native.ARCHIVE.parent / 'gate/pending'
    return {path.name: dict(sha256=core.digest(path.read_bytes()), bytes_b64=base64.b64encode(path.read_bytes()).decode(),
        mode=path.stat().st_mode & 0o777, uid=path.stat().st_uid, inode=path.stat().st_ino)
        for path in directory.iterdir()}


def gate():
    native.imports()
    from control.capture_gate import Gate
    return Gate(native.ARCHIVE.parent / 'gate')


def drain_reason(timeout=.1):
    try:
        with gate().drain(timeout):
            return 'PASS'
    except OSError as error:
        return str(error)


def listening():
    from scripts.owner_week_service_sandbox import run
    return bool(run(['ss', '-ltnH', 'sport', '=', ':18086']).stdout.strip())


def wait_for(predicate, seconds, reason):
    deadline = time.monotonic() + seconds
    while not predicate():
        core.require(time.monotonic() < deadline, reason)
        time.sleep(.02)


def verify_rebind(stopped, inventory, original):
    core.require(stopped.get('ActiveState') == 'inactive' and stopped.get('MainPID') == '0'
                 and stopped.get('Result') == 'success' and stopped.get('ExecMainStatus') == '0'
                 and stopped.get('members') == [], 'HTTP_OLD_NOT_DRAINED_NO_REPLAY')
    core.require(inventory == original, 'HTTP_PENDING_CHANGED_NO_REPLAY')


def verify_process(actual, spec, generation, properties, sockets, previous=None):
    core.require(properties.get('ActiveState') == 'active' and properties.get('SubState') == 'running', 'HTTP_UNIT_NOT_RUNNING')
    core.require(properties.get('ControlGroup') and actual['pid'] in properties.get('members', [])
                 and '0::' + properties['ControlGroup'] in actual.get('cgroup', []), 'HTTP_CGROUP_MEMBERSHIP')
    core.require(properties['MainPID'] == str(actual['pid']) and properties['InvocationID'], 'HTTP_PROCESS_IDENTITY')
    core.require(actual.get('alive') is True and actual.get('stable_unit') is True, 'HTTP_PROCESS_READBACK_RACE')
    core.require(actual.get('starttime') == actual.get('read_starttime') == actual.get('final_starttime')
                 and actual.get('starttime') not in (None, 'UNKNOWN') and actual.get('boot_id') == actual['namespace']['boot_id']
                 and actual.get('invocation_id') == actual.get('effective_invocation') == properties['InvocationID'], 'HTTP_PROCESS_LIFETIME')
    core.require(all(properties.get(name) == value for name, value in STOP.items()), 'HTTP_STOP_PROPERTIES')
    core.require(actual['wrapper_sha256'] == actual['parent_wrapper_sha256'] == spec['wrapper_sha256']
                 and actual['interpreter_sha256'] == spec['interpreter_sha256']
                 and actual['effective_interpreter_sha256'] == spec['interpreter_sha256']
                 and actual['archive_sha256'] == actual['effective_archive_sha256'] == native.HTTP_SHA
                 and actual['archive_executed'], 'HTTP_PROCESS_BINDINGS')
    core.require(actual['sockets'] == actual['effective_sockets'] == sockets, 'HTTP_SOCKET_NAMESPACE')
    namespace = actual['namespace']
    core.require(namespace['method'] == actual['controller_namespace']['method']
                 and namespace['boot_id'] == actual['controller_namespace']['boot_id']
                 and namespace['identifier'] != actual['controller_namespace']['identifier'], 'HTTP_CONTROLLER_NAMESPACE')
    core.require(all(path in actual['mounts'] for path in ('/usr/bin/ssh', '/run/family-connect-http-ssh-original',
        '/run/fc-mesh-owner-control-20261202/nl1.sock', '/run/fc-mesh-owner-control-20261202/nl2.sock')), 'HTTP_MOUNT_BINDINGS')
    for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'Environment', 'WorkingDirectory',
                 'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'NoNewPrivileges', 'MemoryMax', 'TasksMax'):
        core.require(properties[name] == spec['properties'][name], 'HTTP_EFFECTIVE_PROPERTY:' + name)
    if previous is not None:
        core.require((actual['pid'], actual['starttime']) != (previous['identity']['pid'], previous['identity']['starttime'])
                     and properties['InvocationID'] != previous['unit']['InvocationID'], 'HTTP_STALE_PROCESS')
        old_namespace = previous['identity']['namespace']
        core.require(namespace['boot_id'] == old_namespace['boot_id'] and namespace['method'] == old_namespace['method']
                     and namespace['identifier'] != old_namespace['identifier'], 'HTTP_SAME_NAMESPACE')
        core.require(STATE.get('old_completed', {}).get('processes_exited') is True, 'HTTP_OLD_PROCESS_ALIVE')
        if namespace['method'] == 'held-fstat':
            core.require(namespace_identity(HANDLES['old']['namespace']) == old_namespace, 'HTTP_OLD_NAMESPACE_NOT_HELD')
    core.require(spec['operation'] == generation['operation'], 'HTTP_GENERATION_SCOPE')


def start(generation):
    from scripts.owner_week_service_sandbox import put, run, save, route_chain
    core.require(generation in ('old', 'new') and generation not in STATE['proofs']
                 and generation not in STATE.get('start_attempts', []), 'HTTP_START_REPLAY_FORBIDDEN')
    if generation == 'new':
        core.require(STATE['stage'] == 'OLD_COMPLETED', 'HTTP_SWITCH_NOT_READY')
        verify_rebind(unit(), pending(), STATE['historical_pending'])
    spec = json.loads((TEST / ('http-' + generation + '.json')).read_bytes())
    transport = json.loads((TEST / (generation + '.json')).read_bytes())
    core.require(spec['installed_metadata']['http_graceful_stop'] == STOP, 'HTTP_STOP_CONTRACT_UNKNOWN')
    native.environment_files(spec['installed_metadata'])
    save(TEST / ('life-' + generation + '-start.intent.json'), dict(outcome='UNKNOWN', replay='FORBIDDEN'))
    STATE.setdefault('start_attempts', []).append(generation)
    STATE['current_generation'] = generation
    STATE['stage'] = 'STARTING_' + generation
    lines = ['[Service]', 'Restart=no']
    for name, value in spec['properties'].items():
        if name in ('EnvironmentFiles', 'SystemCallFilter'):
            core.require(value in (None, '', '~'), 'HTTP_UNSUPPORTED_PROPERTY')
        elif value is not None:
            lines.append(name + '=' + value)
    lines += ['KillMode=mixed', 'KillSignal=SIGTERM', 'SendSIGKILL=no', 'TimeoutStopSec=infinity',
        'ExecStart=/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_http_lifecycle_sandbox.py --client ' + generation]
    put('/run/systemd/system/' + native.UNIT, '\n'.join(lines) + '\n', 0o644)
    put('/run/systemd/system/' + native.UNIT + '.d/route.conf', base64.b64decode(spec['transition']['override_b64']), 0o644)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', native.UNIT])
    wait_for(listening, 8, 'HTTP_LISTENER_START')
    proof = observe_process(generation, spec, transport)
    STATE['proofs'][generation] = proof
    STATE['stage'] = 'RUNNING_' + generation
    save(TEST / ('life-' + generation + '-proof.json'), proof)
    return proof


def proof(node, purpose=None, invitation=''):
    target = purpose or 'gateway:nl-amsterdam-' + node[-1]
    challenge = native.post('/friends/challenge', dict(public_identity=IDENTITY.public_identity,
        wireguard_public_key=IDENTITY.wireguard_public_key, purpose=target, invitation=invitation))
    core.require(challenge['status'] == 200, 'HTTP_CHALLENGE_FAILED')
    return IDENTITY.prove_transport_key(challenge['body']['challenge'])


def register(generation, node, payload=None):
    from scripts.owner_week_service_sandbox import save, route_chain, process_start, process_fds, GATEWAYS
    core.require(STATE['stage'] == 'RUNNING_' + generation, 'HTTP_REGISTER_STAGE')
    key = generation + '-' + node
    core.require(key not in STATE['requests'], 'HTTP_REQUEST_REPLAY_FORBIDDEN')
    value = payload or proof(node)
    STATE.setdefault('spent', {})[node] = value
    save(TEST / ('life-' + key + '.intent.json'), dict(outcome='UNKNOWN', replay='FORBIDDEN'))
    STATE['requests'][key] = dict(status='UNKNOWN', dispatched=True, acknowledged=False)
    transport = json.loads((TEST / (generation + '.json')).read_bytes())
    before = route_chain(transport, node, generation)
    client = before['owner_client']
    dispatch = dict(before=before, flows=[], status='UNKNOWN')
    STATE.setdefault('dispatches', {})[key] = dispatch
    save(TEST / ('life-' + key + '-dispatch.intent.json'), dispatch)
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(native.post, '/friends/gateway-configuration/nl-amsterdam-' + node[-1], value)
            while not future.done():
                core.require(process_start(client['pid']) == client['starttime'], 'HTTP_OWNER_PID_REUSED')
                descriptors = process_fds(client['pid'])
                for fields in (line.split() for line in Path('/proc/net/tcp').read_text().splitlines()[1:]):
                    remote_address, remote_port = fields[2].split(':')
                    remote_address = socket.inet_ntoa(struct.pack('<I', int(remote_address, 16)))
                    if fields[3] != '01' or remote_address != GATEWAYS[node] or int(remote_port, 16) != 22:
                        continue
                    if 'socket:[' + fields[9] + ']' not in descriptors:
                        continue
                    local_address, local_port = fields[1].split(':')
                    connection = ' '.join((socket.inet_ntoa(struct.pack('<I', int(local_address, 16))), str(int(local_port, 16)), remote_address, '22'))
                    flow = dict(connection=connection, inode=fields[9], owner_client=client)
                    if flow not in dispatch['flows']:
                        dispatch['flows'].append(flow)
                time.sleep(.005)
            response = future.result()
        dispatch['after'] = route_chain(transport, node, generation)
        core.require(all(dispatch['before'][name] == dispatch['after'][name] for name in
            ('port', 'listener_inode', 'session', 'owner', 'forward', 'gateway', 'owner_client')) and dispatch['flows'], 'HTTP_DISPATCH_CHAIN_UNKNOWN')
        dispatch['status'] = 'PASS'
    finally:
        save(TEST / ('life-' + key + '-dispatch.json'), dispatch)
    STATE['requests'][key] = response
    save(TEST / ('life-' + key + '.result.json'), response)
    return response


def stop_once():
    from scripts.owner_week_service_sandbox import run, save
    generation = STATE.get('current_generation', 'UNKNOWN')
    attempts = STATE.setdefault('stop_attempts', {})
    if generation in attempts:
        return
    attempts[generation] = dict(dispatched=False, acknowledged=False, outcome='UNKNOWN')
    save(TEST / ('life-' + generation + '-stop.intent.json'), attempts[generation])
    attempts[generation]['dispatched'] = True
    run(['systemctl', 'stop', '--no-block', native.UNIT])
    attempts[generation].update(acknowledged=True, outcome='ACKNOWLEDGED')
    save(TEST / ('life-' + generation + '-stop.result.json'), attempts[generation])


def stop_active():
    stop_once()
    wait_for(lambda: not listening(), 2, 'HTTP_LISTENER_NOT_CLOSED')
    observed = unit()
    core.require(observed['ActiveState'] == 'deactivating' and observed['SubState'] == 'stop-sigterm'
                 and observed['MainPID'] == STATE['proofs']['old']['unit']['MainPID']
                 and len(observed['members']) >= 2, 'HTTP_ADMITTED_CHILD_NOT_RETAINED')
    observed['processes'] = {str(pid): os.readlink('/proc/' + str(pid) + '/exe') for pid in observed['members']}
    for pid in observed['members']:
        HANDLES['old']['child-' + str(pid)] = os.pidfd_open(pid)
    try:
        with socket.create_connection(('127.0.0.1', 18086), timeout=.2):
            raise ValueError('HTTP_LISTENER_STILL_ACCEPTING')
    except ConnectionRefusedError:
        observed['new_connection'] = 'REFUSED'
    observed['gate_drain'] = drain_reason(.05)
    core.require(observed['gate_drain'] == 'DRAIN_TIMEOUT', 'HTTP_OPERATION_NOT_ADMITTED')
    STATE['stopping'] = observed
    observed.pop('Environment', None)
    return observed


def stopped():
    wait_for(lambda: unit()['ActiveState'] == 'inactive', 5, 'HTTP_STOP_UNKNOWN_NO_KILL')
    value = unit()
    core.require(value['MainPID'] == '0' and not value['members'] and value['Result'] == 'success'
                 and value['ExecMainStatus'] == '0', 'HTTP_STOP_NOT_CLEAN')
    value.pop('Environment', None)
    return value


def guest_action(action, request):
    global IDENTITY, FLIGHT, POOL
    from scripts.owner_week_service_sandbox import guest_boundary, save, run
    role = guest_boundary()
    if action == 'life-readback':
        observed_unit = unit() if role == 'RU' else {}
        observed_unit.pop('Environment', None)
        return dict(unit=observed_unit, state=STATE if role == 'RU' else 'UNKNOWN',
            receipts={path.name: json.loads(path.read_bytes()) for path in TEST.glob('life-rpc-*.json')},
            released=json.loads((TEST / 'http-barrier-release.json').read_bytes()) if (TEST / 'http-barrier-release.json').exists() else 'UNKNOWN')
    if action == 'life-barrier':
        core.require(role == 'NL1', 'HTTP_BARRIER_HOST')
        wait_for(lambda: (TEST / 'http-barrier-ready.json').exists(), 4, 'HTTP_BARRIER_NOT_REACHED')
        value = json.loads((TEST / 'http-barrier-ready.json').read_bytes())
        core.require(Path('/proc/' + str(value['pid'])).exists(), 'HTTP_BARRIER_CHILD_GONE')
        core.require('barrier' not in HANDLES, 'HTTP_BARRIER_ALREADY_OBSERVED')
        HANDLES['barrier'] = dict(pidfd=os.pidfd_open(value['pid']))
        return value
    if action == 'life-child-exit':
        core.require(role == 'NL1' and 'barrier' in HANDLES, 'HTTP_BARRIER_NOT_OBSERVED')
        wait_for(lambda: exited(HANDLES['barrier']['pidfd']), 2, 'HTTP_ADMITTED_RECEIVER_STILL_ALIVE')
        close_handles()
        return dict(exited=True, descriptor_closed=True)
    if action == 'life-release':
        core.require(role == 'NL1', 'HTTP_BARRIER_HOST')
        core.require(not (TEST / 'life-rpc-release.json').exists(), 'HTTP_RELEASE_REPLAY_FORBIDDEN')
        save(TEST / 'life-rpc-release.json', dict(outcome='UNKNOWN', dispatched=True, acknowledged=False))
        value = json.loads((TEST / 'http-barrier-ready.json').read_bytes())
        core.require(request['token'] == value['token'], 'HTTP_BARRIER_TOKEN')
        save(TEST / 'http-barrier-release.json', dict(token=request['token']))
        return dict(released=True)
    core.require(role == 'RU', 'HTTP_LIFECYCLE_HOST')
    native.imports()
    key = action + '-' + request.get('generation', '') + '-' + request.get('node', '') + '-' + request.get('mode', '')
    core.require(key not in STATE.setdefault('rpc_attempts', []), 'HTTP_RPC_REPLAY_FORBIDDEN')
    STATE['rpc_attempts'].append(key)
    save(TEST / ('life-rpc-' + key + '.json'), dict(outcome='UNKNOWN', dispatched=True, acknowledged=False))
    if action == 'life-start':
        return start(request['generation'])
    if action == 'life-admission':
        core.require(listening() and not pending(), 'HTTP_INITIAL_GATE_NOT_CLEAN')
        with gate().drain(.2):
            response = native.post('/friends/challenge', {})
        core.require(response == dict(status=503, body=dict(error='capture-busy')), 'HTTP_CAPTURE_ADMISSION')
        clean = request.get('combined_positive') is True
        if clean:
            core.require(json.loads((TEST / 'combined.json').read_bytes())['mode'] == 'combined-runtime', 'HTTP_COMBINED_SCOPE')
        else:
            from control.capture_gate import external_operation
            try:
                with gate().operation(), external_operation():
                    raise OSError('SYNTHETIC_HISTORICAL_UNKNOWN')
            except OSError:
                pass
        STATE['historical_pending'] = pending()
        core.require(not STATE['historical_pending'] if clean else
            len(STATE['historical_pending']) == 1 and drain_reason() == 'UNSETTLED_OPERATION', 'HTTP_HISTORICAL_UNKNOWN')
        from device_identity.device import DeviceIdentity
        IDENTITY = DeviceIdentity.generate()
        invites = json.loads((native.ROOT / 'invites.json').read_bytes())
        activated = native.post('/friends/activate', proof('nl1', 'activate', invites['nl1']))
        core.require(activated['status'] == 200, 'HTTP_ACTIVATION_FAILED')
        STATE['identity'] = dict(device=IDENTITY.reference, public_identity=IDENTITY.public_identity, public_key=IDENTITY.wireguard_public_key)
        return dict(clean_drain='PASS', busy=response, historical_pending=STATE['historical_pending'], strict_drain=drain_reason())
    if action == 'life-register':
        return register(request['generation'], request['node'])
    if action == 'life-flight':
        core.require(FLIGHT is None, 'HTTP_FLIGHT_REPLAY_FORBIDDEN')
        POOL = ThreadPoolExecutor(max_workers=1)
        FLIGHT = POOL.submit(register, 'old', 'nl1')
        return dict(started=True)
    if action == 'life-stop':
        return stop_active()
    if action == 'life-complete':
        response = FLIGHT.result(timeout=6)
        POOL.shutdown(wait=True)
        core.require(response['status'] == 200, 'HTTP_INFLIGHT_ACK_UNKNOWN_NO_REPLAY')
        value = stopped()
        core.require(all(exited(descriptor) for name, descriptor in HANDLES['old'].items() if name != 'namespace'), 'HTTP_OLD_PROCESS_ALIVE')
        verify_rebind(value, pending(), STATE['historical_pending'])
        STATE['stage'] = 'OLD_COMPLETED'
        STATE['old_completed'] = dict(response=response, unit=value, pending=pending(), strict_drain=drain_reason(), processes_exited=True)
        return STATE['old_completed']
    if action == 'life-negative':
        node, mode = request['node'], request['mode']
        value = STATE['spent'][node] if mode == 'spent-proof' else proof(node)
        if mode == 'bad-proof':
            value = dict(value, signature=base64.b64encode(bytes(64)).decode())
        key = native.KEY.read_bytes()
        try:
            if mode == 'bad-binding':
                native.KEY.write_bytes(key + b'\n')
            response = native.post('/friends/gateway-configuration/nl-amsterdam-' + node[-1], value)
        finally:
            native.KEY.write_bytes(key)
        with sqlite3.connect(native.ROOT / 'access.db') as database:
            consumed = database.execute('SELECT used FROM challenges WHERE nonce=?', (core.digest(value['challenge'].encode()),)).fetchone()[0]
        return dict(response=response, proof_consumed=consumed, binding_restored=native.KEY.read_bytes() == key)
    if action == 'life-finish':
        try:
            stop_once()
            STATE['final_unit'] = stopped()
        finally:
            close_handles()
            STATE['descriptors_closed'] = True
        STATE['pending_final'] = pending()
        core.require(all(STATE['pending_final'].get(name) == value for name, value in STATE.get('historical_pending', {}).items()), 'HTTP_UNKNOWN_LOST')
        with sqlite3.connect(native.ROOT / 'access.db') as database:
            STATE['api_devices'] = list(database.execute('SELECT device,public,wg,tcp,revoked FROM devices'))
        STATE['strict_drain_final'] = drain_reason()
        save(TEST / 'life-final.json', STATE)
        return STATE
    raise ValueError('HTTP_LIFECYCLE_ACTION')


def verify_gateway(value, identity, node, count):
    core.require(value['node'] == node and len(value['records']) == count, 'HTTP_LIFECYCLE_DISPATCH_COUNT')
    for record in value['records']:
        core.require(record['node'] == node and record['returncode'] == 0 and record['receiver_sha256'] == native.RECEIVER_SHA
                     and record['paid_sha256'] == native.PAID_SHA, 'HTTP_LIFECYCLE_RECEIVER')
        core.require(all(record['request'][name] == identity[name] for name in ('device', 'public_key', 'tcp_id')), 'HTTP_LIFECYCLE_IDENTITY')
        core.require(record['response'] == dict(public_key=identity['public_key'], address='10.91.' + node[-1] + '.2/32', transport='amneziawg-3.1'), 'HTTP_LIFECYCLE_REPLY')
    core.require(value['peers'] == [[1, identity['public_key']]] and value['awg'].split() == [identity['public_key'], '10.91.' + node[-1] + '.2/32'], 'HTTP_LIFECYCLE_AWG_DUPLICATE')
    core.require(value['tcp'].get('users') == [dict(email=identity['device'] + '@family.test',
        account=dict(id=identity['tcp_id'], flow='xtls-rprx-vision', _TypedMessage_='xray.proxy.vless.Account'))], 'HTTP_LIFECYCLE_TCP_BINDING')
    core.require(set(value['state']['records']) == {identity['device']} and value['state']['records'][identity['device']]['applied']['allowed'] is True, 'HTTP_LIFECYCLE_PAID')


def verify_dispatch(record, dispatch, proof, operation, node, generation):
    core.require(dispatch.get('status') == 'PASS', 'HTTP_ROUTE_OBSERVATION_UNKNOWN')
    chain = dispatch['before']
    expected = proof['chains'][node]
    for name in ('port', 'listener_inode', 'session', 'owner', 'forward', 'gateway', 'owner_client'):
        core.require(chain[name] == expected[name] == dispatch['after'][name], 'HTTP_ROUTE_CHAIN_CHANGED:' + name)
    core.require(chain['forward']['operation'] == operation and chain['forward']['generation'] == generation
                 and chain['gateway'] == record['node'] == node, 'HTTP_DISPATCH_GENERATION')
    core.require(any(flow['connection'] == record['connection'] and flow['owner_client'] == chain['owner_client']
                     for flow in dispatch['flows']), 'HTTP_RECEIVER_CONNECTION_UNBOUND')


def rehearse(controller, guests, root):
    from scripts.owner_week_service_sandbox import save, GuestRefusal
    report = dict(status='UNKNOWN', stage='START', observations=[], negatives={})
    barrier = None
    released = False
    attempts = report.setdefault('rpc_attempts', {})
    def mutate(endpoint, action, **arguments):
        key = action + '-' + arguments.get('generation', '') + '-' + arguments.get('node', '') + '-' + arguments.get('mode', '')
        core.require(key not in attempts, 'HTTP_HOST_REPLAY_FORBIDDEN')
        receipt = dict(outcome='UNKNOWN', dispatched=False, acknowledged=False)
        attempts[key] = receipt
        save(root / ('rpc-' + key + '.intent.json'), receipt)
        receipt['dispatched'] = True
        save(root / ('rpc-' + key + '.dispatched.json'), receipt)
        try:
            result = endpoint.request(action, **arguments)
        except GuestRefusal as error:
            receipt.update(outcome='REFUSED', acknowledged=True, first_failure=str(error))
            save(root / ('rpc-' + key + '.json'), receipt)
            raise
        except Exception as error:
            try:
                receipt['readback'] = endpoint.request('life-readback')
            except Exception as read_error:
                receipt['readback'] = 'UNKNOWN:' + type(read_error).__name__
            receipt['first_failure'] = str(error)
            save(root / ('rpc-' + key + '.json'), receipt)
            raise RuntimeError('HTTP_RPC_ACK_UNKNOWN_NO_REPLAY:' + key + ':' + str(error)) from error
        receipt.update(outcome='ACKNOWLEDGED', acknowledged=True)
        save(root / ('rpc-' + key + '.json'), receipt)
        return result
    def observe(label):
        value = {node: guests[node.upper()].request('http-readback') for node in native.NODES}
        save(root / ('life-' + label + '-readback.json'), value)
        report['observations'].append(dict(label=label, readbacks=value))
        return value
    try:
        report['old'] = mutate(controller, 'life-start', generation='old')
        report['admission'] = mutate(controller, 'life-admission')
        before = observe('old-nl2-before')
        report['old_nl2'] = mutate(controller, 'life-register', generation='old', node='nl2')
        after = observe('old-nl2-after')
        core.require(not before['nl2']['records'] and len(after['nl2']['records']) == 1 and after['nl1']['records'] == before['nl1']['records'], 'HTTP_OLD_NL2_DISPATCH')
        core.require(report['old_nl2']['status'] == 200 and after['nl2']['records'][0]['returncode'] == 0, 'HTTP_OLD_ACK_UNKNOWN_NO_REPLAY')
        report['stage'] = 'OLD_INFLIGHT'
        observe('old-flight-before')
        mutate(controller, 'life-flight')
        barrier = guests['NL1'].request('life-barrier', _timeout=5)
        report['barrier'] = barrier
        report['stopping'] = mutate(controller, 'life-stop', _timeout=3)
        report['during_stop'] = observe('stopping')
        mutate(guests['NL1'], 'life-release', token=barrier['token'], _timeout=2)
        released = True
        report['old_completed'] = mutate(controller, 'life-complete', _timeout=8)
        report['admitted_receiver_exit'] = guests['NL1'].request('life-child-exit', _timeout=3)
        core.require(report['admitted_receiver_exit'].get('exited') is True, 'HTTP_RECEIVER_EXIT_UNKNOWN')
        report['old_readbacks'] = observe('old-completed')
        core.require(report['during_stop'] == report['old_readbacks'], 'HTTP_DRAIN_EXTRA_EFFECT')
        report['stage'] = 'REBIND'
        report['new'] = mutate(controller, 'life-start', generation='new')
        for node in native.NODES:
            before = observe('new-' + node + '-before')
            report['new_' + node] = mutate(controller, 'life-register', generation='new', node=node)
            after = observe('new-' + node + '-after')
            core.require(report['new_' + node]['status'] == 200 and after[node]['records'][-1]['returncode'] == 0, 'HTTP_NEW_ACK_UNKNOWN_NO_REPLAY')
            core.require(len(after[node]['records']) == len(before[node]['records']) + 1 and after[node]['records'][:-1] == before[node]['records'], 'HTTP_NEW_DISPATCH')
            core.require(all(after[other] == before[other] for other in native.NODES if other != node), 'HTTP_WRONG_GATEWAY')
        report['stage'] = 'NEGATIVES'
        for mode in ('bad-proof', 'spent-proof', 'bad-binding'):
            before = observe(mode + '-before')
            report['negatives'][mode] = mutate(controller, 'life-negative', mode=mode, node='nl1')
            after = observe(mode + '-after')
            core.require(before == after, 'HTTP_NEGATIVE_DISPATCH')
        final = mutate(controller, 'life-finish')
        report['final'] = final
        report['readbacks'] = observe('final')
        core.require(len(final['api_devices']) == 1, 'HTTP_API_IDENTITY_DUPLICATE')
        row = final['api_devices'][0]
        identity = dict(final['identity'], tcp_id=row[3])
        core.require(row == [identity['device'], identity['public_identity'], identity['public_key'], identity['tcp_id'], 0], 'HTTP_API_IDENTITY')
        spec = json.loads((root / 'http-new-bindings.json').read_bytes())
        for node in native.NODES:
            verify_gateway(report['old_readbacks'][node], identity, node, 1)
            verify_gateway(report['readbacks'][node], identity, node, 2)
            for generation in ('old', 'new'):
                generation_spec = json.loads((root / ('http-' + generation + '-bindings.json')).read_bytes())
                record = report['readbacks'][node]['records'][0 if generation == 'old' else 1]
                verify_dispatch(record, final['dispatches'][generation + '-' + node], report[generation], generation_spec['operation'], node, generation)
                response = final['requests'][generation + '-' + node]
                expected = dict(device=identity['device'], country='nl', address='10.91.' + node[-1] + '.2/32',
                    tcp_id=identity['tcp_id'], gateway_id='nl-amsterdam-' + node[-1], catalog=spec['catalog'])
                core.require(response == dict(status=200, body=expected), 'HTTP_LIFECYCLE_RESPONSE')
        core.require([report['negatives'][mode]['response']['status'] for mode in ('bad-proof','spent-proof','bad-binding')] == [400,403,503]
                     and report['negatives']['bad-binding']['binding_restored'] and report['negatives']['bad-binding']['proof_consumed'] == 1, 'HTTP_LIFECYCLE_NEGATIVES')
        core.require(len(final['pending_final']) == len(final['historical_pending']) + 1 and final['strict_drain_final'] == 'UNSETTLED_OPERATION', 'HTTP_UNKNOWN_PRESERVATION')
        report['status'] = 'PASS'
    except Exception as error:
        report.update(status='UNKNOWN' if 'ACK_UNKNOWN' in str(error) else 'FAIL', first_failure=str(error))
    finally:
        if barrier is not None and not released and 'life-release---' not in attempts:
            try:
                mutate(guests['NL1'], 'life-release', token=barrier['token'], _timeout=2)
            except Exception as error:
                report['release_unknown'] = str(error)
        if 'final' not in report and 'life-finish---' not in attempts:
            try:
                report['failure_final'] = mutate(controller, 'life-finish', _timeout=8)
            except Exception as error:
                report['cleanup_unknown'] = str(error)
        save(root / 'http-lifecycle.json', report)
    return report


if __name__ == '__main__':
    core.require(sys.argv[1] == '--client' and sys.argv[2] in ('old', 'new'), 'HTTP_CLIENT_ARGUMENTS')
    native.client(str(TEST / ('http-' + sys.argv[2] + '.json')), 'actual-identity-' + sys.argv[2] + '.json')
