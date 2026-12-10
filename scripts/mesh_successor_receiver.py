"""Disjoint native successor routes, inactive until the exact separate B/C permit."""
import argparse
import base64
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import stat
import sys
import time

DEPENDENCIES = ('control/capture_gate.py', 'control/capture_receiver.py', 'control/capture_mailbox.py',
                'scripts/mesh_http_retirement.py', 'scripts/mesh_whole_state.py', 'scripts/mesh_state_projection.py')


def bootstrap():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    arguments, unused = parser.parse_known_args()
    source = arguments.plan.read_bytes()
    if hashlib.sha256(source).hexdigest() != arguments.plan_sha256:
        raise ValueError('SUCCESSOR_BOOTSTRAP_PLAN_PIN')
    plan = json.loads(source)
    root = Path(__file__).resolve().parents[1]
    if {item['path'] for item in plan['dependencies']} != {str(root/name) for name in DEPENDENCIES}:
        raise ValueError('SUCCESSOR_BOOTSTRAP_DEPENDENCY_SET')
    for item in [dict(path=str(arguments.plan), sha256=arguments.plan_sha256), *plan['dependencies']]:
        path = Path(item['path'])
        if not path.is_absolute() or any(parent.is_symlink() for parent in (path, *path.parents)):
            raise ValueError('SUCCESSOR_BOOTSTRAP_PATH')
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_nlink != 1:
            raise ValueError('SUCCESSOR_BOOTSTRAP_OWNER')
        if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('SUCCESSOR_BOOTSTRAP_SOURCE_CHANGED')


if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    if '--help' not in sys.argv:
        bootstrap()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import capture_mailbox, capture_receiver
from control.capture_gate import Gate, initialize
from scripts.mesh_http_retirement import Budget, digest, read, require, save, sync_directory
from scripts.mesh_whole_state import RECEIVERS

SCHEMA = 'fc-mesh-successor-receivers-v1'
AUTHORITY = Path('/var/lib/fc-mesh-successor/authority/successor.json')
MACHINE = Path('/etc/machine-id')
BOOT = Path('/proc/sys/kernel/random/boot_id')
SNAPSHOT = ('capture_plan_sha256', 'capture_sha256', 'applied_sha256', 'configuration_sha256',
            'projection_sha256', 'runtime_sha256', 'machine_id')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def parsed(path):
    return json.loads(read(path), object_pairs_hook=capture_receiver.unique)


def pin(path):
    return dict(path=str(Path(path).resolve()), sha256=digest(read(Path(path).resolve(), limit=32*1024*1024)))


def directory(path):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve() and re.fullmatch('/[a-zA-Z0-9_./-]+', str(path)),
            'SUCCESSOR_RECEIVER_PATH')
    for parent in (path, *path.parents):
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
                'SUCCESSOR_RECEIVER_DIRECTORY')
    return path


def pinned(binding, limit=32*1024*1024):
    require(set(binding) == {'path', 'sha256'}, 'SUCCESSOR_FILE_PIN_FIELDS')
    with ExitStack() as stack:
        return capture_receiver.pinned(stack, binding['path'], binding['sha256'], limit)[1]


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [pin(root/name) for name in DEPENDENCIES]


def namespace_pin(pid):
    root = Path('/proc', str(pid))
    before = (root/'stat').read_text().rsplit(')', 1)[1].split()[19]
    value = dict(pid=pid, start=before, boot=BOOT.read_text().strip())
    for kind in ('mnt', 'net'):
        info = (root/'ns'/kind).stat()
        value[kind] = [info.st_dev, info.st_ino]
    require((root/'stat').read_text().rsplit(')', 1)[1].split()[19] == before, 'SUCCESSOR_NAMESPACE_PID_REUSED')
    return value


@contextmanager
def entered(binding):
    if binding is None:
        yield
        return
    require(namespace_pin(binding['pid']) == binding, 'SUCCESSOR_NAMESPACE_CHANGED')
    with ExitStack() as stack:
        targets, original = {}, {}
        for kind in ('mnt', 'net'):
            targets[kind] = os.open('/proc/'+str(binding['pid'])+'/ns/'+kind, os.O_RDONLY | os.O_CLOEXEC)
            original[kind] = os.open('/proc/self/ns/'+kind, os.O_RDONLY | os.O_CLOEXEC)
            stack.callback(os.close, targets[kind])
            stack.callback(os.close, original[kind])
            info = os.fstat(targets[kind])
            require([info.st_dev, info.st_ino] == binding[kind], 'SUCCESSOR_NAMESPACE_REPLACED')
        require(namespace_pin(binding['pid']) == binding, 'SUCCESSOR_NAMESPACE_CHANGED')
        try:
            for kind in ('mnt', 'net'):
                os.setns(targets[kind], 0)
            yield
        finally:
            for kind in ('net', 'mnt'):
                os.setns(original[kind], 0)


