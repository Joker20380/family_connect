"""Versioned, offline-only OWNER generation preparation. No deployment entry point."""

import argparse
import ast
import base64
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time
import uuid
import zipfile


WEEK = 604800
NODES = ('nl1', 'nl2')
MIN_HEADROOM = 1800
SCHEMA = 'fc-owner-week-preparation-v1'
TRUST_SCHEMA = 'fc-owner-week-trust-v1'
LOGIN_SOURCE_SHA256 = '5ffbcad535d7d576f5d1ffbe87880bf8e21c4c79286bb943a121131f65aad7f2'
TOOL_HASHES = {
    'fc_extend_week.py': '137aa6cac17d840efdc47e942213d32daa5836a671d322aa0b5a469a7e6a9d9e',
    'fc_week_route.py': 'd1a1e221c4cb3884c65bd38bf5c06aeac616b718852d406dee42859f3573c0f3',
    'fc_week_services.py': 'b75ee807fc6673c34a6d48fb6d524902a85c99969278fd2d96a8758020d534cb',
    'fc_week_verify.py': '9d8498f34b3f1eaee1f687fda87a85edc492426330b46e383fd6f0208861805c',
    'fc_successor_observe.py': '1225924eafbe855fe3140000de47803beaa1d754759aa075c13c7c3f9d5e9c4e',
}
RECEIPTS = {
    'consumers-staged': 'CARRIERS_STAGED',
    'consumers-qualified': 'READ_ONLY_QUALIFIED',
    'consumers-rebound': 'CONSUMERS_REBOUND',
    'consumers-timers-restored': 'OWN_TIMERS_RESTORED',
    'current-material-verified': 'CURRENT_TERMINAL_MATERIAL_VERIFIED',
}
INTENT_TERMINALS = {
    'successor-services-stage': 'consumers-staged',
    'successor-services-qualify': 'consumers-qualified',
    'successor-services-rebind': 'consumers-rebound',
    'successor-services-finish-current': 'consumers-timers-restored',
}


class Rejected(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def binding(path):
    metadata = Path(path).lstat()
    return dict(sha256=digest(Path(path).read_bytes()), uid=metadata.st_uid,
                gid=metadata.st_gid, mode=stat.S_IMODE(metadata.st_mode))


def read_bound(path, expected, limit=8 << 20):
    path = Path(path).absolute()
    require(path.resolve() == path, 'SYMLINK_PATH')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                before.st_size <= limit, 'FILE_TYPE_OR_SIZE')
        require((before.st_uid, before.st_gid, stat.S_IMODE(before.st_mode)) ==
                (expected['uid'], expected['gid'], expected['mode']) and
                not before.st_mode & 0o022, 'FILE_METADATA')
        with os.fdopen(os.dup(descriptor), 'rb') as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(descriptor)
        require((before.st_ino, before.st_dev, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_ino, after.st_dev, after.st_size, after.st_mtime_ns, after.st_ctime_ns) and
                path.lstat().st_ino == before.st_ino, 'FILE_CHANGED')
        require(digest(raw) == expected['sha256'], 'FILE_HASH')
        return raw
    finally:
        os.close(descriptor)


def no_external_effects(event, arguments):
    if event.startswith(('subprocess.', 'socket.', 'os.exec', 'os.spawn')) or event in (
            'os.system', 'os.posix_spawn', 'os.fork', 'os.forkpty'):
        raise Rejected('OFFLINE_EXTERNAL_EFFECT')


def legacy_components(tools):
    tools = Path(tools).absolute()
    sources = {}
    for name, expected in TOOL_HASHES.items():
        metadata = binding(tools / name)
        require(metadata['sha256'] == expected, 'LEGACY_TOOL_HASH')
        sources[name] = read_bound(tools / name, metadata)
    name = '_owner_week_legacy_entry'
    if name not in sys.modules:
        specification = importlib.util.spec_from_file_location(name, tools / 'fc_extend_week.py')
        module = importlib.util.module_from_spec(specification)
        exec(compile(sources['fc_extend_week.py'], str(tools / 'fc_extend_week.py'), 'exec'), module.__dict__)
        module.loaded_components = module.components()
        sys.modules[name] = module
    module = sys.modules[name]
    require(Path(module.__file__).parent == tools, 'LEGACY_TOOL_LOCATION')
    return module.loaded_components


