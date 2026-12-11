"""NL1-only issuer and non-retrying orchestration of physical successor receivers."""
import argparse
import base64
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

SOURCES = ('control/capture_gate.py', 'control/capture_receiver.py', 'control/capture_mailbox.py',
           'scripts/mesh_http_retirement.py', 'scripts/mesh_whole_state.py', 'scripts/mesh_state_projection.py',
           'scripts/mesh_successor_receiver.py', 'scripts/mesh_successor_host.py',
           'control/mesh_host_rpc.py', 'scripts/mesh_host_rpc.py', 'scripts/mesh_rpc_outbound.py',
           'scripts/mesh_runtime_history.py', 'scripts/mesh_successor_maintenance.py')


def bootstrap():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    arguments, unused = parser.parse_known_args()
    raw = arguments.plan.read_bytes()
    if hashlib.sha256(raw).hexdigest() != arguments.plan_sha256:
        raise ValueError('DISTRIBUTED_BOOTSTRAP_PLAN')
    plan = json.loads(raw)
    root = Path(__file__).resolve().parents[1]
    if {item['path'] for item in plan['dependencies']} != {str(root/name) for name in SOURCES}:
        raise ValueError('DISTRIBUTED_BOOTSTRAP_DEPENDENCIES')
    pins = [dict(path=str(arguments.plan), sha256=arguments.plan_sha256), plan['python'],
            dict(path=str(Path(__file__).resolve()), sha256=plan['source_sha256']), *plan['dependencies']]
    for binding in pins:
        path = Path(binding['path'])
        if not path.is_absolute() or path != path.resolve():
            raise ValueError('DISTRIBUTED_BOOTSTRAP_PATH')
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError('DISTRIBUTED_BOOTSTRAP_PARENT')
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_nlink != 1:
            raise ValueError('DISTRIBUTED_BOOTSTRAP_OWNER')
        if info.st_size > 64*1024*1024 or hashlib.sha256(path.read_bytes()).hexdigest() != binding['sha256']:
            raise ValueError('DISTRIBUTED_BOOTSTRAP_PIN')
    if any((root/name/'__init__.py').exists() or (root/name/'__init__.py').is_symlink() for name in ('control', 'scripts')):
        raise ValueError('DISTRIBUTED_BOOTSTRAP_INITIALIZER')


if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    if '--help' not in sys.argv:
        bootstrap()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptography.hazmat.primitives import serialization
from control import mesh_host_rpc as rpc
from scripts import mesh_successor_receiver as receiver
from scripts import mesh_successor_host as host
from scripts import mesh_successor_maintenance as maintenance
from scripts.mesh_host_rpc import Peer, load as peer_load
from scripts.mesh_http_retirement import read, require, save

SCHEMA = 'fc-mesh-successor-distributed-v2'
ROLES = ('RU', 'NL1', 'NL2')


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [receiver.pin(root/name) for name in SOURCES]


def route_read(route, endpoint):
    require(set(route) == {'host', 'port', 'user', 'identity', 'known_hosts', 'command'} and
            str(ipaddress.IPv4Address(route['host'])) == route['host'] and route['port'] == 22 and
            route['user'] == 'root' and route['command'] == endpoint['kind'].replace('awg-register', 'register'),
            'DISTRIBUTED_NATIVE_ROUTE')
    receiver.pinned(route['known_hosts'])
    private = serialization.load_ssh_private_key(receiver.pinned(route['identity']), password=None)
    public = private.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
    fingerprint = 'SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(public.split()[1])).digest()).decode().rstrip('=')
    require(fingerprint == endpoint['key']['fingerprint'], 'DISTRIBUTED_NATIVE_KEY_IDENTITY')