def load(path, expected):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    raw = read(path)
    require(digest(raw) == expected, 'SUCCESSOR_RECEIVER_PLAN_PIN')
    plan = json.loads(raw, object_pairs_hook=capture_receiver.unique)
    require(set(plan) == {'schema', 'root', 'source_sha256', 'machine_id', 'boot_id', 'python',
                         'dependencies', 'endpoints'}, 'SUCCESSOR_RECEIVER_PLAN_FIELDS')
    require(plan['schema'] == SCHEMA and plan['source_sha256'] == digest(read(Path(__file__).resolve())),
            'SUCCESSOR_RECEIVER_SOURCE')
    require(plan['machine_id'] == MACHINE.read_text().strip() and plan['boot_id'] == BOOT.read_text().strip(),
            'SUCCESSOR_RECEIVER_MACHINE_BOOT')
    require(plan['dependencies'] == dependencies(), 'SUCCESSOR_RECEIVER_DEPENDENCY_PINS')
    require(set(plan['endpoints']) == {*RECEIVERS, 'chat'}, 'SUCCESSOR_RECEIVER_FINITE_SET')
    require(len({item['entrypoint'] for item in plan['endpoints'].values()}) == 4 and
            len({item['gate'] for item in plan['endpoints'].values()}) == 4, 'SUCCESSOR_ENDPOINT_ALIAS')
    directory(plan['root'])
    pinned(plan['python'])
    require(plan['python']['path'] == str(Path(sys.executable).resolve()), 'SUCCESSOR_RECEIVER_INTERPRETER')
    return plan


def wrapper(path, expected, endpoint):
    module = Path(__file__).resolve()
    return ('import hashlib,runpy,sys\n'
        'assert sys.argv[1:] in ([],["register"])\n'
        'local = sys.argv[1:] == ["register"]\n'
        f'path={str(module)!r}\n'
        f'assert hashlib.sha256(open(path,"rb").read()).hexdigest()=={digest(read(module))!r}\n'
        f'sys.argv=[path,"--plan",{str(path)!r},"--plan-sha256",{expected!r},"dispatch","--endpoint",{endpoint!r}]\n'
        'if local:sys.argv.append("--local")\n'
        'runpy.run_path(path,run_name="__main__")\n').encode()


def key_read(plan, endpoint):
    binding = endpoint['key']
    require(set(binding) == {'path', 'sha256', 'line_sha256', 'fingerprint'}, 'SUCCESSOR_KEY_FIELDS')
    raw = pinned({name: binding[name] for name in ('path', 'sha256')}, 65536)
    lines = [line for line in raw.decode().splitlines() if digest(line.encode()) == binding['line_sha256']]
    require(len(lines) == 1, 'SUCCESSOR_FORCED_KEY_LINE')
    fields = shlex.split(lines[0])
    command = ' '.join((plan['python']['path'], '-I', '-B', endpoint['entrypoint']))
    require(len(fields) in (3, 4) and fields[0] == 'restrict,command='+command and fields[1] == 'ssh-ed25519',
            'SUCCESSOR_DISJOINT_FORCED_COMMAND')
    encoded = base64.b64decode(fields[2], validate=True)
    fingerprint = 'SHA256:'+base64.b64encode(hashlib.sha256(encoded).digest()).decode().rstrip('=')
    require(fingerprint == binding['fingerprint'], 'SUCCESSOR_FORCED_KEY_FINGERPRINT')
    return binding['sha256']


def route_command(route):
    return ['/usr/bin/ssh', '-F', '/dev/null', '-i', route['identity']['path'], '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=5', '-o',
            'UserKnownHostsFile='+route['known_hosts']['path'], route['user']+'@'+route['host'], route['command']]


