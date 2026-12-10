"""Main-operated isolated successor acceptance; never a production or rollback authority."""
import argparse
import base64
import ctypes
import fcntl
import hashlib
import http.client as http_client
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import socket
import sqlite3
import ssl
import stat
import struct
import subprocess
import sys
import time

ROOT = Path('/var/lib/fc-mesh-chain')
NATIVE = Path('/var/lib/fc-mesh-transfer-native')
REPO = Path(__file__).resolve().parents[2]
LIMIT = 32 * 1024 * 1024
API_SHA256 = '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'
sys.dont_write_bytecode = True


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve(), 'CHECK_PATH')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and
                info.st_nlink == 1 and info.st_size <= LIMIT, 'CHECK_FILE')
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT, 'CHECK_SIZE')
    return raw


def load(path):
    return json.loads(read(path))


def pinned(binding):
    raw = read(binding['path'])
    require(digest(raw) == binding['sha256'], 'CHECK_PIN_CHANGED')
    return raw


def synchronize(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save(path, value):
    raw = value if isinstance(value, bytes) else canonical(value) + b'\n'
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    synchronize(path.parent)
    return digest(raw)


def directory(path):
    path.mkdir(mode=0o700, exist_ok=True)
    info = path.stat()
    require(path == path.resolve() and info.st_uid == 0 and stat.S_IMODE(info.st_mode) == 0o700,
            'CHECK_PRIVATE_DIRECTORY')
    synchronize(path.parent)
    return path


def command(arguments, timeout=15):
    completed = subprocess.run([str(value) for value in arguments], capture_output=True, timeout=timeout)
    require(completed.returncode == 0 and len(completed.stdout) <= LIMIT and len(completed.stderr) <= LIMIT,
            'CHECK_COMMAND_FAILED:' + str(arguments[0]))
    return completed.stdout


def probe_checker_binding(binding=None):
    if binding is None:
        path = Path(__file__).resolve()
        return dict(path=str(path), sha256=digest(read(path)))
    require(isinstance(binding, dict) and set(binding) == {'path', 'sha256'} and
            isinstance(binding['path'], str) and isinstance(binding['sha256'], str) and
            re.fullmatch(r'[a-f0-9]{64}', binding['sha256']), 'CHECK_PROBE_CHECKER_SCHEMA')
    pinned(binding)
    return dict(binding)


def context(root, probe_checker=None):
    require(os.geteuid() == 0 and root == ROOT and Path('/.dockerenv').exists(), 'ISOLATED_CONTAINER_ONLY')
    substrate = load(NATIVE / 'substrate.json')
    require(substrate['closure'] == 'NOT_ATTESTED' and
            {role: node['address'] for role, node in substrate['nodes'].items()} ==
            {'RU': '10.254.93.11', 'NL1': '10.254.93.12', 'NL2': '10.254.93.13'}, 'ISOLATED_SUBSTRATE_ONLY')
    built = load(root / 'built.json')
    master = json.loads(pinned(built['operation_plan']))
    binding = master['admission']['runtime']['plan']
    child = json.loads(pinned(binding))
    source = REPO / 'scripts/mesh_normal_target.py'
    require(digest(read(source)) == child['source_sha256'], 'CHECK_C_SOURCE_PIN')
    sys.path.insert(0, str(REPO))
    specification = importlib.util.spec_from_file_location('checked_successor_target', source)
    target = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(target)
    plan, config, mapping, budget = target.load(Path(binding['path']), binding['sha256'], history=True)
    require(plan['operation'] == master['operation'] and plan['manifest_sha256'] == master['manifest_sha256'],
            'CHECK_COMMON_OPERATION')
    require(config['tls']['probe_host'] in ('127.0.0.1', '::1', 'localhost') and
            config['tls']['server_name'] == 'localhost' and config['tls']['port'] == 8443,
            'CHECK_LOCAL_TLS_ONLY')
    runtime = Path(config['root'])
    active = load(runtime / 'activation.json')
    receipt = target.staged_receipt(plan, binding['sha256'], config, budget)
    target.admission_read(active['admission_path'], active['admission_sha256'], plan, binding['sha256'],
                          receipt['effect_id'], budget, receipt, admitted_at=active['admitted_at'])
    require(active['effect_id'] == receipt['effect_id'], 'CHECK_ACTIVATION_BINDING')
    return dict(root=root, built=built, master=master, binding=binding, target=target, config=config,
                mapping=mapping, runtime=runtime, active=active, receipt=receipt,
                probe_checker=probe_checker_binding(probe_checker))


def unit_properties(name, fields):
    raw = command(['/usr/bin/systemctl', 'show', name, '--property=' + ','.join(fields)], timeout=5)
    require(len(raw) <= 16384, 'CHECK_UNIT_PROPERTIES_BOUND')
    rows = raw.decode().splitlines()
    require(all('=' in row for row in rows), 'CHECK_UNIT_PROPERTIES_FORMAT')
    value = {}
    for row in rows:
        field, item = row.split('=', 1)
        require(field in fields, 'CHECK_UNIT_PROPERTIES_SCHEMA')
        if field == 'TimersMonotonic':
            entries = value.setdefault(field, [])
            require(len(entries) < 8 and len(item) <= 1024 and re.fullmatch(
                r'\{\s*(OnActiveUSec|OnBootUSec|OnStartupUSec|OnUnitActiveUSec|OnUnitInactiveUSec)='
                r'[^;{}\r\n]{1,128};\s*next_elapse=[^{}\r\n]{1,128}\}', item), 'CHECK_TIMER_VECTOR_SCHEMA')
            require(not any(previous.split('=', 1)[0].strip() == item.split('=', 1)[0].strip()
                            for previous in entries), 'CHECK_TIMER_VECTOR_DUPLICATE')
            entries.append(item)
        else:
            require(field not in value, 'CHECK_UNIT_PROPERTIES_SCHEMA')
            value[field] = item
    return value


def boot_id():
    path = Path('/proc/sys/kernel/random/boot_id')
    require(path == path.resolve(strict=True), 'CHECK_BOOT_ID_PATH')
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        info = os.fstat(descriptor)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_gid == 0 and
                info.st_dev == Path('/proc').stat().st_dev and not info.st_mode & 0o222,
                'CHECK_BOOT_ID_SOURCE')
        filesystem = ctypes.create_string_buffer(256)
        libc = ctypes.CDLL(None, use_errno=True)
        libc.fstatfs.argtypes = [ctypes.c_int, ctypes.c_void_p]
        libc.fstatfs.restype = ctypes.c_int
        require(libc.fstatfs(descriptor, filesystem) == 0 and
                ctypes.cast(filesystem, ctypes.POINTER(ctypes.c_long))[0] == 0x9FA0, 'CHECK_BOOT_ID_PROCFS')
        raw = os.read(descriptor, 128)
        require(re.fullmatch(rb'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\n?', raw), 'CHECK_BOOT_ID_UUID')
        return raw.decode('ascii').strip()
    finally:
        os.close(descriptor)


