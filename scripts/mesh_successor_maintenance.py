"""Physical NL maintenance authenticated by durable admission and signed cycle scope."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time

SCHEMA = 'fc-mesh-successor-maintenance-v1'
PURPOSE = 'family-connect/successor-maintenance-cycle/v1'
UNSIGNED_READ_ACTIONS = frozenset(('inspect', 'public-gateway', 'public-authority', 'public-directory', 'recovery-evidence'))
READ_ACTIONS = UNSIGNED_READ_ACTIONS | {'stopped', 'readback', 'rollback-readback'}
SOURCES = ('control/capture_gate.py', 'control/capture_receiver.py', 'control/capture_mailbox.py',
           'scripts/mesh_http_retirement.py', 'scripts/mesh_whole_state.py', 'scripts/mesh_state_projection.py',
           'scripts/mesh_successor_receiver.py', 'scripts/mesh_successor_host.py', 'control/mesh_host_rpc.py')


def bootstrap():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    arguments, unused = parser.parse_known_args()
    raw = arguments.config.read_bytes()
    if len(raw) > 1024*1024 or hashlib.sha256(raw).hexdigest() != arguments.sha256:
        raise ValueError('MAINTENANCE_BOOTSTRAP_CONFIG')
    config = json.loads(raw)
    root = Path(__file__).resolve().parents[1]
    if {item['path'] for item in config['dependencies']} != {str(root/name) for name in SOURCES}:
        raise ValueError('MAINTENANCE_BOOTSTRAP_DEPENDENCIES')
    for binding in [dict(path=str(arguments.config), sha256=arguments.sha256), config['python'],
                    dict(path=str(Path(__file__).resolve()), sha256=config['source_sha256']), *config['dependencies']]:
        path = Path(binding['path'])
        if not path.is_absolute() or path != path.resolve():
            raise ValueError('MAINTENANCE_BOOTSTRAP_PATH')
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError('MAINTENANCE_BOOTSTRAP_PARENT')
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_nlink != 1 or
                info.st_size > 64*1024*1024 or hashlib.sha256(path.read_bytes()).hexdigest() != binding['sha256']):
            raise ValueError('MAINTENANCE_BOOTSTRAP_PIN')
    if any((root/name/'__init__.py').exists() or (root/name/'__init__.py').is_symlink() for name in ('control', 'scripts')):
        raise ValueError('MAINTENANCE_BOOTSTRAP_INITIALIZER')


if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    if '--help' not in sys.argv:
        bootstrap()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import mesh_host_rpc as rpc
from scripts import mesh_successor_host as host
from scripts import mesh_successor_receiver as receiver
from scripts.mesh_http_retirement import Budget, read, require


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [receiver.pin(root/name) for name in SOURCES]


def load(path, expected):
    config = json.loads(rpc.pinned(dict(path=str(path), sha256=expected)))
    require(os.geteuid() == 0 and set(config) == {'schema', 'source_sha256', 'dependencies', 'python', 'host',
        'node', 'runtime', 'snapshot_archive', 'cycle_seconds'} and config['schema'] == SCHEMA, 'MAINTENANCE_POLICY')
    require(config['source_sha256'] == receiver.pin(__file__)['sha256'] and config['dependencies'] == dependencies(),
            'MAINTENANCE_SOURCE')
    for binding in [config['python'], config['snapshot_archive'], *config['dependencies']]:
        rpc.pinned(binding)
    require(type(config['cycle_seconds']) is int and 1 <= config['cycle_seconds'] <= 600, 'MAINTENANCE_CYCLE_BOUND')
    local = host.load(Path(config['host']['path']), config['host']['sha256'])
    require(local['role'] in ('NL1', 'NL2'), 'MAINTENANCE_GATEWAY_ONLY')
    node = json.loads(rpc.pinned(config['node']))
    require(node['role'] == 'NL' and isinstance(node['source_files'], dict) and 'node.py' in node['source_files'] and
            node['source_sha256'] == rpc.digest(rpc.canonical(node['source_files'])), 'MAINTENANCE_NODE_ROLE_SOURCE')
    require(set(config['runtime']) == set(node['source_files']) | {'api.pyz'}, 'MAINTENANCE_RUNTIME_SET')
    parents = set()
    for name, binding in config['runtime'].items():
        require(re.fullmatch(r'[a-z_]+\.py', name) is not None or name == 'api.pyz', 'MAINTENANCE_RUNTIME_NAME')
        rpc.pinned(binding)
        if name != 'api.pyz':
            require(binding['sha256'] == node['source_files'][name] and Path(binding['path']).name == name,
                    'MAINTENANCE_RUNTIME_PIN')
            parents.add(Path(binding['path']).parent)
    require(len(parents) == 1 and config['runtime']['api.pyz'] ==
            dict(path=node['api_archive'], sha256=node['api_sha256']), 'MAINTENANCE_NATIVE_ARCHIVE')
    return config, local, node


def request_read(value, node):
    require(set(value) == {'schema', 'role', 'action', 'operation_id', 'expected_source_sha256', 'payload'} and
            value['schema'] == 1 and value['role'] == 'NL' and value['expected_source_sha256'] == node['source_sha256'] and
            re.fullmatch('[a-z0-9-]{16,96}', value['operation_id']) is not None and
            re.fullmatch('[a-z][a-z-]{1,39}', value['action']) is not None, 'MAINTENANCE_REQUEST_SCOPE')
    return value


def authorize(config, local, request, envelope):
    path, expected = Path(config['host']['path']), config['host']['sha256']
    observed = host.observe(path, expected)
    require(observed['boot_qualified'], 'MAINTENANCE_BOOT_NOT_QUALIFIED')
    if envelope is None:
        require(request['action'] in UNSIGNED_READ_ACTIONS, 'MAINTENANCE_CYCLE_REQUIRED')
        return Budget(time.time()+120)
    require(observed['result'] == 'ACTIVE', 'MAINTENANCE_AUTHORITY_INACTIVE')
    observed = host.observe(path, expected, closed=True)
    accepted = rpc.verified(observed['certificate'], local['authority']['public'])
    value = rpc.verified(envelope, local['authority']['public'])
    fields = {'purpose', 'target', 'role', 'host_plan_sha256', 'generation', 'operation', 'manifest_sha256',
              'effect_id', 'admission_sha256', 'runtime_plan_sha256', 'snapshot', 'request_sha256', 'cycle'}
    require(set(value) == fields and value['purpose'] == PURPOSE and value['target'] == local['machine_id'] and
            value['role'] == local['role'] and value['host_plan_sha256'] == expected and
            value['generation'] == local['authority']['generation'] and
            all(value[name] == accepted[name] for name in ('operation', 'manifest_sha256', 'effect_id',
                'admission_sha256', 'runtime_plan_sha256', 'snapshot')) and
            value['request_sha256'] == rpc.digest(rpc.canonical(request)), 'MAINTENANCE_SIGNED_SCOPE')
    cycle = value['cycle']
    require(set(cycle) == {'operation_id', 'created_at', 'expires_at', 'intent_sha256'} and
            cycle['operation_id'] == request['operation_id'] and rpc.hex_value(cycle['intent_sha256']) and
            all(type(cycle[name]) in (int, float) and math.isfinite(cycle[name]) for name in ('created_at', 'expires_at')) and
            cycle['expires_at'] == cycle['created_at']+config['cycle_seconds'] and
            cycle['created_at'] <= time.time(), 'MAINTENANCE_CYCLE_SCOPE')
    budget = Budget(cycle['expires_at']+(120 if request['action'] in READ_ACTIONS else 0))
    budget.remaining()
    return budget


def child(arguments, payload, budget):
    def bounded():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (rpc.LIMIT+1, rpc.LIMIT+1))
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=output, stderr=errors,
            start_new_session=True, preexec_fn=bounded, env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'PYTHONDONTWRITEBYTECODE': '1'})
        try:
            process.communicate(payload, timeout=min(120, budget.remaining()))
        except BaseException:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            raise
        output.seek(0)
        raw = output.read(rpc.LIMIT+1)
        require(len(raw) <= rpc.LIMIT, 'MAINTENANCE_OUTPUT_BOUND')
        budget.remaining()
        return raw, process.returncode


def execute(path, expected, value):
    require(bool(os.environ.get('SSH_CONNECTION')) and os.environ.get('SSH_ORIGINAL_COMMAND') == 'restricted-sync',
            'MAINTENANCE_RESTRICTED_SSH_REQUIRED')
    config, local, node = load(path, expected)
    with receiver.controller(Path(local['root']), config['host']['sha256'], exclusive=False):
        if value == dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'):
            require(host.observe(Path(config['host']['path']), config['host']['sha256'])['boot_qualified'],
                    'MAINTENANCE_BOOT_NOT_QUALIFIED')
            script = ('import hashlib,sys;from pathlib import Path;'
                'assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==sys.argv[2];'
                'sys.path.insert(0,sys.argv[1]);from control.friends.profile_snapshot import snapshot;'
                'from control.friends.profile_store import Locator;'
                'assert hashlib.sha256(Path(sys.argv[3]).read_bytes()).hexdigest()==sys.argv[4];'
                'sys.stdout.buffer.write(snapshot(Locator.load(Path(sys.argv[3])),sys.stdin.buffer.read(1048577)))')
            return child([config['python']['path'], '-I', '-B', '-c', script,
                config['snapshot_archive']['path'], config['snapshot_archive']['sha256'],
                node['profile_locator'], node['profile_locator_sha256']], rpc.canonical(value), Budget(time.time()+120))
        require(set(value) in ({'schema', 'operation', 'request'}, {'schema', 'operation', 'request', 'authorization'}) and
                value['schema'] == 1 and value['operation'] == 'CREDENTIAL_RENEWAL_RPC', 'MAINTENANCE_ENVELOPE')
        request = request_read(value['request'], node)
        budget = authorize(config, local, request, value.get('authorization'))
        raw, code = child([config['python']['path'], '-E', '-s', '-B', config['runtime']['node.py']['path'],
            '--config', config['node']['path']], rpc.canonical(request), budget)
        response = rpc.document(raw)
        if set(response) == {'result', 'cause'} and response['result'] == 'REJECTED':
            require(code != 0 and isinstance(response['cause'], str) and
                    re.fullmatch('[A-Z][A-Z0-9_]{0,127}', response['cause']) is not None,
                    'MAINTENANCE_NATIVE_CONSTRUCTION_OUTCOME')
            raise ValueError('MAINTENANCE_NATIVE_CONSTRUCTION_REJECTED:'+response['cause'])
        require(set(response) == {'schema', 'role', 'operation_id', 'action', 'source_sha256', 'result', 'payload'} and
                response['schema'] == 1 and response['role'] == 'NL' and
                all(response[name] == request[name] for name in ('operation_id', 'action')) and
                response['source_sha256'] == node['source_sha256'] and
                response['result'] in ('PASS', 'REJECTED'), 'MAINTENANCE_RESPONSE_SCOPE')
        require(code == 0 or response['result'] == 'REJECTED', 'MAINTENANCE_OUTCOME_UNKNOWN_READBACK_REQUIRED')
        return raw, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    raw, code = execute(args.config, args.sha256, rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1)))
    sys.stdout.buffer.write(raw)
    raise SystemExit(code)


if __name__ == '__main__':
    main()
