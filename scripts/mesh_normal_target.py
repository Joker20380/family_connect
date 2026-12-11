"""Inactive mapped successor staging; activation requires separate pinned admission."""
import argparse
import ctypes
import errno
import grp
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import pwd
import re
import socket
import ssl
import stat
import subprocess
import sys
import time
import io
import zipfile

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.mesh_http_retirement import Budget, digest, read, require, save, sync_directory

ARCHIVE_SHA256 = '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'
CHAT_SHA256 = '74234eb8ef84e6d0a140a1da4f20f968c50f863ac815680b874e3799b65ad294'
PAID_SHA256 = 'ff4601aa3bb0990b4f8566aadde1fd6b12120bffbd912b4b901e2d77a114d6aa'
TLS_LIFECYCLE_SHA256 = '3cfe3d667a2a8577df838c10db7e97f140986e981dbe13d3a2b1fae1696d23ba'
LEGACY_CHAT_ROOT = '/opt/apps/family_connect/friends-access'
ASSETS = Path(__file__).resolve().parents[1] / 'deploy/friends/mesh-successor'
MACHINE_ID = Path('/etc/machine-id')
ROLES = ('signer', 'api', 'coordinator')
SNAPSHOT_FIELDS = ('capture_plan_sha256', 'capture_sha256', 'configuration_sha256', 'projection_sha256',
                   'applied_sha256', 'runtime_sha256', 'machine_id')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def absolute(value):
    path = Path(value)
    require(path.is_absolute() and path == path.resolve() and
            re.fullmatch(r'[a-zA-Z0-9_./-]+', str(path)), 'TARGET_PATH')
    return path


def within(value, root):
    path = absolute(value)
    require(root in path.parents, 'TARGET_MAPPING_ESCAPE')
    return path


def interpreter(value):
    path = Path(value)
    absolute(path.parent)
    require(re.fullmatch(r'[a-zA-Z0-9_./-]+', str(path)) and path.is_file() and os.access(path, os.X_OK),
            'TARGET_INTERPRETER')
    info = path.stat()
    require(info.st_uid == 0 and not info.st_mode & 0o022, 'TARGET_INTERPRETER_OWNER')
    return path


def pinned(binding):
    require(set(binding) == {'path', 'sha256'}, 'TARGET_PIN_SCHEMA')
    raw = read(absolute(binding['path']))
    require(digest(raw) == binding['sha256'], 'TARGET_PIN_CHANGED')
    return raw


def operational_digest(value):
    path = absolute(value)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and
                info.st_nlink == 1 and info.st_size <= 64 * 1024 * 1024, 'TARGET_OPERATIONAL_FILE')
        hasher = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            hasher.update(chunk)
        after = os.fstat(stream.fileno())
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink', 'st_size',
                  'st_mtime_ns', 'st_ctime_ns')
        require(all(getattr(after, field) == getattr(info, field) for field in fields),
                'TARGET_OPERATIONAL_FILE_CHANGED')
    return hasher.hexdigest()


def runtime_environment(python, operational_files):
    executable = interpreter(python)
    files = dict(operational_files)
    required = [executable.resolve()]
    configuration = executable.parent.parent / 'pyvenv.cfg'
    if configuration.is_file():
        required.append(configuration)
    for path in required:
        observed = operational_digest(path)
        require(files.get(str(path), observed) == observed, 'TARGET_OPERATIONAL_PIN_CHANGED')
        files[str(path)] = observed
    namespace = dict(schema='fc-mesh-runtime-namespace-v1', python=str(executable),
                     executable=str(executable.resolve()), prefix=str(executable.parent.parent),
                     pyvenv=str(configuration) if configuration.is_file() else None,
                     chat_root_adapter='PINNED_CHAT_SYNC_ROOT_BEFORE_ORIGINAL_74234',
                     api_root_adapter='ORIGINAL_8DC_ROOT_ARGUMENT', uid=0, gid=0)
    return files, namespace


def verify_operational(config):
    files = config['operational_files']
    require(isinstance(files, dict) and 1 <= len(files) <= 1024, 'TARGET_OPERATIONAL_FILES')
    for path, pin in files.items():
        require(isinstance(pin, str) and re.fullmatch('[a-f0-9]{64}', pin) and
                operational_digest(path) == pin, 'TARGET_OPERATIONAL_PIN_CHANGED')
    expected, namespace = runtime_environment(config['python'], files)
    require(files == expected and config['runtime_namespace'] == namespace, 'TARGET_RUNTIME_NAMESPACE')


def runtime_identity(config):
    namespace = config['runtime_namespace']
    require(str(Path(sys.executable).resolve()) == namespace['executable'] and
            sys.prefix == namespace['prefix'] and os.geteuid() == namespace['uid'] and
            os.getegid() == namespace['gid'], 'TARGET_PYTHON_NAMESPACE')
    modules = {}
    for name in ('RNS', 'cryptography'):
        module = importlib.import_module(name)
        path = str(absolute(module.__file__))
        observed = operational_digest(path)
        require(config['operational_files'].get(path) == observed, 'TARGET_IMPORT_PROVENANCE')
        modules[name] = dict(path=path, sha256=observed)
    return dict(schema='fc-mesh-runtime-identity-v1', executable=sys.executable,
                executable_realpath=namespace['executable'], prefix=sys.prefix, base_prefix=sys.base_prefix,
                uid=os.geteuid(), gid=os.getegid(), modules=modules,
                mount_namespace=os.readlink('/proc/self/ns/mnt'),
                cgroup=Path('/proc/self/cgroup').read_text(),
                operational_files_sha256=digest(canonical(config['operational_files'])))


def prepare_configuration(destination, *, root, target_root, mapping_template, archive, runtime_files,
                          node_config, coordinator_config, tls, read_checks, python, unit_prefix,
                          restricted_dir, auxiliary_units=None, publishers=None, machine_id=None,
                          cycle_seconds=600, max_cycles=1440, successor_receiver=None, api_bindings=None,
                          load_publisher=None, native_archive=None, operational_files=None):
    def binding(path):
        path = absolute(path)
        return dict(path=str(path), sha256=digest(read(path)))

    config = dict(schema='fc-mesh-normal-target-v1', root=str(absolute(root)),
                  target_root=str(absolute(target_root)), python=str(interpreter(python)),
                  machine_id=machine_id or read(MACHINE_ID).decode().strip(), unit_prefix=unit_prefix,
                  restricted_dir=restricted_dir, cycle_seconds=cycle_seconds, max_cycles=max_cycles,
                  mapping=dict(path=str(Path(target_root) / 'config/normal-api.json'), sha256=None,
                               template=binding(mapping_template)), archive=binding(archive),
                  runtime=dict(files={name: binding(path) for name, path in runtime_files.items()},
                               node_config=binding(node_config), coordinator_config=binding(coordinator_config)),
                  tls=tls, read_checks=read_checks,
                  barrier_units=[unit_prefix + '-' + name for name in
                                 ('api.service', 'chat.timer', 'chat.service', 'directory.timer', 'directory.service')],
                  auxiliary_units={name: binding(path) for name, path in (auxiliary_units or {}).items()})
    config['operational_files'], config['runtime_namespace'] = runtime_environment(python, operational_files or {})
    verify_operational(config)
    original_node = json.loads(pinned(config['runtime']['node_config']))
    config['runtime']['native_archive'] = binding(native_archive or original_node['api_archive'])
    if publishers is not None:
        require(not auxiliary_units, 'TARGET_AUXILIARY_DUAL_AUTHORITY')
        config['publishers'] = publishers
    if successor_receiver is not None:
        require(set(successor_receiver) == {'script', 'plan'}, 'TARGET_RECEIVER_BINDINGS')
        for value in successor_receiver.values():
            pinned(value)
        config['successor_receiver'] = successor_receiver
    if api_bindings is not None:
        config['api_bindings'] = api_bindings
    if load_publisher is not None:
        config['load_publisher'] = load_publisher
    require(config['archive']['sha256'] == ARCHIVE_SHA256, 'TARGET_ACCEPTED_ARCHIVE')
    barrier_units(config)
    mapped_configs(config, json.loads(pinned(config['mapping']['template'])))
    destination = absolute(destination)
    if destination.exists():
        require(json.loads(read(destination)) == config, 'TARGET_CONFIG_ALREADY_BOUND')
    else:
        save(destination, config)
    return binding(destination)


