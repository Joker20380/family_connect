"""Finite server-owned byte transport. No credential RPCs or deployment effects."""

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time


SCHEMA = 'fc-server-relay-service-v1'
MAX_LEASE = 31 * 86400
DIAGNOSTIC_LIMIT = 8192


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def absolute(value):
    require(type(value) is str and re.fullmatch(r'/[A-Za-z0-9_./-]+', value), 'PATH')
    path = Path(value)
    require(str(path) == os.path.normpath(value) and '..' not in path.parts, 'PATH')
    return path


def checked_file(binding):
    require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'}, 'FILE_SCHEMA')
    path = absolute(binding['path'])
    for parent in path.parents:
        metadata = parent.lstat()
        require(stat.S_ISDIR(metadata.st_mode) and metadata.st_uid == 0 and
                not metadata.st_mode & 0o022, 'PARENT_CUSTODY')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                not before.st_mode & 0o022 and
                (before.st_uid, before.st_gid, stat.S_IMODE(before.st_mode)) ==
                (binding['uid'], binding['gid'], binding['mode']), 'FILE_CUSTODY')
        chunks = []
        while True:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        after = os.fstat(descriptor)
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_uid', 'st_gid',
                  'st_size', 'st_mtime_ns', 'st_ctime_ns')
        require(all(getattr(before, field) == getattr(after, field) ==
                    getattr(path.lstat(), field) for field in fields), 'FILE_CHANGED_DURING_READ')
        raw = b''.join(chunks)
        require(digest(raw) == binding['sha256'], 'FILE_HASH')
        return raw
    finally:
        os.close(descriptor)


def validate(config, now):
    require(set(config) == {'schema', 'operation', 'issued_at', 'expires_at', 'uid', 'gid',
                           'ru', 'routes', 'files', 'lifecycle'}, 'CONFIG_SCHEMA')
    require(config['schema'] == SCHEMA and
            re.fullmatch(r'[a-z0-9][a-z0-9-]{7,79}', config['operation']), 'CONFIG_SCOPE')
    require(all(type(config[key]) is int for key in ('issued_at', 'expires_at', 'uid', 'gid')) and
            config['uid'] > 0 and config['gid'] > 0, 'IDENTITY')
    require(0 < config['expires_at'] - config['issued_at'] <= MAX_LEASE and
            config['issued_at'] <= now < config['expires_at'], 'LEASE')
    require(set(config['ru']) == {'address', 'port', 'account'} and
            re.fullmatch(r'fc-relay-[a-z0-9-]{1,40}', config['ru']['account']), 'RU_ACCOUNT')
    ipaddress.IPv4Address(config['ru']['address'])
    require(type(config['ru']['port']) is int and 0 < config['ru']['port'] < 65536, 'RU_PORT')
    require(set(config['routes']) == {'NL1', 'NL2'}, 'EXACT_ROLES')
    ports = []
    for route in config['routes'].values():
        require(set(route) == {'address', 'port', 'listen_port'}, 'ROUTE_SCHEMA')
        ipaddress.IPv4Address(route['address'])
        require(all(type(route[key]) is int and 1024 < route[key] < 65536
                    for key in ('listen_port',)) and type(route['port']) is int and
                0 < route['port'] < 65536, 'ROUTE_PORT')
        ports.append(route['listen_port'])
    require(len(set(ports)) == 2, 'DUPLICATE_LISTENER')
    require(set(config['files']) == {'ssh', 'key', 'known_hosts', 'python', 'launcher'}, 'FILE_SET')
    paths = []
    for name, binding in config['files'].items():
        require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'}, 'FILE_SCHEMA')
        paths.append(str(absolute(binding['path'])))
        require(re.fullmatch(r'[a-f0-9]{64}', binding['sha256']) and binding['uid'] == 0 and
                binding['gid'] == (config['gid'] if name == 'key' else 0) and
                binding['mode'] == (0o440 if name == 'key' else
                                    0o755 if name in ('ssh', 'python') else 0o644), 'FILE_BINDING')
    require(len(set(paths)) == len(paths), 'FILE_ALIAS')
    lifecycle = config['lifecycle']
    require(set(lifecycle) == {'rotation_owner', 'alert_route', 'alert_at', 'overlap_seconds'} and
            all(type(lifecycle[key]) is str and re.fullmatch(r'[A-Za-z0-9_.:-]{3,100}', lifecycle[key])
                for key in ('rotation_owner', 'alert_route')) and
            type(lifecycle['alert_at']) is int and lifecycle['alert_at'] <= config['expires_at'] - 7 * 86400 and
            type(lifecycle['overlap_seconds']) is int and 0 <= lifecycle['overlap_seconds'] <= 86400,
            'LIFECYCLE_REVIEW_REQUIRED')


