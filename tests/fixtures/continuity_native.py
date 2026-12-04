"""Run only in an isolated root/systemd/OpenSSH container with network=none."""
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time

sys.path.insert(0, '/repo')
from scripts import continuity_transport as transport


def run(*arguments):
    return subprocess.check_output(arguments, text=True, stderr=subprocess.STDOUT, timeout=15).strip()


def wait(predicate, seconds=30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(0.2)
    raise AssertionError('condition timeout')


def write(path, text, mode=0o600):
    path.write_text(text)
    path.chmod(mode)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def binding(path):
    metadata = path.stat()
    return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                uid=metadata.st_uid, gid=metadata.st_gid, mode=metadata.st_mode & 0o777)


root = Path('/root/continuity-native')
root.mkdir(mode=0o700)
run('groupadd', '-g', '982', 'continuity-readers')
run('useradd', '-u', '994', '-g', '982', '-M', '-s', '/usr/sbin/nologin', 'continuity-consumer')
audit = root / 'audit'
audit.mkdir(mode=0o700)
run('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(root / 'host'))
run('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(root / 'key'))
write(root / 'authorized', (root / 'key.pub').read_text())
write(root / 'pins', '[127.0.0.1]:22222 ' + (root / 'host.pub').read_text())
write(root / 'sshd.conf', f'''Port 22222
ListenAddress 127.0.0.1
HostKey {root}/host
AuthorizedKeysFile {root}/authorized
StrictModes yes
PasswordAuthentication no
KbdInteractiveAuthentication no
UsePAM no
PermitRootLogin prohibit-password
PidFile {root}/sshd.pid
AllowTcpForwarding remote
GatewayPorts no
''')
Path('/run/sshd').mkdir(exist_ok=True)
run('passwd', '-d', 'root')
run('systemd-run', '--quiet', '--unit=continuity-test-sshd', '/usr/sbin/sshd', '-D', '-e', '-f', str(root / 'sshd.conf'))
received = []


def accept_loop(address):
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((address, 22))
        listener.listen()
        while True:
            connection, peer = listener.accept()
            with connection:
                payload = connection.recv(4096)
                if payload:
                    received.append(payload)
                    try:
                        connection.sendall(payload)
                    except OSError:
                        pass


for address in ['127.0.0.2', '127.0.0.3']:
    threading.Thread(target=accept_loop, args=(address,), daemon=True).start()
issued = int(time.time()) - 86400 + 85
expiry = issued + 86400
guard = dict(schema=1, role='watchdog', issued_at=issued, expires_at=expiry,
             ports=[48212, 48196], audit=str(audit))
guard_sha = write(root / 'guard.json', json.dumps(guard))
config = dict(schema=1, role='owner', issued_at=issued, expires_at=expiry,
              ports=guard['ports'], ssh=binding(Path('/usr/bin/ssh')),
              key=binding(root / 'key'), pins=binding(root / 'pins'),
              host='root@127.0.0.1', ssh_port=22222, targets=['127.0.0.2:22', '127.0.0.3:22'],
              guard='/repo/scripts/continuity_transport.py', guard_config=str(root / 'guard.json'),
              guard_sha256=guard_sha, interpreter='/usr/bin/python3')
owner_sha = write(root / 'owner.json', json.dumps(config))
front = Path('/run/continuity-native')
front.mkdir(mode=0o750)
os.chown(front, 0, 982)
for node, port in [('nl1', 48212), ('nl2', 48196)]:
    write(Path('/run/systemd/system/continuity-' + node + '.socket'), f'''[Unit]
Description=Isolated continuity socket
[Socket]
ListenStream={front}/{node}.sock
SocketMode=0660
SocketUser=root
SocketGroup=982
RemoveOnStop=yes
''', 0o644)
    write(Path('/run/systemd/system/continuity-' + node + '.service'), f'''[Service]
ExecStart=/usr/lib/systemd/systemd-socket-proxyd 127.0.0.1:{port}
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
''', 0o644)
run('systemctl', 'daemon-reload')
run('systemctl', 'start', 'continuity-nl1.socket', 'continuity-nl2.socket')
run('systemd-run', '--quiet', '--unit=continuity-owner', '-p', 'Restart=on-failure',
    '-p', 'RestartSec=2', '-p', 'RestartPreventExitStatus=78',
    '/usr/bin/python3', '-I', '/repo/scripts/continuity_transport.py', '--config',
    str(root / 'owner.json'), '--sha256', owner_sha)
wait(lambda: list(audit.glob('*-attached.json')))
inodes = [(front / (node + '.sock')).stat().st_ino for node in ['nl1', 'nl2']]
run('systemd-run', '--quiet', '--unit=continuity-consumer', '-p', 'User=994', '-p', 'Group=982',
    '-p', f'BindReadOnlyPaths={front}/nl1.sock:/run/continuity-bound.sock', '/bin/sleep', '150')
consumer_pid = run('systemctl', 'show', 'continuity-consumer', '-p', 'MainPID', '--value')
wait(lambda: Path(f'/proc/{consumer_pid}/root/run/continuity-bound.sock').exists())
consumer_invocation = run('systemctl', 'show', 'continuity-consumer', '-p', 'InvocationID', '--value')


def probe(path, payload):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(4)
        connection.connect(str(path))
        connection.sendall(payload)
        assert connection.recv(4096) == payload


probe(front / 'nl1.sock', b'first-nl1')
probe(front / 'nl2.sock', b'first-nl2')
with socket.socket(socket.AF_UNIX) as connection:
    connection.connect(str(front / 'nl1.sock'))
    connection.sendall(b'accepted-ack-discarded')
    wait(lambda: b'accepted-ack-discarded' in received)
run('systemctl', 'kill', '--kill-whom=all', '--signal=SIGSTOP', 'continuity-owner')
wait(lambda: list(audit.glob('*-stop-intent.json')), 30)
record = json.loads(next(audit.glob('*-stop-intent.json')).read_text())
assert record['reason'] == 'HEARTBEAT_LOST', record
wait(lambda: not Path('/proc/' + str(record['pid'])).exists())
run('systemctl', 'kill', '--kill-whom=all', '--signal=SIGCONT', 'continuity-owner')
wait(lambda: len(list(audit.glob('*-attached.json'))) >= 2)
assert [(front / (node + '.sock')).stat().st_ino for node in ['nl1', 'nl2']] == inodes
assert run('systemctl', 'show', 'continuity-consumer', '-p', 'InvocationID', '--value') == consumer_invocation
assert received.count(b'accepted-ack-discarded') == 1
probe(front / 'nl1.sock', b'new-nl1')
probe(front / 'nl2.sock', b'new-nl2')
run('nsenter', '-t', consumer_pid, '-m', '--setgid=982', '--setuid=994', '/usr/bin/python3', '-c',
    'import socket; channel=socket.socket(socket.AF_UNIX);channel.settimeout(4);'
    'channel.connect("/run/continuity-bound.sock");channel.sendall(b"same-consumer");'
    'assert channel.recv(30)==b"same-consumer"')
run('systemctl', 'kill', '--kill-whom=all', '--signal=SIGKILL', 'continuity-owner')
wait(lambda: len(list(audit.glob('*-attached.json'))) >= 3)
assert received.count(b'accepted-ack-discarded') == 1
probe(front / 'nl1.sock', b'after-controller-kill')
wait(lambda: time.time() >= expiry + 1, seconds=90)
wait(lambda: run('systemctl', 'show', 'continuity-owner', '-p', 'ExecMainStatus', '--value') == '78')
assert run('systemctl', 'show', 'continuity-owner', '-p', 'ActiveState', '--value') == 'failed'
assert run('systemctl', 'show', 'continuity-test-sshd', '-p', 'ActiveState', '--value') == 'active'
try:
    transport.listener_inodes(guard['ports'])
except ValueError as error:
    assert str(error) == 'LISTENERS_MISSING'
else:
    raise AssertionError('listeners survived expiry')
print(json.dumps(dict(result='PASS', heartbeat_loss=True, controller_sigkill=True,
                      stable_socket_inodes=True, same_uid994_consumer=True,
                      no_application_replay=True, absolute_deadline=True,
                      general_sshd_unchanged=True, accepted=len(received))))
