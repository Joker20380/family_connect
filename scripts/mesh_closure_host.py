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
           'scripts/mesh_runtime_history.py', 'scripts/mesh_rpc_outbound.py')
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
from scripts.mesh_http_retirement import require, save, read


def pin(path):
    return dict(path=str(Path(path).resolve()), sha256=rpc.digest(Path(path).read_bytes()))


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [pin(root/name) for name in SOURCES]


def load(path, expected):
    raw = rpc.pinned(dict(path=str(path), sha256=expected))
    require(raw.endswith(b'\n'), 'CLOSURE_HOST_CONFIG_DOCUMENT')
    config = rpc.document(raw[:-1])
    require(os.geteuid() == 0 and set(config) == {'schema', 'root', 'participant', 'controller', 'generation',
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
    require(request['purpose'] == rpc.PURPOSE and request['controller'] == config['controller'] and request['target'] == value['machine_id'] and
            request['boot_id'] == value['boot_id'] and request['generation'] == value['generation'] and
            request['config_sha256'] == value['config_sha256'], 'CLOSURE_HOST_RPC_REQUEST_BINDING')
    if request['action'] == 'closure-step':
        checksum = request['payload']
    else:
        require(request['action'] == 'observe' and set(request['payload']) == {'name', 'value'} and
                request['payload']['name'] == 'closure-step-check', 'CLOSURE_HOST_RPC_ACTION')
        checksum = request['payload']['value']
    selected(config, plan, context, budget, checksum)
    return dict(result='AUTHORIZED', identity=value, request_sha256=rpc.digest(rpc.canonical(request)), admission_sha256=expected)


def bindings(path, expected):
    config, unused_plan, unused_context, unused_budget = load(path, expected)
    base = [config['python']['path'], '-I', '-B', str(Path(__file__).resolve()), '--config', str(path), '--sha256', expected]
    pins = [config['python'], pin(__file__), dict(path=str(path), sha256=expected), *config['dependencies']]
    def profile(action, mutating=False, results=()):
        return dict(argv=[*base, action], pins=pins, timeout=60, mutating=mutating, terminal_results=list(results))
    return dict(qualification=profile('qualify'), authorization=profile('authorize'),
                observations={'closure-step-check': profile('check', results=('CLOSURE_STEP_PREFLIGHT',))},
                actions={'closure-step': profile('execute', True, ('CLOSURE_STEP_EXECUTED',))})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('action', choices=('check', 'execute', 'qualify', 'authorize', 'bindings'))
    args = parser.parse_args()
    if args.action == 'bindings':
        value = bindings(args.config, args.sha256)
    else:
        payload = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
        value = globals()[args.action](args.config, args.sha256, payload)
    sys.stdout.buffer.write(rpc.canonical(value))


if __name__ == '__main__':
    main()