def paths_for(operation, runtime_hash):
    require(re.fullmatch(r'[a-z][a-z0-9-]{15,95}', operation) is not None, 'OPERATION_ID')
    stem = 'fc-mesh-' + operation
    return dict(audit='/root/fc-mesh-route-' + operation,
                grants_audit='/root/fc-mesh-grants-' + operation,
                guard_package='/var/lib/fc-profile-control/continuity-' + runtime_hash[:12] + '-' + operation,
                sockets={node: '/run/fc-mesh-owner-control-20261202/' + node + '-' + operation + '.sock'
                         for node in ('nl1', 'nl2')},
                socket_units={node: stem + '-' + node + '.socket' for node in ('nl1', 'nl2')},
                proxy_units={node: stem + '-' + node + '.service' for node in ('nl1', 'nl2')},
                expiry_base=stem + '-expiry', grant_expiry_base=stem + '-grant-cleanup',
                owner_unit='fc-mesh-owner-' + operation + '.service')


def resources(generation):
    paths = generation['paths']
    return dict(ports=set(generation['ports'].values()),
                units={paths['owner_unit'], paths['expiry_base'] + '.timer',
                       'fc-mesh-owner-login-' + generation['operation'] + '.service',
                       paths['expiry_base'] + '.service', paths['grant_expiry_base'] + '.timer',
                       paths['grant_expiry_base'] + '.service', *paths['socket_units'].values(),
                       *paths['proxy_units'].values()},
                sockets=set(paths['sockets'].values()),
                directories={paths['audit'], paths['grants_audit'], paths['guard_package'],
                             *generation['carriers']['roots'].values(), generation['carriers']['load_view']})


def validate_window(created, expiry, forward, now, headroom=MIN_HEADROOM):
    require(all(type(value) is int for value in (created, expiry, forward, now, headroom)), 'WINDOW_TYPES')
    require(expiry - created == WEEK and forward == expiry - 1, 'EXACT_WEEK_WINDOW')
    require(created <= now < forward, 'PREDECESSOR_EXPIRED_OR_FUTURE')
    require(headroom >= MIN_HEADROOM and forward - now >= headroom, 'INSUFFICIENT_HEADROOM')


def validate_parent_window(previous, now):
    if previous.get('acceptance_scope') != 'FINITE_EMERGENCY_CHANNEL':
        return validate_window(previous['created_at'], previous['expires_at'],
                               previous['forward_expires_at'], now)
    created, expiry, forward = (previous[name] for name in ('created_at', 'expires_at', 'forward_expires_at'))
    require(all(type(value) is int for value in (created, expiry, forward, now)), 'WINDOW_TYPES')
    require(1800 <= expiry - created <= 86400 and forward == expiry - 1, 'FINITE_EMERGENCY_WINDOW')
    require(created <= now < forward, 'PREDECESSOR_EXPIRED_OR_FUTURE')
    require(forward - now >= MIN_HEADROOM, 'INSUFFICIENT_HEADROOM')


def validate_carriers(manifest):
    require(set(manifest['roots']) == {'root', 'load', 'http'}, 'CARRIER_ROLES')
    expected = set()
    for role, parent in manifest['roots'].items():
        require(PurePosixPath(parent).parent == PurePosixPath('/var/lib/fc-profile-control'), 'CARRIER_PATH')
        names = ('carrier.pyz', 'route.json', 'ssh') if role == 'http' else (
            'owner_control_ssh.py', 'owner_control_stream.py', 'route.json', 'ssh')
        expected.update(parent + '/' + name for name in names)
    require(set(manifest['files']) == expected and len(expected) == 11, 'CARRIER_FILES')
    for path, entry in manifest['files'].items():
        raw = base64.b64decode(entry['bytes_b64'], validate=True)
        require(entry['path'] == path and digest(raw) == entry['sha256'], 'CARRIER_HASH')
        require(entry['uid'] == entry['gid'] == 0 and entry['mode'] in (0o644, 0o755), 'CARRIER_METADATA')
        if path.endswith('/owner_control_ssh.py'):
            require(raw.count(b'<= 604800') == 1 and b'<= 86400' not in raw, 'WEEK_HELPER_FORM')
            compile(raw, 'carrier-helper', 'exec')
        if path.endswith('/carrier.pyz'):
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                require(len(archive.infolist()) == 2 and set(archive.namelist()) ==
                        {'__main__.py', 'owner_control_ssh.py'}, 'ARCHIVE_MEMBERS')
                require(all(member.file_size < 262144 and not member.flag_bits & 1
                            for member in archive.infolist()), 'ARCHIVE_METADATA')
                source = archive.read('__main__.py')
                require(source.count(b'<= 604800') == 1 and b'<= 86400' not in source, 'HTTP_WEEK_FORM')
                for member in archive.namelist():
                    compile(archive.read(member), member, 'exec')
    return manifest


