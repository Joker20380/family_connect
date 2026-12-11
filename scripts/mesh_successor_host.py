"""Host-local successor endpoints; admission is signed by the separately admitted NL1."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

SOURCES = ('control/capture_gate.py', 'control/capture_receiver.py', 'control/capture_mailbox.py',
           'scripts/mesh_http_retirement.py', 'scripts/mesh_whole_state.py', 'scripts/mesh_state_projection.py',
           'scripts/mesh_successor_receiver.py', 'control/mesh_host_rpc.py')


def bootstrap():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    arguments, unused = parser.parse_known_args()
    source = arguments.plan.read_bytes()
    if hashlib.sha256(source).hexdigest() != arguments.plan_sha256:
        raise ValueError('HOST_SUCCESSOR_BOOTSTRAP_PLAN')
    plan = json.loads(source)
    root = Path(__file__).resolve().parents[1]
    if {item['path'] for item in plan['dependencies']} != {str(root/name) for name in SOURCES}:
        raise ValueError('HOST_SUCCESSOR_BOOTSTRAP_DEPENDENCIES')
    pins = [dict(path=str(arguments.plan), sha256=arguments.plan_sha256),
            dict(path=str(Path(__file__).resolve()), sha256=plan['source_sha256']), plan['python'], *plan['dependencies']]
    for item in pins:
        path = Path(item['path'])
        if not path.is_absolute() or path != path.resolve():
            raise ValueError('HOST_SUCCESSOR_BOOTSTRAP_PATH')
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError('HOST_SUCCESSOR_BOOTSTRAP_PARENT')
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_nlink != 1:
            raise ValueError('HOST_SUCCESSOR_BOOTSTRAP_OWNER')
        if info.st_size > 64*1024*1024 or hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('HOST_SUCCESSOR_BOOTSTRAP_PIN')
    for name in ('control', 'scripts'):
        path = root/name/'__init__.py'
        if path.exists() or path.is_symlink():
            raise ValueError('HOST_SUCCESSOR_BOOTSTRAP_INITIALIZER')


if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    if '--help' not in sys.argv:
        bootstrap()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import capture_mailbox, capture_receiver, mesh_host_rpc as rpc
from control.capture_gate import Gate, initialize
from scripts import mesh_successor_receiver as receiver
from scripts.mesh_http_retirement import Budget, command, digest, read, require, save, sync_directory

SCHEMA = 'fc-mesh-successor-host-v2'
ADMISSION = 'fc-mesh-successor-host-admission-v2'
ROLES = {'RU': {'RU'}, 'NL1': {'NL1', 'chat'}, 'NL2': {'NL2'}}
SYSTEMD_ROOT = Path('/etc/systemd/system')


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [receiver.pin(root/name) for name in SOURCES]


def load(path, expected):
    require(os.geteuid() == 0 and digest(read(path)) == expected, 'HOST_SUCCESSOR_PLAN_PIN')
    plan = receiver.parsed(path)
    require(set(plan) == {'schema', 'root', 'source_sha256', 'machine_id', 'role', 'python',
                         'dependencies', 'endpoints', 'authority', 'operation', 'manifest_sha256',
                         'old_policies', 'boot_fences', 'api_unit'}, 'HOST_SUCCESSOR_PLAN_FIELDS')
    require(plan['schema'] == SCHEMA and plan['role'] in ROLES and
            plan['source_sha256'] == digest(read(Path(__file__).resolve())) and
            plan['dependencies'] == dependencies(), 'HOST_SUCCESSOR_SOURCE')
    require(plan['machine_id'] == receiver.MACHINE.read_text().strip() and
            set(plan['endpoints']) == set(plan['old_policies']) == ROLES[plan['role']], 'HOST_SUCCESSOR_LOCAL_ROLES')
    require(re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and rpc.hex_value(plan['manifest_sha256']),
            'HOST_SUCCESSOR_OPERATION')
    authority = plan['authority']
    require(set(authority) == {'machine_id', 'public', 'generation'} and
            rpc.hex_value(authority['machine_id'], 32) and rpc.hex_value(authority['public']) and
            type(authority['generation']) is int and authority['generation'] > 0, 'HOST_SUCCESSOR_AUTHORITY')
    require(plan['api_unit'] is None if plan['role'] != 'NL1' else
            type(plan['api_unit']) is str and re.fullmatch('fc-mesh-[a-z0-9-]+-api.service', plan['api_unit']),
            'HOST_SUCCESSOR_LOCAL_API_UNIT')
    receiver.directory(plan['root'])
    require(plan['python']['path'] == str(Path(sys.executable).resolve()), 'HOST_SUCCESSOR_INTERPRETER')
    receiver.pinned(plan['python'])
    require(len({item['entrypoint'] for item in plan['endpoints'].values()}) == len(plan['endpoints']) and
            len({item['gate'] for item in plan['endpoints'].values()}) == len(plan['endpoints']),
            'HOST_SUCCESSOR_ENDPOINT_ALIAS')
    return plan


def wrapper(path, expected, role):
    module = Path(__file__).resolve()
    return ('import hashlib,runpy,sys\n'
        'assert sys.argv[1:] in ([],["register"])\n'
        'local=sys.argv[1:]==["register"]\n'
        f'path={str(module)!r}\n'
        f'assert hashlib.sha256(open(path,"rb").read()).hexdigest()=={digest(read(module))!r}\n'
        f'sys.argv=[path,"--plan",{str(path)!r},"--plan-sha256",{expected!r},"dispatch","--endpoint",{role!r}]\n'
        'if local:sys.argv.append("--local")\n'
        'runpy.run_path(path,run_name="__main__")\n').encode()


def endpoints(plan, path, expected, *, installed=True):
    return {role: receiver.endpoint_read(plan, role, installed=installed, plan_path=path,
            expected=expected, physical=True, render=wrapper) for role in plan['endpoints']}


def retirement_fence(unit, closed_path):
    require(re.fullmatch(r'[a-zA-Z0-9_.@:-]+\.service', unit) and
            re.fullmatch(r'/[a-zA-Z0-9_./-]+/receiver-closed\.json', closed_path),
            'HOST_SUCCESSOR_RETIREMENT_BINDING')
    raw = ('[Unit]\nRefuseManualStart=yes\nConditionPathExists=!' + closed_path + '\n').encode()
    return dict(path=str(SYSTEMD_ROOT / (unit + '.d') / '90-legacy-retirement.conf'),
                sha256=digest(raw), closed_path=closed_path)


def fences(plan, *, closed):
    checks = plan['boot_fences']
    require(set(checks) == {'files', 'units'} and type(checks['files']) is list and
            type(checks['units']) is dict and len(checks['files']) <= 128 and len(checks['units']) <= 32,
            'HOST_SUCCESSOR_BOOT_FENCES')
    files = {item['path']: item['sha256'] for item in checks['files']}
    require(len(files) == len(checks['files']) and
            {item['old_entrypoint'] for item in plan['endpoints'].values()} <= set(files) and
            (plan['role'] != 'RU' or checks['units']), 'HOST_SUCCESSOR_OLD_ENTRYPOINT_FENCES')
    for binding in checks['files']:
        receiver.pinned(binding)
    budget = Budget(time.time()+30)
    for name, binding in checks['units'].items():
        require(re.fullmatch(r'[a-zA-Z0-9_.@:-]+\.(service|timer|path)', name) and
                set(binding) in ({'fragment', 'dropins'}, {'fragment', 'dropins', 'retirement'}),
                'HOST_SUCCESSOR_OLD_UNIT_BINDING')
        receiver.pinned(binding['fragment'])
        for item in binding['dropins']:
            receiver.pinned(item)
        expected_dropins = [item['path'] for item in binding['dropins']]
        if 'retirement' in binding:
            retirement = binding['retirement']
            require(retirement.get('closed_path') in {
                str(Path(item['old_gate']) / 'receiver-closed.json') for item in plan['endpoints'].values()} and
                retirement == retirement_fence(name, retirement['closed_path']) and
                retirement['path'] not in expected_dropins, 'HOST_SUCCESSOR_RETIREMENT_BINDING')
            path = Path(retirement['path'])
            marker = Path(retirement['closed_path'])
            if path.exists() or path.is_symlink():
                receiver.pinned({field: retirement[field] for field in ('path', 'sha256')})
                expected_dropins.append(str(path))
                expected_dropins.sort(key=lambda spelling: (Path(spelling).name, spelling))
            else:
                require(not closed and not marker.exists() and not marker.is_symlink(),
                        'HOST_SUCCESSOR_RETIREMENT_FENCE_MISSING')
        raw = command('/usr/bin/systemctl', 'show', name, '-p',
            'LoadState,ActiveState,MainPID,Job,NeedDaemonReload,FragmentPath,DropInPaths', budget=budget)
        actual = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
        require(actual['LoadState'] == 'loaded' and actual['NeedDaemonReload'] == 'no' and
                actual['FragmentPath'] == binding['fragment']['path'] and
                actual['DropInPaths'].split() == expected_dropins,
                'HOST_SUCCESSOR_OLD_UNIT_PROFILE')
        if closed:
            require(actual['ActiveState'] in ('inactive', 'failed') and actual.get('MainPID', '0') == '0' and
                    actual['Job'] == '', 'HOST_SUCCESSOR_OLD_WRITER_RUNNING')
    for role, binding in plan['old_policies'].items():
        policy = json.loads(receiver.pinned(binding))
        gate = Gate(plan['endpoints'][role]['old_gate'])
        with ExitStack() as stack:
            capture_receiver.admission_policy(stack, gate, Path(binding['path']), binding['sha256'])
            if closed:
                stack.enter_context(gate.drain(1))
                value = dict(schema=1, generation=policy['generation'], operation=plan['operation'],
                             manifest_sha256=plan['manifest_sha256'], policy_sha256=binding['sha256'])
                require(read(gate.directory/'receiver-closed.json') == json.dumps(value, sort_keys=True).encode()+b'\n',
                        'HOST_SUCCESSOR_OLD_GATE_CHANGED')
    budget.remaining()
    return digest(receiver.canonical(dict(checks=checks, policies=plan['old_policies'])))


def certificate(plan, expected, envelope, admitted_at):
    value = rpc.verified(envelope, plan['authority']['public'])
    require(set(value) == {'purpose', 'issuer', 'generation', 'target', 'role', 'host_plan_sha256',
        'contract_sha256', 'operation', 'manifest_sha256', 'effect_id', 'admission_sha256',
        'runtime_plan_sha256', 'snapshot', 'issued_at', 'expires_at', 'boot_fences_sha256'},
        'HOST_SUCCESSOR_CERTIFICATE_FIELDS')
    require(value['purpose'] == ADMISSION and value['issuer'] == plan['authority']['machine_id'] and
            value['generation'] == plan['authority']['generation'] and value['target'] == plan['machine_id'] and
            value['role'] == plan['role'] and value['host_plan_sha256'] == expected and
            value['operation'] == plan['operation'] and value['manifest_sha256'] == plan['manifest_sha256'],
            'HOST_SUCCESSOR_CERTIFICATE_BINDING')
    require(set(value['snapshot']) == set(receiver.SNAPSHOT) and
            value['snapshot']['machine_id'] == value['issuer'] and
            all(rpc.hex_value(value['snapshot'][key]) for key in receiver.SNAPSHOT if key != 'machine_id') and
            all(rpc.hex_value(value[key]) for key in ('contract_sha256', 'effect_id', 'admission_sha256',
                'runtime_plan_sha256', 'boot_fences_sha256')), 'HOST_SUCCESSOR_CERTIFICATE_SNAPSHOT')
    require(type(value['issued_at']) is int and type(value['expires_at']) is int and
            0 < value['expires_at']-value['issued_at'] <= 600 and
            value['issued_at'] <= admitted_at < value['expires_at'] and admitted_at <= time.time(),
            'HOST_SUCCESSOR_CERTIFICATE_LIFETIME')
    require(value['boot_fences_sha256'] == fences(plan, closed=True), 'HOST_SUCCESSOR_CERTIFICATE_FENCES')
    return value


def prepared(plan, expected, values):
    saved = receiver.parsed(Path(plan['root'])/'prepared.json')
    require(saved == dict(plan_sha256=expected, endpoints=values), 'HOST_SUCCESSOR_PREPARED_CHANGED')


def prepare(path, expected):
    plan = load(path, expected)
    root = Path(plan['root'])
    require(not (root/'prepare-intent.json').exists(), 'HOST_SUCCESSOR_PREPARE_UNKNOWN_NO_REPLAY')
    endpoints(plan, path, expected, installed=False)
    fences(plan, closed=False)
    save(root/'prepare-intent.json', dict(plan_sha256=expected))
    save(root/'controller.lock', dict(plan_sha256=expected))
    with receiver.controller(root, expected, exclusive=True):
        for role, item in plan['endpoints'].items():
            require(not Path(item['entrypoint']).exists() and not Path(item['gate']).exists(), 'HOST_SUCCESSOR_FRESH_PATHS')
            initialize(item['gate'])
            descriptor = os.open(item['entrypoint'], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(wrapper(path, expected, role))
                stream.flush()
                os.fsync(stream.fileno())
            sync_directory(Path(item['entrypoint']).parent)
        save(root/'prepared.json', dict(plan_sha256=expected, endpoints=endpoints(plan, path, expected)))
    return observe(path, expected)


def read_active(plan, expected):
    path = Path(plan['root'])/'active.json'
    if not path.exists():
        require(not (path.parent/'activation-intent.json').exists(), 'HOST_SUCCESSOR_ACTIVATION_UNKNOWN_NO_REPLAY')
        return None
    active = receiver.parsed(path)
    require(set(active) == {'certificate', 'admitted_at'}, 'HOST_SUCCESSOR_ACTIVE_RECORD')
    require(receiver.parsed(path.parent/'activation-intent.json') == active, 'HOST_SUCCESSOR_ACTIVE_INTENT_CHANGED')
    certificate(plan, expected, active['certificate'], active['admitted_at'])
    return active


def qualification(plan, expected, values, active, *, drain=False):
    if drain:
        for item in plan['endpoints'].values():
            with Gate(item['gate']).drain(1):
                pass
    return dict(plan_sha256=expected, machine_id=plan['machine_id'], boot_id=receiver.BOOT.read_text().strip(),
                endpoints_sha256=digest(receiver.canonical(values)), fences_sha256=fences(plan, closed=active is not None),
                active_sha256=None if active is None else digest(receiver.canonical(active)))


def qualify(path, expected):
    plan = load(path, expected)
    root = Path(plan['root'])
    with receiver.controller(root, expected, exclusive=True):
        values = endpoints(plan, path, expected)
        prepared(plan, expected, values)
        active = read_active(plan, expected)
        value = qualification(plan, expected, values, active, drain=True)
        require(value['boot_id'] == receiver.BOOT.read_text().strip(), 'HOST_SUCCESSOR_BOOT_CHANGED')
        rpc.atomic(root/'qualified.json', receiver.canonical(value)+b'\n')
    return observe(path, expected)


def observe(path, expected, *, closed=False):
    plan = load(path, expected)
    with receiver.controller(Path(plan['root']), expected, exclusive=False):
        values = endpoints(plan, path, expected)
        prepared(plan, expected, values)
        active = read_active(plan, expected)
        if closed:
            fences(plan, closed=True)
        qualified = Path(plan['root'])/'qualified.json'
        current = qualification(plan, expected, values, active)
        return dict(result='INACTIVE' if active is None else 'ACTIVE', plan_sha256=expected,
                    source_sha256=plan['source_sha256'], machine_id=plan['machine_id'], role=plan['role'],
                    boot_id=current['boot_id'], endpoints_sha256=current['endpoints_sha256'],
                    fences_sha256=current['fences_sha256'], old_closed=closed or active is not None,
                    boot_qualified=qualified.exists() and receiver.parsed(qualified) == current,
                    certificate=None if active is None else active['certificate'])


def activate(path, expected, envelope):
    plan = load(path, expected)
    root = Path(plan['root'])
    with receiver.controller(root, expected, exclusive=True):
        require(not (root/'activation-intent.json').exists() and not (root/'active.json').exists(),
                'HOST_SUCCESSOR_ACTIVATION_UNKNOWN_NO_REPLAY')
        values = endpoints(plan, path, expected)
        prepared(plan, expected, values)
        require(receiver.parsed(root/'qualified.json') == qualification(plan, expected, values, None, drain=True),
                'HOST_SUCCESSOR_FRESH_BOOT_QUALIFICATION')
        admitted_at = time.time()
        certificate(plan, expected, envelope, admitted_at)
        active = dict(certificate=envelope, admitted_at=admitted_at)
        save(root/'activation-intent.json', active)
        save(root/'active.json', active)
        rpc.atomic(root/'qualified.json', receiver.canonical(qualification(plan, expected, values, active))+b'\n')
    return observe(path, expected)


def dispatch(path, expected, role, *, local=False):
    plan = load(path, expected)
    require(role in plan['endpoints'], 'HOST_SUCCESSOR_ENDPOINT_ROLE')
    if local:
        require(role == 'NL1' and not os.environ.get('SSH_CONNECTION') and not os.environ.get('SSH_ORIGINAL_COMMAND') and
                Path('/proc/self/cgroup').read_text().splitlines() == ['0::/system.slice/'+plan['api_unit']],
                'HOST_SUCCESSOR_LOCAL_API_ONLY')
    else:
        require(os.environ.get('SSH_CONNECTION') and os.environ.get('SSH_ORIGINAL_COMMAND') ==
                ('chat-sync' if role == 'chat' else 'register'), 'HOST_SUCCESSOR_FORCED_SSH_ONLY')
    with receiver.controller(Path(plan['root']), expected, exclusive=False), ExitStack() as stack:
        values = endpoints(plan, path, expected)
        prepared(plan, expected, values)
        active = read_active(plan, expected)
        require(active is not None, 'HOST_SUCCESSOR_INACTIVE')
        require(receiver.parsed(Path(plan['root'])/'qualified.json') == qualification(plan, expected, values, active),
                'HOST_SUCCESSOR_BOOT_NOT_QUALIFIED')
        item = plan['endpoints'][role]
        module = capture_mailbox if role == 'chat' else capture_receiver
        gate, invocation = module.load(stack, Path(item['binding']['path']), item['binding']['sha256'])
        capture_receiver.run(gate, invocation, policy=Path(item['policy']['path']), policy_sha256=item['policy']['sha256'])


def rpc_identity(plan, value):
    require(set(value) == {'machine_id', 'role', 'generation', 'config_sha256', 'boot_id'} and
            value['machine_id'] == plan['machine_id'] and value['role'] == plan['role'] and
            value['generation'] == plan['authority']['generation'] and rpc.hex_value(value['config_sha256']) and
            value['boot_id'] == receiver.BOOT.read_text().strip(), 'HOST_SUCCESSOR_RPC_IDENTITY')


def rpc_qualify(path, expected, identity):
    plan = load(path, expected)
    rpc_identity(plan, identity)
    value = observe(path, expected)
    require(value['boot_qualified'], 'HOST_SUCCESSOR_BOOT_NOT_QUALIFIED')
    with receiver.controller(Path(plan['root']), expected, exclusive=True):
        qualification(plan, expected, endpoints(plan, path, expected), read_active(plan, expected), drain=True)
    return dict(identity=identity, result='LOCAL_RUNTIME_QUALIFIED',
                bindings_sha256=digest(receiver.canonical(value)), unresolved=[])


def rpc_authorize(path, expected, payload):
    plan = load(path, expected)
    require(set(payload) == {'identity', 'request'}, 'HOST_SUCCESSOR_RPC_AUTHORIZATION')
    identity, request = payload['identity'], payload['request']
    rpc_identity(plan, identity)
    require(request['purpose'] == rpc.PURPOSE and request['controller'] == plan['authority']['machine_id'] and
            request['target'] == plan['machine_id'] and request['generation'] == plan['authority']['generation'] and
            request['config_sha256'] == identity['config_sha256'] and request['boot_id'] == identity['boot_id'],
            'HOST_SUCCESSOR_RPC_REQUEST_IDENTITY')
    if request['action'] == 'successor-activate':
        binding = certificate(plan, expected, request['payload'], time.time())['admission_sha256']
    elif request['action'] == 'reconcile':
        require(rpc.hex_value(request['payload']), 'HOST_SUCCESSOR_RPC_RECONCILIATION_ID')
        binding = expected
    else:
        require(request['action'] == 'observe' and request['payload'] in (
            dict(name='successor-observe', value=None), dict(name='successor-closed', value=None)),
            'HOST_SUCCESSOR_RPC_ALLOWLIST')
        binding = expected
    return dict(result='AUTHORIZED', identity=identity, request_sha256=digest(receiver.canonical(request)),
                admission_sha256=binding)


def rpc_reconcile(path, expected, payload):
    plan = load(path, expected)
    require(set(payload) == {'identity', 'request'}, 'HOST_SUCCESSOR_RECONCILIATION_FIELDS')
    identity, request = payload['identity'], payload['request']
    rpc_identity(plan, identity)
    require(request['purpose'] == rpc.PURPOSE and request['controller'] == plan['authority']['machine_id'] and
            request['target'] == plan['machine_id'] and request['generation'] == plan['authority']['generation'] and
            request['config_sha256'] == identity['config_sha256'] and request['action'] == 'successor-activate',
            'HOST_SUCCESSOR_RECONCILIATION_REQUEST')
    with receiver.controller(Path(plan['root']), expected, exclusive=True):
        active = read_active(plan, expected)
        require(active is not None and active['certificate'] == request['payload'] and
                request['issued_at']-5 <= active['admitted_at'] <= request['deadline'],
                'HOST_SUCCESSOR_RECONCILIATION_NOT_PROVEN')
        current = qualification(plan, expected, endpoints(plan, path, expected), active, drain=True)
        require(receiver.parsed(Path(plan['root'])/'qualified.json') == current,
                'HOST_SUCCESSOR_BOOT_NOT_QUALIFIED')
    value = observe(path, expected, closed=True)
    require(value['result'] == 'ACTIVE' and value['certificate'] == active['certificate'] and value['boot_qualified'],
            'HOST_SUCCESSOR_RECONCILIATION_CHANGED')
    return dict(result='PROVEN_COMPLETED', identity=identity, request_sha256=digest(receiver.canonical(request)),
        observed_at=time.time(), evidence_sha256=digest(receiver.canonical(dict(active=active, qualification=current))), value=value)


def boot_unit(path, expected):
    plan = load(path, expected)
    endpoints(plan, path, expected)
    paths = (plan['python']['path'], str(Path(__file__).resolve()), str(path))
    require(all(re.fullmatch('/[a-zA-Z0-9_./-]+', value) for value in paths), 'HOST_SUCCESSOR_UNIT_PATH')
    before = 'ssh.service sshd.service'+(' '+plan['api_unit'] if plan['api_unit'] else '')
    return ('[Unit]\nDescription=Requalify local Family Connect successor without reactivation\n'
        'After=local-fs.target\nBefore='+before+'\nRequiresMountsFor='+plan['root']+'\n'
        '[Service]\nType=oneshot\nUser=root\nGroup=root\nUMask=0077\nRemainAfterExit=yes\n'
        'ExecStart='+paths[0]+' -I -B '+paths[1]+' --plan '+paths[2]+' --plan-sha256 '+expected+' qualify\n'
        'TimeoutStartSec=30\nNoNewPrivileges=yes\nCapabilityBoundingSet=\nPrivateTmp=yes\n'
        'PrivateDevices=yes\nProtectSystem=strict\nProtectHome=read-only\nReadWritePaths='+plan['root']+'\n'
        'RestrictAddressFamilies=AF_UNIX\nRestrictSUIDSGID=yes\nLockPersonality=yes\n'
        'LimitNOFILE=256\nTasksMax=32\nMemoryMax=128M\n[Install]\nWantedBy=multi-user.target\n')


def rpc_bindings(path, expected):
    plan = load(path, expected)
    base = [plan['python']['path'], '-I', '-B', str(Path(__file__).resolve()), '--plan', str(path),
            '--plan-sha256', expected]
    pins = [plan['python'], receiver.pin(__file__), dict(path=str(path), sha256=expected), *plan['dependencies']]

    def action(name, mutating=False, results=()):
        return dict(argv=[*base, name], pins=pins, timeout=30, mutating=mutating, terminal_results=list(results))

    return dict(qualification=action('rpc-qualify'), authorization=action('rpc-authorize'),
        actions={'successor-activate': action('activate', True, ('ACTIVE',))},
        reconciliations={'successor-activate': action('rpc-reconcile', results=('PROVEN_COMPLETED',))},
        observations={'successor-observe': action('observe', results=('INACTIVE', 'ACTIVE')),
                      'successor-closed': action('observe-closed', results=('INACTIVE', 'ACTIVE'))})


def rpc_boot_binding(path, expected, binding_path, binding_sha256):
    plan = load(path, expected)
    require(digest(read(binding_path)) == binding_sha256, 'HOST_SUCCESSOR_RPC_BOOT_BINDING')
    binding = receiver.parsed(binding_path)
    require(set(binding) == {'rpc', 'local_unit'} and set(binding['local_unit']) == {'name', 'fragment'},
            'HOST_SUCCESSOR_RPC_BOOT_FIELDS')
    unit = binding['local_unit']
    require(re.fullmatch(r'fc-mesh-[a-z0-9-]+\.service', unit['name']) and
            unit['fragment']['path'] == '/etc/systemd/system/'+unit['name'] and
            receiver.pinned(unit['fragment']) == boot_unit(path, expected).encode(), 'HOST_SUCCESSOR_RPC_BOOT_UNIT')
    config = rpc.document(receiver.pinned(binding['rpc']))
    node = rpc.Host(config, binding['rpc']['sha256'])
    require(config['machine_id'] == plan['machine_id'] and config['role'] == plan['role'] and
            config['generation'] == plan['authority']['generation'] and
            config['controller'] == {key: plan['authority'][key] for key in ('machine_id', 'public')} and
            Path(plan['root']) in node.root.parents and Path(plan['root']) in Path(config['receipt_key']).parents,
            'HOST_SUCCESSOR_RPC_BOOT_LOCAL_IDENTITY')
    profiles = rpc_bindings(path, expected)
    require({name: config[name] for name in profiles} == profiles, 'HOST_SUCCESSOR_RPC_BOOT_HANDLERS')
    return plan, binding, node


def rpc_boot(path, expected, binding_path, binding_sha256):
    require(not os.environ.get('SSH_CONNECTION') and not os.environ.get('SSH_ORIGINAL_COMMAND'),
            'HOST_SUCCESSOR_RPC_BOOT_LOCAL_ONLY')
    plan, binding, node = rpc_boot_binding(path, expected, binding_path, binding_sha256)
    unit = binding['local_unit']
    raw = command('/usr/bin/systemctl', 'show', unit['name'], '-p',
        'LoadState,ActiveState,SubState,Result,NeedDaemonReload,FragmentPath,DropInPaths', budget=Budget(time.time()+10))
    actual = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
    require(actual == dict(LoadState='loaded', ActiveState='active', SubState='exited', Result='success',
            NeedDaemonReload='no', FragmentPath=unit['fragment']['path'], DropInPaths=''),
            'HOST_SUCCESSOR_RPC_BOOT_PREDECESSOR_UNIT')
    return node.qualify_local()


def rpc_boot_unit(path, expected, binding_path, binding_sha256):
    plan, binding, node = rpc_boot_binding(path, expected, binding_path, binding_sha256)
    paths = (plan['python']['path'], str(Path(__file__).resolve()), str(path), str(binding_path))
    require(all(re.fullmatch('/[a-zA-Z0-9_./-]+', value) for value in paths), 'HOST_SUCCESSOR_RPC_UNIT_PATH')
    local = binding['local_unit']['name']
    before = 'ssh.service sshd.service'+(' '+plan['api_unit'] if plan['api_unit'] else '')
    return ('[Unit]\nDescription=Requalify local Family Connect RPC without replay\nRequires='+local+'\nAfter='+local+
        '\nBefore='+before+'\nRequiresMountsFor='+plan['root']+'\n'
        '[Service]\nType=oneshot\nUser=root\nGroup=root\nUMask=0077\nRemainAfterExit=yes\n'
        'ExecStart='+paths[0]+' -I -B '+paths[1]+' --plan '+paths[2]+' --plan-sha256 '+expected+
        ' rpc-boot --boot-binding '+paths[3]+' --boot-binding-sha256 '+binding_sha256+'\n'
        'TimeoutStartSec=45\nNoNewPrivileges=yes\nCapabilityBoundingSet=\nPrivateTmp=yes\n'
        'PrivateDevices=yes\nProtectSystem=strict\nProtectHome=read-only\nReadWritePaths='+plan['root']+'\n'
        'RestrictAddressFamilies=AF_UNIX\nRestrictSUIDSGID=yes\nLockPersonality=yes\n'
        'LimitNOFILE=256\nTasksMax=32\nMemoryMax=128M\n[Install]\nWantedBy=multi-user.target\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('action', choices=('prepare', 'qualify', 'observe', 'observe-closed', 'activate', 'dispatch',
                                          'rpc-qualify', 'rpc-authorize', 'rpc-reconcile', 'boot-unit', 'rpc-bindings', 'rpc-boot', 'rpc-boot-unit'))
    parser.add_argument('--endpoint', choices=('RU', 'NL1', 'NL2', 'chat'))
    parser.add_argument('--local', action='store_true')
    parser.add_argument('--boot-binding', type=Path)
    parser.add_argument('--boot-binding-sha256')
    arguments = parser.parse_args()
    if arguments.action in ('rpc-boot', 'rpc-boot-unit'):
        require(arguments.boot_binding is not None and rpc.hex_value(arguments.boot_binding_sha256),
                'HOST_SUCCESSOR_RPC_BOOT_ARGUMENTS')
        value = globals()[arguments.action.replace('-', '_')](arguments.plan, arguments.plan_sha256,
            arguments.boot_binding, arguments.boot_binding_sha256)
        sys.stdout.buffer.write(value.encode() if type(value) is str else rpc.canonical(value))
        return
    if arguments.action == 'boot-unit':
        print(boot_unit(arguments.plan, arguments.plan_sha256), end='')
        return
    if arguments.action == 'dispatch':
        dispatch(arguments.plan, arguments.plan_sha256, arguments.endpoint, local=arguments.local)
        return
    options = (rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1)),) if arguments.action in (
        'activate', 'rpc-qualify', 'rpc-authorize', 'rpc-reconcile') else ()
    value = observe(arguments.plan, arguments.plan_sha256, closed=True) if arguments.action == 'observe-closed' else \
        globals()[arguments.action.replace('-', '_')](arguments.plan, arguments.plan_sha256, *options)
    sys.stdout.buffer.write(rpc.canonical(value))


if __name__ == '__main__':
    main()
