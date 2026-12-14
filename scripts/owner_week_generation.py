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
    root = Path(root).absolute()
    metadata = root.lstat()
    core.require(root.resolve() == root and stat.S_ISDIR(metadata.st_mode)
                 and metadata.st_uid == os.geteuid() and stat.S_IMODE(metadata.st_mode) == 0o700,
                 'PREDECESSOR_ROOT')
    core.require(manifest['schema'] == SCHEMA and manifest['root'] == str(root)
                 and manifest['execution_authorization'] == 'NONE'
                 and manifest['acceptance_scope'] == 'FINITE_EMERGENCY_CHANNEL', 'PREDECESSOR_MANIFEST_SCOPE')
    raw = read_document(root, manifest, 'plan.json')
    plan_sha = core.digest(raw)
    core.require(plan_sha == manifest['plan_sha256'] ==
                 read_document(root, manifest, 'plan.sha256').decode().strip(), 'PREDECESSOR_PLAN_HASH')
    plan = json.loads(raw)
    core.require(plan['schema'] == EMERGENCY_SCHEMA and plan['local']['root'] == str(root),
                 'PREDECESSOR_PLAN_SCHEMA')
    runtime = read_document(root, manifest, 'owner-package/continuity_transport.py')
    core.require(core.digest(runtime) == plan['runtime']['sha256'] == FINITE_RUNTIME and
                 base64.b64decode(plan['runtime']['source_b64'], validate=True) == runtime,
                 'FINITE_RUNTIME_SOURCE')
    core.require(plan['paths'] == core.paths_for(plan['operation'], FINITE_RUNTIME), 'PREDECESSOR_RESOURCE_SCOPE')
    owner_raw = read_document(root, manifest, 'owner-package/owner.json')
    owner = json.loads(owner_raw)
    ports = plan['emergency']['ports']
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
                 forward['source_sha256'] == FINITE_RUNTIME and forward['owner_unit'] == plan['paths']['owner_unit']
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
        grant_specs=plan['grant_specs'], simulation_only=False,
        acceptance_scope='FINITE_EMERGENCY_CHANNEL', accepted_evidence_sha256=core.digest(core.canonical(manifest)),
        predecessor_renderer=dict(path=str(Path(services_source).absolute()), binding=core.binding(services_source)))
    core.validate_parent_window(previous, now)
    core.validate_destinations(previous)
    return previous


def predecessor_modules(previous, tools, root):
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