def load(path, expected):
    require(os.geteuid() == 0 and rpc.digest(read(path)) == expected, 'DISTRIBUTED_PLAN_PIN')
    plan = receiver.parsed(path)
    fields = {'schema', 'root', 'source_sha256', 'dependencies', 'python', 'machine_id',
                         'generation', 'operation', 'manifest_sha256', 'authority_key', 'authority_public',
                         'hosts', 'endpoints'}
    require(set(plan) in (fields, fields | {'maintenance'}), 'DISTRIBUTED_PLAN_FIELDS')
    require(plan['schema'] == SCHEMA and plan['source_sha256'] == receiver.pin(__file__)['sha256'] and
            plan['dependencies'] == dependencies() and plan['machine_id'] == receiver.MACHINE.read_text().strip() and
            type(plan['generation']) is int and plan['generation'] > 0 and
            re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and rpc.hex_value(plan['manifest_sha256']),
            'DISTRIBUTED_LOCAL_AUTHORITY')
    receiver.directory(plan['root'])
    receiver.pinned(plan['python'])
    require(plan['python']['path'] == str(Path(sys.executable).resolve()) and
            set(plan['hosts']) == set(ROLES) and set(plan['endpoints']) == {'RU', 'NL1', 'NL2', 'chat'},
            'DISTRIBUTED_PARTICIPANTS')
    require(rpc.hex_value(plan['authority_public']), 'DISTRIBUTED_RECEIPT_IDENTITY')
    identities, hosts, peers = set(), {}, {}
    for role, binding in plan['hosts'].items():
        require(set(binding) == {'configuration', 'peer', 'observe', 'closed', 'activate'}, 'DISTRIBUTED_HOST_BINDING')
        require(all(re.fullmatch('[a-z][a-z-]{1,39}', binding[name]) for name in ('observe', 'closed', 'activate')),
                'DISTRIBUTED_ACTION_BINDING')
        local = json.loads(receiver.pinned(binding['configuration']))
        require(local['schema'] == host.SCHEMA and local['role'] == role and
                local['source_sha256'] == receiver.pin(host.__file__)['sha256'] and
                local['operation'] == plan['operation'] and local['manifest_sha256'] == plan['manifest_sha256'] and
                local['authority'] == dict(machine_id=plan['machine_id'], generation=plan['generation'],
                                           public=plan['authority_public']) and
                set(local['endpoints']) == host.ROLES[role], 'DISTRIBUTED_HOST_CONTRACT')
        peer = Peer(peer_load(binding['peer']['path'], binding['peer']['sha256']))
        require(peer.config['target'] == local['machine_id'] and peer.config['role'] == role and
                peer.config['controller'] == plan['machine_id'] and peer.config['generation'] == plan['generation'],
                'DISTRIBUTED_PEER_BINDING')
        identities.add(local['machine_id'])
        for name, endpoint in local['endpoints'].items():
            route = plan['endpoints'][name]
            require(set(route) == {'entrypoint', 'route'} and route['entrypoint'] == endpoint['entrypoint'],
                    'DISTRIBUTED_ENDPOINT_BINDING')
            route_read(route['route'], endpoint)
        hosts[role], peers[role] = local, peer
    require(len(identities) == 3 and hosts['NL1']['machine_id'] == plan['machine_id'], 'DISTRIBUTED_INDEPENDENT_HOSTS')
    if 'maintenance' in plan:
        require(set(plan['maintenance']) == {'NL1', 'NL2'}, 'DISTRIBUTED_MAINTENANCE_HOSTS')
        for role, binding in plan['maintenance'].items():
            require(set(binding) == {'policy', 'source_sha256', 'route'} and rpc.hex_value(binding['source_sha256']),
                    'DISTRIBUTED_MAINTENANCE_BINDING')
            policy = json.loads(receiver.pinned(binding['policy']))
            require(policy['schema'] == maintenance.SCHEMA and
                    policy['source_sha256'] == receiver.pin(maintenance.__file__)['sha256'] and
                    policy['host']['sha256'] == plan['hosts'][role]['configuration']['sha256'],
                    'DISTRIBUTED_MAINTENANCE_POLICY')
            route = binding['route']
            require(set(route) == {'key', 'known_hosts', 'target'} and
                    route['target'] == 'root@'+plan['endpoints'][role]['route']['host'], 'DISTRIBUTED_MAINTENANCE_ROUTE')
            receiver.pinned(route['key'])
            receiver.pinned(route['known_hosts'])
    return plan, hosts, peers