def helper_hashes(manifest):
    return {role + '/' + Path(path).name: entry['sha256']
            for role, parent in manifest['roots'].items()
            for path, entry in manifest['files'].items()
            if path.startswith(parent + '/') and path.endswith(('.py', '.pyz'))}


def load_predecessor(root, tools, trust, now):
    root = Path(root).absolute()
    metadata = root.lstat()
    require(root.resolve() == root and stat.S_ISDIR(metadata.st_mode) and
            (metadata.st_uid, metadata.st_gid, stat.S_IMODE(metadata.st_mode)) ==
            (trust['uid'], trust['gid'], 0o700), 'ROOT_METADATA')
    require(trust['schema'] == TRUST_SCHEMA and trust['root'] == str(root), 'TRUST_SCOPE')
    required = {'plan.json', 'plan.sha256', 'owner-package/owner.json', 'owner-package/continuity_transport.py'}
    required |= {'receipts/' + name + '.json' for name in (*RECEIPTS, 'prepare', 'forward', 'grants-NL1', 'grants-NL2')}
    require(required <= trust['files'].keys(), 'TRUST_FILES_INCOMPLETE')
    saved = {}
    for name, expected in trust['files'].items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'TRUST_PATH')
        require(expected['uid'] == trust['uid'] and expected['gid'] == trust['gid'] and
                expected['mode'] in (0o400, 0o600, 0o700), 'TRUST_FILE_METADATA')
        saved[name] = read_bound(root / name, expected)
    plan = json.loads(saved['plan.json'])
    require(digest(saved['plan.json']) == trust['plan_sha256'] == saved['plan.sha256'].decode().strip()
            and plan['operation'] == trust['operation'], 'TRUSTED_PREDECESSOR_MISMATCH')
    require(plan['schema'] == 'fc-active-week-route-plan-v1' and
            plan['week']['schema'] == 'fc-owner-week-handover-v1', 'PREDECESSOR_SCHEMA')
    require(plan['expires_at'] == trust['expires_at'] and
            plan['forward_expires_at'] == trust['forward_expires_at'], 'TRUSTED_DEADLINES')
    validate_window(plan['created_at'], plan['expires_at'], plan['forward_expires_at'], now)
    runtime = saved['owner-package/continuity_transport.py']
    require(digest(runtime) == plan['runtime']['sha256'] and
            base64.b64decode(plan['runtime']['source_b64'], validate=True) == runtime, 'RUNTIME_HASH')
    require(runtime.count(b'<= 604800') == 1, 'RUNTIME_WEEK_FORM')
    require(plan['paths'] == paths_for(plan['operation'], digest(runtime)), 'RESOURCE_OWNERSHIP')
    owner = json.loads(saved['owner-package/owner.json'])
    require(len(owner['targets']) == 2 and len(set(owner['targets'])) == 2 and
            set(plan['week']['ports']) == set(NODES) and len(set(plan['week']['ports'].values())) == 2,
            'GATEWAY_PORT_BINDING')
    require(owner['role'] == 'owner' and owner['issued_at'] == plan['created_at'] and
            owner['expires_at'] == plan['forward_expires_at'] and
            owner['ports'] == [plan['week']['ports'][node] for node in NODES], 'OWNER_SCOPE')
    receipts = {name: json.loads(raw) for name, raw in saved.items() if name.startswith('receipts/')}
    for name, receipt in receipts.items():
        require(receipt['operation'] == plan['operation'] and receipt['plan_sha256'] == trust['plan_sha256'],
                'RECEIPT_SCOPE')
    for name, result in RECEIPTS.items():
        require(receipts['receipts/' + name + '.json']['result'] == result, 'RECEIPT_NOT_ACCEPTED')
    forward = receipts['receipts/forward.json']['result']
    require(forward['config_sha256'] == digest(saved['owner-package/owner.json']) and
            forward['source_sha256'] == digest(runtime) and forward['owner_unit'] == plan['paths']['owner_unit']
            and forward['expires_at'] == plan['forward_expires_at'], 'FORWARD_RECEIPT')
    prepare = receipts['receipts/prepare.json']['result']
    require(owner['guard_config'] == plan['paths']['guard_package'] + '/watchdog.json' and
            owner['guard_sha256'] == prepare['config_sha256'] == digest(canonical(prepare['config'])) and
            prepare['config']['ports'] == owner['ports'] and
            prepare['config']['expires_at'] == plan['forward_expires_at'], 'GUARD_BINDING')
    for node in ('NL1', 'NL2'):
        grant = receipts['receipts/grants-' + node + '.json']['result']
        require(grant['expires_at'] == plan['expires_at'] and grant['operation'] == plan['operation'] and
                grant['plan_sha256'] == trust['plan_sha256'] and
                {entry['path'] for entry in grant['entries']} == {spec['path'] for spec in plan['grant_specs'][node]} and
                len(grant['entries']) == len({entry['path'] for entry in grant['entries']}) and
                sum(len(entry['added_sha256']) for entry in grant['entries']) == len(plan['grant_specs'][node]),
                'GRANT_RECEIPT')
    for intent in (root / 'journal').glob('*.intent.json'):
        name = intent.name.removesuffix('.intent.json')
        require(str(intent.relative_to(root)) in saved, 'UNREVIEWED_INTENT')
        record = json.loads(saved[str(intent.relative_to(root))])
        require(record['operation'] == plan['operation'] and record['plan_sha256'] == trust['plan_sha256'],
                'INTENT_SCOPE')
        terminal = root / 'receipts' / (INTENT_TERMINALS.get(name, name) + '.json')
        alternate = root / 'receipts' / (name + '.result.json')
        require(any(str(path.relative_to(root)) in saved for path in (terminal, alternate)), 'UNKNOWN_NO_REPLAY')
    require(not trust.get('conflicting_operations'), 'CONFLICTING_OPERATION')
    repair = json.loads(read_bound(trust['acceptance']['path'], trust['acceptance']['binding']))
    require(repair['operation'] == plan['operation'] and repair['plan_sha256'] == trust['plan_sha256'] and
            repair['result'] == 'VPN_SERVER_RECOVERY_AND_SCHEDULED_RUNS_ACCEPTED' and
            repair['route_expires_at'] == plan['expires_at'] and repair['reboot_login_autostart_installed'],
            'PERSISTENT_LAUNCHER_ACCEPTANCE')
    transport = repair['transport']
    require(transport['operation'] == plan['operation'] and transport['plan_sha256'] == trust['plan_sha256']
            and transport['owner']['Id'] == plan['paths']['owner_unit']
            and transport['owner']['ActiveState'] == 'active'
            and forward['config_sha256'] in transport['owner']['ExecStart'], 'SAVED_RESOURCE_OWNERSHIP')
    login_source = read_bound(trust['login_source']['path'], trust['login_source']['binding'])
    require(digest(login_source) == LOGIN_SOURCE_SHA256, 'ACCEPTED_LOGIN_SOURCE')
    tree = ast.parse(login_source)
    agent_functions = [ast.get_source_segment(login_source.decode(), node) for node in tree.body
                       if isinstance(node, ast.FunctionDef) and node.name in ('require', 'read_file', 'usable_agent')]
    require(len(agent_functions) == 3, 'AGENT_CONTRACT_SOURCE')
    agent_module = ('import hashlib\nimport os\nfrom pathlib import Path\nimport stat\nimport subprocess\n\n' +
                    '\n\n'.join(agent_functions) + '\n').encode()
    compile(agent_module, 'preserved-agent-contract', 'exec')
    route, services, verifier = legacy_components(tools)
    recovery = services.Recovery(root, route_script=Path(tools) / 'fc_week_route.py')
    manifest = recovery.manifest
    require(recovery.manifest_sha256 == receipts['receipts/consumers-staged.json']['manifest_sha256'] ==
            receipts['receipts/consumers-qualified.json']['manifest_sha256'] ==
            receipts['receipts/consumers-rebound.json']['manifest_sha256'], 'ACCEPTED_CARRIER_MANIFEST')
    require(receipts['receipts/consumers-staged.json']['roots'] == manifest['roots'], 'STAGED_RESOURCE_OWNERSHIP')
    validate_carriers(manifest)
    result = dict(operation=plan['operation'], plan_sha256=trust['plan_sha256'], created_at=plan['created_at'],
                expires_at=plan['expires_at'], forward_expires_at=plan['forward_expires_at'],
                ports={node: plan['week']['ports'][node] for node in NODES},
                destinations=dict(zip(NODES, owner['targets'])),
                paths=plan['paths'], owner=owner, runtime=plan['runtime'],
                carriers=manifest, approved_helpers=helper_hashes(manifest),
                agent_module_b64=base64.b64encode(agent_module).decode(), agent_module_sha256=digest(agent_module),
                grant_specs=plan['grant_specs'], simulation_only=False,
                accepted_evidence_sha256=digest(canonical(trust)))
    validate_destinations(result)
    return result


