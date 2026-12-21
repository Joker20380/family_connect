"""Four-consumer byte transport qualification; no installation or RPC retries."""
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import signal
import socket
import stat
import sys
import threading
import time

SCHEMA = 'fc-server-consumer-transport-v1'
CANDIDATE = 'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575'
BASELINE = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
CONSUMERS = {'renewal', 'directory', 'load', 'http'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def checked(binding, owners=(0,)):
    require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'}, 'FILE_SCHEMA')
    path = Path(binding['path'])
    require(path.is_absolute() and str(path) == os.path.normpath(path) and
            re.fullmatch(r'/[A-Za-z0-9_./-]+', str(path)), 'FILE_PATH')
    for parent in path.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid in owners and not info.st_mode & 0o022,
                'PARENT_CUSTODY')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                before.st_uid == binding['uid'] and before.st_uid in owners and before.st_gid == binding['gid'] and
                stat.S_IMODE(before.st_mode) == binding['mode'] and not before.st_mode & 0o022,
                'FILE_CUSTODY')
        digest = hashlib.sha256()
        while raw := os.read(descriptor, 65536):
            digest.update(raw)
        after = os.fstat(descriptor)
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_size', 'st_nlink', 'st_mtime_ns', 'st_ctime_ns')
        require(all(getattr(before, field) == getattr(after, field) == getattr(path.lstat(), field)
                    for field in fields), 'FILE_CHANGED_DURING_READ')
        require(digest.hexdigest() == binding['sha256'], 'FILE_HASH')
    finally:
        os.close(descriptor)


def caller_argv(consumer, route):
    key, pins = route['key']['path'], route['pins']['path']
    target = route['account'] + '@' + route['address']
    if consumer in ('renewal', 'directory'):
        return ['-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=2',
                '-i', key, '-o', 'IdentitiesOnly=yes', '-o', 'UserKnownHostsFile=' + pins,
                target, 'restricted-sync']
    return (['-T'] if consumer == 'load' else []) + [
        '-i', key, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o',
        'ConnectTimeout=' + ('4' if consumer == 'load' else '5'), '-o', 'StrictHostKeyChecking=yes',
        '-o', 'UserKnownHostsFile=' + pins, target, 'load' if consumer == 'load' else 'register']


def validate(config, consumer, uid, gid, now):
    require(set(config) == {'schema', 'operation', 'provenance', 'issued_at', 'expires_at',
            'sources', 'files', 'endpoints', 'consumers'} and config['schema'] == SCHEMA, 'PROFILE_SCHEMA')
    require(config['provenance'] == 'ISOLATED_NOT_PRODUCTION_ADMISSION', 'PRODUCTION_NOT_ADMITTED')
    require(re.fullmatch(r'[a-z0-9-]{16,96}', config['operation']), 'OPERATION')
    require(config['sources'] == {'RU-renewal': CANDIDATE, 'RU-directory': BASELINE,
                                  'NL1': BASELINE, 'NL2': BASELINE}, 'RUNTIME_ROLE_BINDING')
    require(type(config['issued_at']) is int and type(config['expires_at']) is int and
            0 < config['expires_at'] - config['issued_at'] <= 31 * 86400 and
            config['issued_at'] <= now < config['expires_at'], 'TRANSPORT_EXPIRED')
    require(set(config['consumers']) == CONSUMERS and consumer in CONSUMERS, 'CONSUMER_SET')
    require(set(config['endpoints']) == {'NL1', 'NL2'}, 'ENDPOINT_SET')
    ports = []
    for endpoint in config['endpoints'].values():
        require(set(endpoint) == {'address', 'listen_port'}, 'ENDPOINT_SCHEMA')
        require(ipaddress.ip_address(endpoint['address']).version == 4, 'IPV4_REQUIRED')
        port = endpoint['listen_port']
        require(type(port) is int and 1024 < port < 65536, 'LISTEN_PORT')
        ports.append(port)
    require(len(set(ports)) == 2, 'DUPLICATE_LISTENER')
    require(set(config['files']) == {'python', 'adapter'}, 'SOURCE_FILES')
    for binding in config['files'].values():
        checked(binding)
    require(config['files']['adapter']['path'] == str(Path(__file__).resolve()) and
            config['files']['python']['path'] == str(Path(sys.executable).resolve()), 'IMPORT_ORIGIN')
    for name, spec in config['consumers'].items():
        require(set(spec) == {'uid', 'gid', 'ssh', 'dependencies', 'routes'}, 'CONSUMER_SCHEMA')
        require((spec['uid'], spec['gid']) == ((994, 982) if name == 'load' else (0, 0)), 'CALLER_ROLE')
        require(set(spec['routes']) == {'NL1', 'NL2'}, 'ROUTE_SET')
        for node, route in spec['routes'].items():
            require(set(route) == {'account', 'address', 'key', 'pins'}, 'ROUTE_SCHEMA')
            require(route['address'] == config['endpoints'][node]['address'] and
                    route['account'] == ('family-restricted' if name in ('renewal', 'directory') else 'root'),
                    'TARGET_ROLE_BINDING')
    selected = config['consumers'][consumer]
    require((uid, gid) == (selected['uid'], selected['gid']), 'CALLER_IDENTITY')
    for binding in [selected['ssh'], *selected['dependencies']]:
        checked(binding)
    for route in selected['routes'].values():
        owners = (0, 994) if consumer == 'load' else (0,)
        checked(route['key'], owners)
        checked(route['pins'], owners)
    return selected