def load(plan_path, pin, *, history=False, stage_only=False):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    raw = read(absolute(plan_path))
    require(digest(raw) == pin, 'OPERATION_PLAN_PIN')
    plan = json.loads(raw)
    require(plan['schema'] == 'fc-mesh-transfer-operation-v1' and
            re.fullmatch(r'[a-z0-9-]{16,96}', plan['operation']) and
            all(re.fullmatch('[a-f0-9]{64}', plan[name]) for name in ('manifest_sha256', 'source_sha256')),
            'OPERATION_PLAN_SCHEMA')
    require(type(plan['expires_at']) in (int, float) and math.isfinite(plan['expires_at']), 'OPERATION_EXPIRY')
    budget = Budget(time.time() + 120 if history else plan['expires_at'])
    budget.remaining()
    config = json.loads(pinned(plan['pinnedconfigs']['normal_target']))
    require(config['schema'] == 'fc-mesh-normal-target-v1', 'TARGET_CONFIG_SCHEMA')
    require(read(MACHINE_ID).decode().strip() == config['machine_id'], 'TARGET_MACHINE')
    root, target = absolute(config['root']), absolute(config['target_root'])
    require(root != target and root not in target.parents and target not in root.parents,
            'TARGET_RUNTIME_OVERLAP')
    require(config['tls']['port'] == 8443, 'TARGET_PERMANENT_PORT')
    require(type(config.get('cycle_seconds', 600)) is int and
            1 <= config.get('cycle_seconds', 600) <= 600, 'TARGET_CYCLE_DEADLINE')
    interpreter(config['python'])
    verify_operational(config)
    require(config['archive']['sha256'] == ARCHIVE_SHA256, 'TARGET_ACCEPTED_ARCHIVE')
    binding = config['mapping']
    if binding['sha256'] is None:
        require(set(binding) == {'path', 'sha256', 'template'}, 'TARGET_MAPPING_TEMPLATE_REQUIRED')
        require(absolute(binding['path']) == target / 'config/normal-api.json', 'TARGET_MAPPING_BINDING')
        template = json.loads(pinned(binding['template']))
        require(template['plan_sha256'] is None and template['capture_sha256'] is None,
                'TARGET_MAPPING_TEMPLATE_SLOTS')
        config['_stage_mapping'] = template
        config['_stage_mapping_pin'] = None
        config['_mapping_template_pin'] = binding['template']['sha256']
        if stage_only:
            mapping = template
        else:
            raw = read(binding['path'])
            mapping = json.loads(raw)
            expected = dict(template, plan_sha256=mapping['plan_sha256'], capture_sha256=mapping['capture_sha256'])
            require(mapping == expected and all(re.fullmatch('[a-f0-9]{64}', mapping[name])
                    for name in ('plan_sha256', 'capture_sha256')), 'TARGET_MAPPING_TEMPLATE_CHANGED')
            config['mapping'] = dict(path=binding['path'], sha256=digest(raw))
    else:
        mapping = json.loads(pinned(binding))
        config['_stage_mapping'] = mapping
        config['_stage_mapping_pin'] = binding['sha256']
        config['_mapping_template_pin'] = None
    require(absolute(config['mapping']['path']) == target / 'config/normal-api.json' and
            mapping['schema'] == 'fc-mesh-normal-api-mapping-v1' and
            mapping['operation'] == plan['operation'] and mapping['activation_permitted'] is False,
            'TARGET_MAPPING_BINDING')
    for name in ('root', 'notices_export'):
        within(target / mapping[name], target)
    within(target / config['restricted_dir'], target)
    budget.remaining()
    return plan, config, mapping, budget


def result(plan, pin, config, outcome, pins, *, package=False):
    effect_id = digest(canonical(dict(operation=plan['operation'], plan_sha256=pin,
                                      config_sha256=plan['pinnedconfigs']['normal_target']['sha256'])))
    mapping = config['_stage_mapping'] if package else json.loads(pinned(config['mapping']))
    response = dict(schema='fc-mesh-normal-target-result-v1', operation=plan['operation'], plan_sha256=pin,
                manifest_sha256=plan['manifest_sha256'], source_sha256=plan['source_sha256'],
                expires_at=plan['expires_at'],
                capture_plan_sha256=mapping['plan_sha256'], capture_sha256=mapping['capture_sha256'],
                configuration_sha256=config['_stage_mapping_pin'] if package else config['mapping']['sha256'],
                projection_sha256=mapping['projection_sha256'], applied_sha256=None,
                runtime_sha256=plan['pinnedconfigs']['normal_target']['sha256'], machine_id=config['machine_id'],
                result=outcome, effect_id=effect_id, pins=pins, activation_permitted=False,
                first_effect_scope='NATIVE_OWNER_ONLY', earlier_api_publication_effects_possible=True,
                authoritative_effect_absence_proven=False, old_writer_reopen_permitted=False,
                runtime_scope=('API_SIGNER_COORDINATOR_PUBLISHERS_TLS' if config.get('publishers') is not None
                               else 'API_SIGNER_COORDINATOR_ONLY'),
                continuity_qualified=False, production_freeze_permitted=False,
                load_contract=dict(result=('NO_CURRENT_SAMPLE' if config.get('load_publisher') else
                    'UNAVAILABLE_NO_SUCCESSOR_SAMPLER'), current=False,
                    publisher=config.get('load_publisher'), historical_state='NOT_EXPOSED_AS_CURRENT'),
                retention_policy=dict(max_cycles=config.get('max_cycles', 1440),
                    max_publications=config.get('max_publications', 10000),
                    settled='AUTOMATIC_LOSSLESS_ARCHIVE_DURABLE_CHECKPOINT',
                    exhaustion='REFUSE_UNKNOWN_OR_DISK_PRESSURE_RETAIN_ALL_EVIDENCE'),
                certificate_lifecycle=dict(mode='RETAINED_RENEWAL_NEW_LISTENER_OBSERVER',
                    renewal_source_sha256=config['tls'].get('lifecycle', {}).get('sha256'),
                    renewal_schedule_qualified=False))
    if package:
        return dict(response, capture_binding='PENDING_APPLIED_MAPPING')
    applied_path = Path(config['target_root']) / 'applied.json'
    descriptor = os.open(applied_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and
                info.st_nlink == 1 and info.st_size <= 32 * 1024 * 1024, 'TARGET_APPLIED_RECEIPT')
        raw = stream.read(32 * 1024 * 1024 + 1)
    require(len(raw) <= 32 * 1024 * 1024, 'TARGET_APPLIED_RECEIPT_SIZE')
    applied = json.loads(raw)
    require(applied['operation'] == plan['operation'] and applied['result'] == 'TARGET_APPLIED_INACTIVE' and
            applied['activation_permitted'] is False and applied['configuration_sha256'] == config['mapping']['sha256'] and
            applied['plan_sha256'] == mapping['plan_sha256'] and applied['capture_sha256'] == mapping['capture_sha256'],
            'TARGET_APPLIED_BINDING')
    return dict(response, applied_sha256=digest(raw), capture_binding='BOUND_APPLIED_MAPPING')


def write_bytes(path, raw, mode=0o600):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def unit_name(role, config):
    require(re.fullmatch(r'fc-mesh-successor-[a-z0-9-]+', config['unit_prefix']), 'TARGET_UNIT_SCOPE')
    return config['unit_prefix'] + '-' + role + '.service'


def barrier_units(config):
    names = config['barrier_units']
    suffixes = ('.service', '.timer', '.service', '.timer', '.service')
    require(len(names) == 5 and len(set(names)) == 5 and names[0] == unit_name('api', config) and
            all(re.fullmatch(re.escape(config['unit_prefix']) + r'-[a-z0-9-]+' + re.escape(suffix), name)
                for name, suffix in zip(names, suffixes)) and
            not {unit_name('signer', config), unit_name('coordinator', config)} & set(names), 'TARGET_BARRIER_UNITS')
    if config.get('publishers') is not None:
        require(not config['auxiliary_units'] and names == [config['unit_prefix'] + '-' + name for name in
                ('api.service', 'chat.timer', 'chat.service', 'directory.timer', 'directory.service')],
                'TARGET_PUBLISHER_BARRIER')
    else:
        require(set(config['auxiliary_units']) == set(names[1:]), 'TARGET_BARRIER_SOURCES_REQUIRED')
    return names


