"""Bounded predecessor evidence and rendering for the existing OWNER-week backend."""

import ast
import base64
import json
import os
from pathlib import Path
import stat

from scripts import owner_week_successor as core


SCHEMA = 'fc-owner-scoped-predecessor-v1'
EMERGENCY_SCHEMA = 'fc-emergency-owner-route-v1'
FINITE_RUNTIME = '064dd0f59782cf95c3ca68845317cbcab276897c0e1fb301b9156d8376a7dcc5'
EMERGENCY_SERVICES = 'b76a5afa1241a23836b8722835255becae47a0f379eb78d9fe8ddab924e1a1f9'
PHASES = ('prepare', 'grants-NL1', 'grants-NL2', 'forward', *core.RECEIPTS)
DISPOSABLE_BASELINE = 'DISPOSABLE_NATIVE_BASELINE_NOT_ACCEPTED_GENERATION'
INITIAL_INSTALLATION = 'DISPOSABLE_INITIAL_NATIVE_INSTALLATION'


def emergency_services(tools, services_source):
    _, services, _ = core.legacy_components(tools)
    accepted = services.import_file('_owner_week_emergency_predecessor', services_source, EMERGENCY_SERVICES)
    if not getattr(accepted, '_generation_import_scope', False):
        imported = accepted.import_file
        def scoped_import(name, path, expected=None):
            return imported('_finite_predecessor_' + name, path, expected)
        accepted.import_file = scoped_import
        accepted._generation_import_scope = True
    return accepted


def read_document(root, manifest, name):
    core.require(name in manifest['files'] and not Path(name).is_absolute()
                 and '..' not in Path(name).parts, 'PREDECESSOR_FILE_SCOPE')
    expected = manifest['files'][name]
    core.require(expected['uid'] == os.geteuid() and expected['mode'] in (0o400, 0o600, 0o700),
                 'PREDECESSOR_PRIVATE_FILE')
    return core.read_bound(root / name, expected)


def scoped_manifest(root, paths, *, plan_sha256, login_source):
    root = Path(root).absolute()
    names = set(paths)
    names |= {'plan.json', 'plan.sha256', 'owner-package/owner.json',
              'owner-package/continuity_transport.py'}
    names |= {'receipts/' + phase + '.json' for phase in PHASES}
    names |= {str(path.relative_to(root)) for path in (root / 'journal').glob('*.intent.json')}
    core.require(all(not Path(name).is_absolute() and '..' not in Path(name).parts for name in names),
                 'PREDECESSOR_FILE_SCOPE')
    return dict(schema=SCHEMA, root=str(root), plan_sha256=plan_sha256,
        files={name: core.binding(root / name) for name in sorted(names)},
        login_source=dict(path=str(Path(login_source).absolute()), binding=core.binding(login_source)),
        execution_authorization='NONE', acceptance_scope='FINITE_EMERGENCY_CHANNEL')


def load_emergency(root, manifest, tools, services_source, now):
    return load_installation(root, manifest, tools, services_source, now)


def disposable_composition(root, manifest, tools):
    from scripts import owner_week_native_plan as native
    from scripts import owner_week_production_contract as contract
    from scripts import owner_week_production_backend as backend
    core.require(manifest['acceptance_scope'] == DISPOSABLE_BASELINE and
                 manifest['production_authorization'] is False, 'DISPOSABLE_BASELINE_SCOPE')
    context = json.loads(read_document(Path(root), manifest, 'bootstrap-context.json'))
    core.require(context['scope'] == 'OFFLINE_RENDERING_SEED_ONLY' and context['accepted_generation'] is False and
                 context['production_credentials'] == [], 'DISPOSABLE_BASELINE_RENDER_CONTEXT')
    core.require(context['sources'] == backend.source_manifest(), 'DISPOSABLE_BASELINE_SOURCE_CHANGED')
    seed = context['rendering_seed']
    previous = contract.Predecessor(contract.FrozenDocument.freeze(seed['descriptor']), seed['plan_sha256'],
        seed['evidence_sha256'], tuple(seed['lineage']), seed['origin'])
    candidate = contract.FrozenDocument.freeze(context['candidate'])
    core.require(previous.origin == 'OFFLINE_ACCEPTED_GENERATION' and
                 previous.descriptor.value['simulation_only'] is True and
                 candidate.value['operation'] == manifest['operation'], 'DISPOSABLE_BASELINE_RENDERING_SEED')
    from scripts import owner_week_operator_approval as approval
    core.require(candidate.value['generation']['owner']['key']['sha256'] != approval.OPERATOR_PUBLIC_KEY_SHA256,
                 'DISPOSABLE_BASELINE_PRODUCTION_KEY')
    return native.composition(root, previous, candidate, tools, context['sources'])