def unit_cgroup(value, unit):
    require(isinstance(value, str) and 0 < len(value) <= 8192, 'CHECK_PROCESS_CGROUP')
    paths = [line.split(':', 2)[2] for line in value.splitlines() if line.count(':') == 2]
    require(paths and any(path.split('/')[-1] == unit for path in paths), 'CHECK_PROCESS_UNIT_CGROUP')


def identity_binding(context, identity, unit):
    config = context['config']
    expected = config['runtime_namespace']
    require(identity['schema'] == 'fc-mesh-runtime-identity-v1' and
            identity['executable'] == expected['python'] and
            identity['executable_realpath'] == expected['executable'] and
            identity['prefix'] == expected['prefix'] and
            identity['uid'] == expected['uid'] and identity['gid'] == expected['gid'] and
            identity['operational_files_sha256'] == digest(canonical(config['operational_files'])),
            'CHECK_RUNTIME_IDENTITY_BINDING')
    require(re.fullmatch(r'mnt:\[[0-9]+\]', identity['mount_namespace']) and
            set(identity['modules']) == {'RNS', 'cryptography'}, 'CHECK_RUNTIME_IDENTITY_SCHEMA')
    unit_cgroup(identity['cgroup'], unit)
    for module in identity['modules'].values():
        require(config['operational_files'].get(module['path']) == module['sha256'] and
                context['target'].operational_digest(module['path']) == module['sha256'],
                'CHECK_RUNTIME_IMPORT_PIN')


def namespace_terminal(journal, intent, observation, executable):
    require(len(journal) <= 2 * 1024 * 1024, 'CHECK_PROBE_JOURNAL_BOUND')
    records = [json.loads(line) for line in journal.splitlines()]
    accounting_id = 'ae8f7b866b0347b9af31fe1c80b127c0'
    require(len(records) == 4 or (len(records) == 5 and records[-1].get('MESSAGE_ID') == accounting_id),
            'CHECK_PROBE_TERMINAL_RECORD_COUNT')
    require(len({record['__CURSOR'] for record in records}) == len(records), 'CHECK_PROBE_DUPLICATE_CURSOR')
    times = [int(record['__REALTIME_TIMESTAMP']) / 1000000 for record in records]
    monotonic = [int(record['__MONOTONIC_TIMESTAMP']) for record in records]
    require(all(intent['at'] <= value <= observation['at'] for value in times) and
            all(left < right for left, right in zip(monotonic, monotonic[1:])), 'CHECK_PROBE_JOURNAL_ORDER')
    start, output, deactivated, finished = records[:4]
    response = json.loads(output['MESSAGE'])
    process = response['process']
    invocation = process['invocation_id']
    manager = intent['manager']
    boot = manager['boot_id'].replace('-', '')
    require(re.fullmatch('[a-f0-9]{32}', boot) and re.fullmatch('[a-f0-9]{32}', invocation) and
            process['boot_id'].replace('-', '') == boot and type(process['pid']) is int and
            process['pid'] > 1 and str(process['start_ticks']).isdigit() and
            int(process['start_ticks']) > 0 and all(record['_BOOT_ID'] == boot for record in records),
            'CHECK_PROBE_PROCESS_BOOT')
    require(manager['pid'] == 1 and manager['executable'] == '/usr/lib/systemd/systemd' and
            re.fullmatch('[a-f0-9]{64}', manager['sha256']), 'CHECK_PROBE_MANAGER_BINDING')
    identifiers = ('7d4958e842da4a758f6c1cdc7b36dcc5', '7ad2d189f7e94e70a38c781354912448',
                   '39f53479d3a045ac8e11786248231fbf')
    manager_records = [start, deactivated, finished]
    if len(records) == 5:
        manager_records.append(records[-1])
        identifiers += (accounting_id,)
    for record, identifier in zip(manager_records, identifiers):
        require(record.get('MESSAGE_ID') == identifier and record.get('UNIT') == intent['unit'] and
                record.get('INVOCATION_ID') == invocation and record.get('_PID') == '1' and
                record.get('_UID') == '0' and record.get('_GID') == '0' and
                record.get('_EXE') == manager['executable'] and record.get('_TRANSPORT') == 'journal' and
                record.get('_SYSTEMD_UNIT') == 'init.scope', 'CHECK_PROBE_PID1_RECORD')
    require(start.get('JOB_TYPE') == finished.get('JOB_TYPE') == 'start' and
            start.get('JOB_ID', '').isdigit() and int(start['JOB_ID']) > 0 and
            start['JOB_ID'] == finished.get('JOB_ID') and finished.get('JOB_RESULT') == 'done',
            'CHECK_PROBE_PID1_JOB')
    require(output.get('_PID') == str(process['pid']) and output.get('_EXE') == executable and
            output.get('_UID') == '0' and output.get('_GID') == '0' and
            output.get('_SYSTEMD_UNIT') == intent['unit'] and output.get('_SYSTEMD_INVOCATION_ID') == invocation and
            output.get('_TRANSPORT') == 'stdout' and response['identity']['executable_realpath'] == executable,
            'CHECK_PROBE_RUNNER_RECORD')
    properties = observation['properties']
    require(properties['InvocationID'] in ('', invocation), 'CHECK_PROBE_RAW_INVOCATION_CONFLICT')
    if 'ExecMainPID' in properties:
        require(properties['ExecMainPID'] in ('0', str(process['pid'])), 'CHECK_PROBE_RAW_PID_CONFLICT')
    terminal = dict(schema='fc-mesh-namespace-terminal-v1', provenance='TRUSTED_PID1_JOURNAL_AND_RUNNER_STDOUT',
        invocation_id=invocation, pid=process['pid'], boot_id=manager['boot_id'], job_id=start['JOB_ID'],
        journal_sha256=digest(journal), manager_sha256=manager['sha256'],
        cursors=[record['__CURSOR'] for record in records], raw_properties_preserved=True)
    return response, terminal