def mapped_configs(config, mapping):
    root, target = Path(config['root']), Path(config['target_root'])
    node = json.loads(pinned(config['runtime']['node_config']))
    coordinator = json.loads(pinned(config['runtime']['coordinator_config']))
    require(node['service_units'] == barrier_units(config), 'TARGET_BARRIER_MAPPING')
    require(node['role'] == 'RU', 'TARGET_LOGICAL_AUTHORITY')
    require(absolute(node['live']) == target / config['restricted_dir'] and
            absolute(node['database']) == target / mapping['root'] / 'access.db', 'TARGET_NODE_MAPPING')
    for name in ('live', 'database', 'state', 'anchor'):
        within(node[name], target)
    within(coordinator['coordinator_state'], target)
    require(coordinator['approved_leaf_crl_schedule'] is True, 'TARGET_SCHEDULE_POLICY')
    require(set(node['source_files']) <= set(config['runtime']['files']), 'TARGET_RUNTIME_MANIFEST')
    require(all(node['source_files'][name] == config['runtime']['files'][name]['sha256']
                for name in node['source_files']), 'TARGET_RUNTIME_MANIFEST')
    require(node['source_sha256'] == digest(canonical(node['source_files'])), 'TARGET_RUNTIME_SOURCE_PIN')
    require('online' not in node, 'TARGET_ONLINE_RUNTIME_NOT_QUALIFIED')
    native = config['runtime']['native_archive']
    require(node['api_sha256'] == native['sha256'], 'TARGET_NATIVE_ARCHIVE_BINDING')
    node.update(api_archive=str(root / 'application/native-api.pyz'))
    coordinator['node_config'] = str(root / 'config/node.json')
    if config.get('publishers') is not None:
        require(coordinator['schema'] == 2 and node['gateway_slot'] == 'RU', 'TARGET_PUBLISHER_GATEWAY_SET')
        node['snapshot_target'] = coordinator['ssh']['target']
    return node, coordinator


def publisher_artifacts(config, mapping, node, coordinator):
    publishers = config['publishers']
    require(set(publishers) == {'chat', 'paid', 'directory'}, 'TARGET_PUBLISHER_SET')
    chat, paid = publishers['chat'], publishers['paid']
    require(set(chat) == {'script', 'imports', 'bindings'} and set(paid) == {'archive', 'commands'} and
            set(publishers['directory']) == {'routes'}, 'TARGET_PUBLISHER_SCHEMA')
    require(chat['script']['sha256'] == CHAT_SHA256 and paid['archive']['sha256'] == PAID_SHA256,
            'TARGET_PUBLISHER_GENERATION')
    api_bindings = config.get('api_bindings')
    require(isinstance(api_bindings, dict) and set(api_bindings) ==
            {'registration_entry', 'registration_key', 'registration_hosts'}, 'TARGET_API_SUCCESSOR_ROUTES')
    root = Path(config['root'])
    files = {'publisher.py': read(ASSETS / 'publisher.py'),
             'application/chat-sync.py': pinned(chat['script']),
             'application/paid-reconcile.pyz': pinned(paid['archive']),
             'config/paid-commands.json': canonical(json.loads(pinned(paid['commands'])))}
    for name, binding in api_bindings.items():
        files['config/api/' + name] = pinned(binding)
    receiver = json.loads(pinned(config['successor_receiver']['plan']))
    route = receiver['endpoints']['NL1']['route']
    require(route['identity'] == api_bindings['registration_key'] and
            route['known_hosts'] == api_bindings['registration_hosts'] and
            route['command'] == 'register' and route['port'] == 22 and route['user'] == 'root',
            'TARGET_API_LOCAL_RECEIVER_BINDING')
    arguments = ['/usr/bin/ssh', '-F', '/dev/null', '-i', route['identity']['path'], '-o', 'IdentitiesOnly=yes',
                 '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
                 '-o', 'UserKnownHostsFile=' + route['known_hosts']['path'], 'root@' + route['host'], 'register']
    files['api-register.py'] = ('import os\nos.execv(' + repr(arguments[0]) + ', ' + repr(arguments) + ')\n').encode()
    required = {'control/friends/__init__.py', 'control/friends/chat_sync.py',
                'control/friends/chat.py', 'control/friends/access.py'}
    require(required <= set(chat['imports']) and len(chat['imports']) <= 512, 'TARGET_CHAT_IMPORTS')
    for name, binding in chat['imports'].items():
        require(re.fullmatch(r'[a-zA-Z0-9_/]+\.py', name) and not name.startswith('/') and
                '..' not in Path(name).parts, 'TARGET_CHAT_IMPORT_PATH')
        files['chat-imports/' + name] = pinned(binding)
    require({'chat-node.json', 'chat-sync-key', 'chat-known-hosts'} <= set(chat['bindings']) and
            set(chat['bindings']) <= {'chat-node.json', 'chat-sync-key', 'chat-known-hosts',
                                     'chat-support.json', 'support-inventory-hmac.key'}, 'TARGET_CHAT_BINDINGS')
    for name, binding in chat['bindings'].items():
        files['config/chat/' + name] = pinned(binding)
    routes = json.loads(pinned(publishers['directory']['routes']))
    expected_routes = {'nl-amsterdam-1': dict(gateway=node['gateway_ids']['NL'], ssh=coordinator['ssh']),
                       'nl-amsterdam-2': dict(gateway=node['gateway_ids']['NL2'], ssh=coordinator['secondary']['ssh'])}
    require(routes == dict(schema=1, gateways=expected_routes), 'TARGET_DIRECTORY_ROUTES')
    files['config/gateway-routes.json'] = canonical(routes)
    files['config/publishers.json'] = canonical(dict(root=str(root), target_root=config['target_root'],
             access=str(Path(config['target_root']) / mapping['root']), legacy_chat_root=LEGACY_CHAT_ROOT,
             chat_bindings=sorted(chat['bindings']), expected_gateways=node['gateway_ids'],
             primary_ssh=coordinator['ssh'], cycle_seconds=60,
             chat_root_adapter=config['runtime_namespace']['chat_root_adapter'],
             chat_sync_sha256=chat['imports']['control/friends/chat_sync.py']['sha256']))
    require('scheduled_evaluate.py' in config['runtime']['files'], 'TARGET_DIRECTORY_RUNTIME_REQUIRED')
    require(sum(len(raw) for raw in files.values()) <= 32 * 1024 * 1024, 'TARGET_PUBLISHER_SIZE')
    return files