def rebind_carriers(previous, operation, created, expiry, *, predecessor_window=WEEK):
    validate_carriers(previous)
    require(type(predecessor_window) is int and
            (1800 <= predecessor_window <= 86400 or predecessor_window == WEEK), 'PREDECESSOR_CARRIER_WINDOW')
    old = previous['roots']
    roots = {role: '/var/lib/fc-profile-control/' + ('http-register-' + operation if role == 'http'
             else 'owner-control-' + operation + '-' + role) for role in old}
    mapping = {old[role]: roots[role] for role in old}
    files = {}
    keys = ('path', 'sha256', 'uid', 'gid', 'mode')

    def destination(path):
        parent = str(PurePosixPath(path).parent)
        require(parent in mapping, 'CARRIER_REFERENCE_PATH')
        return mapping[parent] + '/' + PurePosixPath(path).name

    def add(path, raw):
        entry = copy.deepcopy(previous['files'][path])
        entry.update(path=destination(path), sha256=digest(raw), bytes_b64=base64.b64encode(raw).decode())
        files[entry['path']] = entry

    for path, entry in previous['files'].items():
        if path.endswith(('.py', '.pyz')):
            add(path, base64.b64decode(entry['bytes_b64'], validate=True))

    def transform(value):
        if isinstance(value, list):
            return [transform(item) for item in value]
        if isinstance(value, dict):
            if set(value) == set(keys) and value['path'] in previous['files']:
                entry = previous['files'][value['path']]
                require(value == {key: entry[key] for key in keys}, 'CARRIER_REFERENCE_HASH')
                replacement = files.get(destination(value['path']))
                require(replacement is not None, 'CYCLIC_CARRIER_REFERENCE')
                return {key: replacement[key] for key in keys}
            return {key: transform(item) for key, item in value.items()}
        return value

    configs = {}
    for role, parent in old.items():
        raw = base64.b64decode(previous['files'][parent + '/route.json']['bytes_b64'], validate=True)
        config = json.loads(raw)
        expected_keys = {'schema', 'issued_at', 'expires_at', 'ssh', 'proxy', 'bindings', 'routes'}
        if role == 'http':
            expected_keys |= {'purpose', 'stop_dispatch_at'}
        require(set(config) == expected_keys and config['schema'] == 1, 'CARRIER_CONFIG_SCHEMA')
        require(config['expires_at'] - config['issued_at'] == predecessor_window and
                config['issued_at'] == previous['issued_at'] and config['expires_at'] == previous['expires_at'],
                'CARRIER_WEEK_WINDOW')
        updated = transform(config)
        updated.update(issued_at=created, expires_at=expiry)
        if role == 'http':
            require(config['purpose'] == 'http-registration-continuity' and
                    config['stop_dispatch_at'] == config['expires_at'] - 30, 'HTTP_DISPATCH_BOUNDARY')
            updated['stop_dispatch_at'] = expiry - 30
        require(updated['routes'] == config['routes'] and updated['ssh'] == config['ssh'], 'SSH_RESTRICTIONS')
        encoded = canonical(updated)
        add(parent + '/route.json', encoded)
        wrapper = base64.b64decode(previous['files'][parent + '/ssh']['bytes_b64'], validate=True).decode()
        require(wrapper.startswith('#!/bin/sh\n') and wrapper.count(digest(raw)) == 1, 'WRAPPER_BINDING')
        for path in sorted(previous['files'], key=len, reverse=True):
            for match in re.finditer(re.escape(path), wrapper):
                require(match.end() == len(wrapper) or wrapper[match.end()] in " \t\r\n'\"", 'WRAPPER_PATH_BOUNDARY')
            wrapper = wrapper.replace(path, destination(path))
        wrapper = wrapper.replace(digest(raw), digest(encoded))
        require(not any(parent in wrapper for parent in old.values()), 'OLD_WRAPPER_REFERENCE')
        add(parent + '/ssh', wrapper.encode())
        configs[role] = updated
    return validate_carriers(dict(schema='fc-week-carriers-v2', operation=operation, issued_at=created,
        expires_at=expiry, roots=roots, files=files, configs=configs,
        load_view='/opt/apps/family_connect/server-load/owner-control-view-' + operation))