def load_probe_response(config, response, unit):
    settings = config['load_publisher']
    observed = response['load']
    require(response['result'] == 'LOAD_SANDBOX_OBSERVED' and response['business_effect'] is False and
            observed['result'] == 'LOAD_EXEC_INPUTS_VERIFIED_NO_SAMPLE' and observed['business_effect'] is False and
            observed['uid'] == settings['identity']['uid'] == 993 and
            observed['gid'] == settings['identity']['gid'] == 980 and observed['groups'] == [] and
            observed['capabilities'] == dict(CapInh=0, CapEff=0, CapPrm=0, CapBnd=0, CapAmb=0) and
            observed['no_new_privileges'] is True and
            observed['executable'] == config['runtime_namespace']['executable'] and
            observed['script_sha256'] == settings['script']['sha256'] and
            observed['config_sha256'] == settings['config']['sha256'] and
            type(observed['pid']) is int and observed['pid'] > 1 and observed['pid'] != response['process']['pid'],
            'CHECK_LOAD_SANDBOX_IDENTITY')
    unit_cgroup(observed['cgroup'], unit)
    return observed


def namespace_probe(context, role='namespace'):
    require(role in ('namespace', 'load'), 'CHECK_PROBE_ROLE')
    checker = probe_checker_binding(context.get('probe_checker'))
    root, config = context['runtime'], context['config']
    evidence = context['root'] / 'evidence/fault-harness'
    prefix = role + '-probe'
    unit = config['unit_prefix'] + '-' + prefix + '.service'
    harness = load(evidence / 'intent.json')
    require(harness['operation_plan'] == context['built']['operation_plan'], 'CHECK_PROBE_OPERATION_PLAN')
    staged_raw = read(root / 'staged.json')
    staged = json.loads(staged_raw)
    installed = load(evidence / 'units-installed-inactive.json')
    intent_raw = read(evidence / (prefix + '-intent.json'))
    intent = json.loads(intent_raw)
    observation_raw = read(evidence / (prefix + '-observation.json'))
    observation = json.loads(observation_raw)
    raw_observation = load(evidence / (prefix + '-raw-observation.json'))
    require(raw_observation == {name: value for name, value in observation.items()
                               if name != 'terminal_provenance'}, 'CHECK_PROBE_RAW_OBSERVATION')
    journal = read(evidence / (prefix + '-journal.private.log'))
    expected_unit = context['receipt']['pins']['artifacts']['units/' + unit]
    require(installed['staged_sha256'] == digest(staged_raw) and
            staged['plan_sha256'] == context['binding']['sha256'] and
            staged['effect_id'] == context['receipt']['effect_id'] and
            staged['source_sha256'] == context['receipt']['source_sha256'] and
            staged['runtime_sha256'] == context['receipt']['runtime_sha256'] and
            intent['unit'] == unit and intent['unit_sha256'] == expected_unit and
            intent['operation'] == context['master']['operation'] and
            intent['plan_sha256'] == context['binding']['sha256'] and
            intent['effect_id'] == staged['effect_id'] and intent['source_sha256'] == staged['source_sha256'] and
            intent['runtime_sha256'] == staged['runtime_sha256'] and
            intent['checker'] == checker and
            installed['files']['/etc/systemd/system/' + unit] == expected_unit and
            digest(read(root / 'units' / unit)) == expected_unit, 'CHECK_PROBE_C_PINS')
    properties = observation['properties']
    require(observation['command_returncode'] == 0 and properties['Result'] == 'success' and
            properties['ExecMainStatus'] == '0' and properties['MainPID'] == '0' and
            properties['ActiveState'] == 'inactive' and
            observation['journal_sha256'] == digest(journal), 'CHECK_PROBE_COMPLETION')
    require(all(type(value) in (int, float) and math.isfinite(value)
                for value in (intent['at'], observation['at'])) and
            intent['at'] <= observation['at'] <= context['active']['admitted_at'] and
            observation['at'] <= context['receipt']['expires_at'], 'CHECK_PROBE_ORIGINAL_WINDOW')
    require(intent['manager']['boot_id'] == boot_id() and
            digest(read(intent['manager']['executable'])) == intent['manager']['sha256'],
            'CHECK_PROBE_CURRENT_MANAGER')
    response, terminal = namespace_terminal(journal, intent, observation, config['runtime_namespace']['executable'])
    require(observation['terminal_provenance'] == terminal, 'CHECK_PROBE_TERMINAL_PROVENANCE')
    require(response['result'] == ('RUNTIME_NAMESPACE_OBSERVED' if role == 'namespace' else 'LOAD_SANDBOX_OBSERVED') and
            response['operation'] == context['master']['operation'] and
            response['plan_sha256'] == context['binding']['sha256'] and
            response['effect_id'] == context['receipt']['effect_id'] and
            response['business_effect'] is False, 'CHECK_PROBE_RESPONSE_BINDING')
    identity_binding(context, response['identity'], unit)
    if role == 'load':
        load_probe_response(config, response, unit)
    else:
        identity_binding(context, response['publisher']['identity'], unit)
        chat = response['publisher']['chat']
        require(response['api_module'] == str(root / 'application/friends-http.pyz/control/friends/chat_sync.py') and
                chat['module'] == str(root / 'chat-imports/control/friends/chat_sync.py') and
                chat['sha256'] == config['publishers']['chat']['imports']['control/friends/chat_sync.py']['sha256'] and
                chat['adapter'] == config['runtime_namespace']['chat_root_adapter'] and
                chat['root'] == str(Path(config['target_root']) / context['mapping']['root']) and
                response['identity']['mount_namespace'] == response['publisher']['identity']['mount_namespace'],
                'CHECK_PROBE_PRIVATE_NAMESPACE')
    return dict(result='VERIFIED', operation=response['operation'], plan_sha256=response['plan_sha256'],
                source_sha256=staged['source_sha256'], runtime_sha256=staged['runtime_sha256'],
                effect_id=response['effect_id'], invocation_id=terminal['invocation_id'],
                terminal_provenance=terminal, raw_properties=properties,
                checker=checker,
                unit_sha256=expected_unit, intent_sha256=digest(intent_raw),
                observation_sha256=digest(observation_raw), journal_sha256=digest(journal),
                identity=response['identity'], **({'load': response['load']} if role == 'load' else
                                                  {'publisher': response['publisher']}),
                scope='ORIGINAL_WINDOW_PRE_ADMISSION_PROBE')