def command(config, consumer, arguments, uid, gid, now, config_path, config_sha256):
    spec = validate(config, consumer, uid, gid, now)
    matches = [node for node, route in spec['routes'].items() if caller_argv(consumer, route) == arguments]
    require(len(matches) == 1, 'UNAPPROVED_ARGV')
    proxy = shlex.join([config['files']['python']['path'], '-I', '-S', config['files']['adapter']['path'],
        '--config', config_path, '--sha256', config_sha256, '--consumer', consumer, '--stream', matches[0]])
    return [spec['ssh']['path'], '-F', '/dev/null', '-o', 'IdentityAgent=none', '-o', 'ForwardAgent=no',
            '-o', 'ControlMaster=no', '-o', 'ControlPath=none', '-o', 'ConnectionAttempts=1',
            '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'ProxyCommand=' + proxy, *arguments]


def input_copy(connection):
    try:
        while raw := os.read(0, 65536):
            connection.sendall(raw)
        connection.shutdown(socket.SHUT_WR)
    except OSError:
        connection.shutdown(socket.SHUT_RDWR)


def stream(config, consumer, node):
    validate(config, consumer, os.geteuid(), os.getegid(), time.time())
    require(node in config['endpoints'], 'STREAM_ROLE')
    remaining = config['expires_at'] - time.time()
    require(remaining > 0, 'TRANSPORT_EXPIRED')
    signal.setitimer(signal.ITIMER_REAL, min(120, remaining))
    with socket.create_connection(('127.0.0.1', config['endpoints'][node]['listen_port']), timeout=8) as connection:
        connection.settimeout(None)
        threading.Thread(target=input_copy, args=(connection,), daemon=True).start()
        while raw := connection.recv(65536):
            view = memoryview(raw)
            while view:
                view = view[os.write(1, view):]
    return 0


def main(argv=None):
    try:
        args = list(sys.argv[1:] if argv is None else argv)
        require(len(args) >= 8 and args[0] == '--config' and args[2] == '--sha256' and
                args[4] == '--consumer' and args[6] in ('--', '--stream'), 'ARGUMENTS')
        bound = dict(path=args[1], sha256=args[3], uid=0, gid=0, mode=0o644)
        checked(bound)
        raw = Path(args[1]).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == args[3], 'CONFIG_CHANGED')
        config = json.loads(raw, object_pairs_hook=unique)
        if args[6] == '--stream':
            require(len(args) == 8, 'STREAM_ARGUMENTS')
            return stream(config, args[5], args[7])
        arguments = command(config, args[5], args[7:], os.geteuid(), os.getegid(), time.time(), args[1], args[3])
        os.execve(arguments[0], arguments, {'PATH': '/usr/bin:/bin', 'LANG': 'C', 'HOME': '/'})
    except (ValueError, KeyError, TypeError, OSError) as error:
        print('SERVER_CONSUMER_REFUSED:' + type(error).__name__, file=sys.stderr)
        return 255


if __name__ == '__main__':
    raise SystemExit(main())