def validate_destinations(previous):
    require(previous['owner']['targets'] == [previous['destinations'][node] for node in NODES],
            'GATEWAY_DESTINATION_BINDING')
    for config in previous['carriers']['configs'].values():
        covered = set()
        for route in config['routes']:
            node = Path(route['socket']['path']).stem
            require(node in NODES and previous['destinations'][node] ==
                    route['argv'][-2].rsplit('@', 1)[-1] + ':22', 'GATEWAY_DESTINATION_BINDING')
            covered.add(node)
        require(covered == set(NODES), 'GATEWAY_DESTINATION_BINDING')


def prepare_generation(previous, created, operation, ports, occupied=None, lifetime=WEEK):
    require(type(lifetime) is int and lifetime == WEEK, 'EXACT_WEEK_WINDOW')
    require(operation != previous['operation'], 'RESOURCE_CONFLICT_OPERATION')
    validate_parent_window(previous, created)
    require(helper_hashes(previous['carriers']) == previous['approved_helpers'], 'APPROVED_HELPER_HASHES')
    require(digest(base64.b64decode(previous['runtime']['source_b64'], validate=True)) ==
            previous['runtime']['sha256'], 'RUNTIME_HASH')
    require(set(ports) == {'nl1', 'nl2'} and len(set(ports.values())) == 2 and
            all(type(port) is int and 1024 < port < 65536 for port in ports.values()), 'PORTS')
    ports = {node: ports[node] for node in NODES}
    validate_destinations(previous)
    expiry = created + WEEK
    runtime = copy.deepcopy(previous['runtime'])
    if previous.get('acceptance_scope') == 'FINITE_EMERGENCY_CHANNEL':
        validate_carriers(previous['carriers'])
        raw = base64.b64decode(runtime['source_b64'], validate=True)
        require(raw.count(b'<= 604800') == 1 and b'<= 86400' not in raw, 'RUNTIME_WEEK_FORM')
        carriers = rebind_carriers(previous['carriers'], operation, created, expiry,
                                  predecessor_window=previous['expires_at'] - previous['created_at'])
        validate_carriers(carriers)
        approved_helpers = helper_hashes(carriers)
    else:
        carriers = rebind_carriers(previous['carriers'], operation, created, expiry)
        approved_helpers = copy.deepcopy(previous['approved_helpers'])
    generation = dict(schema=SCHEMA, simulation_only=True, production_apply_allowed=False,
        operation=operation, parent_operation=previous['operation'], parent_sha256=digest(canonical(previous)),
        created_at=created, expires_at=expiry, forward_expires_at=expiry - 1, ports=copy.deepcopy(ports),
        runtime=runtime, paths=paths_for(operation, runtime['sha256']),
        approved_helpers=approved_helpers,
        destinations=copy.deepcopy(previous['destinations']),
        agent_module_b64=previous['agent_module_b64'], agent_module_sha256=previous['agent_module_sha256'],
        grant_specs=copy.deepcopy(previous['grant_specs']),
        carriers=carriers)
    old_resources, new_resources = resources(previous), resources(generation)
    retained = {category: old_resources[category] | set(previous.get('retained_resources', {}).get(category, []))
                for category in old_resources}
    for category in old_resources:
        require(not new_resources[category] & (retained[category] | set((occupied or {}).get(category, []))),
                'RESOURCE_CONFLICT_' + category.upper())
    generation['retained_resources'] = {category: sorted(values) for category, values in retained.items()}
    owner = copy.deepcopy(previous['owner'])
    watchdog = dict(schema=1, role='watchdog', issued_at=created, expires_at=expiry - 1,
                    ports=[ports[node] for node in NODES], audit=generation['paths']['audit'] + '/sessions')
    owner.update(issued_at=created, expires_at=expiry - 1, ports=[ports[node] for node in NODES],
                 guard=generation['paths']['guard_package'] + '/continuity_transport.py',
                 guard_config=generation['paths']['guard_package'] + '/watchdog.json',
                 guard_sha256=digest(canonical(watchdog)))
    generation.update(owner=owner, watchdog=watchdog)
    generation['login_launcher'] = dict(schema='fc-owner-login-integration-v1', operation=operation,
        unit=generation['paths']['owner_unit'], expires_at=expiry - 1,
        config_sha256=digest(canonical(owner)), runtime_sha256=generation['runtime']['sha256'],
        public_identity=copy.deepcopy(owner['key']), ssh=copy.deepcopy(owner['ssh']), pins=copy.deepcopy(owner['pins']),
        agent_contract='same-key-exactly-once-and-ssh-add-T-stable-owned-socket',
        policy='start-only-if-unit-not-found; never-restart-loaded-stopped-failed',
        install_allowed=False)
    generation['cleanup'] = dict(operation=operation, resources={key: sorted(value) for key, value in new_resources.items()},
        preserve_parent=previous['operation'], on_unknown='STOP_NO_REPLAY', executable=False)
    generation['grant_requests'] = {node: dict(operation=operation, expires_at=expiry,
        restrictions=copy.deepcopy(specs), installation_allowed=False) for node, specs in generation['grant_specs'].items()}
    generation['integration_gate'] = dict(live_prestate_required=True, agent_signature_required=True,
        ownership_receipts_required=True, grant_installation_required=True, login_installation_required=True,
        no_renewal=True, no_vpn_restart=True, acceptance='NOT_RUN')
    generation['predecessor_contract'] = dict(operation=previous['operation'],
        accepted_evidence_sha256=previous.get('accepted_evidence_sha256'),
        runtime_sha256=previous['runtime']['sha256'], expires_at=previous['expires_at'],
        forward_expires_at=previous['forward_expires_at'], resources={key: sorted(value) for key, value in old_resources.items()},
        owner_config_sha256=digest(canonical(previous['owner'])), required_headroom=MIN_HEADROOM,
        simulation_parent=previous['simulation_only'])
    generation['components'] = render_components(generation)
    generation['components_sha256'] = digest(canonical(generation['components']))
    return generation


