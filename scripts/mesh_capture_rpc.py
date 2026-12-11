"""One host-local sealed capture, controlled by a pinned non-retrying physical RPC."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import uuid

SOURCES = ('control/mesh_host_rpc.py', 'scripts/mesh_host_rpc.py', 'scripts/mesh_http_retirement.py',
           'scripts/mesh_whole_state.py', 'scripts/mesh_state_projection.py',
           'scripts/mesh_capture_delivery.py', 'deploy/friends/restricted/nl-control-state-contract.json')
SCHEMA = 'fc-mesh-physical-capture-v1'


def bootstrap():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    arguments, unused = parser.parse_known_args()
    raw = arguments.plan.read_bytes()
    if len(raw) > 1024*1024 or hashlib.sha256(raw).hexdigest() != arguments.plan_sha256:
        raise ValueError('CAPTURE_RPC_BOOTSTRAP_PLAN')
    config = json.loads(raw)
    root = Path(__file__).resolve().parents[1]
    if {item['path'] for item in config['dependencies']} != {str(root/name) for name in SOURCES}:
        raise ValueError('CAPTURE_RPC_BOOTSTRAP_DEPENDENCIES')
    for binding in [dict(path=str(arguments.plan), sha256=arguments.plan_sha256), config['python'],
                    dict(path=str(Path(__file__).resolve()), sha256=config['source_sha256']), *config['dependencies']]:
        path = Path(binding['path'])
        if not path.is_absolute() or path != path.resolve():
            raise ValueError('CAPTURE_RPC_BOOTSTRAP_PATH')
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError('CAPTURE_RPC_BOOTSTRAP_PARENT')
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or
                info.st_nlink != 1 or info.st_size > 64*1024*1024 or
                hashlib.sha256(path.read_bytes()).hexdigest() != binding['sha256']):
            raise ValueError('CAPTURE_RPC_BOOTSTRAP_PIN')
    if any((root/name/'__init__.py').exists() or (root/name/'__init__.py').is_symlink()
           for name in ('control', 'scripts')):
        raise ValueError('CAPTURE_RPC_BOOTSTRAP_INITIALIZER')


if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    if '--help' not in sys.argv:
        bootstrap()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import mesh_host_rpc as rpc
from scripts import mesh_capture_delivery as delivery
from scripts import mesh_whole_state as whole
from scripts.mesh_host_rpc import Peer, load as peer_load
from scripts.mesh_http_retirement import Budget, read, require, save


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [delivery.pin(root/name) for name in SOURCES]


def load(path, expected):
    config = json.loads(rpc.pinned(dict(path=str(path), sha256=expected)))
    fields = {'schema', 'mode', 'root', 'source_sha256', 'dependencies', 'python', 'operation',
              'manifest_sha256', 'expires_at', 'source', 'target', 'generation', 'capture'}
    require(os.geteuid() == 0 and config.get('schema') == SCHEMA and config.get('mode') in ('host', 'client') and
            set(config) == fields | ({'peer'} if config['mode'] == 'client' else set()), 'CAPTURE_RPC_CONFIG_FIELDS')
    require(config['source_sha256'] == delivery.pin(__file__)['sha256'] and config['dependencies'] == dependencies() and
            config['python']['path'] == str(Path(sys.executable).resolve()), 'CAPTURE_RPC_SOURCE_PIN')
    for binding in [config['python'], *config['dependencies']]:
        rpc.pinned(binding)
    source, target = config['source'], config['target']
    require(set(source) == {'role', 'machine_id', 'boot_id'} and set(target) == {'role', 'machine_id'} and
            source['role'] == 'RU' and target['role'] == 'NL1' and
            all(rpc.hex_value(value['machine_id'], 32) for value in (source, target)) and
            source['machine_id'] != target['machine_id'] and type(config['generation']) is int and
            config['generation'] > 0, 'CAPTURE_RPC_PARTICIPANTS')
    require(str(uuid.UUID(source['boot_id'])) == source['boot_id'], 'CAPTURE_RPC_SOURCE_BOOT')
    require(rpc.MACHINE.read_text().strip() == (source if config['mode'] == 'host' else target)['machine_id'] and
            (config['mode'] != 'host' or rpc.BOOT.read_text().strip() == source['boot_id']), 'CAPTURE_RPC_LOCAL_IDENTITY')
    rpc.private(config['root'], directory=True)
    capture = config['capture']
    require(set(capture) == {'template', 'plan_path', 'output'}, 'CAPTURE_RPC_CAPTURE_BINDING')
    rpc.pinned(capture['template'])
    template = whole.plan_read(Path(capture['template']['path']), capture['template']['sha256'])
    require(template['schema'] == 'fc-mesh-whole-state-plan-v2' and
            all(template[name] == config[name] for name in ('operation', 'manifest_sha256', 'expires_at')) and
            all(value['sha256'] is None for value in template['proofs'].values()) and
            template['projection']['target']['machine_id'] == target['machine_id'], 'CAPTURE_RPC_TEMPLATE_BINDING')
    for name in ('plan_path', 'output'):
        value = Path(capture[name])
        require(value.is_absolute() and value == value.resolve() and value.parent == Path(config['root']),
                'CAPTURE_RPC_LOCAL_OUTPUT')
    require(capture['plan_path'] != capture['output'] and capture['plan_path'] != capture['template']['path'],
            'CAPTURE_RPC_OUTPUT_COLLISION')
    root = Path(config['root'])
    for spelling in (*template['roots'].values(), template['projection']['target']['root']):
        candidate = Path(spelling)
        require(root != candidate and root not in candidate.parents and candidate not in root.parents,
                'CAPTURE_RPC_STATE_OVERLAP')
    return config, template, Budget(config['expires_at'])


@contextmanager
def locked(root):
    descriptor = os.open(root/'controller.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        rpc.private(root/'controller.lock')
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def bound_plan(config, template):
    path = Path(config['capture']['plan_path'])
    raw = read(path)
    candidate = whole.plan_read(path, rpc.digest(raw))
    expected = json.loads(rpc.canonical(template))
    for role, binding in candidate['proofs'].items():
        require(rpc.hex_value(binding['sha256']), 'CAPTURE_RPC_PROOF_HASH')
        expected['proofs'][role]['sha256'] = binding['sha256']
    require(candidate == expected, 'CAPTURE_RPC_TEMPLATE_CHANGED')
    return path, rpc.digest(raw)


def result(config, state, **values):
    return dict(schema=SCHEMA, result=state, operation=config['operation'], manifest_sha256=config['manifest_sha256'],
                source_sha256=config['source_sha256'],
                expires_at=config['expires_at'], source=config['source'], target=config['target'],
                generation=config['generation'], activation_permitted=False, **values)


def observe(config, template):
    root = Path(config['root'])
    intent = root/'capture-intent.json'
    if not intent.exists():
        require(not any((root/name).exists() for name in ('capture-result.json',)) and
                not Path(config['capture']['plan_path']).exists() and
                not Path(config['capture']['output']).exists(), 'CAPTURE_RPC_ORPHAN_OUTPUT')
        return result(config, 'NOT_STARTED')
    require(json.loads(read(intent)) == dict(config_sha256=rpc.digest(rpc.canonical(config))), 'CAPTURE_RPC_INTENT_CHANGED')
    path = Path(config['capture']['plan_path'])
    if not path.exists():
        return result(config, 'UNKNOWN_RETAINED_NO_REPLAY')
    path, checksum = bound_plan(config, template)
    observed = whole.reconcile(path, checksum, Path(config['capture']['output']))
    if observed['result'] != 'WHOLE_STATE_VERIFIED_INACTIVE':
        return result(config, 'UNKNOWN_RETAINED_NO_REPLAY')
    value = result(config, observed['result'], capture_plan_sha256=checksum, capture_sha256=observed['capture_sha256'])
    terminal = root/'capture-result.json'
    require(not terminal.exists() or json.loads(read(terminal)) == value, 'CAPTURE_RPC_RESULT_CHANGED')
    return value


def capture(path, expected, payload):
    config, template, budget = load(path, expected)
    require(config['mode'] == 'host' and payload is None, 'CAPTURE_RPC_ACTION_SCOPE')
    root = Path(config['root'])
    with locked(root):
        if (root/'capture-intent.json').exists():
            return observe(config, template)
        require(not Path(config['capture']['plan_path']).exists() and
                not Path(config['capture']['output']).exists() and not (root/'capture-result.json').exists(),
                'CAPTURE_RPC_NOT_FRESH')
        require(shutil.disk_usage(root).free >= 64*rpc.LIMIT, 'CAPTURE_RPC_DISK_RESERVE')
        for binding in template['proofs'].values():
            binding['sha256'] = rpc.digest(read(binding['path']))
        whole.proofs_read(template, budget)
        budget.remaining()
        save(root/'capture-intent.json', dict(config_sha256=rpc.digest(rpc.canonical(config))))
        plan = Path(config['capture']['plan_path'])
        save(plan, template)
        whole.capture(plan, rpc.digest(read(plan)), Path(config['capture']['output']))
        config, original, budget = load(path, expected)
        value = observe(config, original)
        require(value['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE', 'CAPTURE_RPC_CAPTURE_UNKNOWN')
        save(root/'capture-result.json', value)
        return value


def local_identity(config, identity):
    require(set(identity) == {'machine_id', 'boot_id', 'role', 'generation', 'config_sha256'} and
            all(identity[name] == config['source'][name] for name in ('machine_id', 'boot_id', 'role')) and
            identity['generation'] == config['generation'], 'CAPTURE_RPC_HOST_IDENTITY')


def qualify(path, expected, identity):
    config, template, budget = load(path, expected)
    require(config['mode'] == 'host', 'CAPTURE_RPC_HOST_ONLY')
    local_identity(config, identity)
    require(shutil.disk_usage(config['root']).free >= 64*rpc.LIMIT, 'CAPTURE_RPC_DISK_RESERVE')
    return dict(result='LOCAL_RUNTIME_QUALIFIED', identity=identity, bindings_sha256=expected, unresolved=[])


def authorize(path, expected, payload):
    config, template, budget = load(path, expected)
    require(config['mode'] == 'host' and set(payload) == {'identity', 'request'}, 'CAPTURE_RPC_AUTH_FIELDS')
    identity, request = payload['identity'], payload['request']
    local_identity(config, identity)
    require(request['purpose'] == rpc.PURPOSE and request['controller'] == config['target']['machine_id'] and
            request['target'] == identity['machine_id'] and request['boot_id'] == identity['boot_id'] and
            request['generation'] == identity['generation'] and request['config_sha256'] == identity['config_sha256'] and
            (request['action'] == 'capture' and request['payload'] is None or
             request['action'] == 'reconcile' and rpc.hex_value(request['payload']) or
             request['action'] == 'observe' and request['payload'] == dict(name='capture-state', value=None)),
            'CAPTURE_RPC_AUTH_SCOPE')
    return dict(result='AUTHORIZED', identity=identity, request_sha256=rpc.digest(rpc.canonical(request)),
                admission_sha256=expected)


def bindings(path, expected):
    config, template, budget = load(path, expected)
    require(config['mode'] == 'host', 'CAPTURE_RPC_HOST_ONLY')
    base = [config['python']['path'], '-I', '-B', str(Path(__file__).resolve()),
            '--plan', str(path), '--plan-sha256', expected]
    pins = [config['python'], delivery.pin(__file__), delivery.pin(path), *config['dependencies']]
    def profile(action, mutating=False, terminal=()):
        return dict(argv=[*base, action], pins=pins, timeout=60, mutating=mutating, terminal_results=list(terminal))
    return dict(qualification=profile('qualify'), authorization=profile('authorize'),
        actions={'capture': profile('capture', True, ('WHOLE_STATE_VERIFIED_INACTIVE',))},
        reconciliations={'capture': profile('reconcile', terminal=('PROVEN_COMPLETED',))},
        observations={'capture-state': profile('observe', terminal=('NOT_STARTED', 'UNKNOWN_RETAINED_NO_REPLAY',
                                                                   'WHOLE_STATE_VERIFIED_INACTIVE'))})


def reconcile(path, expected, payload):
    config, template, budget = load(path, expected)
    authorize(path, expected, payload)
    identity, request = payload['identity'], payload['request']
    require(request['action'] == 'capture' and request['payload'] is None, 'CAPTURE_RPC_RECONCILIATION_SCOPE')
    with locked(Path(config['root'])):
        value = observe(config, template)
        require(value['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE', 'CAPTURE_RPC_RECONCILIATION_NOT_PROVEN')
        evidence = dict(intent=json.loads(read(Path(config['root'])/'capture-intent.json')), value=value)
    return dict(result='PROVEN_COMPLETED', identity=identity, request_sha256=rpc.digest(rpc.canonical(request)),
                observed_at=time.time(), evidence_sha256=rpc.digest(rpc.canonical(evidence)), value=value)


def validate_request(peer, config, envelope):
    request = rpc.verified(envelope, peer.key.public_key().public_bytes_raw().hex())
    require(request['action'] == 'capture' and request['payload'] is None and request['purpose'] == rpc.PURPOSE and
            request['target'] == peer.config['target'] and request['controller'] == peer.config['controller'] and
            request['boot_id'] == config['source']['boot_id'] and request['generation'] == config['generation'] and
            request['config_sha256'] == peer.config['config_sha256'], 'CAPTURE_RPC_REQUEST_CHANGED')
    return request


def validate_reconciliation(peer, request, body):
    value = body.get('reconciliation')
    if value is None:
        return
    require(type(value) is dict and set(value) == {'request', 'proof'}, 'CAPTURE_RPC_RECONCILIATION_FIELDS')
    fresh = rpc.verified(value['request'], peer.key.public_key().public_bytes_raw().hex())
    proof = value['proof']
    require(fresh['action'] == 'reconcile' and fresh['payload'] == request['id'] and fresh['id'] != request['id'] and
            all(fresh[name] == request[name] for name in ('purpose', 'target', 'controller', 'boot_id', 'generation', 'config_sha256')) and
            proof['result'] == 'PROVEN_COMPLETED' and proof['identity'] == body['identity'] and
            proof['request_sha256'] == rpc.digest(rpc.canonical(request)) and proof['value'] == body['result'] and
            rpc.hex_value(proof['evidence_sha256']) and
            fresh['issued_at']-5 <= proof['observed_at'] <= fresh['deadline'], 'CAPTURE_RPC_RECONCILIATION_PROOF')


def peer_for(config):
    require(config['mode'] == 'client', 'CAPTURE_RPC_CLIENT_ONLY')
    peer = Peer(peer_load(config['peer']['path'], config['peer']['sha256']))
    require(peer.config['target'] == config['source']['machine_id'] and peer.config['role'] == 'RU' and
            peer.config['controller'] == config['target']['machine_id'] and
            peer.config['generation'] == config['generation'], 'CAPTURE_RPC_PEER_BINDING')
    return peer


def preflight(path, expected):
    config, template, budget = load(path, expected)
    peer = peer_for(config)
    state = peer.call('status', None, config['source']['boot_id'])['body']['result']
    require(state['unresolved'] == 0 and state['pending'] is None, 'CAPTURE_RPC_PREFLIGHT_OWNER')
    value = peer.call('observe', dict(name='capture-state', value=None), config['source']['boot_id'])['body']['result']
    require(value == result(config, 'NOT_STARTED') and
            not any((Path(config['root'])/name).exists() for name in ('request.json', 'response.json')),
            'CAPTURE_RPC_PREFLIGHT_NOT_FRESH')
    budget.remaining()
    return value


def remote(path, expected, *, readonly=False):
    config, template, budget = load(path, expected)
    peer = peer_for(config)
    root = Path(config['root'])
    with locked(root):
        request_path, response_path = root/'request.json', root/'response.json'
        if readonly:
            value = peer.call('observe', dict(name='capture-state', value=None), config['source']['boot_id'])['body']['result']
            if value['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE':
                require(request_path.exists(), 'CAPTURE_RPC_UNOWNED_REMOTE_CAPTURE')
                request = validate_request(peer, config, json.loads(read(request_path)))
                recorded = peer.call('result', request['id'], config['source']['boot_id'])['body']['result']
                if recorded['state'] != 'COMPLETED':
                    return result(config, 'UNKNOWN_RETAINED_NO_REPLAY')
        else:
            if request_path.exists():
                envelope = json.loads(read(request_path))
            else:
                require(not response_path.exists(), 'CAPTURE_RPC_ORPHAN_RESPONSE')
                envelope = peer.request('capture', None, config['source']['boot_id'])
                save(request_path, envelope)
                peer.exchange(envelope)
            request = validate_request(peer, config, envelope)
            if response_path.exists():
                answer = json.loads(read(response_path))
            else:
                observed = peer.call('result', request['id'], config['source']['boot_id'])['body']['result']
                require(observed['replay_permitted'] is False and
                        observed['original_sha256'] == rpc.digest(rpc.canonical(request)), 'CAPTURE_RPC_UNKNOWN_NO_REPLAY')
                if observed['state'] != 'COMPLETED':
                    current = peer.call('observe', dict(name='capture-state', value=None), config['source']['boot_id'])['body']['result']
                    require(current['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE', 'CAPTURE_RPC_RECONCILIATION_NOT_PROVEN')
                    settled = peer.call('reconcile', request['id'], config['source']['boot_id'])['body']['result']
                    require(settled['state'] == 'COMPLETED' and settled['replay_permitted'] is False,
                            'CAPTURE_RPC_RECONCILIATION_UNSETTLED')
                    peer.call('qualify', None, config['source']['boot_id'])
                    observed = peer.call('result', request['id'], config['source']['boot_id'])['body']['result']
                require(observed['state'] == 'COMPLETED', 'CAPTURE_RPC_UNKNOWN_NO_REPLAY')
                answer = observed['response']
            body = rpc.verified(answer, peer.config['receipt_public'])
            require(body['purpose'] == rpc.PURPOSE and body['request_id'] == request['id'] and
                    body['request_sha256'] == rpc.digest(rpc.canonical(request)) and
                    body['identity'] == dict(config['source'], generation=config['generation'],
                                             config_sha256=peer.config['config_sha256']), 'CAPTURE_RPC_SIGNED_RESPONSE')
            validate_reconciliation(peer, request, body)
            value = body['result']
        require(type(value) is dict and all(value.get(name) == item for name, item in
                result(config, value.get('result')).items()), 'CAPTURE_RPC_RESPONSE_SCOPE')
        require(value['result'] in ('WHOLE_STATE_VERIFIED_INACTIVE', 'NOT_STARTED', 'UNKNOWN_RETAINED_NO_REPLAY'),
                'CAPTURE_RPC_RESPONSE_STATE')
        if value['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE':
            unused_path, checksum = bound_plan(config, template)
            require(value['capture_plan_sha256'] == checksum and rpc.hex_value(value['capture_sha256']),
                    'CAPTURE_RPC_REMOTE_CAPTURE_BINDING')
        if not readonly and not response_path.exists():
            save(response_path, answer)
        budget.remaining()
        return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('action', choices=('capture', 'observe', 'qualify', 'authorize', 'reconcile', 'preflight', 'run', 'status'))
    args = parser.parse_args()
    if args.action == 'preflight':
        value = preflight(args.plan, args.plan_sha256)
    elif args.action in ('run', 'status'):
        value = remote(args.plan, args.plan_sha256, readonly=args.action == 'status')
    else:
        payload = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
        if args.action == 'observe':
            require(payload is None, 'CAPTURE_RPC_OBSERVATION_PAYLOAD')
            config, template, budget = load(args.plan, args.plan_sha256)
            require(config['mode'] == 'host', 'CAPTURE_RPC_HOST_ONLY')
            value = observe(config, template)
        else:
            value = globals()[args.action](args.plan, args.plan_sha256, payload)
    sys.stdout.buffer.write(rpc.canonical(value))


if __name__ == '__main__':
    main()