def runtime_routes(plan, config):
    local = plan['endpoints']['NL1']
    require(config['api_bindings'] == dict(registration_entry=pin(local['entrypoint']),
        registration_key=local['route']['identity'], registration_hosts=local['route']['known_hosts']),
        'SUCCESSOR_API_ROUTE_BINDING')
    chat = plan['endpoints']['chat']['route']
    bindings = config['publishers']['chat']['bindings']
    require(bindings['chat-sync-key'] == chat['identity'] and bindings['chat-known-hosts'] == chat['known_hosts'] and
            json.loads(pinned(bindings['chat-node.json']))['host'] == chat['host'], 'SUCCESSOR_CHAT_ROUTE_BINDING')
    names = dict(RU='gateway-ru', NL1='nl-amsterdam-1', NL2='nl-amsterdam-2')
    require(json.loads(pinned(config['publishers']['paid']['commands'])) ==
            {name: route_command(plan['endpoints'][role]['route']) for role, name in names.items()},
            'SUCCESSOR_PAID_ROUTE_BINDING')


def endpoint_read(plan, role, *, installed=True, plan_path=None, expected=None, physical=False, render=None):
    item = plan['endpoints'][role]
    fields = {'kind', 'entrypoint', 'native', 'paid', 'binding', 'policy', 'gate',
              'old_gate', 'old_entrypoint', 'key'}
    require(set(item) == fields | (set() if physical else {'view', 'route'}), 'SUCCESSOR_ENDPOINT_FIELDS')
    require(item['kind'] == ('chat-sync' if role == 'chat' else 'awg-register'), 'SUCCESSOR_ENDPOINT_KIND')
    root = directory(plan['root'])
    gate_path = Path(item['gate'])
    require(root in gate_path.parents and gate_path != Path(item['old_gate']) and
            Path(item['old_gate']) not in gate_path.parents and gate_path not in Path(item['old_gate']).parents,
            'SUCCESSOR_DISJOINT_GATE_REQUIRED')
    require(item['entrypoint'] != item['old_entrypoint'] and item['native']['path'] not in
            (item['entrypoint'], item['old_entrypoint']), 'SUCCESSOR_DISJOINT_NATIVE_REQUIRED')
    require(all(root in Path(value).parents for value in (item['entrypoint'], item['native']['path'],
                item['binding']['path'], item['policy']['path'])), 'SUCCESSOR_ENDPOINT_ROOT')
    directory(Path(item['entrypoint']).parent)
    pinned(item['native'])
    binding = json.loads(pinned(item['binding']))
    policy = json.loads(pinned(item['policy']))
    require(policy == dict(schema=1, generation='successor-'+role.lower(), capture_gate=item['gate']),
            'SUCCESSOR_POLICY_BINDING')
    if role == 'chat':
        require(item['paid'] is None and item['native']['sha256'] == capture_mailbox.NATIVE and
                binding == dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=item['gate'],
                    native=item['native'], python=plan['python'], imports=[dict(path=str(capture_mailbox.ROOT/'app'/name),
                    sha256=checksum) for name, checksum in capture_mailbox.IMPORTS]), 'SUCCESSOR_MAILBOX_BINDING')
        for value in binding['imports']:
            pinned(value)
    else:
        pinned(item['paid'])
        require((item['native']['sha256'], item['paid']['sha256']) == RECEIVERS[role] and binding ==
                dict(schema=1, kind='awg-register', capture_gate=item['gate'], entry_path=item['native']['path'],
                     entry_sha256=item['native']['sha256'], libraries=[item['paid']]), 'SUCCESSOR_NATIVE_BINDING')
    if not physical:
        require(set(item['route']) == {'host', 'port', 'user', 'identity', 'known_hosts', 'command'} and
                item['route']['user'] == 'root' and type(item['route']['port']) is int and
                1 <= item['route']['port'] <= 65535 and item['route']['command'] ==
                ('chat-sync' if role == 'chat' else 'register'), 'SUCCESSOR_ROUTE_FIELDS')
        require(str(ipaddress.IPv4Address(item['route']['host'])) == item['route']['host'] and
                item['route']['port'] == 22, 'SUCCESSOR_EXPLICIT_IPV4_SSH_ROUTE')
        pinned(item['route']['identity'])
        pinned(item['route']['known_hosts'])
    keys = key_read(plan, item)
    result = dict(key_sha256=keys, binding_sha256=item['binding']['sha256'],
                  policy_sha256=item['policy']['sha256'], native_sha256=item['native']['sha256'])
    if installed:
        require(read(item['entrypoint']) == (render or wrapper)(plan_path, expected, role), 'SUCCESSOR_WRAPPER_CHANGED')
        gate = Gate(item['gate'])
        require(not (gate_path/'receiver-closed.json').exists(), 'SUCCESSOR_GENERATION_PERMANENTLY_CLOSED')
        result.update(gate_pins={name: list(value) for name, value in gate.pins.items()},
                      entrypoint_sha256=digest(read(item['entrypoint'])))
    return result