def render_components(generation):
    components = copy.deepcopy(generation['carriers']['files'])

    def add(path, raw, scope='RU', mode=0o644):
        components[scope + ':' + path] = dict(path=path, scope=scope, mode=mode,
            sha256=digest(raw), bytes_b64=base64.b64encode(raw).decode(), installation_allowed=False)

    paths = generation['paths']
    for node in NODES:
        port = generation['ports'][node]
        socket = paths['sockets'][node]
        socket_unit = ('[Unit]\nDescription=Bounded Family Connect recovery ' + node + '\n[Socket]\n' +
                       'ListenStream=' + socket + '\nSocketMode=0660\nSocketUser=root\n' +
                       'SocketGroup=fc-load\nRemoveOnStop=yes\n')
        proxy_unit = ('[Service]\nExecStart=/usr/lib/systemd/systemd-socket-proxyd 127.0.0.1:' + str(port) +
                      '\nNoNewPrivileges=yes\nPrivateTmp=yes\nProtectSystem=strict\nProtectHome=yes\n')
        add('/run/systemd/system/' + paths['socket_units'][node], socket_unit.encode())
        add('/run/systemd/system/' + paths['proxy_units'][node], proxy_unit.encode())
    runtime = base64.b64decode(generation['runtime']['source_b64'], validate=True)
    add(paths['guard_package'] + '/continuity_transport.py', runtime)
    add(paths['guard_package'] + '/watchdog.json', canonical(generation['watchdog']), mode=0o600)
    add('owner-package/continuity_transport.py', runtime, scope='OWNER', mode=0o600)
    add('owner-package/owner.json', canonical(generation['owner']), scope='OWNER', mode=0o600)
    agent_module = base64.b64decode(generation['agent_module_b64'], validate=True)
    require(digest(agent_module) == generation['agent_module_sha256'], 'AGENT_CONTRACT_HASH')
    add('login/agent_contract.py', agent_module, scope='OWNER', mode=0o600)
    add('login/integration.json', canonical(generation['login_launcher']), scope='OWNER', mode=0o600)
    return components


