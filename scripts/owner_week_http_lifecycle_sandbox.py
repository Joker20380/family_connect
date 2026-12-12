"""One-shot pinned HTTP drain/rebind rehearsal; isolated guest boundary only."""

import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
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
    core.require(properties['MainPID'] == str(actual['pid']) and properties['InvocationID'], 'HTTP_PROCESS_IDENTITY')
    core.require(all(properties.get(name) == value for name, value in STOP.items()), 'HTTP_STOP_PROPERTIES')
    core.require(actual['wrapper_sha256'] == actual['parent_wrapper_sha256'] == spec['wrapper_sha256']
                 and actual['interpreter_sha256'] == spec['interpreter_sha256']
                 and actual['archive_sha256'] == native.HTTP_SHA, 'HTTP_PROCESS_BINDINGS')
    core.require(actual['sockets'] == sockets and actual['mount_namespace'] != os.readlink('/proc/self/ns/mnt'), 'HTTP_SOCKET_NAMESPACE')
    for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'Environment', 'WorkingDirectory',
                 'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'NoNewPrivileges', 'MemoryMax', 'TasksMax'):
        core.require(properties[name] == spec['properties'][name], 'HTTP_EFFECTIVE_PROPERTY:' + name)
    if previous is not None:
        core.require(actual['pid'] != previous['identity']['pid']
                     and actual['mount_namespace'] != previous['identity']['mount_namespace']
                     and properties['InvocationID'] != previous['unit']['InvocationID'], 'HTTP_STALE_PROCESS')
    core.require(spec['operation'] == generation['operation'], 'HTTP_GENERATION_SCOPE')


def start(generation):
    from scripts.owner_week_service_sandbox import put, run, save, route_chain
    core.require(generation in ('old', 'new') and generation not in STATE['proofs'], 'HTTP_START_REPLAY_FORBIDDEN')
    if generation == 'new':
        core.require(STATE['stage'] == 'OLD_COMPLETED', 'HTTP_SWITCH_NOT_READY')
        verify_rebind(unit(), pending(), STATE['historical_pending'])
    spec = json.loads((TEST / ('http-' + generation + '.json')).read_bytes())
    transport = json.loads((TEST / (generation + '.json')).read_bytes())
    core.require(spec['installed_metadata']['http_graceful_stop'] == STOP, 'HTTP_STOP_CONTRACT_UNKNOWN')
    native.environment_files(spec['installed_metadata'])
    save(TEST / ('life-' + generation + '-start.intent.json'), dict(outcome='UNKNOWN', replay='FORBIDDEN'))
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
    actual = json.loads((native.ROOT / ('actual-identity-' + generation + '.json')).read_bytes())
    actual['parent_wrapper_sha256'] = core.digest(Path('/proc/' + str(actual['pid']) + '/root/usr/bin/ssh').read_bytes())
    properties = unit()
    sockets = {node: dict(inode=Path(path).stat().st_ino, device=Path(path).stat().st_dev)
               for node, path in transport['paths']['sockets'].items()}
    verify_process(actual, spec, transport, properties, sockets, STATE['proofs'].get('old') if generation == 'new' else None)
    proof = dict(identity=actual, unit=properties, chains={node: route_chain(transport, node, generation) for node in native.NODES})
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
    from scripts.owner_week_service_sandbox import save
    core.require(STATE['stage'] == 'RUNNING_' + generation, 'HTTP_REGISTER_STAGE')
    key = generation + '-' + node
    core.require(key not in STATE['requests'], 'HTTP_REQUEST_REPLAY_FORBIDDEN')
    value = payload or proof(node)
    STATE.setdefault('spent', {})[node] = value
    save(TEST / ('life-' + key + '.intent.json'), dict(outcome='UNKNOWN', replay='FORBIDDEN'))
    response = native.post('/friends/gateway-configuration/nl-amsterdam-' + node[-1], value)
    STATE['requests'][key] = response
    save(TEST / ('life-' + key + '.result.json'), response)
    return response


