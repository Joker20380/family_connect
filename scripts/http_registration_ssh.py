"""Finite HTTP-only registration carrier; other SSH commands keep their original path."""
import json
import os
import shlex
import sys
import time

if __package__:
    from . import owner_control_ssh as binding
else:
    import owner_control_ssh as binding


KEY = '/opt/apps/family_connect/friends-awg/registration-key'
PINS = '/opt/apps/family_connect/friends-awg/known_hosts'
HOSTS = {'185.10.158.212': 'nl1.sock', '185.10.158.196': 'nl2.sock'}
ORIGINAL = '/run/family-connect-http-ssh-original'


def registration(host):
    return ['-i', KEY, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
            '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=' + PINS, 'root@' + host, 'register']


def command(config, arguments, uid, now):
    binding.require(set(config) == {'schema', 'purpose', 'issued_at', 'stop_dispatch_at',
                                   'expires_at', 'ssh', 'proxy', 'bindings', 'routes'} and
                    config['schema'] == 1 and config['purpose'] == 'http-registration-continuity',
                    'REGISTRATION_CONFIG_SCHEMA')
    binding.require(uid == 0 and config['ssh']['path'] == ORIGINAL, 'REGISTRATION_EXECUTION_SCOPE')
    binding.checked_file(config['ssh'])
    selected = 'register' in arguments or KEY in arguments
    if not selected:
        return [ORIGINAL, *arguments]
    binding.require(all(type(config[name]) is int for name in
                        ('issued_at', 'stop_dispatch_at', 'expires_at')) and
                    30 < config['expires_at'] - config['issued_at'] <= 21600 and
                    config['stop_dispatch_at'] == config['expires_at'] - 30 and
                    config['issued_at'] <= now < config['stop_dispatch_at'],
                    'REGISTRATION_WINDOW_CLOSED')
    binding.require(len(config['routes']) == 2, 'REGISTRATION_ROUTE_SET')
    selected_route = None
    observed = set()
    for route in config['routes']:
        binding.require(set(route) == {'host', 'argv', 'socket'} and route['host'] in HOSTS,
                        'REGISTRATION_ROUTE_SCHEMA')
        host = route['host']
        binding.require(host not in observed and route['argv'] == registration(host) and
                        route['socket'] == {'path': '/run/fc-mesh-owner-control-20261202/' + HOSTS[host],
                                            'gid': 982}, 'REGISTRATION_ROUTE_BINDING')
        observed.add(host)
        if route['argv'] == arguments:
            selected_route = route
    binding.require(selected_route is not None, 'UNAPPROVED_REGISTRATION_COMMAND')
    proxy = config['proxy']['path']
    binding.require(proxy.startswith('/var/lib/fc-profile-control/owner-control-') and
                    proxy.count('/') == 5 and proxy.endswith('/owner_control_stream.py'),
                    'REGISTRATION_PROXY_PATH')
    paths = [item['path'] for item in config['bindings']]
    binding.require(len(paths) == len(set(paths)) and
                    {KEY, PINS, '/usr/bin/python3.14'} <= set(paths), 'REGISTRATION_DEPENDENCIES')
    for item in [config['proxy'], *config['bindings']]:
        binding.checked_file(item)
    binding.checked_socket(selected_route['socket'])
    proxy_command = shlex.join(['/usr/bin/python3.14', '-I', '-S', proxy,
                               selected_route['socket']['path'], str(config['expires_at'])])
    return [ORIGINAL, '-F', '/dev/null', '-o', 'ConnectionAttempts=1',
            '-o', 'ProxyCommand=' + proxy_command, *arguments]


def main(argv=None):
    try:
        supplied = list(sys.argv[1:] if argv is None else argv)
        binding.require(len(supplied) >= 5 and supplied[0] == '--config' and
                        supplied[2] == '--sha256' and supplied[4] == '--', 'FIXED_ARGUMENT_SEPARATOR')
        raw = binding.checked_file(dict(path=supplied[1], sha256=supplied[3], uid=0, gid=0, mode=0o644))
        arguments = command(json.loads(raw), supplied[5:], os.geteuid(), time.time())
    except (ValueError, KeyError, TypeError, OSError):
        print('HTTP_REGISTRATION_ROUTE_REFUSED', file=sys.stderr)
        return 255
    os.execv(arguments[0], arguments)


if __name__ == '__main__':
    raise SystemExit(main())
