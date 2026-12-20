"""Fresh rendering input; neither an installed predecessor nor admission."""

import base64
import copy
import json
from pathlib import Path
import re

from scripts import owner_week_successor as core


SCOPE = 'FRESH_ISOLATED_RENDERING_PARENT_V1'
ROLES = ('owner', 'root', 'load', 'http')
BIND_KEYS = ('path', 'sha256', 'uid', 'gid', 'mode')


def encoded_file(path, raw, mode):
    return dict(path=path, sha256=core.digest(raw), uid=0, gid=0, mode=mode,
                bytes_b64=base64.b64encode(raw).decode())


def file_reference(entry):
    return {name: entry[name] for name in BIND_KEYS}


def public_fingerprint(raw):
    words = raw.decode().strip().split()
    core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519', 'ISOLATED_PARENT_PUBLIC_KEY')
    blob = base64.b64decode(words[1], validate=True)
    core.require(len(blob) == 51 and blob[:19] == b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20',
                 'ISOLATED_PARENT_PUBLIC_KEY')
    return core.digest(blob)


def initialize(source, source_sha256, key_root, custody_sha256, operation, created):
    core.require(core.digest(core.canonical(source)) == source_sha256, 'ISOLATED_PARENT_SOURCE_CHANGED')
    core.require(re.fullmatch(r'preview-isolated-parent-[a-f0-9]{16}', operation), 'ISOLATED_PARENT_OPERATION')
    core.require(type(created) is int, 'WINDOW_TYPES')
    key_root = Path(key_root).absolute()
    custody_raw = core.read_bound(key_root / 'custody.json', core.binding(key_root / 'custody.json'))
    core.require(core.digest(custody_raw) == custody_sha256, 'ISOLATED_PARENT_CUSTODY_CHANGED')
    custody = json.loads(custody_raw)
    core.require(custody['scope'] == SCOPE and custody['operation'] == operation and
                 custody['network_mode'] == 'none' and custody['published_ports'] == [] and
                 custody['exit_code'] == 0 and custody['production_credentials'] == [], 'ISOLATED_PARENT_CUSTODY')
    core.require(set(custody['public_keys']) == set(ROLES), 'ISOLATED_PARENT_KEY_ROLES')
    public = {}
    for role in ROLES:
        public[role] = core.read_bound(key_root / (role + '.pub'), custody['public_keys'][role])
    fingerprints = {role: public_fingerprint(raw) for role, raw in public.items()}
    inherited = {entry['fingerprint'] for entries in source['grant_specs'].values() for entry in entries}
    core.require(len(set(fingerprints.values())) == 4 and not inherited & set(fingerprints.values()),
                 'ISOLATED_PARENT_FOREIGN_IDENTITY')
    core.require(public['owner'].split()[:2] != Path(source['owner']['key']['path']).read_bytes().split()[:2],
                 'ISOLATED_PARENT_FOREIGN_OWNER')
    runtime_raw = base64.b64decode(source['runtime']['source_b64'], validate=True)
    agent_raw = base64.b64decode(source['agent_module_b64'], validate=True)
    core.require(core.digest(runtime_raw) == source['runtime']['sha256'] and
                 core.digest(agent_raw) == source['agent_module_sha256'], 'ISOLATED_PARENT_RUNTIME_SOURCE')
    core.validate_carriers(source['carriers'])
    core.require(core.helper_hashes(source['carriers']) == source['approved_helpers'], 'APPROVED_HELPER_HASHES')
    expiry = created + core.WEEK
    roots = {role: '/var/lib/fc-profile-control/' + ('http-register-' + operation if role == 'http'
             else 'owner-control-' + operation + '-' + role) for role in ('root', 'load', 'http')}
    files = {}
    mapping = {}
    for role, parent in source['carriers']['roots'].items():
        for path, entry in source['carriers']['files'].items():
            if str(Path(path).parent) == parent and path.endswith(('.py', '.pyz')):
                destination = roots[role] + '/' + Path(path).name
                raw = base64.b64decode(entry['bytes_b64'], validate=True)
                files[destination] = encoded_file(destination, raw, entry['mode'])
                mapping[path] = files[destination]

    def reference(value):
        if isinstance(value, list):
            return [reference(item) for item in value]
        if isinstance(value, dict):
            if set(value) == set(BIND_KEYS) and value['path'] in mapping:
                core.require(value == file_reference(source['carriers']['files'][value['path']]),
                             'ISOLATED_PARENT_HELPER_REFERENCE')
                return file_reference(mapping[value['path']])
            return {name: reference(item) for name, item in value.items()}
        return value

    configs = {}
    for role, parent in roots.items():
        template = source['carriers']['configs'][role]
        config = dict(schema=1, issued_at=created, expires_at=expiry,
                      ssh=reference(template['ssh']), proxy=reference(template['proxy']),
                      bindings=reference(template['bindings']), routes=copy.deepcopy(template['routes']))
        for binding in config['bindings']:
            if binding['path'].endswith('/registration-key'):
                binding['sha256'] = custody['private_keys']['http']['sha256']
            elif binding['path'].endswith('/known_hosts'):
                binding['sha256'] = custody['rendering_pins']['sha256']
        if role == 'http':
            config.update(purpose='http-registration-continuity', stop_dispatch_at=expiry - 30)
        configs[role] = config
        raw = core.canonical(config)
        path = parent + '/route.json'
        files[path] = encoded_file(path, raw, 0o644)
        helper = parent + ('/carrier.pyz' if role == 'http' else '/owner_control_ssh.py')
        interpreter = '/usr/bin/python3.14' if role == 'http' else '/usr/bin/python3'
        options = ' -I' if role == 'root' else ' -I -S'
        wrapper = ('#!/bin/sh\nexec ' + interpreter + options + ' ' + helper + ' --config ' + path +
                   ' --sha256 ' + core.digest(raw) + ' -- "$@"\n').encode()
        files[parent + '/ssh'] = encoded_file(parent + '/ssh', wrapper, 0o755)
    carriers = dict(schema='fc-week-carriers-v2', operation=operation, issued_at=created, expires_at=expiry,
                    roots=roots, files=files, configs=configs,
                    load_view='/opt/apps/family_connect/server-load/owner-control-view-' + operation)
    core.validate_carriers(carriers)
    paths = core.paths_for(operation, source['runtime']['sha256'])
    watchdog = dict(schema=1, role='watchdog', issued_at=created, expires_at=expiry-1,
                    ports=[61212, 61196], audit=paths['audit'] + '/sessions')
    owner = dict(schema=1, role='owner', issued_at=created, expires_at=expiry-1,
        ports=[61212, 61196], host=source['owner']['host'], ssh_port=22,
        targets=copy.deepcopy(source['owner']['targets']), interpreter='/usr/bin/python3.14',
        ssh=copy.deepcopy(source['owner']['ssh']),
        key=dict(path=str(key_root / 'owner.pub'), **custody['public_keys']['owner']),
        pins=dict(path=str(key_root / 'rendering-known-hosts'), **custody['rendering_pins']),
        guard=paths['guard_package'] + '/continuity_transport.py',
        guard_config=paths['guard_package'] + '/watchdog.json', guard_sha256=core.digest(core.canonical(watchdog)))
    from scripts.owner_week_issuance_execution import native_initial_grant_specs
    grants = native_initial_grant_specs({role: public[role].decode() for role in ('root', 'load', 'http')})
    descriptor = dict(scope=SCOPE, simulation_only=True, rendering_only=True, accepted_generation=False,
        production_apply_allowed=False, production_credentials=[], operation=operation,
        created_at=created, expires_at=expiry, forward_expires_at=expiry-1,
        ports=dict(nl1=61212, nl2=61196), paths=paths, owner=owner, watchdog=watchdog,
        runtime=copy.deepcopy(source['runtime']), carriers=carriers, approved_helpers=core.helper_hashes(carriers),
        destinations=copy.deepcopy(source['destinations']), agent_module_b64=source['agent_module_b64'],
        agent_module_sha256=source['agent_module_sha256'], grant_specs=grants)
    result = dict(scope=SCOPE, operation=operation, source_sha256=source_sha256,
        source_role='APPROVED_CODE_AND_RENDERING_SCHEMA_ONLY_NOT_AUTHORITY_OR_LIVE_PRESTATE',
        custody_sha256=custody_sha256, key_root=str(key_root), fingerprints=fingerprints,
        descriptor=descriptor, descriptor_sha256=core.digest(core.canonical(descriptor)),
        actual_predecessor='NOT_INSTALLED', full_admission='NOT_COLLECTED')
    validate(result, operation, source_sha256, custody_sha256, created, source=source)
    return result