@contextmanager
def controller(root, expected, *, exclusive):
    path = root/'controller.lock'
    require(parsed(path) == dict(plan_sha256=expected), 'SUCCESSOR_CONTROLLER_OWNER')
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def receipt(plan, expected, result, endpoints, **fields):
    return dict(schema='fc-mesh-successor-receivers-result-v1', result=result, plan_sha256=expected,
        source_sha256=plan['source_sha256'], endpoints_sha256=digest(canonical(endpoints)),
        endpoints=endpoints, activation_permitted=result == 'ACTIVE', **fields)


def prepare(path, expected):
    path = Path(path)
    plan = load(path, expected)
    root = Path(plan['root'])
    if (root/'prepared.json').exists():
        return observe(path, expected)
    require(not (root/'prepare-intent.json').exists(), 'SUCCESSOR_PARTIAL_PREPARE_RETAINED')
    save(root/'prepare-intent.json', dict(plan_sha256=expected))
    save(root/'controller.lock', dict(plan_sha256=expected))
    with controller(root, expected, exclusive=True):
        values = {}
        for role, item in plan['endpoints'].items():
            with entered(item['view']):
                endpoint_read(plan, role, installed=False)
                require(not Path(item['entrypoint']).exists() and not Path(item['gate']).exists(),
                        'SUCCESSOR_FRESH_PATHS_REQUIRED')
                initialize(item['gate'])
                descriptor = os.open(item['entrypoint'], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
                with os.fdopen(descriptor, 'wb') as stream:
                    stream.write(wrapper(path, expected, role))
                    stream.flush()
                    os.fsync(stream.fileno())
                sync_directory(Path(item['entrypoint']).parent)
                values[role] = endpoint_read(plan, role, plan_path=path, expected=expected)
        result = receipt(plan, expected, 'INACTIVE', values)
        save(root/'prepared.json', result)
        return result


def authority_read(runtime_path, runtime_pin, admission_path, admission_pin, *, admitted_at):
    runtime = json.loads(pinned(dict(path=str(runtime_path), sha256=runtime_pin)))
    require(runtime['schema'] == 'fc-mesh-transfer-operation-v1' and
            runtime['source_sha256'] == pin(Path(__file__).with_name('mesh_normal_target.py'))['sha256'],
            'SUCCESSOR_RUNTIME_SCHEMA_SOURCE')
    permit = json.loads(pinned(dict(path=str(admission_path), sha256=admission_pin)))
    require(type(permit.get('snapshot')) is dict and set(permit['snapshot']) == set(SNAPSHOT),
            'SUCCESSOR_EXACT_SEPARATE_ADMISSION')
    config_binding = runtime['pinnedconfigs']['normal_target']
    config = json.loads(pinned(config_binding))
    require(config['schema'] == 'fc-mesh-normal-target-v1', 'SUCCESSOR_RUNTIME_SCHEMA')
    mapping_raw = read(config['mapping']['path'])
    mapping = json.loads(mapping_raw)
    if config['mapping']['sha256'] is None:
        template = json.loads(pinned(config['mapping']['template']))
        require(mapping == dict(template, plan_sha256=mapping['plan_sha256'], capture_sha256=mapping['capture_sha256']),
                'SUCCESSOR_MAPPING_TEMPLATE')
    else:
        require(digest(mapping_raw) == config['mapping']['sha256'], 'SUCCESSOR_MAPPING_PIN')
    applied_raw = pinned(dict(path=str(Path(config['target_root'])/'applied.json'),
                              sha256=permit['snapshot']['applied_sha256']))
    applied = json.loads(applied_raw)
    require(mapping['operation'] == runtime['operation'] and mapping['activation_permitted'] is False and
            applied['operation'] == runtime['operation'] and applied['result'] == 'TARGET_APPLIED_INACTIVE' and
            applied['activation_permitted'] is False and applied['plan_sha256'] == mapping['plan_sha256'] and
            applied['capture_sha256'] == mapping['capture_sha256'] and
            applied['configuration_sha256'] == digest(mapping_raw), 'SUCCESSOR_ACTUAL_INACTIVE_APPLY')
    snapshot = dict(capture_plan_sha256=mapping['plan_sha256'], capture_sha256=mapping['capture_sha256'],
        applied_sha256=digest(applied_raw), configuration_sha256=digest(mapping_raw),
        projection_sha256=mapping['projection_sha256'], runtime_sha256=config_binding['sha256'],
        machine_id=MACHINE.read_text().strip())
    require(config['machine_id'] == snapshot['machine_id'] and all(re.fullmatch('[a-f0-9]{64}', snapshot[name])
            for name in SNAPSHOT if name != 'machine_id'), 'SUCCESSOR_SNAPSHOT_PINS')
    effect = digest(canonical(dict(operation=runtime['operation'], plan_sha256=runtime_pin,
                                  config_sha256=config_binding['sha256'])))
    require(permit['schema'] == 'fc-mesh-successor-admission-v1' and permit['activation_permitted'] is True and
            permit['operation'] == runtime['operation'] and permit['manifest_sha256'] == runtime['manifest_sha256'] and
            permit['expires_at'] == runtime['expires_at'] and admitted_at <= time.time() and
            admitted_at < permit['expires_at'] and
            permit['plan_sha256'] == runtime_pin and permit['effect_id'] == effect and
            permit['snapshot'] == snapshot, 'SUCCESSOR_EXACT_SEPARATE_ADMISSION')
    claim = parsed(AUTHORITY)
    require(claim['schema'] == permit['schema'] and claim['successor'] == 'NL1' and
            all(claim[name] == permit[name] for name in ('operation', 'manifest_sha256', 'expires_at', 'snapshot')) and
            claim['plan_sha256'] == permit['operation_plan_sha256'], 'SUCCESSOR_CANONICAL_EXCLUSIVE_CLAIM')
    return permit, config


def permit_read(contract_path, contract_pin, runtime_path, runtime_pin, admission_path, admission_pin, *, admitted_at):
    permit, config = authority_read(runtime_path, runtime_pin, admission_path, admission_pin, admitted_at=admitted_at)
    require(config['successor_receiver'] ==
            dict(script=pin(Path(__file__).resolve()), plan=dict(path=str(contract_path), sha256=contract_pin)),
            'SUCCESSOR_RUNTIME_CONTRACT_BINDING')
    contract = json.loads(pinned(dict(path=str(contract_path), sha256=contract_pin)))
    runtime_routes(contract, config)
    for endpoint in contract['endpoints'].values():
        closed = parsed(Path(endpoint['old_gate'])/'receiver-closed.json')
        require(closed['operation'] == permit['operation'] and closed['manifest_sha256'] == permit['manifest_sha256'],
                'SUCCESSOR_OLD_GENERATION_MUST_STAY_CLOSED')
    return permit, config


def observe(path, expected):
    path = Path(path)
    plan = load(path, expected)
    root = Path(plan['root'])
    with controller(root, expected, exclusive=False):
        prepared = parsed(root/'prepared.json')
        values = {}
        for role, item in plan['endpoints'].items():
            with entered(item['view']):
                values[role] = endpoint_read(plan, role, plan_path=path, expected=expected)
        require(prepared == receipt(plan, expected, 'INACTIVE', values), 'SUCCESSOR_PREPARED_BINDING_CHANGED')
        if not (root/'active.json').exists():
            if (root/'activation-intent.json').exists():
                intent = parsed(root/'activation-intent.json')
                require(intent['plan_sha256'] == expected, 'SUCCESSOR_ACTIVATION_OWNER')
                return receipt(plan, expected, 'UNKNOWN', values, intent=intent, replay_permitted=False)
            return prepared
        active = parsed(root/'active.json')
        require(active['plan_sha256'] == expected, 'SUCCESSOR_ACTIVE_OWNER')
        permit, config = permit_read(path, expected, active['runtime_plan'], active['runtime_plan_sha256'],
                                    active['admission'], active['admission_sha256'], admitted_at=active['admitted_at'])
        return receipt(plan, expected, 'ACTIVE', values, effect_id=permit['effect_id'],
            admission_sha256=active['admission_sha256'], snapshot=permit['snapshot'], operation=permit['operation'])


def activate(path, expected, runtime_path, runtime_pin, admission_path, admission_pin):
    path = Path(path)
    plan = load(path, expected)
    root = Path(plan['root'])
    before = observe(path, expected)
    if before['result'] == 'ACTIVE':
        require(before['admission_sha256'] == admission_pin, 'SUCCESSOR_OTHER_ACTIVE_ADMISSION')
        return before
    require(before['result'] == 'INACTIVE', 'SUCCESSOR_ACTIVATION_UNKNOWN')
    admitted_at = time.time()
    permit, config = permit_read(path, expected, runtime_path, runtime_pin, admission_path, admission_pin,
                                admitted_at=admitted_at)
    budget = Budget(permit['expires_at'])
    value = dict(plan_sha256=expected, runtime_plan=str(runtime_path), runtime_plan_sha256=runtime_pin,
                 admission=str(admission_path), admission_sha256=admission_pin, admitted_at=admitted_at)
    with controller(root, expected, exclusive=True):
        budget.remaining()
        require(not (root/'activation-intent.json').exists() and not (root/'active.json').exists(),
                'SUCCESSOR_ACTIVATION_UNKNOWN')
        save(root/'activation-intent.json', value)
        permit_read(path, expected, runtime_path, runtime_pin, admission_path, admission_pin, admitted_at=time.time())
        budget.remaining()
        save(root/'active.json', value)
        budget.remaining()
    return observe(path, expected)


def dispatch(path, expected, role, *, local=False):
    path = Path(path)
    plan = load(path, expected)
    require(role in plan['endpoints'], 'SUCCESSOR_ENDPOINT_UNKNOWN')
    root = Path(plan['root'])
    item = plan['endpoints'][role]
    if local:
        require(role == 'NL1' and not os.environ.get('SSH_CONNECTION') and
                not os.environ.get('SSH_ORIGINAL_COMMAND'), 'SUCCESSOR_LOCAL_API_ONLY')
    else:
        require(os.environ.get('SSH_CONNECTION') and os.environ.get('SSH_ORIGINAL_COMMAND') ==
                ('chat-sync' if role == 'chat' else 'register'), 'SUCCESSOR_FORCED_SSH_ONLY')
    with controller(root, expected, exclusive=False), ExitStack() as stack:
        active = parsed(root/'active.json')
        require(active['plan_sha256'] == expected, 'SUCCESSOR_NOT_ACTIVE')
        permit, config = permit_read(path, expected, active['runtime_plan'], active['runtime_plan_sha256'],
                                    active['admission'], active['admission_sha256'], admitted_at=active['admitted_at'])
        owner = parsed(Path(config['root'])/'activation.json')
        require(owner['operation'] == permit['operation'] and owner['plan_sha256'] == active['runtime_plan_sha256'] and
                owner['effect_id'] == permit['effect_id'] and owner['admission_sha256'] == active['admission_sha256'],
                'SUCCESSOR_MAPPED_WRITER_NOT_ACTIVE')
        if local:
            require(Path('/proc/self/cgroup').read_text().splitlines() ==
                    ['0::/system.slice/'+config['unit_prefix']+'-api.service'], 'SUCCESSOR_LOCAL_API_CGROUP')
        observed = endpoint_read(plan, role, plan_path=path, expected=expected)
        require(parsed(root/'prepared.json')['endpoints'][role] == observed, 'SUCCESSOR_ENDPOINT_CHANGED')
        if item['view'] is not None:
            info = Path('/proc/self/ns/net').stat()
            require([info.st_dev, info.st_ino] == item['view']['net'], 'SUCCESSOR_NATIVE_NETWORK_NAMESPACE')
        if role == 'chat':
            gate, invocation = capture_mailbox.load(stack, Path(item['binding']['path']), item['binding']['sha256'])
        else:
            gate, invocation = capture_receiver.load(stack, Path(item['binding']['path']), item['binding']['sha256'])
        capture_receiver.run(gate, invocation, policy=Path(item['policy']['path']),
                             policy_sha256=item['policy']['sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('action', choices=('prepare', 'observe', 'activate', 'dispatch'))
    parser.add_argument('--runtime-plan', type=Path)
    parser.add_argument('--runtime-plan-sha256')
    parser.add_argument('--admission', type=Path)
    parser.add_argument('--admission-sha256')
    parser.add_argument('--endpoint')
    parser.add_argument('--local', action='store_true')
    args = parser.parse_args()
    if args.action == 'dispatch':
        dispatch(args.plan, args.plan_sha256, args.endpoint, local=args.local)
        return
    if args.action == 'activate':
        result = activate(args.plan, args.plan_sha256, args.runtime_plan, args.runtime_plan_sha256,
                          args.admission, args.admission_sha256)
    else:
        result = (prepare if args.action == 'prepare' else observe)(args.plan, args.plan_sha256)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