def maintenance_request(path, expected, role, request, cycle_path):
    plan, hosts, peers = load(path, expected)
    require(role in ('NL1', 'NL2') and role in plan.get('maintenance', {}), 'DISTRIBUTED_MAINTENANCE_REQUIRED')
    binding = plan['maintenance'][role]
    maintenance.request_read(request, dict(source_sha256=binding['source_sha256']))
    root = Path(plan['root'])
    active = receiver.parsed(root/'active.json')
    require(active == receiver.parsed(root/'activation-intent.json'), 'DISTRIBUTED_MAINTENANCE_ACTIVE_CHANGED')
    runtime, admission = active['runtime'], active['admission']
    runtime_plan = json.loads(receiver.pinned(runtime))
    config = json.loads(receiver.pinned(runtime_plan['pinnedconfigs']['normal_target']))
    activation = receiver.parsed(Path(config['root'])/'activation.json')
    permit, config = receiver.authority_read(Path(runtime['path']), runtime['sha256'],
        Path(admission['path']), admission['sha256'], admitted_at=activation['admitted_at'])
    require(config['successor_receiver'] == dict(script=receiver.pin(__file__), plan=dict(path=str(path), sha256=expected)) and
            activation['admission_sha256'] == admission['sha256'] and activation['effect_id'] == permit['effect_id'] and
            activation['plan_sha256'] == runtime['sha256'], 'DISTRIBUTED_MAINTENANCE_RUNTIME')
    cycle_path = Path(cycle_path)
    require(cycle_path == Path(config['root'])/'records/cycles'/request['operation_id']/'intent.json',
            'DISTRIBUTED_MAINTENANCE_CYCLE_PATH')
    raw = read(cycle_path)
    cycle = json.loads(raw, object_pairs_hook=rpc.unique)
    require(cycle['operation_id'] == request['operation_id'] and cycle['effect_id'] == permit['effect_id'] and
            cycle['transfer_operation'] == plan['operation'] and cycle['admission_sha256'] == admission['sha256'] and
            cycle['at'] == cycle['created_at'] <= time.time() and
            cycle['expires_at'] == cycle['created_at']+config.get('cycle_seconds', 600), 'DISTRIBUTED_MAINTENANCE_CYCLE')
    policy = json.loads(receiver.pinned(binding['policy']))
    require(policy['cycle_seconds'] == config.get('cycle_seconds', 600), 'DISTRIBUTED_MAINTENANCE_DEADLINE')
    budget = maintenance.Budget(cycle['expires_at']+(120 if request['action'] in maintenance.READ_ACTIONS else 0))
    budget.remaining()
    certificate = rpc.verified(active['certificates'][role], plan['authority_public'])
    fields = ('target', 'role', 'host_plan_sha256', 'generation', 'operation', 'manifest_sha256', 'effect_id',
              'admission_sha256', 'runtime_plan_sha256', 'snapshot')
    require(certificate['target'] == hosts[role]['machine_id'] and certificate['role'] == role and
            certificate['host_plan_sha256'] == plan['hosts'][role]['configuration']['sha256'] and
            certificate['generation'] == plan['generation'] and certificate['operation'] == plan['operation'] and
            certificate['manifest_sha256'] == plan['manifest_sha256'] and certificate['effect_id'] == permit['effect_id'] and
            certificate['admission_sha256'] == admission['sha256'] and certificate['runtime_plan_sha256'] == runtime['sha256'] and
            certificate['snapshot'] == permit['snapshot'], 'DISTRIBUTED_MAINTENANCE_CERTIFICATE')
    key = rpc.Ed25519PrivateKey.from_private_bytes(rpc.private(plan['authority_key']).read_bytes())
    require(key.public_key().public_bytes_raw().hex() == plan['authority_public'], 'DISTRIBUTED_MAINTENANCE_SIGNER')
    value = dict(purpose=maintenance.PURPOSE, **{name: certificate[name] for name in fields},
        request_sha256=rpc.digest(rpc.canonical(request)), cycle=dict(operation_id=request['operation_id'],
            created_at=cycle['created_at'], expires_at=cycle['expires_at'], intent_sha256=rpc.digest(raw)))
    envelope = dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=request, authorization=rpc.signed(value, key))
    return binding, envelope, budget


def renewal(path, expected, value):
    require(set(value) == {'role', 'request', 'cycle'}, 'DISTRIBUTED_MAINTENANCE_ARGUMENTS')
    binding, envelope, budget = maintenance_request(path, expected, value['role'], value['request'], value['cycle'])
    route = binding['route']
    arguments = ['/usr/bin/ssh', '-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
        '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=2',
        '-i', route['key']['path'], '-o', 'IdentitiesOnly=yes', '-o', 'UserKnownHostsFile='+route['known_hosts']['path'],
        route['target'], 'restricted-sync']
    raw, code = maintenance.child(arguments, rpc.canonical(envelope), budget)
    response = rpc.document(raw)
    request = value['request']
    require(set(response) == {'schema', 'role', 'operation_id', 'action', 'source_sha256', 'result', 'payload'} and
            response['schema'] == 1 and response['role'] == 'NL' and
            all(response[name] == request[name] for name in ('operation_id', 'action')) and
            response['source_sha256'] == binding['source_sha256'], 'DISTRIBUTED_MAINTENANCE_RESPONSE')
    require(code == 0 and response['result'] == 'PASS', 'DISTRIBUTED_MAINTENANCE_UNKNOWN_READBACK_REQUIRED')
    return response['payload']