def artifacts(plan_path, pin, plan, config, mapping):
    root = Path(config['root'])
    node, coordinator = mapped_configs(config, mapping)
    runner = read(ASSETS / 'runner.py')
    files = {'runner.py': runner, 'scripts/__init__.py': b'',
             'scripts/mesh_normal_target.py': read(Path(__file__).resolve()),
             'scripts/mesh_http_retirement.py': read(Path(__file__).resolve().with_name('mesh_http_retirement.py')),
             'scripts/mesh_runtime_history.py': read(Path(__file__).resolve().with_name('mesh_runtime_history.py')),
             'application/friends-http.pyz': pinned(config['archive']),
             'application/native-api.pyz': pinned(config['runtime']['native_archive']),
             'config/node.json': canonical(node),
             'config/coordinator.json': canonical(coordinator)}
    with zipfile.ZipFile(io.BytesIO(files['application/friends-http.pyz'])) as archive:
        files['gate_runtime.py'] = archive.read('control/capture_gate.py')
    if config['tls'].get('lifecycle') is not None:
        require(config['tls']['lifecycle']['sha256'] == TLS_LIFECYCLE_SHA256, 'TARGET_TLS_LIFECYCLE_GENERATION')
        files['config/tls-lifecycle.source'] = pinned(config['tls']['lifecycle'])
    for name, binding in config['runtime']['files'].items():
        require(re.fullmatch(r'[a-z][a-z0-9_]*\.py', name), 'TARGET_MODULE_NAME')
        files['application/' + name] = pinned(binding)
    require({'node.py', 'runtime_controller.py', 'production_controller.py', 'production_transport.py'} <=
            set(config['runtime']['files']), 'TARGET_RUNTIME_INCOMPLETE')
    if config.get('publishers') is not None:
        files.update(publisher_artifacts(config, mapping, node, coordinator))
    if config.get('successor_receiver') is not None:
        require(set(config['successor_receiver']) == {'script', 'plan'}, 'TARGET_RECEIVER_BINDINGS')
        for name, binding in config['successor_receiver'].items():
            files['config/receiver-' + name + '.source'] = pinned(binding)
    if config.get('load_publisher') is not None:
        load_config = config['load_publisher']
        require(set(load_config) == {'script', 'config', 'identity', 'output'}, 'TARGET_LOAD_CONFIG')
        output = absolute(load_config['output'])
        require(Path(config['target_root']) not in output.parents and root not in output.parents,
                'TARGET_LOAD_DERIVED_ONLY')
        for name in ('script', 'config'):
            files['config/load-' + name + '.source'] = pinned(load_config[name])
        fields = dict(ROOT=str(root), PYTHON=str(interpreter(config['python'])),
                      OUTPUT_PARENT=str(output.parent), SERVICE_UNIT=unit_name('load', config))
        for suffix in ('service', 'timer'):
            text = read(ASSETS / ('load.' + suffix + '.in')).decode()
            for name, value in fields.items():
                text = text.replace('@' + name + '@', value)
            require('@' not in text, 'TARGET_TEMPLATE_PLACEHOLDER')
            files['units/' + config['unit_prefix'] + '-load.' + suffix] = text.encode()
            if suffix == 'service':
                probe = text.replace('ConditionPathExists=' + str(root) + '/activation.json\n', '')
                probe = probe.replace('Description=Admitted successor physical-role load samples',
                                      'Description=Read-only successor load sandbox qualification')
                probe = probe.replace('/config/binding.json load\n', '/config/binding.json load-check\n')
                files['units/' + unit_name('load-probe', config)] = probe.encode()
    for role in (*ROLES, 'tls-reload'):
        template = read(ASSETS / (role + '.service.in')).decode()
        replacements = dict(ROOT=str(root), PYTHON=str(interpreter(config['python'])), PLAN=str(absolute(plan_path)),
                            PIN=pin, TARGET=str(Path(config['target_root'])),
                            TLS=str(absolute(config['tls']['root'])),
                            API_UNIT=unit_name('api', config), SIGNER_UNIT=unit_name('signer', config))
        for name, value in replacements.items():
            template = template.replace('@' + name + '@', value)
        require('@' not in template, 'TARGET_TEMPLATE_PLACEHOLDER')
        files['units/' + unit_name(role, config)] = template.encode()
    template = read(ASSETS / 'namespace-probe.service.in').decode()
    for name, value in replacements.items():
        template = template.replace('@' + name + '@', value)
    template = template.replace('@LEGACY@', LEGACY_CHAT_ROOT)
    require('@' not in template, 'TARGET_TEMPLATE_PLACEHOLDER')
    files['units/' + unit_name('namespace-probe', config)] = template.encode()
    for name, binding in config['auxiliary_units'].items():
        files['units/' + name] = pinned(binding)
    timer = read(ASSETS / 'coordinator.timer.in').decode()
    timer = timer.replace('@ROOT@', str(root)).replace('@COORDINATOR_UNIT@', unit_name('coordinator', config))
    files['units/' + config['unit_prefix'] + '-coordinator.timer'] = timer.encode()
    if config.get('publishers') is not None:
        replacements = dict(ROOT=str(root), PYTHON=str(interpreter(config['python'])),
                            TARGET=config['target_root'], ACCESS=str(Path(config['target_root']) / mapping['root']),
                            LEGACY=LEGACY_CHAT_ROOT, TLS=absolute(config['tls']['root']).as_posix(),
                            CERTIFICATE=config['tls']['certificate'], PRIVATE_KEY=config['tls']['private_key'],
                            TLS_LIVE=str(Path(config['tls']['certificate']).parent),
                            TLS_RELOAD_UNIT=unit_name('tls-reload', config))
        for role in ('chat', 'directory', 'paid'):
            text = read(ASSETS / 'publisher.service.in').decode()
            extra = ''
            if role == 'chat':
                extra = 'BindReadOnlyPaths=' + str(root / 'chat-imports') + ':' + LEGACY_CHAT_ROOT + '/app\n'
                for name in sorted(config['publishers']['chat']['bindings']):
                    extra += 'BindReadOnlyPaths=' + str(root / 'config/chat' / name) + ':' + replacements['ACCESS'] + '/' + name + '\n'
            fields = dict(replacements, ROLE=role, NAMESPACE=extra, SERVICE_UNIT=unit_name(role, config),
                          TIMER_DEPENDENCIES=('Wants=' + config['unit_prefix'] + '-chat.timer' if role == 'directory' else ''))
            for name, value in fields.items():
                text = text.replace('@' + name + '@', value)
            require('@' not in text, 'TARGET_TEMPLATE_PLACEHOLDER')
            files['units/' + unit_name(role, config)] = text.encode()
            if role == 'chat':
                api_name = 'units/' + unit_name('api', config)
                namespace = extra
                namespace += 'BindReadOnlyPaths=' + str(root / 'config/paid-commands.json') + ':' + replacements['ACCESS'] + '/transport-commands.json\n'
                legacy_registration = '/opt/apps/family_connect/friends-awg/'
                for source, destination in (('api-register.py', 'awg-gateway.py'),
                    ('config/api/registration_key', 'registration-key'), ('config/api/registration_hosts', 'known_hosts')):
                    namespace += 'BindReadOnlyPaths=' + str(root / source) + ':' + legacy_registration + destination + '\n'
                files[api_name] += ('\nPrivateMounts=yes\n' + namespace).encode()
            text = read(ASSETS / 'publisher.timer.in').decode()
            for name, value in fields.items():
                text = text.replace('@' + name + '@', value)
            files['units/' + config['unit_prefix'] + '-' + role + '.timer'] = text.encode()
        for suffix in ('path', 'timer'):
            text = read(ASSETS / ('tls-reload.' + suffix + '.in')).decode()
            for name, value in replacements.items():
                text = text.replace('@' + name + '@', value)
            require('@' not in text, 'TARGET_TEMPLATE_PLACEHOLDER')
            files['units/' + config['unit_prefix'] + '-tls-reload.' + suffix] = text.encode()
    files['config/binding.json'] = canonical(dict(plan_path=str(plan_path), plan_sha256=pin,
                                                 operation=plan['operation'])) + b'\n'
    return files


def stage(plan_path, pin):
    plan, config, mapping, budget = load(plan_path, pin, stage_only=True)
    load_identity = load_preflight(config, budget) if config.get('load_publisher') else None
    root = Path(config['root'])
    files = artifacts(plan_path, pin, plan, config, mapping)
    pins = dict(config=plan['pinnedconfigs']['normal_target']['sha256'], mapping=config['mapping']['sha256'],
                mapping_template=config['_mapping_template_pin'],
                archive=ARCHIVE_SHA256, signer_source=json.loads(files['config/node.json'])['source_sha256'],
                native_archive=config['runtime']['native_archive']['sha256'],
                artifacts={name: digest(raw) for name, raw in files.items()})
    response = result(plan, pin, config, 'STAGED_INACTIVE', pins, package=True)
    if root.exists():
        require((root / 'staged.json').is_file(), 'TARGET_PARTIAL_STAGE_RETAINED')
        require(json.loads(read(root / 'staged.json')) == response, 'TARGET_STAGE_BINDING')
        verify_files(root, response, budget)
        require(not (root / 'activation-intent.json').exists(), 'TARGET_ALREADY_ATTEMPTED')
        budget.remaining()
        return response
    require(all(parent.stat().st_uid == 0 and not parent.stat().st_mode & 0o022 for parent in root.parents),
            'TARGET_RUNTIME_ANCESTOR')
    root.mkdir(mode=0o700)
    sync_directory(root.parent)
    save(root / 'stage-intent.json', response)
    if load_identity is not None:
        save(root / 'load-preflight.json', dict(load_identity, operation=plan['operation'], plan_sha256=pin,
             effect_id=response['effect_id'], at=time.time()))
    for directory in ('scripts', 'application', 'config', 'units', 'records'):
        (root / directory).mkdir(mode=0o700)
        sync_directory(root)
    for name, raw in files.items():
        budget.remaining()
        (root / name).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_bytes(root / name, raw)
    budget.remaining()
    save(root / 'staged.json', response)
    budget.remaining()
    return response


