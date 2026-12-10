"""Pinned host-local closure actions with durable non-replay boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time

SOURCES = ('control/capture_gate.py', 'control/capture_receiver.py', 'control/capture_mailbox.py',
           'control/capture_renewal.py', 'control/mesh_host_rpc.py', 'scripts/mesh_host_rpc.py',
           'scripts/mesh_closure_proof.py', 'scripts/mesh_closure_rpc.py', 'scripts/mesh_closure_step_rpc.py',
           'scripts/mesh_cohort_retirement.py', 'scripts/mesh_receiver_jobs.py',
           'scripts/mesh_receiver_retirement.py', 'scripts/mesh_receiver_entrypoint.py',
           'scripts/mesh_mailbox_entrypoint.py', 'scripts/mesh_sender_retirement.py',
           'scripts/mesh_ssh_retirement.py', 'scripts/mesh_static_close.py', 'scripts/mesh_whole_state.py',
           'scripts/mesh_state_projection.py', 'scripts/mesh_http_proof.py', 'scripts/mesh_http_retirement.py',
           'scripts/mesh_runtime_history.py', 'scripts/mesh_rpc_outbound.py',
           'messenger/__init__.py', 'messenger/membership.py')
SCHEMA = 'fc-mesh-closure-host-v1'


def bootstrap():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    args, unused = parser.parse_known_args()
    raw = args.config.read_bytes()
    if len(raw) > 1024*1024 or hashlib.sha256(raw).hexdigest() != args.sha256:
        raise ValueError('CLOSURE_HOST_BOOTSTRAP_CONFIG')
    config = json.loads(raw)
    root = Path(__file__).resolve().parents[1]
    if {item['path'] for item in config['dependencies']} != {str(root/name) for name in SOURCES}:
        raise ValueError('CLOSURE_HOST_BOOTSTRAP_DEPENDENCIES')
    for binding in [dict(path=str(args.config), sha256=args.sha256), config['python'],
                    dict(path=str(Path(__file__).resolve()), sha256=config['source_sha256']), *config['dependencies']]:
        path = Path(binding['path'])
        if not path.is_absolute() or path != path.resolve():
            raise ValueError('CLOSURE_HOST_BOOTSTRAP_PATH')
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError('CLOSURE_HOST_BOOTSTRAP_PARENT')
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_nlink != 1 or
                info.st_size > 64*1024*1024 or hashlib.sha256(path.read_bytes()).hexdigest() != binding['sha256']):
            raise ValueError('CLOSURE_HOST_BOOTSTRAP_PIN')
    if any((root/name/'__init__.py').exists() or (root/name/'__init__.py').is_symlink() for name in ('scripts', 'control')):
        raise ValueError('CLOSURE_HOST_BOOTSTRAP_INITIALIZER')


if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    if '--help' not in sys.argv:
        bootstrap()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import mesh_host_rpc as rpc
from scripts import mesh_closure_proof as closure
from scripts.mesh_closure_step_rpc import SCHEMA as STEP_SCHEMA, validate as validate_result
from scripts.mesh_closure_rpc import ROLES
from scripts import mesh_closure_rpc as domain
from scripts.mesh_http_retirement import require, save, read


def pin(path):
    return dict(path=str(Path(path).resolve()), sha256=rpc.digest(Path(path).read_bytes()))


def proof_name(role):
    require(role in ROLES, 'CLOSURE_HOST_PROOF_ROLE')
    return 'closure-proof-'+{'NL1': 'nl-one', 'NL2': 'nl-two'}.get(role, role.lower())


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [pin(root/name) for name in SOURCES]


def load(path, expected):
    raw = rpc.pinned(dict(path=str(path), sha256=expected))
    require(raw.endswith(b'\n'), 'CLOSURE_HOST_CONFIG_DOCUMENT')
    config = rpc.document(raw[:-1])
    require(os.geteuid() == 0 and set(config)-{'proof_observers'} == {'schema', 'root', 'participant', 'controller', 'generation',
            'plan', 'python', 'source_sha256', 'dependencies'} and config['schema'] == SCHEMA,
            'CLOSURE_HOST_CONFIG_FIELDS')
    require(config['participant'] in ('RU', 'NL1', 'NL2') and rpc.hex_value(config['controller'], 32) and
            type(config['generation']) is int and config['generation'] > 0 and
            config['source_sha256'] == pin(__file__)['sha256'] and config['dependencies'] == dependencies() and
            config['python']['path'] == str(Path(sys.executable).resolve()), 'CLOSURE_HOST_SOURCE_BINDING')
    for binding in [config['python'], *config['dependencies']]:
        rpc.pinned(binding)
    root = closure.cohort.secure_directory(config['root'])
    binding = config['plan']
    require(set(binding) == {'path', 'sha256'}, 'CLOSURE_HOST_PLAN_BINDING')
    plan_path = Path(binding['path'])
    plan, context, budget = closure.config_read(plan_path.parent, binding['sha256'], plan_path=plan_path, step='finalize')
    require(context['participant'] == config['participant'] and 0 < len(context['sequence']) <= 64 and
            plan['participants'][config['participant']] == dict(machine_id=rpc.MACHINE.read_text().strip(),
                boot_id=rpc.BOOT.read_text().strip()), 'CLOSURE_HOST_LOCAL_IDENTITY')
    observers = config.get('proof_observers', {})
    require(type(observers) is dict and len(observers) <= 4, 'CLOSURE_HOST_PROOF_OBSERVERS')
    machines = {value['machine_id'] for value in plan['participants'].values()}
    for machine, roles in observers.items():
        require(rpc.hex_value(machine, 32) and machine in machines and machine != config['controller'] and
                type(roles) is list and 0 < len(roles) <= len(ROLES) and
                all(type(role) is str and role in ROLES and ROLES[role] == config['participant'] and
                    role in context['live'] for role in roles) and len(roles) == len(set(roles)),
                'CLOSURE_HOST_PROOF_OBSERVER_SCOPE')
    checksums = set()
    for item in context['sequence']:
        require(set(item) <= {'kind', 'action', 'root', 'plan_sha256', 'plan_path', 'runtime_contract'} and
                {'kind', 'action', 'root', 'plan_sha256'} <= set(item) and
                item['kind'] in closure.ALLOWED_STEPS and item['action'] in closure.ALLOWED_STEPS[item['kind']] and
                Path(item['root']) != root, 'CLOSURE_HOST_LOCAL_STEP')
        checksum = rpc.digest(rpc.canonical(item))
        require(checksum not in checksums, 'CLOSURE_HOST_DUPLICATE_STEP')
        checksums.add(checksum)
    return config, plan, context, budget


def selected(config, plan, context, budget, checksum):
    require(rpc.hex_value(checksum), 'CLOSURE_HOST_STEP_DIGEST')
    matches = [item for item in context['sequence'] if rpc.digest(rpc.canonical(item)) == checksum]
    require(len(matches) == 1, 'CLOSURE_HOST_STEP_ALLOWLIST')
    item = matches[0]
    with closure.component_runtime(item):
        child = closure.sequence_child_preflight(plan, context, item, budget)
    kind = item['kind']
    if kind == 'proof':
        role = child['steps']['closure']['role']
    elif kind in ('cohort', 'sender', 'static', 'http', 'mailbox'):
        role = {'sender': 'cohort', 'static': 'cohort', 'mailbox': 'chat'}.get(kind, kind)
    else:
        role = child.get('intent', child)['participant']
    require(ROLES.get(role) == config['participant'], 'CLOSURE_HOST_STEP_PARTICIPANT')
    return item, role


def result(plan, item, role, checksum, state, value=None):
    return dict(schema=STEP_SCHEMA, result=state, operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
                expires_at=plan['expires_at'], kind=item['kind'], action=item['action'], role=role,
                step_sha256=checksum, observed_at=time.time(), value=value)


def check(path, expected, checksum):
    config, plan, context, budget = load(path, expected)
    item, role = selected(config, plan, context, budget, checksum)
    return result(plan, item, role, checksum, 'CLOSURE_STEP_PREFLIGHT')


def proof_context(config, plan, context, role):
    require(role in ROLES and ROLES[role] == config['participant'] and
            role in context['live'], 'CLOSURE_HOST_PROOF_ROLE')
    producer = context['live'][role]
    if role == 'http':
        require(set(producer) in ({'root', 'plan_sha256', 'retirement_sha256'},
                {'root', 'plan_sha256', 'retirement_sha256', 'static_close'}) and
                producer['retirement_sha256'] == plan.get('retirement_sha256'),
                'CLOSURE_HOST_HTTP_LOCAL_BINDING')
        root = Path(producer['root'])
        items = [item for item in context['sequence'] if item['kind'] == 'http' and
                 item['root'] == str(root) and item['plan_sha256'] == producer['plan_sha256']]
        require({item['action'] for item in items} == {'retire', 'attest'},
                'CLOSURE_HOST_HTTP_ATTESTATION_REQUIRED')
        child = closure.sequence_child_preflight(plan, context, items[0], closure.http.Budget(plan['expires_at']))
        binding = dict(path=str(root/'proof.json'), sha256=None, schema='fc-mesh-http-retirement-proof-v1',
            source_sha256=pin(closure.http_proof.__file__)['sha256'],
            retirement_plan_sha256=producer['plan_sha256'], unit=child['unit'])
        return dict(schema=domain.SCHEMA, role=role, plan=plan, producer=producer, proof=binding)
    require(set(producer) == {'root', 'plan_sha256'}, 'CLOSURE_HOST_PROOF_LOCAL_BINDING')
    root = Path(producer['root'])
    child, selected_config, unused_budget = closure.config_read(root, producer['plan_sha256'])
    closure.shared(plan, child)
    require(selected_config['role'] == role and child['participants'][config['participant']] ==
            plan['participants'][config['participant']], 'CLOSURE_HOST_PROOF_PARTICIPANT')
    require(any(item['kind'] == 'proof' and item['action'] == 'attest' and
                item['root'] == str(root) and item['plan_sha256'] == producer['plan_sha256']
                for item in context['sequence']), 'CLOSURE_HOST_PROOF_ATTESTATION_REQUIRED')
    binding = dict(path=str(root/'proof.json'), sha256=None, schema='fc-mesh-retirement-closure-v1',
        source_sha256=selected_config['source_sha256'], fence_id=selected_config['fence_id'],
        effective_bindings_sha256=selected_config['effective_bindings_sha256'])
    return dict(schema=domain.SCHEMA, role=role, plan=plan, producer=producer, proof=binding)


def proof(path, expected, role, payload):
    require(payload is None, 'CLOSURE_HOST_PROOF_PAYLOAD')
    config, plan, context, budget = load(path, expected)
    observation = proof_context(config, plan, context, role)
    kind = 'http' if role == 'http' else 'proof'
    attestation = next(item for item in context['sequence'] if item['kind'] == kind and
        item['action'] == 'attest' and item['root'] == observation['producer']['root'] and
        item['plan_sha256'] == observation['producer']['plan_sha256'])
    checksum = rpc.digest(rpc.canonical(attestation))
    saved = closure.cohort.parsed(Path(config['root'])/(checksum+'-result.json'))
    intent = dict(config_sha256=expected, step_sha256=checksum, step=attestation)
    require(saved['intent'] == intent and
            closure.cohort.parsed(Path(config['root'])/(checksum+'-intent.json')) == intent,
            'CLOSURE_HOST_PROOF_OWNER')
    validate_result(plan, dict(attestation, role=role, step_sha256=checksum), saved['result'], 'CLOSURE_STEP_EXECUTED')
    raw = read(observation['proof']['path'])
    require(saved['result']['value'] == domain.sealed_proof(raw), 'CLOSURE_HOST_PROOF_RESULT_CHANGED')
    observation['proof']['sha256'] = rpc.digest(raw)
    value = domain.observe(observation, payload)
    budget.remaining()
    return value


def execute(path, expected, checksum):
    config, plan, context, budget = load(path, expected)
    item, role = selected(config, plan, context, budget, checksum)
    root = Path(config['root'])
    with closure.cohort.controller(root, expected):
        intent_path, receipt_path = root/(checksum+'-intent.json'), root/(checksum+'-result.json')
        intent = dict(config_sha256=expected, step_sha256=checksum, step=item)
        if intent_path.exists():
            require(closure.cohort.parsed(intent_path) == intent and receipt_path.exists(),
                    'CLOSURE_HOST_UNKNOWN_NO_REPLAY')
            saved = closure.cohort.parsed(receipt_path)
            require(saved['intent'] == intent, 'CLOSURE_HOST_RESULT_OWNER')
            return validate_result(plan, dict(item, role=role, step_sha256=checksum), saved['result'], 'CLOSURE_STEP_EXECUTED')
        require(not receipt_path.exists(), 'CLOSURE_HOST_ORPHAN_RESULT')
        for previous in context['sequence'][:context['sequence'].index(item)]:
            previous_sha = rpc.digest(rpc.canonical(previous))
            previous_intent = dict(config_sha256=expected, step_sha256=previous_sha, step=previous)
            require(closure.cohort.parsed(root/(previous_sha+'-result.json'))['intent'] == previous_intent,
                    'CLOSURE_HOST_PREDECESSOR_NOT_COMPLETED')
        budget.remaining()
        require(shutil.disk_usage(root).free >= 64*rpc.LIMIT, 'CLOSURE_HOST_DISK_RESERVE')
        save(intent_path, intent)
        value = closure.execute_step(plan, context, item, budget)
        answer = result(plan, item, role, checksum, 'CLOSURE_STEP_EXECUTED', value)
        budget.remaining()
        save(receipt_path, dict(intent=intent, result=answer))
        return answer


def identity(config, plan, value):
    participant = plan['participants'][config['participant']]
    require(type(value) is dict and set(value) == {'machine_id', 'boot_id', 'role', 'generation', 'config_sha256'} and
            all(value[name] == participant[name] for name in ('machine_id', 'boot_id')) and
            value['role'] == config['participant'] and value['generation'] == config['generation'] and
            rpc.hex_value(value['config_sha256']), 'CLOSURE_HOST_RPC_IDENTITY')


def qualify(path, expected, value):
    config, plan, context, budget = load(path, expected)
    identity(config, plan, value)
    for item in context['sequence']:
        checksum = rpc.digest(rpc.canonical(item))
        selected(config, plan, context, budget, checksum)
        root = Path(config['root'])
        require(not (root/(checksum+'-intent.json')).exists() or (root/(checksum+'-result.json')).exists(),
                'CLOSURE_HOST_UNRESOLVED_STEP')
    return dict(identity=value, result='LOCAL_RUNTIME_QUALIFIED', bindings_sha256=expected, unresolved=[])


def authorize(path, expected, payload):
    config, plan, context, budget = load(path, expected)
    require(set(payload) == {'identity', 'request'}, 'CLOSURE_HOST_RPC_AUTHORIZATION')
    value, request = payload['identity'], payload['request']
    identity(config, plan, value)
    require(request['purpose'] == rpc.PURPOSE and request['target'] == value['machine_id'] and
            request['boot_id'] == value['boot_id'] and request['generation'] == value['generation'] and
            request['config_sha256'] == value['config_sha256'], 'CLOSURE_HOST_RPC_REQUEST_BINDING')
    if request['controller'] != config['controller']:
        roles = config.get('proof_observers', {}).get(request['controller'], [])
        require(roles and request['action'] == 'observe' and type(request['payload']) is dict and
                set(request['payload']) == {'name', 'value'} and request['payload']['value'] is None and
                request['payload']['name'] in {proof_name(role) for role in roles},
                'CLOSURE_HOST_PROOF_OBSERVER_ONLY')
    readback = False
    if request['action'] == 'closure-step':
        checksum = request['payload']
    else:
        require(request['action'] == 'observe' and set(request['payload']) == {'name', 'value'},
                'CLOSURE_HOST_RPC_ACTION')
        if request['payload']['name'] == 'closure-step-check':
            checksum = request['payload']['value']
        else:
            names = {proof_name(role): role for role in ROLES
                     if ROLES[role] == config['participant'] and role in context['live']}
            require(request['payload']['name'] in names and request['payload']['value'] is None,
                    'CLOSURE_HOST_RPC_PROOF_SCOPE')
            proof_context(config, plan, context, names[request['payload']['name']])
            readback = True
    if not readback:
        selected(config, plan, context, budget, checksum)
    return dict(result='AUTHORIZED', identity=value, request_sha256=rpc.digest(rpc.canonical(request)), admission_sha256=expected)


def bindings(path, expected, *, observer=None):
    config, plan, context, unused_budget = load(path, expected)
    require(observer is None or observer in config.get('proof_observers', {}), 'CLOSURE_HOST_PROOF_OBSERVER_UNKNOWN')
    base = [config['python']['path'], '-I', '-B', str(Path(__file__).resolve()), '--config', str(path), '--sha256', expected]
    pins = [config['python'], pin(__file__), dict(path=str(path), sha256=expected), *config['dependencies']]
    def profile(action, mutating=False, results=(), role=None):
        return dict(argv=[*base, action, *([] if role is None else ['--role', role])],
                    pins=pins, timeout=60, mutating=mutating, terminal_results=list(results))
    observations = {} if observer is not None else {'closure-step-check': profile('check', results=('CLOSURE_STEP_PREFLIGHT',))}
    for role in ROLES:
        if (role in context['live'] and ROLES[role] == config['participant'] and
                (observer is None or role in config['proof_observers'][observer])):
            proof_context(config, plan, context, role)
            observations[proof_name(role)] = profile('proof', results=('LIVE_CLOSURE_OBSERVED',), role=role)
    return dict(qualification=profile('qualify'), authorization=profile('authorize'),
                observations=observations,
                actions={} if observer is not None else {'closure-step': profile('execute', True, ('CLOSURE_STEP_EXECUTED',))})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('action', choices=('check', 'execute', 'qualify', 'authorize', 'bindings', 'proof'))
    parser.add_argument('--role', choices=tuple(ROLES))
    args = parser.parse_args()
    require((args.action == 'proof') == (args.role is not None), 'CLOSURE_HOST_CLI_PROOF_SCOPE')
    if args.action == 'bindings':
        value = bindings(args.config, args.sha256)
    else:
        payload = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
        value = (proof(args.config, args.sha256, args.role, payload) if args.action == 'proof' else
                 globals()[args.action](args.config, args.sha256, payload))
    sys.stdout.buffer.write(rpc.canonical(value))


if __name__ == '__main__':
    main()