def load_disposable_baseline(root, manifest, tools, now):
    if manifest.get('kind') == INITIAL_INSTALLATION:
        return load_disposable_initial(root, manifest, tools, now)
    composition = disposable_composition(root, manifest, tools)
    return load_installation(root, manifest, tools, None, now, disposable=composition)


def load_disposable_initial(root, manifest, tools, now):
    from scripts import owner_week_native_plan as native
    from scripts import owner_week_production_contract as contract
    root = Path(root).absolute()
    metadata = root.lstat()
    core.require(root.resolve() == root and stat.S_ISDIR(metadata.st_mode) and
        metadata.st_uid == os.geteuid() and stat.S_IMODE(metadata.st_mode) == 0o700, 'INITIAL_BASELINE_ROOT')
    core.require(manifest['schema'] == SCHEMA and manifest['root'] == str(root) and
        manifest['kind'] == INITIAL_INSTALLATION and manifest['acceptance_scope'] == DISPOSABLE_BASELINE and
        manifest['production_authorization'] is False and manifest['execution_authorization'] == 'NONE',
        'INITIAL_BASELINE_SCOPE')
    raw = read_document(root, manifest, 'plan.json')
    plan = json.loads(raw)
    core.require(core.digest(raw) == manifest['plan_sha256'] ==
        read_document(root, manifest, 'plan.sha256').decode().strip(), 'INITIAL_BASELINE_PLAN_HASH')
    seed = json.loads(read_document(root, manifest, 'rendering-seed.json'))
    core.require(seed['scope'] == 'OFFLINE_RENDERING_SEED_ONLY' and seed['accepted_generation'] is False and
        seed['production_authorization'] is False and seed['plan'] == plan and
        plan['schema'] == 'fc-owner-disposable-initial-installation-v1' and
        plan['scope'] == 'OFFLINE_RENDERING_SEED_ONLY' and plan['accepted_generation'] is False and
        plan['production_credentials'] == [] and plan['local']['root'] == str(root), 'INITIAL_BASELINE_SEED_SCOPE')
    previous = seed['rendering_seed']['descriptor']
    core.require(previous['plan_sha256'] == manifest['plan_sha256'] and
        seed['rendering_seed']['plan_sha256'] == previous['plan_sha256'] and
        seed['rendering_seed']['origin'] == 'OFFLINE_ACCEPTED_GENERATION' and
        previous['rendering_only'] is True and previous['accepted_generation'] is False and
        previous['simulation_only'] is True and previous['acceptance_scope'] == DISPOSABLE_BASELINE and
        previous['disposable_runtime'] == plan['disposable_runtime'], 'INITIAL_BASELINE_DESCRIPTOR')
    for field in ('operation', 'created_at', 'expires_at', 'forward_expires_at', 'paths', 'runtime', 'carriers', 'grant_specs'):
        core.require(previous[field] == plan[field], 'INITIAL_BASELINE_DESCRIPTOR_CHANGED')
    owner_raw = read_document(root, manifest, 'owner-package/owner.json')
    core.require(json.loads(owner_raw) == previous['owner'] and
        plan['local']['owner_config_input']['sha256'] == core.digest(owner_raw), 'INITIAL_BASELINE_OWNER')
    runtime = read_document(root, manifest, 'owner-package/continuity_transport.py')
    core.require(core.digest(runtime) == plan['runtime']['sha256'] and
        base64.b64decode(plan['runtime']['source_b64'], validate=True) == runtime and
        plan['paths'] == core.paths_for(plan['operation'], plan['runtime']['sha256']), 'INITIAL_BASELINE_RUNTIME')
    login = manifest['login_source']
    core.require(core.digest(core.read_bound(login['path'], login['binding'])) == core.LOGIN_SOURCE_SHA256,
                 'INITIAL_BASELINE_LOGIN_SOURCE')
    route, unused_services, unused_verifier = core.legacy_components(tools)
    frozen, unused_consumers, unused_renewal, unused_root = route.load_components(plan['successor']['bundle'])
    for role in ('RU', 'NL1', 'NL2'):
        value = json.loads(read_document(root, manifest, 'initial-expiry-' + role + '.json'))
        record = value['record']
        core.require(value['operation'] == record['operation'] == plan['operation'] and
            value['plan_sha256'] == record['plan_sha256'] == manifest['plan_sha256'] and
            value['accepted_generation'] is record['accepted_generation'] is False and
            value['scope'] == record['scope'] == 'DISPOSABLE_INITIAL_INSTALLATION_ONLY' and
            value['boot_id'] == record['boot_id'] == plan['disposable_runtime'][role]['boot_id'] and
            value['resource_binding']['sha256'] == core.digest(core.canonical(record)), 'INITIAL_BASELINE_RECORD_SCOPE')
        primitive = frozen.ROUTE_CLEANUP if role == 'RU' else frozen.GRANT_CLEANUP
        expiry = plan['forward_expires_at'] if role == 'RU' else plan['expires_at']
        unit = plan['paths']['expiry_base'] if role == 'RU' else plan['paths']['grant_expiry_base']
        filename = 'initial-route.json' if role == 'RU' else 'initial-grants.json'
        audit = plan['paths']['audit'] if role == 'RU' else plan['paths']['grants_audit']
        core.require(value['resource_binding']['path'] == audit + '/' + filename and
            (value['resource_binding']['uid'], value['resource_binding']['gid'], value['resource_binding']['mode']) ==
            (0, 0, 0o600) and value['cleanup_sha256'] == core.digest(primitive.encode()) and
            value['timer']['expires_at'] == expiry and value['timer']['state']['Id'] == unit + '.timer' and
            value['timer']['state']['ActiveState'] == 'active', 'INITIAL_BASELINE_RESOURCE_BINDINGS')
        core.require(record['result'] == ('INITIAL_ROUTE_OBSERVED' if role == 'RU' else 'INITIAL_GRANTS_OBSERVED'),
                     'INITIAL_BASELINE_NOT_TRANSITION_RECEIPT')
        if role == 'RU':
            watchdog = dict(schema=1, role='watchdog', issued_at=plan['created_at'],
                expires_at=plan['forward_expires_at'], ports=[previous['ports'][name] for name in core.NODES],
                audit=plan['paths']['audit'] + '/sessions')
            rendered = core.render_components(dict(previous, watchdog=watchdog, login_launcher={}))
            expected = {entry['path']: dict(path=entry['path'], sha256=entry['sha256'],
                uid=0, gid=0, mode=entry['mode']) for name, entry in rendered.items() if name.startswith('RU:')}
            core.require(len(record['files']) == len(expected) and
                {entry['path']: entry for entry in record['files']} == expected and
                record['config'] == watchdog and record['config_sha256'] == core.digest(core.canonical(watchdog)) and
                record['source_sha256'] == previous['runtime']['sha256'] and
                previous['owner']['guard_sha256'] == record['config_sha256'] and
                set(record['sockets']) == set(core.NODES), 'INITIAL_BASELINE_ROUTE_FILE_SET')
            for name, socket in record['sockets'].items():
                core.require(socket['path'] == plan['paths']['sockets'][name] and socket['inode'] > 0 and
                    (socket['uid'], socket['gid'], socket['mode']) == (0, 982, 0o660), 'INITIAL_BASELINE_SOCKET_BINDING')
        else:
            core.require({entry['path'] for entry in record['entries']} ==
                {entry['path'] for entry in plan['grant_specs'][role]} and
                sum(len(entry['added_sha256']) for entry in record['entries']) == len(plan['grant_specs'][role]),
                'INITIAL_BASELINE_GRANT_SET')
            from scripts import owner_week_command_acceptance as acceptance
            before = {}
            for entry in record['entries']:
                actual = base64.b64decode(entry['bytes_b64'], validate=True)
                core.require(core.digest(actual) == entry['baseline_sha256'], 'INITIAL_BASELINE_GRANT_DIGEST')
                hashes = [core.digest(line) for line in actual.splitlines()]
                core.require(all(hashes.count(value) == 1 for value in entry['added_sha256']),
                             'INITIAL_BASELINE_GRANT_DUPLICATE_OR_MISSING')
                raw = b''.join(line for line in actual.splitlines(keepends=True)
                    if core.digest(line.rstrip(b'\r\n')) not in entry['added_sha256'])
                before[entry['path']] = dict(bytes_b64=base64.b64encode(raw).decode(), sha256=core.digest(raw))
            expected = acceptance.expected_grants(dict(plan, prestate={role: dict(authorized_keys=before)}), role)
            core.require(all(expected[entry['path']]['added_sha256'] == entry['added_sha256']
                             for entry in record['entries']), 'INITIAL_BASELINE_FOREIGN_GRANT_CLEANUP')
    core.validate_carriers(previous['carriers'])
    core.require(core.helper_hashes(previous['carriers']) == previous['approved_helpers'], 'INITIAL_BASELINE_HELPERS')
    core.validate_parent_window(previous, now)
    core.validate_destinations(previous)
    native.disposable_runtime_profile(contract.Predecessor(contract.FrozenDocument.freeze(previous),
        previous['plan_sha256'], previous['accepted_evidence_sha256'], (previous['operation'],),
        'OFFLINE_ACCEPTED_GENERATION'))
    previous.update(rendering_only=False, initial_installation=True,
        accepted_evidence_sha256=core.digest(core.canonical(manifest)),
        disposable_baseline=dict(root=str(root), manifest_sha256=core.digest(core.canonical(manifest)),
            manifest_binding=core.binding(root / 'bootstrap-manifest.json'), accepted_generation=False,
            kind=INITIAL_INSTALLATION))
    return previous