def verify_files(root, response, budget):
    for name, checksum in response['pins']['artifacts'].items():
        require(digest(read(within(root / name, root))) == checksum, 'TARGET_STAGED_BYTES_CHANGED')
        budget.remaining()


def staged_receipt(plan, pin, config, budget, *, bind=False):
    root = Path(config['root'])
    receipt = json.loads(read(root / 'staged.json'))
    expected = result(plan, pin, config, 'STAGED_INACTIVE', receipt['pins'], package=True)
    require(receipt == expected, 'TARGET_STAGE_BINDING')
    verify_files(root, receipt, budget)
    resolved = result(plan, pin, config, 'STAGED_INACTIVE', dict(receipt['pins'], mapping=config['mapping']['sha256']))
    binding_path = root / 'capture-binding.json'
    if binding_path.exists():
        require(json.loads(read(binding_path)) == resolved, 'TARGET_CAPTURE_BINDING_CHANGED')
    else:
        require(bind, 'TARGET_CAPTURE_NOT_BOUND')
        budget.remaining()
        save(binding_path, resolved)
    budget.remaining()
    return resolved


def bind(plan_path, pin):
    plan, config, mapping, budget = load(plan_path, pin)
    root = Path(config['root'])
    require(not (root / 'activation-intent.json').exists() and not (root / 'gate').exists(), 'TARGET_ALREADY_ATTEMPTED')
    receipt = staged_receipt(plan, pin, config, budget, bind=True)
    budget.remaining()
    return dict(receipt, result='BOUND_INACTIVE')


def actual_readable(path, identity, budget):
    account = pwd.getpwnam(identity['name'])
    require(account.pw_uid == identity['uid'] and account.pw_gid == identity['gid'] and
            grp.getgrgid(identity['gid']).gr_gid == identity['gid'], 'TARGET_UID_CHANGED')
    path = absolute(path)
    child = os.fork()
    if child == 0:
        try:
            os.setgroups([])
            os.setgid(identity['gid'])
            os.setuid(identity['uid'])
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            info = os.fstat(descriptor)
            require(stat.S_ISREG(info.st_mode), 'TARGET_READ_TYPE')
            os.read(descriptor, 1)
            os.close(descriptor)
            os._exit(0)
        except BaseException:
            os._exit(1)
    try:
        while True:
            pid, status_code = os.waitpid(child, os.WNOHANG)
            if pid:
                child = None
                require(os.WIFEXITED(status_code) and os.WEXITSTATUS(status_code) == 0,
                        'TARGET_ACTUAL_UID_READ_DENIED')
                break
            budget.remaining()
            time.sleep(.01)
    finally:
        if child is not None:
            os.kill(child, 9)
            os.waitpid(child, 0)
    budget.remaining()


def load_interpreter(config):
    executable = str(absolute(config['runtime_namespace']['executable']))
    require(config['operational_files'].get(executable) == operational_digest(executable),
            'TARGET_LOAD_INTERPRETER_PIN')
    return str(interpreter(executable))


def drop_load_identity(identity):
    library = ctypes.CDLL(None, use_errno=True)
    require(library.prctl(38, 1, 0, 0, 0) == 0, 'TARGET_LOAD_NO_NEW_PRIVILEGES')
    require(library.prctl(47, 4, 0, 0, 0) == 0, 'TARGET_LOAD_AMBIENT_CLEAR')
    for capability in range(64):
        present = library.prctl(23, capability, 0, 0, 0)
        if present == -1 and ctypes.get_errno() == errno.EINVAL:
            break
        require(present in (0, 1), 'TARGET_LOAD_CAPABILITY_READ')
        if present:
            require(library.prctl(24, capability, 0, 0, 0) == 0, 'TARGET_LOAD_CAPABILITY_DROP')
    os.setgroups([])
    os.setgid(identity['gid'])
    os.setuid(identity['uid'])
    class Header(ctypes.Structure):
        _fields_ = [('version', ctypes.c_uint32), ('pid', ctypes.c_int)]
    class Data(ctypes.Structure):
        _fields_ = [('effective', ctypes.c_uint32), ('permitted', ctypes.c_uint32), ('inheritable', ctypes.c_uint32)]
    header = Header(0x20080522, 0)
    values = (Data * 2)()
    library.capset.argtypes = [ctypes.POINTER(Header), ctypes.POINTER(Data)]
    library.capset.restype = ctypes.c_int
    require(library.capset(ctypes.byref(header), values) == 0, 'TARGET_LOAD_CAPSET_CLEAR')
    observed = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
    require(all(int(observed[name], 16) == 0 for name in ('CapInh', 'CapEff', 'CapPrm', 'CapBnd', 'CapAmb')) and
            observed['NoNewPrivs'].strip() == '1', 'TARGET_LOAD_CAPABILITIES')


def load_preflight(config, budget):
    settings = config['load_publisher']
    identity = settings['identity']
    account = pwd.getpwnam(identity['name'])
    require((account.pw_uid, account.pw_gid) == (identity['uid'], identity['gid']) == (993, 980),
            'TARGET_LOAD_IDENTITY')
    for name in ('script', 'config'):
        pinned(settings[name])
    executable = load_interpreter(config)
    code = '''import hashlib,importlib.util,json,os,sys
from pathlib import Path
script,script_pin,configuration,configuration_pin,output=sys.argv[1:]
assert hashlib.sha256(Path(script).read_bytes()).hexdigest()==script_pin
spec=importlib.util.spec_from_file_location('pinned_load_preflight',script)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
module.plan_read(Path(configuration),configuration_pin,Path(output))
status=dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines())
caps={name:int(status[name],16) for name in ('CapInh','CapEff','CapPrm','CapBnd','CapAmb')}
assert all(value==0 for value in caps.values()) and status['NoNewPrivs'].strip()=='1'
print(json.dumps(dict(result='LOAD_EXEC_INPUTS_VERIFIED_NO_SAMPLE',uid=os.geteuid(),gid=os.getegid(),pid=os.getpid(),
groups=os.getgroups(),executable=str(Path('/proc/self/exe').resolve()),capabilities=caps,
cgroup=Path('/proc/self/cgroup').read_text(),
no_new_privileges=True,script_sha256=script_pin,config_sha256=configuration_pin,business_effect=False)))
'''
    completed = subprocess.run([executable, '-I', '-B', '-c', code, settings['script']['path'],
        settings['script']['sha256'], settings['config']['path'], settings['config']['sha256'], settings['output']],
        capture_output=True, timeout=min(10, budget.remaining()), preexec_fn=lambda: drop_load_identity(identity))
    budget.remaining()
    require(completed.returncode == 0 and not completed.stderr and len(completed.stdout) < 4096,
            'TARGET_LOAD_EXEC_PREFLIGHT')
    observed = json.loads(completed.stdout)
    require(observed['uid'] == identity['uid'] and observed['gid'] == identity['gid'] and
            observed['groups'] == [] and observed['executable'] == executable and
            observed['script_sha256'] == settings['script']['sha256'] and
            observed['config_sha256'] == settings['config']['sha256'] and observed['business_effect'] is False,
            'TARGET_LOAD_EXEC_IDENTITY')
    return observed


def tls_paths(config):
    tls = config['tls']
    root = absolute(tls['root'])
    paths = []
    for name in ('certificate', 'private_key'):
        original = Path(tls[name])
        require(original.is_absolute() and root in original.parents and '..' not in original.parts,
                'TARGET_TLS_LINEAGE')
        resolved = original.resolve(strict=True)
        within(resolved, root)
        read(resolved)
        paths.append(resolved)
    return paths


def tls_context(config):
    certificate, key = tls_paths(config)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certificate, key)
    return context


