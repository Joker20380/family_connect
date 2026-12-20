"""Versioned mixed-source verifier. Source proof alone never grants deployment admission."""
import hashlib
import json
from pathlib import Path
import stat

BASELINE = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
CANDIDATE = 'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575'
API = '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4'
SERIALIZER = '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'
MODULES = frozenset(('credential_renewal.py', 'expired_recovery.py', 'gateway_set.py', 'grant_cutover.py',
    'maintenance_policy.py', 'node.py', 'offline_handoff.py', 'production_controller.py', 'production_node.py',
    'production_transport.py', 'renewal_cli.py', 'renewal_health.py', 'runtime_controller.py', 'scheduled_evaluate.py'))


class Rejected(ValueError):
    pass


def require(condition, cause):
    if not condition:
        raise Rejected(cause)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_root_file(path, expected_mode=None):
    import os
    path = Path(path)
    require(path.is_absolute() and not path.is_symlink(), 'UNTRUSTED_PATH')
    for parent in path.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, 'UNTRUSTED_PARENT')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == 0 and before.st_nlink == 1
                and not before.st_mode & 0o022 and before.st_size <= 2_000_000, 'UNTRUSTED_FILE')
        require(expected_mode is None or stat.S_IMODE(before.st_mode) == expected_mode, 'FILE_MODE')
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(2_000_001)
        after = os.fstat(descriptor)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                and path.lstat() == after and len(raw) == before.st_size, 'FILE_CHANGED_DURING_READ')
        return raw
    finally:
        os.close(descriptor)


def verify_closure(role, runtime, config_path, expected_config, api_path, *, read=read_root_file):
    require(role in ('RU', 'NL1', 'NL2'), 'ROLE')
    expected_source = CANDIDATE if role == 'RU' else BASELINE
    runtime = Path(runtime)
    require(runtime.is_absolute(), 'RUNTIME_PATH')
    config_raw = read(config_path)
    require(config_raw == expected_config, 'CONFIG_PREIMAGE_CHANGED')
    config = json.loads(config_raw)
    require(set(config['source_files']) == MODULES and config['source_sha256'] == expected_source, 'MIXED_SOURCE_PLAN')
    require(config['role'] == ('RU' if role == 'RU' else 'NL'), 'NODE_ROLE')
    actual = {name: digest(read(runtime / name)) for name in sorted(MODULES)}
    require(actual == config['source_files'] and digest(canonical(actual)) == expected_source, 'SOURCE_BYTES_CHANGED')
    require(config['api_archive'] == str(api_path) and config['api_sha256'] == API
            and digest(read(api_path)) == API, 'API_BYTES_CHANGED')
    require(read(config_path) == config_raw, 'CONFIG_CHANGED_DURING_READ')
    return dict(schema=1, role=role, source_sha256=expected_source, source_files=actual,
                config_sha256=digest(config_raw), api_sha256=API, result='SOURCE_SCOPE_VERIFIED_NOT_ADMISSION')


def verify_controller(raw, expected_raw, ru_config, remote_sources):
    require(raw == expected_raw, 'CONTROLLER_PREIMAGE_CHANGED')
    config = json.loads(raw)
    require(config['schema'] == 2 and config['node_config'] == str(ru_config)
            and config['nl_source_sha256'] == config['secondary']['source_sha256'] == BASELINE
            and remote_sources == {'NL1': BASELINE, 'NL2': BASELINE}, 'CONTROLLER_SOURCE_SCOPE')
    require(config['approved_leaf_crl_schedule'] is True, 'SCHEDULE_SCOPE')
    for route in [config['ssh'], config['secondary']['ssh']]:
        require(set(route) == {'key', 'known_hosts', 'target'}, 'SSH_ROUTE_SCOPE')
    return config


def verify_launcher(serializer, argv, expected_argv, properties, expected_properties):
    require(digest(serializer) == SERIALIZER, 'SERIALIZER_BYTES_CHANGED')
    require(type(argv) is list and argv == expected_argv and len(argv) == 7
            and argv[1] == '-I' and argv[3] == '--runtime' and argv[5] == '--config', 'SERIALIZER_ARGV_CHANGED')
    require(set(properties) == set(expected_properties) and properties == expected_properties, 'EFFECTIVE_UNIT_CHANGED')
    return [argv[0], '-E', '-s', '-B', argv[4] + '/runtime_controller.py', '--config', argv[6], '--mode', 'scheduled']


def classify_terminal(record, completed, pending):
    require(set(completed) == set(pending) == {'RU', 'NL1', 'NL2'}, 'PARTICIPANT_SET')
    require(not any(pending.values()), 'UNKNOWN_PENDING_EFFECTS')
    require(record.get('state') == 'COMMITTED' and record.get('commit_decided') is True, 'UNKNOWN_NONTERMINAL')
    operation = record['operation_id']
    require(all(value.get(operation, {}).get('result') == 'CLEANED' for value in completed.values()), 'UNKNOWN_CLEANUP')
    return dict(operation_id=operation, result='COMMITTED_CLEANED_NOT_MATERIAL_ACCEPTANCE')