def active_timers(context, observed):
    prefix = context['config']['unit_prefix']
    names = {'schedule': 'coordinator.timer', **{name + '.timer': name + '.timer'
             for name in ('paid', 'chat', 'directory', 'tls-reload')}}
    if context['config'].get('load_publisher') is not None:
        names['load.timer'] = 'load.timer'
    fields = ('LoadState', 'ActiveState', 'SubState', 'InvocationID', 'Unit', 'Result', 'ConditionResult',
              'TimersMonotonic', 'NextElapseUSecMonotonic', 'NextElapseUSecRealtime')
    proofs = {}
    for key, suffix in names.items():
        name = prefix + '-' + suffix
        current = unit_properties(name, fields)
        require(current['LoadState'] == 'loaded' and current['ActiveState'] == 'active' and
                observed[key]['ActiveState'] == 'active' and
                current['InvocationID'] == observed[key]['InvocationID'] and
                re.fullmatch('[a-f0-9]{32}', current['InvocationID']) and
                current['Unit'] == name.removesuffix('.timer') + '.service' and
                current['Result'] == 'success' and current['ConditionResult'] == 'yes' and
                isinstance(current['TimersMonotonic'], list) and current['TimersMonotonic'] and
                all(isinstance(item, str) and item for item in current['TimersMonotonic']), 'CHECK_TIMER_NOT_ACTIVE_READY')
        next_events = [current.get(field, '') for field in ('NextElapseUSecMonotonic', 'NextElapseUSecRealtime')]
        if current['SubState'] == 'waiting':
            require(any(value not in ('', '0', '0us', 'n/a', 'infinity') for value in next_events),
                    'CHECK_TIMER_NO_NEXT_EVENT')
        else:
            require(current['SubState'] == 'running', 'CHECK_TIMER_NOT_WAITING_OR_RUNNING')
            trigger = unit_properties(current['Unit'], ('LoadState', 'ActiveState'))
            require(trigger['LoadState'] == 'loaded' and trigger['ActiveState'] in ('active', 'activating'),
                    'CHECK_TIMER_TRIGGER_NOT_RUNNING')
        proofs[name] = current
    return dict(result='VERIFIED', units=proofs)


def live_process(pid):
    root = Path('/proc') / str(pid)
    raw = (root / 'stat').read_text()
    fields = raw.rsplit(')', 1)[1].split()
    require(int(raw.split('(', 1)[0].strip()) == pid and fields[0] not in ('Z', 'X'), 'CHECK_PROCESS_NOT_LIVE')
    status = dict(line.split(':', 1) for line in (root / 'status').read_text().splitlines() if ':' in line)
    return dict(pid=pid, start_ticks=fields[19],
                boot_id=boot_id(),
                uid=int(status['Uid'].split()[1]), gid=int(status['Gid'].split()[1]),
                executable_realpath=os.readlink(root / 'exe'),
                mount_namespace=os.readlink(root / 'ns/mnt'), cgroup=(root / 'cgroup').read_text())


def live_start(context, role, observed):
    unit = context['config']['unit_prefix'] + '-' + role + '.service'
    fields = ('LoadState', 'ActiveState', 'MainPID', 'InvocationID')
    current = unit_properties(unit, fields)
    require(current['LoadState'] == 'loaded' and current['ActiveState'] == 'active' and
            current['MainPID'].isdigit() and int(current['MainPID']) > 1 and
            re.fullmatch('[a-f0-9]{32}', current['InvocationID']) and
            all(current[field] == observed[role][field] for field in fields), 'CHECK_LIVE_UNIT_CHANGED')
    raw = read(context['runtime'] / 'records' / (role + '-start-' + current['InvocationID'] + '.json'))
    receipt = json.loads(raw)
    process, identity = receipt['process'], receipt['runtime_identity']
    require(receipt['effect_id'] == context['receipt']['effect_id'] and receipt['business_replay'] is False and
            process['invocation_id'] == current['InvocationID'] and
            process['pid'] == int(current['MainPID']), 'CHECK_START_CURRENT_INVOCATION')
    identity_binding(context, identity, unit)
    actual = live_process(process['pid'])
    require(all(process[field] == actual[field] for field in ('pid', 'start_ticks', 'boot_id')) and
            all(identity[field] == actual[field] for field in
                ('uid', 'gid', 'executable_realpath', 'mount_namespace', 'cgroup')), 'CHECK_START_LIVE_PROCESS')
    require(unit_properties(unit, fields) == current and live_process(process['pid']) == actual,
            'CHECK_START_CONCURRENT_CHANGE')
    return dict(result='VERIFIED', unit=unit, invocation_id=current['InvocationID'],
                receipt_sha256=digest(raw), process=actual, identity=identity)


def proof_observation(callback):
    try:
        return callback()
    except Exception as error:
        reason = str(error)
        reason = reason if re.fullmatch('[A-Z][A-Z0-9_]{0,95}', reason) else 'CHECK_PROOF_UNAVAILABLE_OR_INVALID'
        return dict(result='NOT_VERIFIED', reason=reason, exception_type=type(error).__name__[:64])