def command(arguments, budget):
    limit = 90 if arguments[:2] == ['/usr/bin/systemctl', 'start'] else 20
    completed = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=min(limit, budget.remaining()), check=True)
    budget.remaining()
    return completed.stdout.decode()


def units(config, budget, *, inactive):
    observed = {}
    entries = {role: unit_name(role, config) for role in ROLES}
    entries.update({name: name for name in config['auxiliary_units']})
    entries['schedule'] = config['unit_prefix'] + '-coordinator.timer'
    entries['namespace-probe'] = unit_name('namespace-probe', config)
    if config.get('publishers') is not None:
        entries.update({name: config['unit_prefix'] + '-' + name for name in
                        ('chat.service', 'chat.timer', 'directory.service', 'directory.timer',
                         'paid.service', 'paid.timer', 'tls-reload.service', 'tls-reload.path', 'tls-reload.timer')})
    if config.get('load_publisher') is not None:
        entries.update({name: config['unit_prefix'] + '-' + name for name in
                        ('load.service', 'load.timer', 'load-probe.service')})
    for role, name in entries.items():
        output = command(['/usr/bin/systemctl', 'show', name, '--property=LoadState,ActiveState,MainPID,'
                          'FragmentPath,DropInPaths,NeedDaemonReload,Restart,InvocationID'], budget)
        properties = dict(line.split('=', 1) for line in output.splitlines())
        require(properties['LoadState'] == 'loaded' and properties['DropInPaths'] == '' and
                properties['NeedDaemonReload'] == 'no', 'TARGET_UNIT_BINDING')
        service = name.endswith('.service')
        if service:
            require('MainPID' in properties and properties['MainPID'].isdigit() and
                    'Restart' in properties, 'TARGET_SERVICE_PROPERTIES')
        else:
            require(name.endswith(('.timer', '.path')) and
                    ('MainPID' not in properties or properties['MainPID'] in ('', '0')),
                    'TARGET_NONPROCESS_UNIT_PROPERTIES')
        if role in ROLES:
            require(properties['Restart'] == ('on-failure' if role in ('api', 'signer') else 'no'), 'TARGET_RESTART_POLICY')
        elif name.endswith('.service'):
            require(properties['Restart'] == 'no', 'TARGET_PUBLISHER_RESTART_POLICY')
        fragment = Path(properties['FragmentPath']).resolve(strict=True)
        require(digest(read(fragment)) == digest(read(Path(config['root']) / 'units' / name)), 'TARGET_UNIT_BYTES')
        if inactive:
            require(properties['ActiveState'] == 'inactive' and
                    (not service or properties['MainPID'] == '0'), 'TARGET_NOT_INACTIVE')
        observed[role] = properties
    return observed


def readiness(plan_path, pin):
    plan, config, mapping, budget = load(plan_path, pin, history=True)
    root = Path(config['root'])
    receipt = staged_receipt(plan, pin, config, budget)
    require(config.get('publishers') is not None, 'TARGET_CONTINUITY_RUNTIME_REQUIRED')
    require(not (root / 'activation-intent.json').exists() and not (root / 'gate').exists(), 'TARGET_ALREADY_ATTEMPTED')
    require(not (root / 'initial-publications.json').exists(), 'TARGET_INITIAL_PUBLICATIONS_ORPHAN')
    receivers = receiver_command(config, budget)
    require(receivers['result'] == 'INACTIVE', 'TARGET_RECEIVERS_NOT_INACTIVE')
    tls_context(config)
    require(config['read_checks'], 'TARGET_READ_CHECKS_REQUIRED')
    for check in config['read_checks']:
        actual_readable(within(check['path'], Path(config['target_root'])), check['identity'], budget)
    if config.get('load_publisher') is not None:
        settings = config['load_publisher']
        load_preflight(config, budget)
        for name in ('script', 'config'):
            actual_readable(settings[name]['path'], settings['identity'], budget)
        output = absolute(settings['output'])
        info = output.parent.stat()
        require(not output.parent.is_symlink() and info.st_uid == settings['identity']['uid'] and
                info.st_gid == settings['identity']['gid'] and info.st_mode & 0o777 == 0o755,
                'TARGET_LOAD_OUTPUT_DIRECTORY')
    for relative in (mapping['root'], config['restricted_dir']):
        require((Path(config['target_root']) / relative).is_dir(), 'TARGET_MAPPED_DIRECTORY')
    command([config['python'], '-I', '-B', str(root / 'runner.py'), '--plan', str(plan_path),
             '--plan-sha256', pin, 'check'], budget)
    observed = units(config, budget, inactive=True)
    with socket.socket() as probe:
        probe.bind((config['tls']['bind'], config['tls']['port']))
    response = result(plan, pin, config, 'READY_INACTIVE', receipt['pins'])
    response.update(units=observed, actual_uid_readability=True, tls_context_loaded=True,
                    captured_gate_untouched=True, derived_load='NOT_IMPORTED_AS_CURRENT', receivers=receivers)
    budget.remaining()
    return response


def receiver_command(config, budget, *, activation=None):
    binding = config.get('successor_receiver')
    require(isinstance(binding, dict) and set(binding) == {'script', 'plan'}, 'TARGET_SUCCESSOR_RECEIVERS_REQUIRED')
    for value in binding.values():
        pinned(value)
    receiver = json.loads(pinned(binding['plan']))
    python = config['python']
    if receiver.get('schema') == 'fc-mesh-successor-distributed-v2':
        executable = receiver['python']
        require(set(executable) == {'path', 'sha256'}, 'TARGET_PIN_SCHEMA')
        python = str(interpreter(executable['path']))
        require(operational_digest(python) == executable['sha256'], 'TARGET_OPERATIONAL_PIN_CHANGED')
    arguments = [python, '-B', binding['script']['path'], '--plan', binding['plan']['path'],
                 '--plan-sha256', binding['plan']['sha256'], 'activate' if activation else 'observe']
    if activation:
        arguments.extend(['--runtime-plan', str(activation['plan_path']), '--runtime-plan-sha256', activation['pin'],
                          '--admission', str(activation['admission_path']), '--admission-sha256', activation['admission_pin']])
    observed = json.loads(command(arguments, budget))
    require(observed['source_sha256'] == binding['script']['sha256'] and
            observed['plan_sha256'] == binding['plan']['sha256'] and
            re.fullmatch('[a-f0-9]{64}', observed['endpoints_sha256']), 'TARGET_RECEIVER_OBSERVATION_BINDING')
    return observed


def load_observation(config):
    settings = config.get('load_publisher')
    unavailable = dict(result='UNAVAILABLE', current=False)
    if settings is None:
        return unavailable
    try:
        path = absolute(settings['output'])
        require(not any(parent.is_symlink() for parent in path.parents), 'TARGET_LOAD_PATH')
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                    info.st_uid == settings['identity']['uid'] and not info.st_mode & 0o022 and
                    info.st_size <= 1024 * 1024, 'TARGET_LOAD_OUTPUT')
            value = json.loads(stream.read(1024 * 1024 + 1))
        require(value['schema'] == 'fc-mesh-successor-load-v1' and value['result'] == 'CURRENT' and
                value['config_sha256'] == settings['config']['sha256'] and
                value['roles'] == ['RU', 'NL', 'NL2'] and isinstance(value['public'], dict) and
                all(type(value[name]) in (int, float) and math.isfinite(value[name])
                    for name in ('sampled_at', 'expires_at')) and
                value['sampled_at'] <= time.time() < value['expires_at'] <= value['sampled_at'] + 90,
                'TARGET_LOAD_NOT_CURRENT')
        validator = dict(__name__='successor_load_validation', __file__=settings['script']['path'])
        exec(compile(pinned(settings['script']), settings['script']['path'], 'exec'), validator)
        public = value['public']
        require(public['schema'] == 1 and set(public['gateways']) == {'ru', 'nl'} and
                set(public['nodes']) == {'nl-amsterdam-1', 'nl-amsterdam-2'} and
                public['gateways']['nl'] == public['nodes']['nl-amsterdam-1'], 'TARGET_LOAD_PUBLIC_SCOPE')
        for identifier in ('ru', 'nl-amsterdam-1', 'nl-amsterdam-2'):
            sample = public['gateways']['ru'] if identifier == 'ru' else public['nodes'][identifier]
            validator['validate_sample'](sample, identifier, time.time())
        return dict(value, current=True)
    except (OSError, ValueError, KeyError, TypeError):
        return unavailable