def seal_disposable_initial(root, tools, login_source, now):
    root = Path(root).absolute()
    core.require(not os.path.lexists(root / 'bootstrap-manifest.json'), 'INITIAL_BASELINE_ALREADY_SEALED')
    names = ('plan.json', 'plan.sha256', 'rendering-seed.json', 'owner-package/owner.json',
             'owner-package/continuity_transport.py', 'initial-expiry-RU.json',
             'initial-expiry-NL1.json', 'initial-expiry-NL2.json')
    manifest = dict(schema=SCHEMA, root=str(root), kind=INITIAL_INSTALLATION,
        execution_authorization='NONE', production_authorization=False, acceptance_scope=DISPOSABLE_BASELINE,
        plan_sha256=core.binding(root / 'plan.json')['sha256'], files={name: core.binding(root / name) for name in names},
        login_source=dict(path=str(Path(login_source).absolute()), binding=core.binding(login_source)))
    from scripts import owner_week_production_backend as backend
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        backend.write_file(descriptor, 'bootstrap-manifest.json', core.canonical(manifest))
    finally:
        os.close(descriptor)
    return load_disposable_initial(root, manifest, tools, now), manifest


def seal_disposable_baseline(root, tools, login_source, now):
    root = Path(root).absolute()
    plan = json.loads(core.read_bound(root / 'plan.json', core.binding(root / 'plan.json')))
    manifest = scoped_manifest(root, ['bootstrap-context.json'],
        plan_sha256=core.digest(core.canonical(plan)), login_source=login_source)
    manifest.update(acceptance_scope=DISPOSABLE_BASELINE, production_authorization=False, operation=plan['operation'])
    disposable_composition(root, manifest, tools)
    descriptor = os.open(root / 'bootstrap-manifest.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, 'wb', closefd=False) as output:
            output.write(core.canonical(manifest))
            output.flush()
            os.fsync(descriptor)
    finally:
        os.close(descriptor)
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return load_disposable_baseline(root, manifest, tools, now), manifest


def load_installation(root, manifest, tools, services_source, now, *, disposable=None):
    root = Path(root).absolute()
    metadata = root.lstat()
    core.require(root.resolve() == root and stat.S_ISDIR(metadata.st_mode)
                 and metadata.st_uid == os.geteuid() and stat.S_IMODE(metadata.st_mode) == 0o700,
                 'PREDECESSOR_ROOT')
    core.require(manifest['schema'] == SCHEMA and manifest['root'] == str(root)
                 and manifest['execution_authorization'] == 'NONE'
                 and manifest['acceptance_scope'] == (DISPOSABLE_BASELINE if disposable else 'FINITE_EMERGENCY_CHANNEL'),
                 'PREDECESSOR_MANIFEST_SCOPE')
    raw = read_document(root, manifest, 'plan.json')
    plan_sha = core.digest(raw)
    core.require(plan_sha == manifest['plan_sha256'] ==
                 read_document(root, manifest, 'plan.sha256').decode().strip(), 'PREDECESSOR_PLAN_HASH')
    plan = json.loads(raw)
    expected_schema = disposable['plan']['schema'] if disposable else EMERGENCY_SCHEMA
    core.require(plan['schema'] == expected_schema and plan['local']['root'] == str(root),
                 'PREDECESSOR_PLAN_SCHEMA')
    runtime = read_document(root, manifest, 'owner-package/continuity_transport.py')
    runtime_sha = disposable['plan']['runtime']['sha256'] if disposable else FINITE_RUNTIME
    core.require(core.digest(runtime) == plan['runtime']['sha256'] == runtime_sha and
                 base64.b64decode(plan['runtime']['source_b64'], validate=True) == runtime,
                 'FINITE_RUNTIME_SOURCE')
    core.require(plan['paths'] == core.paths_for(plan['operation'], runtime_sha), 'PREDECESSOR_RESOURCE_SCOPE')
    owner_raw = read_document(root, manifest, 'owner-package/owner.json')
    owner = json.loads(owner_raw)
    ports = plan['r1']['ports'] if disposable else plan['emergency']['ports']
    core.require(set(ports) == set(core.NODES) and len(set(ports.values())) == 2 and
                 all(type(port) is int and 1024 < port < 65536 for port in ports.values()), 'PREDECESSOR_PORTS')
    core.require(owner['schema'] == 1 and owner['role'] == 'owner' and
                 owner['issued_at'] == plan['created_at'] and owner['expires_at'] == plan['forward_expires_at']
                 and owner['ports'] == [ports[node] for node in core.NODES], 'PREDECESSOR_OWNER_SCOPE')
    records = {phase: json.loads(read_document(root, manifest, 'receipts/' + phase + '.json'))
               for phase in PHASES}
    for record in records.values():
        core.require(record['operation'] == plan['operation'] and record['plan_sha256'] == plan_sha,
                     'PREDECESSOR_RECEIPT_SCOPE')
    for phase, expected in core.RECEIPTS.items():
        core.require(records[phase]['result'] == expected, 'PREDECESSOR_RECEIPT_NOT_ACCEPTED')
    for path in (root / 'journal').glob('*.intent.json'):
        name = path.name.removesuffix('.intent.json')
        intent = json.loads(read_document(root, manifest, str(path.relative_to(root))))
        terminal = core.INTENT_TERMINALS.get(name, name)
        core.require(intent['operation'] == plan['operation'] and intent['plan_sha256'] == plan_sha,
                     'PREDECESSOR_INTENT_SCOPE')
        core.require(terminal in records, 'PREDECESSOR_UNKNOWN_NO_REPLAY')
    forward = records['forward']['result']
    core.require(forward['config_sha256'] == core.digest(owner_raw) and
                 forward['source_sha256'] == runtime_sha and forward['owner_unit'] == plan['paths']['owner_unit']
                 and forward['expires_at'] == plan['forward_expires_at'], 'PREDECESSOR_FORWARD')
    prepare = records['prepare']['result']
    core.require(owner['guard_config'] == plan['paths']['guard_package'] + '/watchdog.json' and
                 owner['guard_sha256'] == prepare['config_sha256'] == core.digest(core.canonical(prepare['config']))
                 and prepare['config']['ports'] == owner['ports'] and
                 prepare['config']['expires_at'] == plan['forward_expires_at'], 'PREDECESSOR_WATCHDOG')
    for node in ('NL1', 'NL2'):
        grant = records['grants-' + node]['result']
        core.require(grant['expires_at'] == plan['expires_at'] and grant['operation'] == plan['operation']
                     and grant['plan_sha256'] == plan_sha and len(grant['entries']) ==
                     len({entry['path'] for entry in grant['entries']}) and
                     {entry['path'] for entry in grant['entries']} ==
                     {entry['path'] for entry in plan['grant_specs'][node]} and
                     sum(len(entry['added_sha256']) for entry in grant['entries']) == len(plan['grant_specs'][node]),
                     'PREDECESSOR_GRANT_SCOPE')
    if disposable:
        recovery = disposable['recovery']
    else:
        source = core.read_bound(services_source, core.binding(services_source))
        core.require(core.digest(source) == EMERGENCY_SERVICES, 'EMERGENCY_RENDERER_SOURCE')
        accepted = emergency_services(tools, services_source)
        recovery = accepted.Recovery(root, route_script=Path(services_source).with_name('fc_week_route.py'))
    core.require(recovery.plan['_sha256'] == plan_sha, 'PREDECESSOR_SOURCE_PLAN_CHANGED')
    carriers = recovery.manifest
    core.validate_carriers(carriers)
    for phase in ('consumers-staged', 'consumers-qualified', 'consumers-rebound'):
        core.require(records[phase]['manifest_sha256'] == core.digest(core.canonical(carriers)),
                     'PREDECESSOR_CARRIERS_CHANGED')
    core.require(records['consumers-staged']['roots'] == carriers['roots'], 'PREDECESSOR_CARRIER_ROOTS')
    login = manifest['login_source']
    raw = core.read_bound(login['path'], login['binding'])
    core.require(core.digest(raw) == core.LOGIN_SOURCE_SHA256, 'ACCEPTED_AGENT_SOURCE')
    functions = [ast.get_source_segment(raw.decode(), node) for node in ast.parse(raw).body
                 if isinstance(node, ast.FunctionDef) and node.name in ('require', 'read_file', 'usable_agent')]
    core.require(len(functions) == 3, 'ACCEPTED_AGENT_FUNCTIONS')
    agent = ('import hashlib\nimport os\nfrom pathlib import Path\nimport stat\nimport subprocess\n\n' +
             '\n\n'.join(functions) + '\n').encode()
    previous = dict(operation=plan['operation'], plan_sha256=plan_sha, created_at=plan['created_at'],
        expires_at=plan['expires_at'], forward_expires_at=plan['forward_expires_at'], ports=ports,
        paths=plan['paths'], owner=owner, runtime=plan['runtime'], carriers=carriers,
        approved_helpers=core.helper_hashes(carriers), destinations=dict(zip(core.NODES, owner['targets'])),
        agent_module_b64=base64.b64encode(agent).decode(), agent_module_sha256=core.digest(agent),
        grant_specs=plan['grant_specs'], simulation_only=disposable is not None,
        acceptance_scope=DISPOSABLE_BASELINE if disposable else 'FINITE_EMERGENCY_CHANNEL',
        accepted_evidence_sha256=core.digest(core.canonical(manifest)))
    if disposable:
        previous['disposable_baseline'] = dict(root=str(root), manifest_sha256=core.digest(core.canonical(manifest)),
            manifest_binding=core.binding(root / 'bootstrap-manifest.json'), accepted_generation=False)
    else:
        previous['predecessor_renderer'] = dict(path=str(Path(services_source).absolute()), binding=core.binding(services_source))
    core.validate_parent_window(previous, now)
    core.validate_destinations(previous)
    return previous


def predecessor_modules(previous, tools, root):
    if previous.get('acceptance_scope') == DISPOSABLE_BASELINE:
        reference = previous['disposable_baseline']
        core.require(Path(root).absolute() == Path(reference['root']), 'DISPOSABLE_BASELINE_ROOT')
        raw = core.read_bound(Path(root) / 'bootstrap-manifest.json', reference['manifest_binding'])
        core.require(core.digest(raw) == reference['manifest_sha256'], 'DISPOSABLE_BASELINE_MANIFEST_CHANGED')
        manifest = json.loads(raw)
        if manifest.get('kind') == INITIAL_INSTALLATION:
            from scripts import owner_week_native_plan as native
            from scripts import owner_week_production_contract as contract
            parent = contract.Predecessor(contract.FrozenDocument.freeze(previous), previous['plan_sha256'],
                previous['accepted_evidence_sha256'], (previous['operation'],), 'DISPOSABLE_BASELINE')
            composition = native.initial_readonly_composition(root, manifest, tools, parent)
        else:
            composition = disposable_composition(root, manifest, tools)
        bridge = composition['bridge']
        bridge.remote_json = composition['route'].remote_json
        return bridge, composition['services'], composition['verifier']
    if previous.get('acceptance_scope') == 'NATIVE_ACCEPTED_GENERATION':
        from scripts import owner_week_production_backend as backend
        reference = previous['native_acceptance']
        parent = backend.StageExecutor.from_native_context(reference['ledger_root'], reference['operation'])
        core.require(parent.native.successor_root == Path(root).absolute() and parent.native.tools == Path(tools).absolute(),
                     'NATIVE_PREDECESSOR_SOURCE_LOCATION')
        composition = parent.native.scoped_composition()
        bridge = composition['bridge']
        bridge.remote_json = composition['route'].remote_json
        bridge.native_predecessor_executor = parent
        return bridge, composition['services'], composition['verifier']
    route, services, verifier = core.legacy_components(tools)
    if previous.get('acceptance_scope') != 'FINITE_EMERGENCY_CHANNEL':
        return route, services, verifier
    entry = previous['predecessor_renderer']
    core.require(core.digest(core.read_bound(entry['path'], entry['binding'])) == EMERGENCY_SERVICES,
                 'EMERGENCY_RENDERER_SOURCE')
    accepted = emergency_services(tools, entry['path'])
    recovery = accepted.Recovery(root, route_script=Path(entry['path']).with_name('fc_week_route.py'))
    core.require(recovery.plan['_sha256'] == previous['plan_sha256'], 'PREDECESSOR_SOURCE_PLAN_CHANGED')
    return recovery.successor, accepted, verifier


def select_ports(previous, inventory, *, first=48000, last=59000):
    core.require(type(first) is int and type(last) is int and 1024 < first < last < 65536, 'PORT_POOL')
    core.require(inventory['read_only'] is True and set(inventory['listening_ports']) == {'RU', 'OWNER'},
                 'PORT_INVENTORY_SCOPE')
    used = set(previous['ports'].values()) | set(previous.get('retained_resources', {}).get('ports', []))
    for values in inventory['listening_ports'].values():
        core.require(type(values) is list and all(type(port) is int and 0 < port < 65536 for port in values),
                     'PORT_INVENTORY_VALUES')
        used.update(values)
    choices = [port for port in range(first, last + 1) if port not in used]
    core.require(len(choices) >= 2, 'NO_DISTINCT_PORTS')
    return dict(zip(core.NODES, choices[:2]))