def runtime_readiness(context, current, actions, cycle_observation):
    proofs = dict(namespace_probe=proof_observation(lambda: namespace_probe(context)),
                  timers=proof_observation(lambda: active_timers(context, current['units'])))
    if context['config'].get('load_publisher') is not None:
        proofs['load_sandbox'] = proof_observation(lambda: namespace_probe(context, 'load'))
    for role in ('api', 'signer'):
        proofs[role] = proof_observation(lambda selected=role: live_start(context, selected, current['units']))
    blockers = [name for name, value in proofs.items() if value['result'] != 'VERIFIED']
    if current['result'] != 'ACTIVATION_DISPATCHED' or current['initial_publications']['result'] != 'CONFIRMED':
        blockers.append('ACTIVATION_OR_INITIAL_PUBLICATIONS_NOT_CONFIRMED')
    if (cycle_observation['result'] == 'UNKNOWN' or
            any(value['result'] == 'UNKNOWN_NO_REPLAY' for value in actions.values()) or
            any(value['result'] == 'UNKNOWN' for value in current.get('publications', {}).values()) or
            'UNKNOWN' in current['first_effect']['result']):
        blockers.append('EARLIER_UNKNOWN_RETAINED')
    return dict(result='RUNTIME_READINESS_VERIFIED' if not blockers else 'NOT_QUALIFIED',
                blockers=blockers, proofs=proofs, observation_only=True,
                production_qualified=False, old_writer_reopen_permitted=False)


def certificate(context):
    settings = context['config']['tls']
    trusted = ssl.create_default_context(cafile=settings['certificate'])
    with socket.create_connection((settings['probe_host'], 8443), timeout=5) as connection:
        with trusted.wrap_socket(connection, server_hostname=settings['server_name']) as secured:
            return digest(secured.getpeercert(binary_form=True))