def admission_read(path, pin, plan, plan_pin, effect_id, budget, snapshot, *, admitted_at=None):
    raw = read(absolute(path))
    require(digest(raw) == pin, 'TARGET_ADMISSION_PIN')
    admission = json.loads(raw)
    require(admission['schema'] == 'fc-mesh-successor-admission-v1' and
            admission['operation'] == plan['operation'] and admission['plan_sha256'] == plan_pin and
            admission['manifest_sha256'] == plan['manifest_sha256'] and
            admission['effect_id'] == effect_id and admission['activation_permitted'] is True and
            (time.time() if admitted_at is None else admitted_at) < admission['expires_at'] <= plan['expires_at'],
            'TARGET_SEPARATE_ADMISSION_REQUIRED')
    require(admission['snapshot'] == {name: snapshot[name] for name in SNAPSHOT_FIELDS}, 'TARGET_ADMISSION_SNAPSHOT')
    budget.remaining()
    return admission


def tls_probe(config, budget):
    certificate, _ = tls_paths(config)
    certificate_pem = read(certificate).decode().split('-----END CERTIFICATE-----', 1)[0] + '-----END CERTIFICATE-----\n'
    expected = digest(ssl.PEM_cert_to_DER_cert(certificate_pem))
    context = ssl.create_default_context(cafile=str(certificate))
    with socket.create_connection((config['tls']['probe_host'], 8443), timeout=min(5, budget.remaining())) as connection:
        with context.wrap_socket(connection, server_hostname=config['tls']['server_name']) as secured:
            require(digest(secured.getpeercert(binary_form=True)) == expected, 'TARGET_TLS_LISTENER_CERTIFICATE')
    budget.remaining()
    return expected


def activate(plan_path, pin, admission_path, admission_pin):
    plan, config, mapping, budget = load(plan_path, pin, history=True)
    root = Path(config['root'])
    if (root / 'activation-intent.json').exists():
        intent = json.loads(read(root / 'activation-intent.json'))
        require(intent['admission_path'] == str(admission_path) and intent['admission_sha256'] == admission_pin,
                'TARGET_ACTIVATION_ADMISSION_CHANGED')
        require(digest(read(admission_path)) == admission_pin, 'TARGET_ACTIVATION_ADMISSION_CHANGED')
        require((root / 'activated.json').exists(), 'TARGET_ALREADY_ATTEMPTED_UNKNOWN_NO_REPLAY')
        observed = status(plan_path, pin)
        saved = json.loads(read(root / 'activated.json'))
        require(saved['effect_id'] == observed['effect_id'] and saved['pins'] == observed['pins'],
                'TARGET_ACTIVATION_READBACK_BINDING')
        budget.remaining()
        return observed
    plan, config, mapping, budget = load(plan_path, pin)
    ready = readiness(plan_path, pin)
    admission = admission_read(admission_path, admission_pin, plan, pin, ready['effect_id'], budget, ready)
    budget = Budget(min(plan['expires_at'], admission['expires_at']))
    admitted_at = time.time()
    budget.remaining()
    root = Path(config['root'])
    save(root / 'activation-intent.json', dict(ready, result='ACTIVATION_UNKNOWN',
         admission_path=str(admission_path), admission_sha256=admission_pin))
    receiver_command(config, budget, activation=dict(plan_path=plan_path, pin=pin,
                     admission_path=admission_path, admission_pin=admission_pin))
    receivers = receiver_command(config, budget)
    require(receivers['result'] == 'ACTIVE' and receivers['effect_id'] == ready['effect_id'] and
            receivers['admission_sha256'] == admission_pin and
            receivers['endpoints_sha256'] == ready['receivers']['endpoints_sha256'] and
            receivers['snapshot'] == {name: ready[name] for name in SNAPSHOT_FIELDS},
            'TARGET_RECEIVER_ACTIVATION_UNCONFIRMED')
    command([config['python'], '-I', '-B', str(root / 'runner.py'), '--plan', str(plan_path),
             '--plan-sha256', pin, 'initialize-gate'], budget)
    save(root / 'activation.json', dict(operation=plan['operation'], plan_sha256=pin,
         effect_id=ready['effect_id'], admission_path=str(admission_path), admission_sha256=admission_pin,
         admitted_at=admitted_at))
    for role in ('signer', 'api'):
        command(['/usr/bin/systemctl', 'start', unit_name(role, config)], budget)
    deadline = min(time.time() + 15, plan['expires_at'])
    while True:
        try:
            certificate = tls_probe(config, budget)
            break
        except (OSError, ssl.SSLError):
            require(time.time() < deadline, 'TARGET_TLS_LISTENER_UNCONFIRMED')
            time.sleep(.1)
    publications = {}
    for role in ('paid', 'chat', 'directory'):
        command(['/usr/bin/systemctl', 'start', unit_name(role, config)], budget)
        observed = publication_history(root, role, ready['effect_id'])
        latest = observed.get('latest')
        require(latest is not None and latest['value']['result'] == role.upper() + '_PUBLISHED' and
                latest['created_at'] >= admitted_at, 'TARGET_INITIAL_PUBLICATION_UNCONFIRMED')
        publications[role] = observed
    budget.remaining()
    save(root / 'initial-publications.json', dict(schema='fc-mesh-initial-publications-v1',
         operation=plan['operation'], plan_sha256=pin, effect_id=ready['effect_id'],
         admission_sha256=admission_pin, publications={role: observed['latest']
         for role, observed in publications.items()}))
    budget.remaining()
    initial_publications(config, ready)
    for role in ('paid', 'chat', 'directory'):
        command(['/usr/bin/systemctl', 'start', config['unit_prefix'] + '-' + role + '.timer'], budget)
    for suffix in ('path', 'timer'):
        command(['/usr/bin/systemctl', 'start', config['unit_prefix'] + '-tls-reload.' + suffix], budget)
    if config.get('load_publisher') is not None:
        command(['/usr/bin/systemctl', 'start', unit_name('load', config)], budget)
        require(load_observation(config)['current'], 'TARGET_INITIAL_LOAD_UNAVAILABLE')
        command(['/usr/bin/systemctl', 'start', config['unit_prefix'] + '-load.timer'], budget)
    command(['/usr/bin/systemctl', 'start', config['unit_prefix'] + '-coordinator.timer'], budget)
    response = dict(ready, result='ACTIVATION_DISPATCHED', activation_permitted=True,
                    receivers=receivers,
                    tls_listener_sha256=certificate, coordinator_result='SEPARATE_SETTLEMENT_REQUIRED',
                    publications=publications, continuity_result='FIRST_NATIVE_PUBLICATIONS_CONFIRMED')
    budget.remaining()
    save(root / 'activated.json', response)
    budget.remaining()
    return response


def status(plan_path, pin):
    plan, config, mapping, budget = load(plan_path, pin, history=True, stage_only=True)
    root = Path(config['root'])
    if not (root / 'capture-binding.json').exists():
        receipt = json.loads(read(root / 'staged.json'))
        require(receipt == result(plan, pin, config, 'STAGED_INACTIVE', receipt['pins'], package=True),
                'TARGET_STAGE_BINDING')
        verify_files(root, receipt, budget)
        require(not (root / 'activation-intent.json').exists(), 'TARGET_CAPTURE_NOT_BOUND')
        budget.remaining()
        return dict(receipt, observation_mode='READ_ONLY_NO_REPLAY', first_effect=dict(result='NOT_ATTEMPTED'))
    plan, config, mapping, budget = load(plan_path, pin, history=True)
    root = Path(config['root'])
    receipt = staged_receipt(plan, pin, config, budget)
    outcome = 'STAGED_INACTIVE'
    if (root / 'activation-intent.json').exists():
        outcome = 'ACTIVATION_UNKNOWN'
    if (root / 'activated.json').exists():
        outcome = 'ACTIVATION_DISPATCHED'
    response = result(plan, pin, config, outcome, receipt['pins'])
    response['units'] = units(config, budget, inactive=False)
    response['observation_mode'] = 'READ_ONLY_NO_REPLAY'
    response['first_effect'] = first_effect_status(root, receipt['effect_id'])
    response['load_observation'] = load_observation(config)
    response['initial_publications'] = initial_publications(config, response)
    if config.get('successor_receiver') is not None:
        response['receivers'] = receiver_command(config, budget)
    if config.get('publishers') is not None:
        response['publications'] = {role: publication_history(root, role, receipt['effect_id'], allow_unknown=True)
                                    for role in ('chat', 'directory', 'paid')}
    budget.remaining()
    return response


