"""Pinned server-originated maintenance transport; never replay an RPC."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import stat
import sys
import time


ENDPOINTS = {'NL1': ('185.10.158.212', 40212), 'NL2': ('185.10.158.196', 40196)}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked_file(binding):
    require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'}, 'FILE_SCHEMA')
    path = Path(binding['path'])
    require(path.is_absolute() and str(path) == os.path.normpath(path), 'FILE_PATH')
    metadata = path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and not metadata.st_mode & 0o022, 'FILE_TYPE_MODE')
    require((metadata.st_uid, metadata.st_gid, stat.S_IMODE(metadata.st_mode)) ==
            (binding['uid'], binding['gid'], binding['mode']), 'FILE_OWNERSHIP')
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == binding['sha256'], 'FILE_CHANGED')
    return raw


def grant(config, now):
    require(config['schema'] == 1 and config['transport'] == 'nl-originated-loopback-v1', 'CONFIG_SCHEMA')
    require(type(config['issued_at']) is int and type(config['expires_at']) is int and
            0 < config['expires_at'] - config['issued_at'] <= 31 * 86400 and
            config['issued_at'] <= now < config['expires_at'], 'TRANSPORT_GRANT_EXPIRED_OR_INVALID')
    for binding in [config['ssh'], *config['bindings']]:
        checked_file(binding)


def command(config, arguments, uid, now):
    require(set(config) == {'schema', 'transport', 'issued_at', 'expires_at', 'ssh',
                           'bindings', 'proxy', 'interpreter', 'routes'}, 'CONFIG_SCHEMA')
    grant(config, now)
    matches = [route for route in config['routes'] if route['argv'] == arguments and route['uid'] == uid]
    require(len(matches) == 1, 'UNAPPROVED_SSH_COMMAND')
    route = matches[0]
    require(set(route) == {'argv', 'uid', 'files', 'node'} and route['node'] in ENDPOINTS, 'ROUTE_SCHEMA')
    host, port = ENDPOINTS[route['node']]
    identity, action = ('root', 'load') if uid == 994 else ('family-restricted', 'restricted-sync')
    require(uid in (0, 994) and arguments[-2:] == [identity + '@' + host, action] and
            arguments.count('StrictHostKeyChecking=yes') == 1 and
            arguments.count('IdentitiesOnly=yes') == 1 and arguments.count('BatchMode=yes') == 1 and
            not any('Proxy' in value or 'Control' in value or 'HostKeyAlias' in value or
                    'ConnectionAttempts' in value or value == '-p' for value in arguments), 'SSH_SECURITY_CONTRACT')
    proxy = Path(config['proxy']['path'])
    require(config['ssh']['path'] == '/run/family-connect-ssh-original' and
            proxy.name == 'server_control_stream.py' and
            proxy.parent.parent == Path('/var/lib/fc-profile-control') and
            proxy.parent.name.startswith('server-control-') and
            config['interpreter']['path'] == '/usr/bin/python3.14', 'EXECUTABLE_PATH')
    for binding in [config['proxy'], config['interpreter'], *route['files']]:
        checked_file(binding)
    proxy_command = shlex.join([config['interpreter']['path'], '-I', '-S', str(proxy),
                                str(port), str(config['expires_at'])])
    return [config['ssh']['path'], '-F', '/dev/null', '-o', 'ConnectionAttempts=1',
            '-o', 'ProxyCommand=' + proxy_command, *arguments]


def tunnel_command(config, uid, now):
    require(set(config) == {'schema', 'transport', 'issued_at', 'expires_at', 'ssh',
                           'bindings', 'node', 'uid', 'key', 'known_hosts'}, 'CONFIG_SCHEMA')
    grant(config, now)
    require(config['node'] in ENDPOINTS and uid == config['uid'] and uid != 0, 'TUNNEL_IDENTITY')
    require(config['ssh']['path'] == '/usr/bin/ssh', 'SSH_PATH')
    for binding in [config['key'], config['known_hosts']]:
        checked_file(binding)
    port = ENDPOINTS[config['node']][1]
    return [config['ssh']['path'], '-F', '/dev/null', '-NT', '-i', config['key']['path'],
            '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=' + config['known_hosts']['path'],
            '-o', 'ConnectionAttempts=1', '-o', 'ConnectTimeout=8', '-o', 'ExitOnForwardFailure=yes',
            '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=2',
            '-R', f'127.0.0.1:{port}:127.0.0.1:22',
            'fc-mesh-' + config['node'].lower() + '@185.251.89.19']


def main(argv=None):
    try:
        supplied = list(sys.argv[1:] if argv is None else argv)
        require(len(supplied) >= 5 and supplied[0] == '--config' and supplied[2] == '--sha256'
                and supplied[4] in ('--', '--tunnel'), 'ARGUMENT_SEPARATOR')
        raw = checked_file(dict(path=supplied[1], sha256=supplied[3], uid=0, gid=0, mode=0o644))
        config = json.loads(raw)
        now = time.time()
        if supplied[4] == '--tunnel':
            require(len(supplied) == 5, 'TUNNEL_ARGUMENTS')
            arguments = tunnel_command(config, os.geteuid(), now)
            signal.alarm(max(1, int(config['expires_at'] - now)))
        else:
            arguments = command(config, supplied[5:], os.geteuid(), now)
    except (ValueError, KeyError, TypeError, OSError):
        print('SERVER_CONTROL_ROUTE_REFUSED', file=sys.stderr)
        return 78 if len(supplied) >= 5 and supplied[4] == '--tunnel' else 255
    os.execv(arguments[0], arguments)


if __name__ == '__main__':
    raise SystemExit(main())