def http(context, method, route, payload=None):
    settings = context['config']['tls']
    connection = http_client.HTTPSConnection('localhost', 8443, timeout=10,
                  context=ssl.create_default_context(cafile=settings['certificate']))
    try:
        body = canonical(payload) if payload is not None else None
        connection.request(method, route, body=body, headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        raw = response.read(2 * 1024 * 1024 + 1)
        require(len(raw) <= 2 * 1024 * 1024, 'CHECK_HTTP_SIZE')
        return response.status, raw
    finally:
        connection.close()


def cycles(context):
    folder = context['runtime'] / 'records/cycles'
    completed, unknown = [], []
    if not folder.exists():
        return dict(result='NOT_ATTEMPTED', completed=[], unknown=[], two_scheduled_cycles=False)
    native = load(context['root'] / 'native-runtime.json')
    local = load(context['runtime'] / 'config/node.json')
    states = {'RU': Path(local['state'])}
    for role in ('NL', 'NL2'):
        settings = json.loads(pinned(native['nodes'][role]['config']))
        states[role] = Path(settings['state'])
    entries = sorted(folder.iterdir())
    require(len(entries) <= 10000, 'CHECK_CYCLE_LIMIT')
    for entry in entries:
        intent_raw = read(entry / 'intent.json')
        intent = json.loads(intent_raw)
        require(intent['effect_id'] == context['receipt']['effect_id'] and
                intent['admission_sha256'] == context['active']['admission_sha256'] and
                intent['transfer_operation'] == context['master']['operation'] and
                intent['operation_id'] == entry.name and intent['process']['invocation_id'] and
                0 < intent['expires_at'] - intent['created_at'] <= 600, 'CHECK_CYCLE_BINDING')
        if not (entry / 'result.json').exists():
            unknown.append(entry.name)
            continue
        raw = read(entry / 'result.json')
        terminal = json.loads(raw)
        require(terminal['intent_sha256'] == digest(intent_raw), 'CHECK_CYCLE_RESULT')
        outcome = terminal['value']['result']
        require(outcome in ('COMMITTED', 'NOOP'), 'CHECK_CYCLE_UNSETTLED')
        observed = dict(operation_id=entry.name, result=outcome, intent_sha256=digest(intent_raw),
                        receipt_sha256=digest(raw), invocation_id=intent['process']['invocation_id'],
                        created_at=intent['created_at'])
        if outcome == 'COMMITTED':
            observed['transaction_sha256'] = terminal['value']['transaction_sha256']
            archives = {}
            for role, state in states.items():
                ledger = load(state / 'completed.json')
                record = ledger[entry.name]
                require(record['result'] == 'CLEANED', 'CHECK_NATIVE_NOT_CLEANED')
                location = state / 'archive' / entry.name
                manifest = load(location / 'archive-manifest.json')
                require(record['manifest_sha256'] == digest(canonical(manifest)), 'CHECK_ARCHIVE_MANIFEST')
                for name, checksum in manifest.items():
                    require(re.fullmatch(r'[A-Za-z0-9_.-]+', name) and name not in ('.', '..') and
                            digest(read(location / name)) == checksum, 'CHECK_ARCHIVE_MEMBER')
                archives[role] = dict(result='CLEANED', manifest_sha256=record['manifest_sha256'],
                                      owner_present=(state / 'owner.json').exists())
            observed['archives'] = archives
        completed.append(observed)
    completed.sort(key=lambda value: value['created_at'])
    commits = [value for value in completed if value['result'] == 'COMMITTED']
    if commits:
        settings = load(context['runtime'] / 'config/coordinator.json')
        transaction_raw = read(Path(settings['coordinator_state']) / 'transaction.json')
        transaction = json.loads(transaction_raw)
        require(transaction['operation_id'] == commits[-1]['operation_id'] and
                transaction['state'] == 'COMMITTED' and transaction['commit_decided'] is True and
                digest(transaction_raw) == commits[-1]['transaction_sha256'],
                'CHECK_COORDINATOR_COMMIT')
    return dict(result='UNKNOWN' if unknown else 'OBSERVED', completed=completed, unknown=unknown,
                two_scheduled_cycles=bool(len(completed) >= 2 and commits and not unknown and
                    not any(value['owner_present'] for commit in commits for value in commit['archives'].values())))


def observe(context):
    binding, target, settings = context['binding'], context['target'], context['config']
    current = target.status(Path(binding['path']), binding['sha256'])
    master_source = REPO / 'scripts/mesh_transfer_operation.py'
    require(digest(read(master_source)) == context['master']['source_sha256'], 'CHECK_B_SOURCE_PIN')
    master = context['built']['operation_plan']
    composer = json.loads(command(['/usr/bin/python3.14', '-I', '-B', master_source, 'status', '--history',
                     '--plan', master['path'], '--plan-sha256', master['sha256']], timeout=120))
    journal = command(['/usr/bin/journalctl', '--no-pager', '-o', 'json', '-n', '120',
                      '-u', settings['unit_prefix'] + '-coordinator.service'])
    journal_rows = [json.loads(line) for line in journal.splitlines()]
    load_status, load_raw = http(context, 'GET', '/status/server-load.json')
    load_observed = target.load_observation(settings)
    require((load_status == 200 and load_observed['current'] and json.loads(load_raw) == load_observed['public']) or
            (load_status == 503 and not load_observed['current']), 'CHECK_LOAD_ROUTE_BINDING')
    actions = {}
    for name in ('issue', 'restart-api', 'restart-signer', 'reload-tls'):
        folder = context['root'] / 'evidence/successor-check' / name
        if not (folder / 'intent.json').exists():
            actions[name] = dict(result='NOT_ATTEMPTED')
        elif not (folder / 'result.json').exists():
            actions[name] = dict(result='UNKNOWN_NO_REPLAY', intent_sha256=digest(read(folder / 'intent.json')))
        else:
            result = load(folder / 'result.json')
            require(result['effect_id'] == context['receipt']['effect_id'] and
                    result['admission_sha256'] == context['active']['admission_sha256'] and
                    result['intent_sha256'] == digest(read(folder / 'intent.json')), 'CHECK_ACTION_RECEIPT')
            require(all(re.fullmatch(r'[A-Za-z0-9_.-]+', filename) and digest(read(folder / filename)) == checksum
                        for filename, checksum in result['evidence'].items()), 'CHECK_ACTION_EVIDENCE_CHANGED')
            actions[name] = dict(result='COMPLETED', at=result['at'], value=result['value'],
                                 receipt_sha256=digest(read(folder / 'result.json')))
    cycle_observation = cycles(context)
    readiness = runtime_readiness(context, current, actions, cycle_observation)
    return dict(schema='fc-mesh-successor-check-v1', result='OBSERVED_NOT_PRODUCTION_ACCEPTANCE',
                operation=context['master']['operation'], effect_id=context['receipt']['effect_id'],
                admission_sha256=context['active']['admission_sha256'], source_sha256=digest(read(Path(__file__))),
                observer=dict(path=str(Path(__file__).resolve()), sha256=digest(read(Path(__file__).resolve()))),
                probe_checker=probe_checker_binding(context.get('probe_checker')),
                first_effect_scope='NATIVE_OWNER_ONLY', authoritative_effect_absence_proven=False,
                old_writer_reopen_permitted=False, target=current, composer=composer,
                cycles=cycle_observation, actions=actions, runtime_readiness=readiness,
                tls_certificate_sha256=certificate(context), load=load_observed,
                journal=dict(sha256=digest(journal), entries=len(journal_rows), invocation_ids=sorted({
                    row[key] for row in journal_rows for key in ('_SYSTEMD_INVOCATION_ID', 'OBJECT_SYSTEMD_INVOCATION_ID')
                    if key in row})))


def snapshot(context, device, eligibility):
    path = Path(context['config']['target_root']) / context['mapping']['root'] / 'access.db'
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as database:
        database.execute('PRAGMA query_only=ON')
        database.row_factory = sqlite3.Row
        grant = eligibility(database)
        require(grant['device'] == device and not grant['revoked'] and not grant['invite_revoked'] and
                not grant['grant_revoked'], 'CHECK_ACTIVATED_IDENTITY_REQUIRED')
        database.row_factory = None
        certificates = database.execute('SELECT revision,serial,expires,certificate FROM restricted_certificates '
                                       'WHERE device=? ORDER BY serial', (device,)).fetchall()
        tables = [row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        counters = {}
        for name in tables:
            if re.fullmatch(r'[a-z_]+', name) and any(word in name for word in ('sequence', 'counter')):
                rows = database.execute('SELECT * FROM "' + name + '" LIMIT 1001').fetchall()
                require(len(rows) <= 1000, 'CHECK_COUNTER_SIZE')
                counters[name] = sorted(rows, key=repr)
    return dict(revision=grant['revision'], certificates=certificates, counters=counters)


def issue(context, folder, deadline):
    archive = context['runtime'] / 'application/friends-http.pyz'
    require(digest(read(archive)) == API_SHA256, 'CHECK_ACCEPTED_API')
    require(Path(sys.prefix) == Path('/opt/apps/family_connect/friends-access/venv'), 'CHECK_ACTUAL_VENV_REQUIRED')
    sys.path.insert(0, str(archive))
    import RNS
    from device_identity.device import DeviceIdentity
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from cryptography.x509.oid import NameOID
    from control.friends.restricted import activated_grant, admission_policy, delegation, directory as validate_directory
    require(str(archive) in sys.modules['control.friends.restricted'].__file__ and
            str(archive) in sys.modules['device_identity.device'].__file__, 'CHECK_NO_REPO_IDENTITY_FALLBACK')
    business = load(context['root'] / 'business.json')
    permanent = RNS.Identity(create_keys=False)
    require(permanent.load_private_key(pinned(business['client_identity']['reticulum.key'])), 'CHECK_EXISTING_IDENTITY')
    device = DeviceIdentity(permanent, X25519PrivateKey.from_private_bytes(pinned(business['client_identity']['wireguard.key'])))
    require(device.reference == business['device'], 'CHECK_DEVICE_CHANGED')
    node = load(context['runtime'] / 'config/node.json')
    anchor = base64.b64decode(read(Path(node['anchor'])).strip(), validate=True)
    require(digest(anchor) == business['anchor_sha256'], 'CHECK_ANCHOR_CHANGED')
    _, all_activated = admission_policy(read(Path(node['live']) / 'admission.json'))
    require(all_activated, 'CHECK_ALL_ACTIVATED_POLICY_REQUIRED')
    trust, _ = delegation(load(Path(node['live']) / 'issuer.json'), anchor, int(time.time()))
    def eligibility(database):
        return activated_grant(database, device.reference, trust['family'], trust['minimum_revision'])
    baseline = snapshot(context, device.reference, eligibility)
    original_crl = x509.load_pem_x509_crl(read(Path(node['live']) / 'revocations.pem'))
    minimum_crl = original_crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
    save(folder / 'database-before.json', baseline)
    observations = []
    def request(label, route, body):
        deadline.remaining()
        save(folder / (label + '.request.json'), dict(method='POST', route=route, body=body, at=time.time()))
        status, raw = http(context, 'POST', route, body)
        save(folder / (label + '.response.json'), dict(status=status, raw_base64=base64.b64encode(raw).decode(), at=time.time()))
        deadline.remaining()
        require(status == 200, 'CHECK_HTTP_REJECTED:' + str(status))
        return json.loads(raw)
    for index in range(2):
        prefix = 'request-' + str(index)
        challenge = request(prefix + '-challenge', '/friends/restricted-readiness/challenge',
                            dict(public_identity=device.public_identity, wireguard_public_key=device.wireguard_public_key))
        value = request(prefix + '-readiness', '/friends/restricted-readiness', device.prove_transport_key(challenge['challenge']))
        trust, authority = delegation(value['issuer'], anchor, int(time.time()))
        leaf = x509.load_pem_x509_certificate(value['certificate'].encode())
        leaf.verify_directly_issued_by(authority)
        crl = x509.load_pem_x509_crl(value['revocations'].encode())
        require(crl.is_signature_valid(authority.public_key()) and
                crl.get_revoked_certificate_by_serial_number(leaf.serial_number) is None, 'CHECK_CRL')
        validate_directory(canonical(value['directory']), trust['family'], trust['gateway'], int(time.time()))
        require(leaf.subject.get_attributes_for_oid(NameOID.SERIAL_NUMBER)[0].value == device.reference and
                leaf.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw) ==
                base64.b64decode(device.public_identity)[32:] and
                value['device'] == device.reference and value['revision'] >= baseline['revision'] and
                value['revision'] >= trust['minimum_revision'] and
                value['minimum_crl'] >= minimum_crl and
                value['minimum_crl'] == crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number and
                int(leaf.not_valid_before_utc.timestamp()) <= int(time.time()) and
                crl.last_update_utc.timestamp() <= time.time() < crl.next_update_utc.timestamp() and
                int(time.time()) < value['expires_at'] <= int(leaf.not_valid_after_utc.timestamp()), 'CHECK_LEAF_FLOORS')
        current = snapshot(context, device.reference, eligibility)
        save(folder / (prefix + '-database.json'), current)
        observations.append(dict(serial=str(leaf.serial_number), device=device.reference, revision=value['revision'],
                                 minimum_crl=value['minimum_crl'], leaf_sha256=digest(leaf.public_bytes(Encoding.DER)),
                                 issuer_sha256=digest(canonical(value['issuer'])), database_sha256=digest(canonical(current))))
    require(observations[0] == observations[1], 'CHECK_SAME_IDENTITY_REISSUED_OR_CONCURRENT_GENERATION')
    return dict(result='ACTUAL_HTTPS_SAME_IDENTITY_RETAINED', observations=observations,
                first_effect_scope='ACTUAL_API_REQUESTS_NOT_GLOBAL_FIRST_WRITE', previous_api_effects_possible=True)


def restart(context, action, folder, deadline):
    descriptor = os.open(context['runtime'] / 'records/maintenance.lock',
                         os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(cycles(context)['two_scheduled_cycles'], 'CHECK_SETTLED_AUTOMATIC_CYCLES_REQUIRED')
        deadline.remaining()
        return restart_locked(context, action, folder, deadline)
    finally:
        os.close(descriptor)


def signer_listener(context, observed, timeout):
    path = context['runtime'] / 'records/signer.sock'
    require(stat.S_ISSOCK(path.lstat().st_mode), 'CHECK_SIGNER_SOCKET_TYPE')
    identity = context['config']['runtime_namespace']
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(timeout)
        connection.connect(str(path))
        peer = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    require(peer == (int(observed['signer']['MainPID']), identity['uid'], identity['gid']),
            'CHECK_SIGNER_LISTENER_PROCESS')
    return dict(pid=peer[0], uid=peer[1], gid=peer[2], business_request_sent=False)


def restart_locked(context, action, folder, deadline):
    role = action.removeprefix('restart-')
    target, config = context['target'], context['config']
    before = target.units(config, deadline, inactive=False)
    provenance_before = live_start(context, role, before)
    timers_before = active_timers(context, before)
    evidence = {str(path): digest(read(path)) for path in (context['runtime'] / 'records').glob('*.json')
                if 'start-' not in path.name and not path.name.startswith('api-listener-')}
    permit = digest(read(context['active']['admission_path']))
    requests = {str(path): load(path)['request']['operation_id']
                for path in (context['runtime'] / 'records').glob('rpc-*-intent.json')}
    previous_listener = signer_listener(context, before, min(5, deadline.remaining())) if role == 'signer' else None
    previous_certificate = certificate(context) if role == 'api' else None
    save(folder / 'units-before.json', before)
    save(folder / 'restart-baseline.json', dict(admission_sha256=permit, records=evidence, requests=requests,
                                              provenance=provenance_before, listener=previous_listener))
    command(['/usr/bin/systemctl', 'restart', target.unit_name(role, config)], timeout=min(20, deadline.remaining()))
    ready_until = time.monotonic() + min(12, deadline.remaining())
    while True:
        try:
            if role == 'api':
                require(certificate(context) == previous_certificate, 'CHECK_RESTART_TLS_CHANGED')
            else:
                observed = target.units(config, deadline, inactive=False)
                require(observed[role]['InvocationID'] != before[role]['InvocationID'],
                        'CHECK_SIGNER_INVOCATION_NOT_REPLACED')
                signer_listener(context, observed, min(5, deadline.remaining()))
            break
        except (OSError, ValueError):
            require(time.monotonic() < ready_until, 'CHECK_RESTART_LISTENER_NOT_READY')
            deadline.remaining()
            time.sleep(.1)
    after = target.units(config, deadline, inactive=False)
    require(after[role]['ActiveState'] == 'active' and after[role]['InvocationID'] != before[role]['InvocationID'] and
            digest(read(context['active']['admission_path'])) == permit and
            all(digest(read(path)) == checksum for path, checksum in evidence.items()), 'CHECK_RESTART_BINDING')
    for path in (context['runtime'] / 'records').glob('rpc-*-intent.json'):
        if str(path) not in requests:
            require(load(path)['request']['operation_id'] not in requests.values(), 'CHECK_OLD_OPERATION_DISPATCHED_AFTER_RESTART')
    provenance_after = live_start(context, role, after)
    timers_after = active_timers(context, after)
    deadline.remaining()
    return dict(result='SAME_ADMISSION_LISTENER_RESTARTED', role=role, before=before[role], after=after[role],
                admission_sha256=permit, prior_business_records_unchanged=True, automatic_cycle_replay='NOT_INFERRED',
                provenance_before=provenance_before, provenance_after=provenance_after,
                timers_before=timers_before, timers_after=timers_after)


def reload_tls(context, arguments, folder, deadline):
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_pem_private_key
    settings = context['config']['tls']
    certificate_path, key_path = Path(settings['certificate']), Path(settings['private_key'])
    require(certificate_path.parent == key_path.parent == ROOT / 'inputs/tls' and
            certificate_path == certificate_path.resolve() and key_path == key_path.resolve(), 'CHECK_SYNTHETIC_TLS_ONLY')
    new_certificate, new_key = arguments.certificate, arguments.private_key
    require(new_certificate is not None and new_key is not None and ROOT / 'evidence' in new_certificate.parents and
            ROOT / 'evidence' in new_key.parents, 'CHECK_EXPLICIT_TLS_INPUTS')
    raw = pinned(dict(path=str(new_certificate), sha256=arguments.certificate_sha256))
    private = pinned(dict(path=str(new_key), sha256=arguments.private_key_sha256))
    replacement = x509.load_pem_x509_certificate(raw)
    original = x509.load_pem_x509_certificate(read(certificate_path))
    for leaf in (original, replacement):
        leaf.verify_directly_issued_by(leaf)
        require(leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
                == ['localhost'], 'CHECK_SYNTHETIC_LOCALHOST_CERTIFICATE')
    require(replacement.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo) ==
            load_pem_private_key(private, None).public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo),
            'CHECK_TLS_KEY_MATCH')
    before = certificate(context)
    expected = digest(replacement.public_bytes(Encoding.DER))
    require(before != expected, 'CHECK_TLS_REPLACEMENT_MUST_DIFFER')
    for destination, content in ((key_path, private), (certificate_path, raw)):
        deadline.remaining()
        save(folder / ('previous-' + destination.name), read(destination))
        temporary = destination.with_name(destination.name + '.successor-check-new')
        save(temporary, content)
        os.replace(temporary, destination)
        synchronize(destination.parent)
    command(['/usr/bin/systemctl', 'start', context['config']['unit_prefix'] + '-tls-reload.service'],
            timeout=min(20, deadline.remaining()))
    observed = certificate(context)
    require(observed == expected, 'CHECK_REAL_TLS_RELOAD')
    return dict(result='ACTUAL_TLS_LISTENER_NEW_CERTIFICATE', before_sha256=before, after_sha256=observed)