def initial_publications(config, receipt):
    root = Path(config['root'])
    marker = root / 'initial-publications.json'
    if not marker.exists():
        require(not (root / 'activated.json').exists(), 'TARGET_INITIAL_PUBLICATIONS_MISSING')
        return dict(result='NOT_CONFIRMED')
    raw = read(marker)
    value = json.loads(raw)
    active = json.loads(read(root / 'activation.json'))
    require(value['schema'] == 'fc-mesh-initial-publications-v1' and
            all(value[name] == receipt[name] for name in ('operation', 'plan_sha256', 'effect_id')) and
            value['admission_sha256'] == active['admission_sha256'] and
            active['effect_id'] == receipt['effect_id'] and
            set(value['publications']) == {'paid', 'chat', 'directory'}, 'TARGET_INITIAL_PUBLICATIONS_BINDING')
    for role, selected in value['publications'].items():
        cycle = within(selected['path'], root / 'records/publications' / role)
        for filename, field in (('intent.json', 'intent_sha256'), ('result.json', 'receipt_sha256'),
                                ('native-result.json', 'native_result_sha256')):
            require(digest(read(cycle / filename)) == selected[field], 'TARGET_INITIAL_PUBLICATIONS_RECEIPT')
        intent = json.loads(read(cycle / 'intent.json'))
        terminal = json.loads(read(cycle / 'result.json'))
        require(intent['transfer_operation'] == receipt['operation'] and
                intent['admission_sha256'] == active['admission_sha256'] and
                intent['effect_id'] == receipt['effect_id'] and intent['role'] == role and
                terminal['value']['result'] == role.upper() + '_PUBLISHED' and
                terminal['value'] == selected['value'] and selected['created_at'] >= active['admitted_at'],
                'TARGET_INITIAL_PUBLICATIONS_RECEIPT')
    return dict(result='CONFIRMED', sha256=digest(raw), **value)


def publication_history(root, role, effect_id, *, allow_unknown=False):
    folder = root / 'records/publications' / role
    if not folder.exists():
        return dict(result='NOT_ATTEMPTED', latest=None)
    completed = []
    unknown = []
    for cycle in sorted(folder.iterdir()):
        intent_raw = read(within(cycle / 'intent.json', folder))
        intent = json.loads(intent_raw)
        require(intent['effect_id'] == effect_id and intent['role'] == role, 'TARGET_PUBLICATION_IDENTITY')
        if not (cycle / 'result.json').exists():
            unknown.append(str(cycle))
            continue
        terminal_raw = read(cycle / 'result.json')
        terminal = json.loads(terminal_raw)
        native_raw = read(cycle / 'native-result.json')
        native = json.loads(native_raw)
        require(terminal['effect_id'] == effect_id and terminal['intent_sha256'] == digest(intent_raw) and
                native['intent_sha256'] == digest(intent_raw) and terminal['native_result_sha256'] == digest(native_raw) and
                terminal['value'] == native['value'] and
                native['value']['result'] in (role.upper() + '_PUBLISHED', 'SKIPPED_MAINTENANCE') and
                intent['created_at'] <= native['at'] <= terminal['at'] <= intent['expires_at'],
                'TARGET_PUBLICATION_SETTLEMENT')
        for index, observed in enumerate(native['commands']):
            prefix = cycle / ('command-' + str(index))
            require(observed['prefix'] == str(prefix), 'TARGET_PUBLICATION_COMMAND_PATH')
            command = json.loads(read(prefix.with_suffix('.result.json')))
            command_intent = json.loads(read(prefix.with_suffix('.intent.json')))
            require(command['intent_sha256'] == digest(read(prefix.with_suffix('.intent.json'))) and
                    command['request_sha256'] == digest(read(prefix.with_suffix('.request'))) and
                    command['response_sha256'] == digest(read(prefix.with_suffix('.response'))) and
                    dict(observed, prefix=None) == dict(command, prefix=None) and
                    intent['created_at'] <= command_intent['at'] <= command['at'] <= native['at'] and
                    command_intent['expires_at'] == intent['expires_at'], 'TARGET_PUBLICATION_COMMAND_BINDING')
        require(native['commands'] or native['value']['result'] == 'SKIPPED_MAINTENANCE', 'TARGET_PUBLICATION_NO_COMMAND')
        completed.append(dict(path=str(cycle), intent_sha256=digest(intent_raw), receipt_sha256=digest(terminal_raw),
                              native_result_sha256=digest(native_raw), value=terminal['value'],
                              created_at=intent['created_at'], at=terminal['at']))
    require(allow_unknown or not unknown, 'TARGET_PUBLICATION_UNKNOWN_NO_REPLAY')
    return dict(result='UNKNOWN' if unknown else 'NATIVE_PUBLICATION_RECORDED', unknown=unknown,
                latest=max(completed, key=lambda value: value['created_at']) if completed else None)


def first_effect_status(root, effect_id):
    intent, terminal = root / 'records/first-effect-intent.json', root / 'records/first-effect-result.json'
    scope = dict(first_effect_scope='NATIVE_OWNER_ONLY', earlier_api_publication_effects_possible=True,
                 authoritative_effect_absence_proven=False, old_writer_reopen_permitted=False)
    if not intent.exists():
        require(not terminal.exists(), 'TARGET_ORPHAN_EFFECT_RESULT')
        return dict(scope, result='NOT_ATTEMPTED')
    raw = read(intent)
    require(json.loads(raw)['effect_id'] == effect_id, 'TARGET_EFFECT_BINDING')
    answer = dict(scope, result='UNKNOWN', intent_path=str(intent), intent_sha256=digest(raw))
    if terminal.exists():
        final = read(terminal)
        value = json.loads(final)
        require(value['intent_sha256'] == digest(raw) and value['effect_id'] == effect_id,
                'TARGET_EFFECT_RESULT_BINDING')
        answer.update(result='FIRST_EFFECT_OBSERVED', receipt_path=str(terminal), receipt_sha256=digest(final),
                      kind=value['kind'], observed=value['observed'])
    return answer


def failure_reason(error):
    reason = str(error)
    if isinstance(error, subprocess.CalledProcessError):
        reason = ''
        output = error.stdout or b''
        if isinstance(output, bytes):
            output = output.decode('utf-8', errors='replace')
        if len(output) <= 8192:
            try:
                value = json.loads(output)
                reason = value.get('reason', '') if isinstance(value, dict) else ''
            except ValueError:
                pass
        if not reason:
            errors = error.stderr or b''
            if isinstance(errors, bytes):
                errors = errors.decode('utf-8', errors='replace')
            final = errors[-8192:].splitlines()
            match = re.fullmatch(r'(?:(?:ValueError|RuntimeError|AssertionError): |HOST_RPC_REFUSED:)'
                                 r'([A-Z][A-Z0-9_]{1,95})',
                                 final[-1] if final else '')
            reason = match.group(1) if match else ''
    return reason if isinstance(reason, str) and re.fullmatch('[A-Z][A-Z0-9_]{1,95}', reason) else 'PRECONDITION_OR_RUNTIME_EXCEPTION'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('action', choices=('stage', 'bind', 'readiness', 'activate', 'status'))
    parser.add_argument('--admission', type=Path)
    parser.add_argument('--admission-sha256')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == 'activate':
            require(args.admission and args.admission_sha256, 'TARGET_ADMISSION_REQUIRED')
            response = activate(args.plan, args.plan_sha256, args.admission, args.admission_sha256)
        else:
            response = globals()[args.action](args.plan, args.plan_sha256)
        print(json.dumps(response, sort_keys=True))
    except Exception as error:
        print(json.dumps(dict(result='REFUSED_OR_UNKNOWN', automatic_retry=False, reason=failure_reason(error))))
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
