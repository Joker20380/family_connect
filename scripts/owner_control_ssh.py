"""Lease-bound, exact-argv SSH carrier for an explicitly installed recovery route."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import stat
import sys
import time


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


def checked_socket(binding):
    require(set(binding) == {'path', 'gid'}, 'SOCKET_SCHEMA')
    path = Path(binding['path'])
    require(path.parent == Path('/run/fc-mesh-owner-control-20261202') and
            path.name in ('nl1.sock', 'nl2.sock'), 'SOCKET_PATH')
    parent = path.parent.lstat()
    require(stat.S_ISDIR(parent.st_mode) and parent.st_uid == 0 and
            parent.st_gid == binding['gid'] and stat.S_IMODE(parent.st_mode) == 0o750,
            'SOCKET_PARENT')
    metadata = path.lstat()
    require(stat.S_ISSOCK(metadata.st_mode) and metadata.st_uid == 0 and
            metadata.st_gid == binding['gid'] and stat.S_IMODE(metadata.st_mode) == 0o660,
            'SOCKET_OWNERSHIP')


def command(config, arguments, uid, now):
    require(set(config) == {'schema', 'issued_at', 'expires_at', 'ssh', 'proxy', 'bindings', 'routes'}
            and config['schema'] == 1, 'CONFIG_SCHEMA')
    require(type(config['issued_at']) is int and type(config['expires_at']) is int and
            0 < config['expires_at'] - config['issued_at'] <= 21600 and
            config['issued_at'] <= now < config['expires_at'], 'LEASE_EXPIRED_OR_INVALID')
    matches = [route for route in config['routes'] if route['argv'] == arguments and route['uid'] == uid]
    require(len(matches) == 1, 'UNAPPROVED_SSH_COMMAND')
    route = matches[0]
    require(set(route) == {'argv', 'uid', 'files', 'socket'}, 'ROUTE_SCHEMA')
    proxy_path = Path(config['proxy']['path'])
    require(config['ssh']['path'] == '/run/family-connect-ssh-original' and
            proxy_path.name == 'owner_control_stream.py' and
            proxy_path.parent.parent == Path('/var/lib/fc-profile-control') and
            proxy_path.parent.name.startswith('owner-control-'), 'EXECUTABLE_PATH')
    require(arguments.count('StrictHostKeyChecking=yes') == 1 and
            arguments.count('IdentitiesOnly=yes') == 1 and arguments.count('BatchMode=yes') == 1 and
            arguments[-2] in ('family-restricted@185.10.158.212', 'family-restricted@185.10.158.196',
                              'root@185.10.158.212', 'root@185.10.158.196') and
            arguments[-1] in ('restricted-sync', 'load') and
            not any('Proxy' in value or 'Control' in value or 'HostKeyAlias' in value or
                    'ConnectionAttempts' in value or value == '-p' for value in arguments),
            'SSH_SECURITY_CONTRACT')
    for binding in [config['ssh'], config['proxy'], *config['bindings'], *route['files']]:
        checked_file(binding)
    checked_socket(route['socket'])
    require(any(binding['path'] == '/usr/bin/python3.14' for binding in config['bindings']),
            'PROXY_INTERPRETER_BINDING')
    proxy = shlex.join(['/usr/bin/python3.14', '-I', config['proxy']['path'],
                        route['socket']['path'], str(config['expires_at'])])
    return [config['ssh']['path'], '-F', '/dev/null', '-o', 'ConnectionAttempts=1',
            '-o', 'ProxyCommand=' + proxy, *arguments]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('ssh_arguments', nargs=argparse.REMAINDER)
    options = parser.parse_args(argv)
    try:
        raw = checked_file(dict(path=options.config, sha256=options.sha256, uid=0, gid=0, mode=0o644))
        config = json.loads(raw)
        require(options.ssh_arguments[:1] == ['--'], 'SSH_ARGUMENT_SEPARATOR')
        arguments = command(config, options.ssh_arguments[1:], os.geteuid(), time.time())
    except (ValueError, KeyError, TypeError, OSError):
        print('OWNER_CONTROL_ROUTE_REFUSED', file=sys.stderr)
        return 255
    os.execv(arguments[0], arguments)


if __name__ == '__main__':
    raise SystemExit(main())
