"""Fresh derived load from three explicit read-only transports, never captured history."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import selectors
import signal
import stat
import subprocess
import tempfile
import time

IDENTITY = (993, 980)
NODES = {'ru': 'ru', 'nl-amsterdam-1': 'nl', 'nl-amsterdam-2': 'nl'}
SCHEMA = 'fc-mesh-successor-load-v1'
CONFIG = 'fc-mesh-successor-load-plan-v1'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def absolute(value):
    path = Path(value)
    require(path.is_absolute() and '..' not in path.parts and not any(
        item.is_symlink() for item in (path, *path.parents)), 'LOAD_UNSAFE_PATH')
    return path


def read_file(path, uid, gid, modes, maximum):
    path = absolute(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                (info.st_uid, info.st_gid) == (uid, gid) and
                stat.S_IMODE(info.st_mode) in modes and info.st_size <= maximum, 'LOAD_FILE_METADATA')
        raw = stream.read(maximum + 1)
    require(len(raw) <= maximum, 'LOAD_FILE_SIZE')
    return raw


def pinned(binding, *, key=False, executable=False):
    require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'}, 'LOAD_PIN_SCHEMA')
    allowed = {(IDENTITY[0], IDENTITY[1], 0o600), (0, IDENTITY[1], 0o640)} if key else {
        (0, 0, 0o644), (0, IDENTITY[1], 0o640), (0, 0, 0o755)}
    require((binding['uid'], binding['gid'], binding['mode']) in allowed, 'LOAD_PIN_METADATA_SCOPE')
    require(not executable or binding['path'] == '/usr/bin/ssh' and binding['mode'] == 0o755,
            'LOAD_EXECUTABLE_SCOPE')
    raw = read_file(binding['path'], binding['uid'], binding['gid'], {binding['mode']},
                    4 * 1024 * 1024 if executable else 65536)
    require(hashlib.sha256(raw).hexdigest() == binding['sha256'], 'LOAD_INPUT_PIN')
    return binding['path']


def plan_read(path, pin, output):
    raw = read_file(path, 0, IDENTITY[1], {0o640}, 65536)
    require(hashlib.sha256(raw).hexdigest() == pin, 'LOAD_CONFIG_PIN')
    plan = json.loads(raw)
    require(plan['schema'] == CONFIG and plan['identity'] == dict(uid=IDENTITY[0], gid=IDENTITY[1]) and
            set(plan['nodes']) == set(NODES), 'LOAD_CONFIG_SCOPE')
    require(str(absolute(output)) == plan['output'], 'LOAD_OUTPUT_MAPPING')
    parent = absolute(output).parent.stat()
    require((parent.st_uid, parent.st_gid, stat.S_IMODE(parent.st_mode)) == (*IDENTITY, 0o755),
            'LOAD_OUTPUT_PARENT')
    require(len({item['host'] for item in plan['nodes'].values()}) == 3, 'LOAD_DISTINCT_PHYSICAL_NODES')
    pinned(plan['ssh'], executable=True)
    for identifier, node in plan['nodes'].items():
        require(set(node) == {'host', 'key', 'known_hosts', 'country', 'gateway_id'} and
                str(ipaddress.IPv4Address(node['host'])) == node['host'] and
                node['country'] == NODES[identifier] and node['gateway_id'] == identifier,
                'LOAD_PHYSICAL_ROLE_BINDING')
        require(node['host'] not in ('186.246.45.246', '186.246.51.201'), 'LOAD_EXCLUDED_HOST')
        pinned(node['key'], key=True)
        pinned(node['known_hosts'])
    return plan


def number(value, lower, upper=None):
    return type(value) in (int, float) and math.isfinite(value) and value >= lower and (
        upper is None or value <= upper)


def validate_sample(value, identifier, now):
    required = {'country', 'observed_at', 'cpu_percent', 'rx_mbps', 'tx_mbps', 'capacity_mbps',
                'capacity_direction', 'capacity_basis', 'channel_percent', 'load_percent', 'reason'}
    require(isinstance(value, dict) and required <= set(value) <= required | {'gateway_id'}, 'LOAD_SAMPLE_SCHEMA')
    require(value['country'] == NODES[identifier] and value.get('gateway_id', 'ru') == identifier,
            'LOAD_SAMPLE_ROLE')
    require(type(value['observed_at']) is int and -15 <= now - value['observed_at'] < 45,
            'LOAD_SAMPLE_STALE')
    require(number(value['cpu_percent'], 0, 100) and number(value['rx_mbps'], 0) and
            number(value['tx_mbps'], 0) and value['capacity_direction'] in ('duplex', 'egress') and
            type(value['capacity_basis']) is str and len(value['capacity_basis']) <= 128,
            'LOAD_SAMPLE_VALUES')
    if value['capacity_mbps'] is None:
        require(value['channel_percent'] is None and value['load_percent'] is None and
                value['reason'] == 'capacity-unknown', 'LOAD_UNKNOWN_CAPACITY')
    else:
        require(number(value['capacity_mbps'], .000001) and number(value['channel_percent'], 0, 100) and
                number(value['load_percent'], 0, 100) and value['reason'] is None, 'LOAD_CAPACITY_VALUES')
    return value


def remote(plan, identifier, deadline):
    node = plan['nodes'][identifier]
    arguments = [pinned(plan['ssh'], executable=True), '-F', '/dev/null', '-T',
                 '-i', pinned(node['key'], key=True), '-oIdentitiesOnly=yes', '-oBatchMode=yes',
                 '-oConnectTimeout=4', '-oStrictHostKeyChecking=yes',
                 '-oUserKnownHostsFile=' + pinned(node['known_hosts']), 'root@' + node['host'], 'load']
    require(deadline > time.monotonic(), 'LOAD_READ_DEADLINE')
    environment = {key: value for key, value in os.environ.items() if key not in ('SSH_AUTH_SOCK', 'SSH_AGENT_PID')}
    raw = transport(arguments, min(deadline, time.monotonic() + 6), environment)
    return validate_sample(json.loads(raw), identifier, time.time())


def transport(arguments, deadline, environment):
    process = subprocess.Popen(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               stdin=subprocess.DEVNULL, env=environment, start_new_session=True)
    buffers = dict(stdout=bytearray(), stderr=bytearray())
    try:
        with selectors.DefaultSelector() as selector:
            for name in buffers:
                selector.register(getattr(process, name), selectors.EVENT_READ, name)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                require(remaining > 0, 'LOAD_READ_DEADLINE')
                for key, unused in selector.select(remaining):
                    raw = os.read(key.fileobj.fileno(), 4097)
                    if not raw:
                        selector.unregister(key.fileobj)
                    buffers[key.data].extend(raw)
                    require(len(buffers[key.data]) <= 4096, 'LOAD_RESPONSE_SIZE')
        require(process.wait(timeout=max(.001, deadline - time.monotonic())) == 0 and
                deadline > time.monotonic(), 'LOAD_TRANSPORT_FAILED')
        return bytes(buffers['stdout'])
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=2)
        process.stdout.close()
        process.stderr.close()


def publish(output, value):
    output = absolute(output)
    if output.exists():
        read_file(output, *IDENTITY, {0o644}, 32768)
    descriptor, temporary = tempfile.mkstemp(prefix='.load-', dir=output.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            os.fchmod(stream.fileno(), 0o644)
            stream.write(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, output)
        directory = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def run(path, pin, output, action):
    require(action in ('sample', 'status'), 'LOAD_ACTION')
    plan = plan_read(path, pin, output)
    if action == 'status':
        if not Path(output).exists():
            return dict(schema=SCHEMA, result='UNAVAILABLE', reason='NO_SUCCESSOR_SAMPLE')
        value = json.loads(read_file(output, *IDENTITY, {0o644}, 32768))
        require(value['schema'] == SCHEMA and value['config_sha256'] == pin, 'LOAD_OUTPUT_BINDING')
        now = time.time()
        if value['result'] != 'CURRENT' or not value['sampled_at'] <= now < value['expires_at'] <= value['sampled_at'] + 90:
            return dict(schema=SCHEMA, result='UNAVAILABLE', reason='NO_FRESH_SUCCESSOR_SAMPLE')
        require(value['roles'] == ['RU', 'NL', 'NL2'] and set(value['public']['nodes']) == set(NODES) - {'ru'},
                'LOAD_PUBLIC_SCOPE')
        for identifier in NODES:
            sample = value['public']['gateways']['ru'] if identifier == 'ru' else value['public']['nodes'][identifier]
            validate_sample(sample, identifier, now)
        require(value['public']['gateways']['nl'] == value['public']['nodes']['nl-amsterdam-1'], 'LOAD_COMPATIBILITY_ALIAS')
        return value
    require((os.geteuid(), os.getegid()) == IDENTITY, 'LOAD_SERVICE_IDENTITY')
    deadline = time.monotonic() + 8
    try:
        with ThreadPoolExecutor(max_workers=3) as executor:
            values = dict(zip(NODES, executor.map(lambda identifier: remote(plan, identifier, deadline), NODES)))
        now = time.time()
        require(time.monotonic() < deadline, 'LOAD_READ_DEADLINE')
        for identifier, sample in values.items():
            validate_sample(sample, identifier, now)
        value = dict(schema=SCHEMA, config_sha256=pin, result='CURRENT', sampled_at=now,
                     expires_at=min(now + 45, min(sample['observed_at'] for sample in values.values()) + 45),
                     roles=['RU', 'NL', 'NL2'], public=dict(schema=1,
                         gateways=dict(ru=values['ru'], nl=values['nl-amsterdam-1']),
                         nodes={identifier: values[identifier] for identifier in NODES if identifier != 'ru'}))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        now = time.time()
        value = dict(schema=SCHEMA, config_sha256=pin, result='UNAVAILABLE', sampled_at=now,
                     expires_at=now, reason='COMPLETE_FRESH_NODE_SET_UNAVAILABLE')
    publish(output, value)
    return dict(schema=SCHEMA, result=value['result'], sampled_at=value['sampled_at'], expires_at=value['expires_at'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--config-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('action', choices=('sample', 'status'))
    arguments = parser.parse_args()
    print(json.dumps(run(arguments.config, arguments.config_sha256, arguments.output, arguments.action), sort_keys=True))


if __name__ == '__main__':
    main()