def stop_active():
    from scripts.owner_week_service_sandbox import run
    run(['systemctl', 'stop', '--no-block', native.UNIT])
    wait_for(lambda: not listening(), 2, 'HTTP_LISTENER_NOT_CLOSED')
    observed = unit()
    core.require(observed['ActiveState'] == 'deactivating' and observed['SubState'] == 'stop-sigterm'
                 and observed['MainPID'] == STATE['proofs']['old']['unit']['MainPID']
                 and len(observed['members']) >= 2, 'HTTP_ADMITTED_CHILD_NOT_RETAINED')
    observed['processes'] = {str(pid): os.readlink('/proc/' + str(pid) + '/exe') for pid in observed['members']}
    try:
        with socket.create_connection(('127.0.0.1', 18086), timeout=.2):
            raise ValueError('HTTP_LISTENER_STILL_ACCEPTING')
    except ConnectionRefusedError:
        observed['new_connection'] = 'REFUSED'
    observed['gate_drain'] = drain_reason(.05)
    core.require(observed['gate_drain'] == 'DRAIN_TIMEOUT', 'HTTP_OPERATION_NOT_ADMITTED')
    STATE['stopping'] = observed
    return observed


def stopped():
    wait_for(lambda: unit()['ActiveState'] == 'inactive', 5, 'HTTP_STOP_UNKNOWN_NO_KILL')
    value = unit()
    core.require(value['MainPID'] == '0' and not value['members'] and value['Result'] == 'success'
                 and value['ExecMainStatus'] == '0', 'HTTP_STOP_NOT_CLEAN')
    return value


def guest_action(action, request):
    global IDENTITY, FLIGHT, POOL
    from scripts.owner_week_service_sandbox import guest_boundary, save, run
    role = guest_boundary()
    if action == 'life-barrier':
        core.require(role == 'NL1', 'HTTP_BARRIER_HOST')
        wait_for(lambda: (TEST / 'http-barrier-ready.json').exists(), 4, 'HTTP_BARRIER_NOT_REACHED')
        value = json.loads((TEST / 'http-barrier-ready.json').read_bytes())
        core.require(Path('/proc/' + str(value['pid'])).exists(), 'HTTP_BARRIER_CHILD_GONE')
        return value
    if action == 'life-release':
        core.require(role == 'NL1', 'HTTP_BARRIER_HOST')
        value = json.loads((TEST / 'http-barrier-ready.json').read_bytes())
        core.require(request['token'] == value['token'], 'HTTP_BARRIER_TOKEN')
        save(TEST / 'http-barrier-release.json', dict(token=request['token']))
        return dict(released=True)
    core.require(role == 'RU', 'HTTP_LIFECYCLE_HOST')
    native.imports()
    if action == 'life-start':
        return start(request['generation'])
    if action == 'life-admission':
        core.require(listening() and not pending(), 'HTTP_INITIAL_GATE_NOT_CLEAN')
        with gate().drain(.2):
            response = native.post('/friends/challenge', {})
        core.require(response == dict(status=503, body=dict(error='capture-busy')), 'HTTP_CAPTURE_ADMISSION')
        from control.capture_gate import external_operation
        try:
            with gate().operation(), external_operation():
                raise OSError('SYNTHETIC_HISTORICAL_UNKNOWN')
        except OSError:
            pass
        STATE['historical_pending'] = pending()
        core.require(len(STATE['historical_pending']) == 1 and drain_reason() == 'UNSETTLED_OPERATION', 'HTTP_HISTORICAL_UNKNOWN')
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
        verify_rebind(value, pending(), STATE['historical_pending'])
        STATE['stage'] = 'OLD_COMPLETED'
        STATE['old_completed'] = dict(response=response, unit=value, pending=pending(), strict_drain=drain_reason())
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
        run(['systemctl', 'stop', '--no-block', native.UNIT])
        STATE['final_unit'] = stopped()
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