def observations(plan, peers, *, closed=False):
    results = {}
    for role in ROLES:
        peer, binding = peers[role], plan['hosts'][role]
        status = peer.call('status', None, None)['body']
        require(status['result']['unresolved'] == 0, 'DISTRIBUTED_RPC_UNRESOLVED')
        boot = status['identity']['boot_id']
        started = time.monotonic()
        body = peer.call('observe', dict(name=binding['closed' if closed else 'observe'], value=None), boot)['body']
        value = body['result']
        require(time.monotonic()-started <= 10 and value['machine_id'] == peer.config['target'] and
                value['role'] == role and value['boot_id'] == body['identity']['boot_id'] == boot and
                value['source_sha256'] == receiver.pin(host.__file__)['sha256'] and
                value['plan_sha256'] == binding['configuration']['sha256'] and value['boot_qualified'] is True and
                type(value['old_closed']) is bool and (not closed or value['old_closed']) and
                all(rpc.hex_value(value[name]) for name in ('endpoints_sha256', 'fences_sha256')) and
                value['result'] in ('INACTIVE', 'ACTIVE'), 'DISTRIBUTED_FRESH_LOCAL_OBSERVATION')
        results[role] = value
    return results


def state(plan, expected, values):
    root = Path(plan['root'])
    endpoints = rpc.digest(rpc.canonical({role: value['endpoints_sha256'] for role, value in values.items()}))
    result = dict(source_sha256=plan['source_sha256'], plan_sha256=expected, endpoints_sha256=endpoints)
    intent = root/'activation-intent.json'
    if not intent.exists():
        require(all(value['result'] == 'INACTIVE' and value['certificate'] is None for value in values.values()),
                'DISTRIBUTED_UNEXPECTED_ACTIVE')
        return dict(result, result='INACTIVE')
    saved = receiver.parsed(intent)
    require(set(saved) == {'plan_sha256', 'endpoints_sha256', 'certificates', 'runtime', 'admission'} and
            saved['plan_sha256'] == expected and saved['endpoints_sha256'] == endpoints and
            set(saved['certificates']) == set(ROLES), 'DISTRIBUTED_INTENT_CHANGED')
    certificates = []
    for role, value in values.items():
        require(value['result'] == 'ACTIVE' and value['old_closed'] and
                value['certificate'] == saved['certificates'][role], 'DISTRIBUTED_ACTIVATION_UNKNOWN_NO_REPLAY')
        certificate = rpc.verified(value['certificate'], plan['authority_public'])
        require(certificate['contract_sha256'] == expected and certificate['operation'] == plan['operation'] and
                certificate['manifest_sha256'] == plan['manifest_sha256'] and certificate['target'] == value['machine_id'] and
                certificate['role'] == role and certificate['host_plan_sha256'] == value['plan_sha256'] and
                certificate['generation'] == plan['generation'] and certificate['issuer'] == plan['machine_id'] and
                certificate['boot_fences_sha256'] == value['fences_sha256'], 'DISTRIBUTED_ACTIVE_BINDING')
        certificates.append(certificate)
    common = {name: certificates[0][name] for name in ('effect_id', 'admission_sha256', 'runtime_plan_sha256', 'snapshot')}
    require(all(all(value[name] == binding for name, binding in common.items()) for value in certificates),
            'DISTRIBUTED_ACTIVE_GENERATIONS_DISAGREE')
    if (root/'active.json').exists():
        require(receiver.parsed(root/'active.json') == saved, 'DISTRIBUTED_ACTIVE_CHANGED')
    return dict(result, result='ACTIVE', **common)