def command(config):
    files = config['files']
    arguments = [files['ssh']['path'], '-F', '/dev/null', '-NT', '-i', files['key']['path'],
                 '-p', str(config['ru']['port'])]
    options = ['BatchMode=yes', 'IdentitiesOnly=yes', 'IdentityAgent=none', 'ForwardAgent=no',
               'StrictHostKeyChecking=yes', 'UserKnownHostsFile=' + files['known_hosts']['path'],
               'GlobalKnownHostsFile=/dev/null', 'UpdateHostKeys=no', 'PasswordAuthentication=no',
               'KbdInteractiveAuthentication=no', 'PreferredAuthentications=publickey',
               'ControlMaster=no', 'ControlPath=none', 'ConnectionAttempts=1', 'ConnectTimeout=8',
               'ExitOnForwardFailure=yes', 'ServerAliveInterval=15', 'ServerAliveCountMax=2']
    for option in options:
        arguments.extend(['-o', option])
    for role in ('NL1', 'NL2'):
        route = config['routes'][role]
        arguments.extend(['-R', f"127.0.0.1:{route['listen_port']}:{route['address']}:{route['port']}"])
    return arguments + [config['ru']['account'] + '@' + config['ru']['address']]


def unit(config, config_path, config_sha256):
    validate(config, config['issued_at'])
    absolute(config_path)
    require(re.fullmatch(r'[a-f0-9]{64}', config_sha256), 'CONFIG_HASH')
    files = config['files']
    launch = [files['python']['path'], '-I', '-S', files['launcher']['path'],
              '--config', config_path, '--sha256', config_sha256]
    return '\n'.join([
        '[Unit]', 'Description=Family Connect finite server byte relay',
        'Wants=network-online.target', 'After=network-online.target',
        'StartLimitIntervalSec=300', 'StartLimitBurst=3', '[Service]', 'Type=exec',
        'User=' + str(config['uid']), 'Group=' + str(config['gid']),
        'ExecStart=' + ' '.join(launch), 'Restart=on-failure', 'RestartSec=10',
        'RestartPreventExitStatus=78', 'TimeoutStopSec=5', 'KillMode=control-group',
        'NoNewPrivileges=yes', 'ProtectSystem=strict', 'ProtectHome=yes', 'PrivateTmp=yes',
        'PrivateDevices=yes', 'ProtectKernelTunables=yes', 'ProtectKernelModules=yes',
        'ProtectControlGroups=yes', 'RestrictSUIDSGID=yes', 'LockPersonality=yes',
        'CapabilityBoundingSet=', 'RestrictAddressFamilies=AF_INET AF_UNIX', 'UMask=0077',
        'Environment=HOME=/nonexistent PATH=/usr/bin:/bin LC_ALL=C',
        'UnsetEnvironment=SSH_AUTH_SOCK SSH_AGENT_PID SSH_ASKPASS DISPLAY XDG_RUNTIME_DIR',
        'StandardInput=null', 'StandardOutput=null', 'StandardError=journal',
        '[Install]', 'WantedBy=multi-user.target', ''])


