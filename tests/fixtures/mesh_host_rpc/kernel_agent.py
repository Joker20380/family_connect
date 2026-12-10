"""Private serial test controller inside a disposable, network-isolated KVM guest."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/opt/fc-rpc-source/tests/fixtures/mesh_host_rpc')
import host


def command(arguments, payload=None):
    result = subprocess.run(arguments, input=None if payload is None else host.rpc.canonical(payload),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35)
    return dict(code=result.returncode, output=result.stdout.decode(errors='replace'),
                error=result.stderr.decode(errors='replace')[-4096:])


def configure():
    role = Path('/etc/fc-fixture-role').read_text().strip()
    address = '10.87.0.1' if role == 'NL1' else '10.87.0.2'
    interfaces = [entry.name for entry in Path('/sys/class/net').iterdir() if entry.name != 'lo']
    assert len(interfaces) == 1
    subprocess.run(['/usr/sbin/ip', 'address', 'replace', address+'/30', 'dev', interfaces[0]], check=True)
    subprocess.run(['/usr/sbin/ip', 'link', 'set', interfaces[0], 'up'], check=True)
    if not host.ROOT.exists():
        host.ROOT.mkdir(mode=0o700)
        signing = host.rpc.Ed25519PrivateKey.generate()
        host.store('signing.key', signing.private_bytes_raw())
        host.durable_ssh_key()
        host.store('identity.json', dict(machine_id=host.rpc.MACHINE.read_text().strip(), role=role,
                   public=signing.public_key().public_bytes_raw().hex(),
                   ssh=(host.ROOT/'ssh-key.pub').read_text().strip()))
    if (host.ROOT/'authorized_keys').exists():
        start_sshd()


def start_sshd():
    Path('/run/sshd').mkdir(exist_ok=True)
    config = ('Port 2222\nListenAddress 10.87.0.2\nHostKey '+str(host.ROOT/'ssh-key')+'\n'
        'AuthorizedKeysFile '+str(host.ROOT/'authorized_keys')+'\nPidFile /run/rpc-sshd.pid\n'
        'PermitRootLogin prohibit-password\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n'
        'UsePAM no\nAllowTcpForwarding no\nAllowAgentForwarding no\nX11Forwarding no\n'
        'PermitTunnel no\nPermitTTY no\nMaxSessions 1\nMaxStartups 2\nLoginGraceTime 10\n')
    Path('/run/rpc-sshd.conf').write_text(config)
    subprocess.run(['/usr/sbin/sshd', '-t', '-f', '/run/rpc-sshd.conf'], check=True, timeout=5)
    subprocess.run(['/usr/sbin/sshd', '-f', '/run/rpc-sshd.conf', '-E', '/run/rpc-sshd.log'],
                   check=True, timeout=5)


def handle(request):
    action = request['action']
    if action == 'hello':
        return dict(identity=host.read('identity.json'), boot_id=host.rpc.BOOT.read_text().strip(),
                    kernel=os.uname().release, pid1=Path('/proc/1/comm').read_text().strip())
    if action == 'sshd':
        start_sshd()
        return dict(started=True)
    if action == 'flush':
        os.sync()
        return dict(flushed=True)
    if action == 'peer-ready':
        deadline = time.monotonic()+15
        while True:
            try:
                result = host.call('status', None)
                assert result['body']['result']['unresolved'] == 0
                return dict(ready=True)
            except subprocess.CalledProcessError as error:
                if time.monotonic() >= deadline:
                    raise AssertionError(error.stderr[-2048:]) from error
                time.sleep(.5)
    if action == 'fence':
        path = host.ROOT/'old-receiver/receiver-closed.json'
        return dict(sha256=host.rpc.digest(path.read_bytes()) if path.exists() else None)
    if action == 'begin-close':
        with (host.ROOT/'close.stdout').open('wb') as stdout, (host.ROOT/'close.stderr').open('wb') as stderr:
            process = subprocess.Popen([sys.executable, '-I', '-B', host.__file__, 'close-peer'],
                                       stdin=subprocess.PIPE, stdout=stdout, stderr=stderr)
        process.stdin.write(host.rpc.canonical(request['payload']))
        process.stdin.close()
        return dict(started=True)
    if action == 'boot-refusal':
        peer = host.Peer(host.read('peer.json'))
        boot = request.get('boot') or peer.call('status', None, None)['body']['identity']['boot_id']
        original = host.read('closing-request.json')['body']['payload']
        envelope = peer.request('close-receiver', original, boot)
        try:
            peer.exchange(envelope)
        except subprocess.CalledProcessError as error:
            assert error.returncode == 75 and error.stderr == b'HOST_RPC_REFUSED:ValueError\n'
            observed = peer.call('result', envelope['body']['id'], None)['body']['result']
            assert observed['state'] == 'NOT_FOUND' and observed['replay_permitted'] is False
            return dict(refused=True, envelope=envelope)
        raise AssertionError('KERNEL_EXPECTED_BOOT_REFUSAL')
    if action == 'verify-boot-refusal':
        config = host.read('config.json')
        node = host.rpc.Host(config, host.rpc.digest(host.rpc.canonical(config)))
        try:
            node.authenticate(request['envelope'])
            qualified = host.rpc.document(host.rpc.private(node.root/'qualified.json').read_bytes())
            host.rpc.require(qualified['identity'] == node.identity(), 'HOST_RPC_REQUALIFICATION_REQUIRED')
        except ValueError as error:
            assert str(error) == request['expected']
            return dict(refused=request['expected'], read_only=True)
        raise AssertionError('KERNEL_LOCAL_BOOT_PROOF_MISSING')
    allowed = {'receiver', 'peer', 'qualify-peer', 'readback-peer', 'duplicate-peer', 'observe-peer',
               'late-native', 'interrupt-client', 'wrong-host-key', 'forbidden-command'}
    assert action in allowed
    arguments = [sys.executable, '-I', '-B', host.__file__, action]
    if action == 'peer':
        arguments.append('10.87.0.2')
    return command(arguments, request.get('payload'))


def main():
    os.umask(0o077)
    configure()
    subprocess.run(['/usr/sbin/modprobe', 'virtio_console'], check=True, timeout=5)
    deadline = time.monotonic()+15
    while True:
        ports = [entry for entry in Path('/sys/class/virtio-ports').glob('*')
                 if (entry/'name').read_text().strip() == 'fc.fixture']
        if len(ports) == 1:
            break
        assert time.monotonic() < deadline, 'KERNEL_PRIVATE_CONTROL_PORT'
        time.sleep(.1)
    with open('/dev/'+ports[0].name, 'r+b', buffering=0) as channel:
        while True:
            raw = channel.readline(1024*1024)
            if not raw:
                time.sleep(.1)
                continue
            try:
                request = json.loads(raw)
                result = dict(ok=True, result=handle(request))
            except BaseException as error:
                result = dict(ok=False, error=type(error).__name__+':'+str(error))
            channel.write(json.dumps(result, sort_keys=True).encode()+b'\n')


if __name__ == '__main__':
    main()