def action(context, arguments):
    root = directory(directory(context['root'] / 'evidence') / 'successor-check')
    folder = directory(root / arguments.action)
    intent_path, result_path = folder / 'intent.json', folder / 'result.json'
    inputs = dict(certificate=str(arguments.certificate) if arguments.certificate else None,
                  certificate_sha256=arguments.certificate_sha256,
                  private_key=str(arguments.private_key) if arguments.private_key else None,
                  private_key_sha256=arguments.private_key_sha256)
    binding = dict(operation=context['master']['operation'], effect_id=context['receipt']['effect_id'],
                   admission_sha256=context['active']['admission_sha256'], action=arguments.action, inputs=inputs,
                   source_sha256=digest(read(Path(__file__))))
    if intent_path.exists():
        intent = load(intent_path)
        require(all(intent[name] == value for name, value in binding.items()), 'CHECK_INTENT_CHANGED')
        require(result_path.exists(), 'CHECK_UNKNOWN_NO_REPLAY')
        result = load(result_path)
        require(result['intent_sha256'] == digest(read(intent_path)), 'CHECK_RESULT_BINDING')
        require(all(re.fullmatch(r'[A-Za-z0-9_.-]+', name) and digest(read(folder / name)) == checksum
                    for name, checksum in result['evidence'].items()), 'CHECK_RESULT_EVIDENCE_CHANGED')
        return dict(result, observation_mode='READ_ONLY_NO_REPLAY')
    require(context['target'].status(Path(context['binding']['path']), context['binding']['sha256'])['result'] ==
            'ACTIVATION_DISPATCHED', 'CHECK_COMPLETED_ACTIVATION_REQUIRED')
    started = time.time()
    deadline = context['target'].Budget(started + 90)
    save(intent_path, dict(binding, created_at=started, expires_at=started + 90,
                           old_writer_reopen_permitted=False, result='UNKNOWN_UNTIL_DURABLE_RESULT'))
    deadline.remaining()
    if arguments.action == 'issue':
        value = issue(context, folder, deadline)
    elif arguments.action.startswith('restart-'):
        value = restart(context, arguments.action, folder, deadline)
    else:
        value = reload_tls(context, arguments, folder, deadline)
    deadline.remaining()
    result = dict(binding, value=value, intent_sha256=digest(read(intent_path)), at=time.time(),
                  old_writer_reopen_permitted=False, production_qualified=False,
                  evidence={path.name: digest(read(path)) for path in folder.iterdir() if path.is_file()})
    save(result_path, result)
    deadline.remaining()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('observe', 'issue', 'restart-api', 'restart-signer', 'reload-tls'))
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--probe-checker', type=Path)
    parser.add_argument('--probe-checker-sha256')
    parser.add_argument('--certificate', type=Path)
    parser.add_argument('--certificate-sha256')
    parser.add_argument('--private-key', type=Path)
    parser.add_argument('--private-key-sha256')
    arguments = parser.parse_args()
    require((arguments.probe_checker is None) == (arguments.probe_checker_sha256 is None),
            'CHECK_PROBE_CHECKER_PAIR_REQUIRED')
    checker = None if arguments.probe_checker is None else dict(
        path=str(arguments.probe_checker), sha256=arguments.probe_checker_sha256)
    current = context(arguments.root, checker)
    result = observe(current) if arguments.action == 'observe' else action(current, arguments)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