def ru_policy(config, source_address, public_key, authorized_keys_path):
    validate(config, config['issued_at'])
    ipaddress.IPv4Address(source_address)
    absolute(authorized_keys_path)
    fields = public_key.split()
    require(len(fields) == 2 and fields[0] == 'ssh-ed25519', 'TRANSPORT_PUBLIC_KEY')
    blob = base64.b64decode(fields[1], validate=True)
    require(len(blob) == 51 and blob[:19] == b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20', 'TRANSPORT_PUBLIC_KEY')
    expiry = datetime.fromtimestamp(config['expires_at'], timezone.utc).strftime('%Y%m%d%H%M%SZ')
    listeners = ['127.0.0.1:'+str(config['routes'][role]['listen_port']) for role in ('NL1', 'NL2')]
    options = ['restrict', 'port-forwarding', 'from="'+source_address+'"', 'expiry-time="'+expiry+'"']
    options.extend('permitlisten="'+listener+'"' for listener in listeners)
    key_line = ','.join(options)+' '+public_key+'\n'
    account = config['ru']['account']
    snippet = '\n'.join(['Match User '+account, '    AllowUsers '+account+'@'+source_address,
        '    AuthorizedKeysFile '+authorized_keys_path, '    AuthenticationMethods publickey',
        '    PasswordAuthentication no', '    KbdInteractiveAuthentication no', '    MaxSessions 0',
        '    AllowTcpForwarding remote', '    AllowStreamLocalForwarding no', '    GatewayPorts no',
        '    PermitListen '+' '.join(listeners), '    PermitOpen none', '    PermitTTY no',
        '    AllowAgentForwarding no', '    X11Forwarding no', '    PermitTunnel no',
        '    ClientAliveInterval 15', '    ClientAliveCountMax 2', 'Match all', ''])
    return dict(authorized_key=key_line, sshd_match=snippet)


def supervise(config):
    stopped = []
    previous = {}
    for number in (signal.SIGTERM, signal.SIGINT):
        previous[number] = signal.signal(number, lambda received, frame: stopped.append(received))
    started = time.monotonic()
    deadline = started + max(0, config['expires_at'] - time.time())
    diagnostic = bytearray()
    diagnostic_bytes = 0
    child = None
    reason = 'STARTUP_UNKNOWN'
    try:
        child = subprocess.Popen(command(config), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE, close_fds=True,
                                 env={'HOME': '/nonexistent', 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
        with selectors.DefaultSelector() as selector:
            selector.register(child.stderr, selectors.EVENT_READ)
            while True:
                for selected, unused in selector.select(0.1):
                    chunk = os.read(selected.fileobj.fileno(), 4096)
                    diagnostic_bytes += len(chunk)
                    diagnostic.extend(chunk[:max(0, DIAGNOSTIC_LIMIT - len(diagnostic))])
                    if not chunk:
                        selector.unregister(selected.fileobj)
                if child.poll() is not None:
                    reason = 'TRANSPORT_EXIT'
                    break
                if stopped:
                    reason = 'SERVICE_STOP'
                    break
                if time.time() >= config['expires_at'] or time.monotonic() >= deadline:
                    reason = 'LEASE_EXPIRED'
                    break
    finally:
        if child is not None:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    child.kill()
            child.wait(timeout=1)
            child.stderr.close()
        for number, handler in previous.items():
            signal.signal(number, handler)
        print(json.dumps(dict(schema=SCHEMA, operation=config['operation'], reason=reason,
            child_exit=None if child is None else child.returncode, reaped=child is not None,
            elapsed=time.monotonic()-started, stderr_bytes=diagnostic_bytes,
            retained_bytes=len(diagnostic), stderr_prefix_sha256=digest(diagnostic),
            truncated=diagnostic_bytes > len(diagnostic))), file=sys.stderr, flush=True)
    if reason == 'SERVICE_STOP':
        return 0
    if reason == 'LEASE_EXPIRED' or any(marker in diagnostic for marker in (
            b'Permission denied (publickey', b'Host key verification failed',
            b'REMOTE HOST IDENTIFICATION HAS CHANGED')):
        return 78
    return 255


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    parser.add_argument('--sha256', required=True)
    arguments = parser.parse_args(argv)
    try:
        raw = checked_file(dict(path=arguments.config, sha256=arguments.sha256, uid=0, gid=0, mode=0o644))
        config = json.loads(raw)
        validate(config, time.time())
        require((os.geteuid(), os.getegid()) == (config['uid'], config['gid']), 'SERVICE_IDENTITY')
        for binding in config['files'].values():
            checked_file(binding)
        require(Path(__file__).absolute() == Path(config['files']['launcher']['path']) and
                Path(sys.executable).absolute() == Path(config['files']['python']['path']), 'IMPORT_ORIGIN')
        require(time.time() < config['expires_at'], 'LEASE')
    except (ValueError, KeyError, TypeError, OSError):
        print('SERVER_RELAY_CONFIG_REFUSED', file=sys.stderr)
        return 78
    return supervise(config)


if __name__ == '__main__':
    raise SystemExit(main())
