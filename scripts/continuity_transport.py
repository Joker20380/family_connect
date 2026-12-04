"""Bounded SSH forwarding heartbeat; reconnect transport, never an application RPC."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_config(path, digest, now):
    path = Path(path)
    metadata = path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and not metadata.st_mode & 0o022 and
            metadata.st_uid == os.geteuid(), 'CONFIG_METADATA')
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, 'CONFIG_CHANGED')
    config = json.loads(raw)
    require(config['schema'] == 1 and type(config['issued_at']) is int and
            type(config['expires_at']) is int and
            0 < config['expires_at'] - config['issued_at'] <= 21600 and
            config['issued_at'] <= now < config['expires_at'], 'WINDOW_CLOSED')
    require(len(config['ports']) == 2 and len(set(config['ports'])) == 2 and
            all(type(port) is int and 1024 < port < 65536 for port in config['ports']),
            'PORTS')
    return config


def checked(binding):
    path = Path(binding['path'])
    metadata = path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and not metadata.st_mode & 0o022 and
            metadata.st_uid == binding['uid'] and metadata.st_gid == binding['gid'] and
            stat.S_IMODE(metadata.st_mode) == binding['mode'], 'FILE_METADATA')
    require(hashlib.sha256(path.read_bytes()).hexdigest() == binding['sha256'], 'FILE_CHANGED')
    return str(path)


def owner_command(config, token):
    require(config['role'] == 'owner' and set(config) == {
        'schema', 'role', 'issued_at', 'expires_at', 'ports', 'ssh', 'key', 'pins',
        'host', 'ssh_port', 'targets', 'guard', 'guard_config', 'guard_sha256',
        'interpreter'}, 'OWNER_SCHEMA')
    require(re.fullmatch(r'[a-f0-9]{32}', token) is not None, 'TOKEN')
    require(re.fullmatch(r'[a-z_][a-z0-9_-]*@[0-9.]+', config['host']) is not None and
            type(config['ssh_port']) is int and 0 < config['ssh_port'] < 65536,
            'SSH_DESTINATION')
    require(len(config['targets']) == 2 and all(
        re.fullmatch(r'[0-9.]+:22', target) for target in config['targets']), 'TARGETS')
    arguments = [checked(config['ssh']), '-F', '/dev/null', '-T',
                 '-i', checked(config['key']), '-p', str(config['ssh_port']),
                 '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
                 '-o', 'StrictHostKeyChecking=yes',
                 '-o', 'UserKnownHostsFile=' + checked(config['pins']),
                 '-o', 'ConnectionAttempts=1', '-o', 'ConnectTimeout=6',
                 '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=5',
                 '-o', 'ServerAliveCountMax=2']
    for port, target in zip(config['ports'], config['targets']):
        arguments += ['-R', f'127.0.0.1:{port}:{target}']
    remote = [config['interpreter'], '-I', '-S', config['guard'], '--config',
              config['guard_config'], '--sha256', config['guard_sha256'], '--token', token]
    return arguments + [config['host'], 'exec ' + shlex.join(remote)]


def owner(config):
    errors = tempfile.TemporaryFile()
    child = subprocess.Popen(owner_command(config, uuid.uuid4().hex), stdin=subprocess.PIPE,
                             stderr=errors)
    try:
        while child.poll() is None and time.time() < config['expires_at']:
            child.stdin.write(b'heartbeat\n')
            child.stdin.flush()
            try:
                child.wait(timeout=min(3, max(0.01, config['expires_at'] - time.time())))
            except subprocess.TimeoutExpired:
                pass
    except BrokenPipeError:
        pass
    finally:
        try:
            child.stdin.close()
        except BrokenPipeError:
            pass
        if child.poll() is None:
            child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
    errors.seek(0)
    diagnostic = errors.read(65536)
    errors.close()
    if diagnostic:
        sys.stderr.write(diagnostic.decode(errors='replace'))
    if any(marker in diagnostic for marker in (b'Permission denied (publickey',
                                               b'Host key verification failed',
                                               b'REMOTE HOST IDENTIFICATION HAS CHANGED',
                                               b'CONTINUITY_REFUSED:')):
        return 78
    return 78 if time.time() >= config['expires_at'] else 255


def process_start(pid):
    return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[19]


def listener_inodes(ports):
    result = {}
    for line in Path('/proc/net/tcp').read_text().splitlines()[1:]:
        fields = line.split()
        address, port = fields[1].split(':')
        if address == '0100007F' and fields[3] == '0A' and int(port, 16) in ports:
            require(int(port, 16) not in result, 'DUPLICATE_LISTENER')
            result[int(port, 16)] = fields[9]
    require(set(result) == set(ports), 'LISTENERS_MISSING')
    return result


def session(ports):
    expected = {'socket:[' + inode + ']' for inode in listener_inodes(ports).values()}
    parent = os.getppid()
    for unused in range(3):
        process = Path(f'/proc/{parent}')
        name = (process / 'cmdline').read_bytes().split(b'\0')[0]
        descriptors = set()
        for descriptor in (process / 'fd').iterdir():
            try:
                descriptors.add(os.readlink(descriptor))
            except FileNotFoundError:
                pass
        if name.startswith((b'sshd: ', b'sshd-session: ')) and expected <= descriptors:
            require(process.stat().st_uid == 0 and parent > 1, 'SESSION_UID')
            return parent, process_start(parent), expected
        status = (process / 'status').read_text()
        parent = int(next(line.split()[1] for line in status.splitlines() if line.startswith('PPid:')))
        require(parent > 1, 'SESSION_NOT_FOUND')
    raise ValueError('SESSION_NOT_FOUND')


def durable_record(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def watchdog(config, token):
    require(os.geteuid() == 0 and config['role'] == 'watchdog' and set(config) == {
        'schema', 'role', 'issued_at', 'expires_at', 'ports', 'audit'}, 'WATCHDOG_SCHEMA')
    require(re.fullmatch(r'[a-f0-9]{32}', token) is not None, 'TOKEN')
    audit = Path(config['audit'])
    metadata = audit.lstat()
    require(stat.S_ISDIR(metadata.st_mode) and metadata.st_uid == 0 and
            stat.S_IMODE(metadata.st_mode) == 0o700, 'AUDIT_METADATA')
    parent, start, descriptors = session(config['ports'])
    handle = os.pidfd_open(parent)
    try:
        require(process_start(parent) == start, 'SESSION_REPLACED')
        durable_record(audit / (token + '-attached.json'), dict(
            at=time.time(), pid=parent, start=start, descriptors=sorted(descriptors),
            expires_at=config['expires_at']))
        print('CONTINUITY_ATTACHED', flush=True)
        last = time.monotonic()
        reason = 'WINDOW_CLOSED'
        pending = b''
        while time.time() < config['expires_at']:
            wait = min(1, max(0, config['expires_at'] - time.time()))
            if select.select([0], [], [], wait)[0]:
                received = os.read(0, 4096)
                if not received:
                    reason = 'HEARTBEAT_EOF'
                    break
                pending += received
                while b'\n' in pending:
                    message, pending = pending.split(b'\n', 1)
                    if message != b'heartbeat':
                        reason = 'HEARTBEAT_PROTOCOL'
                        break
                    last = time.monotonic()
                if reason == 'HEARTBEAT_PROTOCOL' or len(pending) >= len(b'heartbeat\n') or not b'heartbeat\n'.startswith(pending):
                    reason = 'HEARTBEAT_PROTOCOL'
                    break
            if time.monotonic() - last >= 20:
                reason = 'HEARTBEAT_LOST'
                break
        require(process_start(parent) == start, 'SESSION_REPLACED')
        durable_record(audit / (token + '-stop-intent.json'), dict(
            at=time.time(), pid=parent, start=start, reason=reason))
        signal.pidfd_send_signal(handle, signal.SIGTERM)
    finally:
        os.close(handle)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--token')
    arguments = parser.parse_args(argv)
    os.umask(0o077)
    try:
        config = read_config(arguments.config, arguments.sha256, time.time())
        if config['role'] == 'owner':
            require(arguments.token is None, 'OWNER_TOKEN')
            return owner(config)
        return watchdog(config, arguments.token or '')
    except (ValueError, KeyError, TypeError, OSError) as error:
        print('CONTINUITY_REFUSED:' + type(error).__name__ + ':' + str(error), file=sys.stderr)
        return 78


if __name__ == '__main__':
    raise SystemExit(main())