def cleanup_scope(generation, operation, outcome):
    require(operation == generation['operation'] == generation['cleanup']['operation'], 'CLEANUP_SCOPE')
    require(outcome == 'VERIFIED_TERMINAL', 'UNKNOWN_NO_REPLAY')
    expected = {key: sorted(value) for key, value in resources(generation).items()}
    require(generation['cleanup']['resources'] == expected, 'CLEANUP_BINDING')
    require(all(not set(values) & set(generation['retained_resources'][category])
                for category, values in expected.items()), 'CLEANUP_PREDECESSOR_OVERLAP')
    return expected


def login_decision(generation, now, unit_state, agent_proof):
    require(generation['schema'] == SCHEMA, 'LOGIN_GENERATION')
    launcher = generation['login_launcher']
    require(launcher['operation'] == generation['operation'] and launcher['unit'] == generation['paths']['owner_unit']
            and launcher['expires_at'] == generation['forward_expires_at']
            and launcher['config_sha256'] == digest(canonical(generation['owner']))
            and launcher['runtime_sha256'] == generation['runtime']['sha256'], 'LOGIN_BINDING')
    require(generation['created_at'] <= now < launcher['expires_at'], 'LOGIN_EXPIRED')
    require(agent_proof.get('identity') == launcher['public_identity'] and
            agent_proof.get('key_count') == 1 and agent_proof.get('signature_valid') is True and
            agent_proof.get('owned_socket_stable') is True, 'LOGIN_AGENT_PROOF')
    return 'PREPARED_START_INTENT_ONLY' if unit_state == 'not-found' else 'PRESERVE_EXISTING_UNIT'