def prepare(path, expected):
    plan, hosts, peers = load(path, expected)
    root = Path(plan['root'])
    require(not (root/'controller.lock').exists(), 'DISTRIBUTED_PREPARE_NO_REPLAY')
    value = state(plan, expected, observations(plan, peers))
    require(value['result'] == 'INACTIVE', 'DISTRIBUTED_PREPARE_INACTIVE_ONLY')
    save(root/'controller.lock', dict(plan_sha256=expected))
    save(root/'prepared.json', value)
    return value


def observe(path, expected):
    plan, hosts, peers = load(path, expected)
    with receiver.controller(Path(plan['root']), expected, exclusive=False):
        value = state(plan, expected, observations(plan, peers))
        saved = receiver.parsed(Path(plan['root'])/'prepared.json')
        require(all(saved[name] == value[name] for name in ('source_sha256', 'plan_sha256', 'endpoints_sha256')),
                'DISTRIBUTED_PREPARED_CHANGED')
        return value


def activate(path, expected, runtime_path, runtime_pin, admission_path, admission_pin):
    plan, hosts, peers = load(path, expected)
    root = Path(plan['root'])
    with receiver.controller(root, expected, exclusive=True):
        require(not (root/'activation-intent.json').exists(), 'DISTRIBUTED_ACTIVATION_UNKNOWN_NO_REPLAY')
        permit, config = receiver.authority_read(runtime_path, runtime_pin, admission_path, admission_pin, admitted_at=time.time())
        require(config['successor_receiver'] == dict(script=receiver.pin(__file__), plan=dict(path=str(path), sha256=expected)) and
                permit['operation'] == plan['operation'] and permit['manifest_sha256'] == plan['manifest_sha256'],
                'DISTRIBUTED_RUNTIME_CONTRACT')
        receiver.runtime_routes(plan, config)
        current = observations(plan, peers, closed=True)
        ready = state(plan, expected, current)
        require(ready == receiver.parsed(root/'prepared.json') and ready['result'] == 'INACTIVE',
                'DISTRIBUTED_PREPARED_CHANGED')
        key = rpc.Ed25519PrivateKey.from_private_bytes(rpc.private(plan['authority_key']).read_bytes())
        require(key.public_key().public_bytes_raw().hex() == plan['authority_public'], 'DISTRIBUTED_ISSUER_KEY')
        issued = int(time.time())
        expires = min(issued+300, permit['expires_at'])
        require(expires-issued >= 30, 'DISTRIBUTED_ADMISSION_WINDOW')
        certificates = {role: rpc.signed(dict(purpose=host.ADMISSION, issuer=plan['machine_id'], generation=plan['generation'],
            target=hosts[role]['machine_id'], role=role, host_plan_sha256=plan['hosts'][role]['configuration']['sha256'],
            contract_sha256=expected, operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
            effect_id=permit['effect_id'], admission_sha256=admission_pin, runtime_plan_sha256=runtime_pin,
            snapshot=permit['snapshot'], issued_at=issued, expires_at=expires,
            boot_fences_sha256=current[role]['fences_sha256']), key) for role in ROLES}
        intent = dict(plan_sha256=expected, endpoints_sha256=ready['endpoints_sha256'], certificates=certificates,
                      runtime=dict(path=str(runtime_path), sha256=runtime_pin),
                      admission=dict(path=str(admission_path), sha256=admission_pin))
        save(root/'activation-intent.json', intent)
        for role in ROLES:
            save(root/('attempt-'+role+'.json'), dict(certificate_sha256=rpc.digest(rpc.canonical(certificates[role]))))
            peers[role].call(plan['hosts'][role]['activate'], certificates[role], current[role]['boot_id'])
        value = state(plan, expected, observations(plan, peers, closed=True))
        save(root/'active.json', intent)
        return value