def validate(value, operation, source_sha256, custody_sha256, now, *, source):
    core.require(core.digest(core.canonical(source)) == source_sha256, 'ISOLATED_PARENT_SOURCE_CHANGED')
    core.require(value['scope'] == SCOPE and value['operation'] == operation and
                 value['source_sha256'] == source_sha256 and value['custody_sha256'] == custody_sha256 and
                 value['actual_predecessor'] == 'NOT_INSTALLED' and value['full_admission'] == 'NOT_COLLECTED',
                 'ISOLATED_PARENT_PROVENANCE')
    descriptor = value['descriptor']
    core.require(core.digest(core.canonical(descriptor)) == value['descriptor_sha256'], 'ISOLATED_PARENT_MANIFEST')
    core.require(descriptor['scope'] == SCOPE and descriptor['operation'] == operation and
                 descriptor['accepted_generation'] is False and descriptor['rendering_only'] is True and
                 descriptor['production_apply_allowed'] is False and descriptor['production_credentials'] == [],
                 'ISOLATED_PARENT_SCOPE')
    core.validate_parent_window(descriptor, now)
    core.require(descriptor['paths'] == core.paths_for(operation, descriptor['runtime']['sha256']),
                 'ISOLATED_PARENT_PATHS')
    core.require(core.digest(base64.b64decode(descriptor['runtime']['source_b64'], validate=True)) ==
                 descriptor['runtime']['sha256'], 'RUNTIME_HASH')
    core.validate_carriers(descriptor['carriers'])
    core.require(core.helper_hashes(descriptor['carriers']) == descriptor['approved_helpers'], 'APPROVED_HELPER_HASHES')
    core.require(descriptor['approved_helpers'] == core.helper_hashes(source['carriers']) and
                 descriptor['runtime'] == source['runtime'] and
                 descriptor['agent_module_b64'] == source['agent_module_b64'] and
                 descriptor['agent_module_sha256'] == source['agent_module_sha256'],
                 'ISOLATED_PARENT_SOURCE_COMPONENTS')
    for role, config in descriptor['carriers']['configs'].items():
        core.require(config['issued_at'] == descriptor['created_at'] and config['expires_at'] == descriptor['expires_at'],
                     'ISOLATED_PARENT_BINDING_WINDOW')
        parent = descriptor['carriers']['roots'][role]
        entry = descriptor['carriers']['files'][parent + '/route.json']
        core.require(base64.b64decode(entry['bytes_b64']) == core.canonical(config), 'ISOLATED_PARENT_CONFIG')
        wrapper = base64.b64decode(descriptor['carriers']['files'][parent + '/ssh']['bytes_b64'])
        core.require(wrapper.count(entry['sha256'].encode()) == 1, 'ISOLATED_PARENT_WRAPPER')
        if role == 'http':
            core.require(config['stop_dispatch_at'] == descriptor['expires_at'] - 30, 'HTTP_DISPATCH_BOUNDARY')
    core.require(descriptor['owner']['issued_at'] == descriptor['created_at'] and
                 descriptor['owner']['expires_at'] == descriptor['forward_expires_at'] and
                 descriptor['watchdog']['issued_at'] == descriptor['created_at'] and
                 descriptor['watchdog']['expires_at'] == descriptor['forward_expires_at'], 'ISOLATED_PARENT_OWNER_WINDOW')
    key_root = Path(value['key_root'])
    custody_raw = core.read_bound(key_root / 'custody.json', core.binding(key_root / 'custody.json'))
    core.require(core.digest(custody_raw) == custody_sha256, 'ISOLATED_PARENT_CUSTODY_CHANGED')
    custody = json.loads(custody_raw)
    public = {role: core.read_bound(key_root / (role + '.pub'), custody['public_keys'][role]) for role in ROLES}
    core.require({role: public_fingerprint(raw) for role, raw in public.items()} == value['fingerprints'],
                 'ISOLATED_PARENT_IDENTITY_CHANGED')
    core.require(descriptor['owner']['key'] == dict(path=str(key_root / 'owner.pub'), **custody['public_keys']['owner']) and
                 descriptor['owner']['pins'] == dict(path=str(key_root / 'rendering-known-hosts'), **custody['rendering_pins']),
                 'ISOLATED_PARENT_OWNER_IDENTITY')
    core.read_bound(key_root / 'rendering-known-hosts', custody['rendering_pins'])
    from scripts.owner_week_issuance_execution import native_initial_grant_specs
    core.require(descriptor['grant_specs'] == native_initial_grant_specs(
        {role: public[role].decode() for role in ('root', 'load', 'http')}), 'ISOLATED_PARENT_GRANTS')
    core.validate_destinations(descriptor)
    return descriptor