def offline_check(root, tools, trust, now, ports):
    previous = load_predecessor(root, tools, trust, now)
    route, services, verifier = legacy_components(tools)
    plan = json.loads((Path(root) / 'plan.json').read_bytes())
    plan['_sha256'] = trust['plan_sha256']
    failures = []
    for attempt in (lambda: route._previous_local(root, plan['week']['bundle'], plan['week']['previous_tools']),
                    lambda: services.build_carriers(dict(plan, carriers=previous['carriers']))):
        try:
            attempt()
        except RuntimeError as error:
            failures.append(str(error))
    require(failures == ['PREVIOUS_PLAN_IDENTITY', 'DAY_SOURCE_PREIMAGE:http-registration'], 'LEGACY_REGRESSION')
    first = prepare_generation(previous, now, 'preview-owner-week-' + uuid.uuid4().hex[:16], ports)
    occupied = resources(previous)
    next_ports = dict(nl1=max(ports.values()) + 1, nl2=max(ports.values()) + 2)
    second = prepare_generation(first, now + 1, 'preview-owner-week-' + uuid.uuid4().hex[:16], next_ports, occupied)
    return dict(result='OFFLINE_PREPARATION_PASS', production_readiness=False, integration_acceptance='NOT_RUN',
        legacy_refusals=failures, generations=[first, second], predecessor_sha256=trust['plan_sha256'],
        effects=dict(ssh=0, systemctl=0, network=0, production_mutations=0, production_plans=0))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline-check', action='store_true', required=True)
    parser.add_argument('--predecessor', type=Path, required=True)
    parser.add_argument('--legacy-tools', type=Path, required=True)
    parser.add_argument('--trust', type=Path, required=True)
    parser.add_argument('--trust-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--nl1-port', type=int, required=True)
    parser.add_argument('--nl2-port', type=int, required=True)
    arguments = parser.parse_args(argv)
    sys.dont_write_bytecode = True
    sys.addaudithook(no_external_effects)
    trust_metadata = binding(arguments.trust)
    require(trust_metadata['sha256'] == arguments.trust_sha256 and
            trust_metadata['uid'] == os.geteuid() and trust_metadata['mode'] == 0o600, 'TRUST_ANCHOR')
    trust = json.loads(read_bound(arguments.trust, trust_metadata))
    parent = arguments.output.parent.stat()
    require(parent.st_uid == os.geteuid() and stat.S_IMODE(parent.st_mode) == 0o700, 'PRIVATE_OUTPUT_REQUIRED')
    require(not arguments.output.exists() and arguments.output.parent.resolve() == arguments.output.parent.absolute(),
            'OUTPUT_EXISTS_OR_SYMLINK')
    result = offline_check(arguments.predecessor, arguments.legacy_tools, trust, int(time.time()),
                           dict(nl1=arguments.nl1_port, nl2=arguments.nl2_port))
    descriptor = os.open(arguments.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(canonical(result))
    print(json.dumps({key: value for key, value in result.items() if key != 'generations'}))


if __name__ == '__main__':
    main()