def rehearse(controller, guests, root):
    from scripts.owner_week_service_sandbox import save
    report = dict(status='UNKNOWN', stage='START', observations=[], negatives={})
    barrier = None
    released = False
    def observe(label):
        value = {node: guests[node.upper()].request('http-readback') for node in native.NODES}
        save(root / ('life-' + label + '-readback.json'), value)
        report['observations'].append(dict(label=label, readbacks=value))
        return value
    try:
        report['old'] = controller.request('life-start', generation='old')
        report['admission'] = controller.request('life-admission')
        before = observe('old-nl2-before')
        report['old_nl2'] = controller.request('life-register', generation='old', node='nl2')
        after = observe('old-nl2-after')
        core.require(not before['nl2']['records'] and len(after['nl2']['records']) == 1 and after['nl1']['records'] == before['nl1']['records'], 'HTTP_OLD_NL2_DISPATCH')
        core.require(report['old_nl2']['status'] == 200 and after['nl2']['records'][0]['returncode'] == 0, 'HTTP_OLD_ACK_UNKNOWN_NO_REPLAY')
        report['stage'] = 'OLD_INFLIGHT'
        observe('old-flight-before')
        controller.request('life-flight')
        barrier = guests['NL1'].request('life-barrier', _timeout=5)
        report['barrier'] = barrier
        report['stopping'] = controller.request('life-stop', _timeout=3)
        report['during_stop'] = observe('stopping')
        guests['NL1'].request('life-release', token=barrier['token'], _timeout=2)
        released = True
        report['old_completed'] = controller.request('life-complete', _timeout=8)
        report['old_readbacks'] = observe('old-completed')
        core.require(report['during_stop'] == report['old_readbacks'], 'HTTP_DRAIN_EXTRA_EFFECT')
        report['stage'] = 'REBIND'
        report['new'] = controller.request('life-start', generation='new')
        for node in native.NODES:
            before = observe('new-' + node + '-before')
            report['new_' + node] = controller.request('life-register', generation='new', node=node)
            after = observe('new-' + node + '-after')
            core.require(report['new_' + node]['status'] == 200 and after[node]['records'][-1]['returncode'] == 0, 'HTTP_NEW_ACK_UNKNOWN_NO_REPLAY')
            core.require(len(after[node]['records']) == len(before[node]['records']) + 1 and after[node]['records'][:-1] == before[node]['records'], 'HTTP_NEW_DISPATCH')
            core.require(all(after[other] == before[other] for other in native.NODES if other != node), 'HTTP_WRONG_GATEWAY')
        report['stage'] = 'NEGATIVES'
        for mode in ('bad-proof', 'spent-proof', 'bad-binding'):
            before = observe(mode + '-before')
            report['negatives'][mode] = controller.request('life-negative', mode=mode, node='nl1')
            after = observe(mode + '-after')
            core.require(before == after, 'HTTP_NEGATIVE_DISPATCH')
        final = controller.request('life-finish')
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
            for record in report['readbacks'][node]['records']:
                core.require(record['operation'] == spec['operation'], 'HTTP_FOREIGN_OPERATION')
            for generation in ('old', 'new'):
                response = final['requests'][generation + '-' + node]
                expected = dict(device=identity['device'], country='nl', address='10.91.' + node[-1] + '.2/32',
                    tcp_id=identity['tcp_id'], gateway_id='nl-amsterdam-' + node[-1], catalog=spec['catalog'])
                core.require(response == dict(status=200, body=expected), 'HTTP_LIFECYCLE_RESPONSE')
        core.require([report['negatives'][mode]['response']['status'] for mode in ('bad-proof','spent-proof','bad-binding')] == [400,403,503]
                     and report['negatives']['bad-binding']['binding_restored'] and report['negatives']['bad-binding']['proof_consumed'] == 1, 'HTTP_LIFECYCLE_NEGATIVES')
        core.require(len(final['pending_final']) == len(final['historical_pending']) + 1 and final['strict_drain_final'] == 'UNSETTLED_OPERATION', 'HTTP_UNKNOWN_PRESERVATION')
        report['status'] = 'PASS'
    except Exception as error:
        report.update(status='FAIL', first_failure=str(error))
    finally:
        if barrier is not None and not released:
            try:
                guests['NL1'].request('life-release', token=barrier['token'], _timeout=2)
            except Exception as error:
                report['release_unknown'] = str(error)
        if 'final' not in report:
            try:
                report['failure_final'] = controller.request('life-finish', _timeout=8)
            except Exception as error:
                report['cleanup_unknown'] = str(error)
        save(root / 'http-lifecycle.json', report)
    return report


if __name__ == '__main__':
    core.require(sys.argv[1] == '--client' and sys.argv[2] in ('old', 'new'), 'HTTP_CLIENT_ARGUMENTS')
    native.client(str(TEST / ('http-' + sys.argv[2] + '.json')), 'actual-identity-' + sys.argv[2] + '.json')