def recover(path, expected):
    plan, hosts, peers = load(path, expected)
    root = Path(plan['root'])
    with receiver.controller(root, expected, exclusive=True):
        intent = receiver.parsed(root/'activation-intent.json')
        require(set(intent) == {'plan_sha256', 'endpoints_sha256', 'certificates', 'runtime', 'admission'} and
                intent['plan_sha256'] == expected and set(intent['certificates']) == set(ROLES),
                'DISTRIBUTED_INTENT_CHANGED')
        for role, peer in peers.items():
            status = peer.call('status', None, None)['body']
            if status['result']['unresolved']:
                pending = status['result'].get('pending')
                require(rpc.hex_value(pending), 'DISTRIBUTED_RPC_UNRESOLVED')
                boot = status['identity']['boot_id']
                current = peer.call('observe', dict(name=plan['hosts'][role]['closed'], value=None), boot)['body']['result']
                require(current['result'] == 'ACTIVE' and current['boot_qualified'] and current['old_closed'] and
                        current['certificate'] == intent['certificates'][role], 'DISTRIBUTED_RECONCILIATION_NOT_PROVEN')
                settled = peer.call('reconcile', pending, boot)['body']['result']
                require(settled['state'] == 'COMPLETED' and settled['replay_permitted'] is False,
                        'DISTRIBUTED_RECONCILIATION_UNSETTLED')
                peer.call('qualify', None, boot)
        values = observations(plan, peers, closed=True)
        endpoints = rpc.digest(rpc.canonical({role: value['endpoints_sha256'] for role, value in values.items()}))
        require(endpoints == intent['endpoints_sha256'] and receiver.parsed(root/'prepared.json') == dict(
            source_sha256=plan['source_sha256'], plan_sha256=expected, endpoints_sha256=endpoints, result='INACTIVE'),
                'DISTRIBUTED_PREPARED_CHANGED')
        pending = []
        for role, value in values.items():
            if value['result'] == 'ACTIVE':
                require(value['certificate'] == intent['certificates'][role], 'DISTRIBUTED_RECOVERY_ACTIVE_CHANGED')
            else:
                require(value['certificate'] is None and not (root/('attempt-'+role+'.json')).exists(),
                        'DISTRIBUTED_RECOVERY_ATTEMPTED_UNKNOWN_NO_REPLAY')
                pending.append(role)
        if pending:
            runtime, admission = intent['runtime'], intent['admission']
            require(set(runtime) == set(admission) == {'path', 'sha256'}, 'DISTRIBUTED_RECOVERY_INPUT_BINDING')
            permit, config = receiver.authority_read(Path(runtime['path']), runtime['sha256'],
                Path(admission['path']), admission['sha256'], admitted_at=time.time())
            require(config['successor_receiver'] == dict(script=receiver.pin(__file__), plan=dict(path=str(path), sha256=expected)),
                    'DISTRIBUTED_RUNTIME_CONTRACT')
            receiver.runtime_routes(plan, config)
            for role in ROLES:
                certificate = rpc.verified(intent['certificates'][role], plan['authority_public'])
                require(certificate == dict(purpose=host.ADMISSION, issuer=plan['machine_id'], generation=plan['generation'],
                    target=hosts[role]['machine_id'], role=role, host_plan_sha256=plan['hosts'][role]['configuration']['sha256'],
                    contract_sha256=expected, operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
                    effect_id=permit['effect_id'], admission_sha256=admission['sha256'], runtime_plan_sha256=runtime['sha256'],
                    snapshot=permit['snapshot'], issued_at=certificate['issued_at'], expires_at=certificate['expires_at'],
                    boot_fences_sha256=values[role]['fences_sha256']), 'DISTRIBUTED_RECOVERY_CERTIFICATE_CHANGED')
                if role in pending:
                    require(certificate['issued_at'] <= time.time() < certificate['expires_at'] and
                            0 < certificate['expires_at']-certificate['issued_at'] <= 600,
                            'DISTRIBUTED_RECOVERY_GRANT_EXPIRED')
            for role in pending:
                certificate = intent['certificates'][role]
                save(root/('attempt-'+role+'.json'), dict(certificate_sha256=rpc.digest(rpc.canonical(certificate))))
                peers[role].call(plan['hosts'][role]['activate'], certificate, values[role]['boot_id'])
        value = state(plan, expected, observations(plan, peers, closed=True))
        if not (root/'active.json').exists():
            save(root/'active.json', intent)
        return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('action', choices=('prepare', 'observe', 'activate', 'recover', 'renewal'))
    parser.add_argument('--runtime-plan', type=Path)
    parser.add_argument('--runtime-plan-sha256')
    parser.add_argument('--admission', type=Path)
    parser.add_argument('--admission-sha256')
    arguments = parser.parse_args()
    extra = (arguments.runtime_plan, arguments.runtime_plan_sha256, arguments.admission, arguments.admission_sha256) \
        if arguments.action == 'activate' else ()
    if arguments.action == 'renewal':
        extra = (rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1)),)
    result = globals()[arguments.action](arguments.plan, arguments.plan_sha256, *extra)
    sys.stdout.buffer.write(rpc.canonical(result))


if __name__ == '__main__':
    main()
