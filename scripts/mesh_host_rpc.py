"""Pinned forced-command host endpoint and non-retrying strict SSH client."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import mesh_host_rpc as rpc


def load(path, expected):
    return rpc.document(rpc.pinned(dict(path=str(path), sha256=expected)))


def wrapper(config, expected):
    root = Path(__file__).resolve().parents[1]
    sources = [Path(__file__).resolve(), root/'control/mesh_host_rpc.py']
    pins = {str(path): rpc.digest(path.read_bytes()) for path in sources}
    return ('import hashlib,runpy,sys,stat,types\nfrom pathlib import Path\n'
            f'pins={pins!r}\n'
            'for path,checksum in pins.items():\n'
            ' path=Path(path)\n'
            ' assert path.is_absolute() and path==path.resolve()\n'
            ' for item in (path,*path.parents):\n'
            '  info=item.lstat()\n'
            '  assert info.st_uid==0 and not info.st_mode&0o022 and not stat.S_ISLNK(info.st_mode)\n'
            ' assert path.is_file() and path.stat().st_nlink==1 and path.stat().st_size<=67108864\n'
            ' assert hashlib.sha256(open(path,"rb").read()).hexdigest()==checksum\n'
            f'initializer=Path({str(root/"control/__init__.py")!r})\n'
            'assert not initializer.exists() and not initializer.is_symlink()\n'
            'package=types.ModuleType("control")\n'
            f'package.__path__=[{str(root/"control")!r}]\n'
            'sys.modules["control"]=package\n'
            f'sys.argv=[{str(sources[0])!r},"serve","--config",{str(config)!r},"--sha256",{expected!r}]\n'
            f'runpy.run_path({str(sources[0])!r},run_name="__main__")\n').encode()


class Peer:
    def __init__(self, config):
        rpc.require(set(config) == {'target', 'role', 'generation', 'config_sha256', 'receipt_public',
                                   'controller', 'controller_key', 'ssh', 'journal'}, 'HOST_RPC_PEER_CONFIG')
        rpc.require(config['role'] in ('RU', 'NL1', 'NL2') and rpc.hex_value(config['target'], 32) and
                    rpc.hex_value(config['receipt_public']) and rpc.hex_value(config['config_sha256']) and
                    rpc.hex_value(config['controller'], 32) and type(config['generation']) is int and
                    config['generation'] > 0, 'HOST_RPC_PEER_IDENTITY')
        rpc.require(config['controller'] == rpc.MACHINE.read_text().strip(), 'HOST_RPC_CONTROLLER_MACHINE')
        self.config = config
        self.root = rpc.private(config['journal'], directory=True)
        self.key = rpc.Ed25519PrivateKey.from_private_bytes(rpc.private(config['controller_key']).read_bytes())
        route = config['ssh']
        rpc.require(set(route) == {'host', 'port', 'key', 'known_hosts', 'executable'}, 'HOST_RPC_SSH_CONFIG')
        import ipaddress
        rpc.require(str(ipaddress.IPv4Address(route['host'])) == route['host'] and
                    type(route['port']) is int and 1 <= route['port'] <= 65535, 'HOST_RPC_SSH_ADDRESS')
        for binding in (route['key'], route['known_hosts'], route['executable']):
            rpc.pinned(binding)
        rpc.private(route['key']['path'])

    def request(self, action, payload, boot_id):
        now = int(time.time())
        sequence = 0
        if action not in ('status', 'qualify', 'result', 'observe', 'reconcile'):
            descriptor = os.open(self.root/'counter.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            try:
                rpc.private(self.root/'counter.lock')
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                path = self.root/'counter.json'
                if path.exists() or path.is_symlink():
                    value = rpc.document(rpc.private(path).read_bytes())
                    rpc.require(set(value) == {'config_sha256', 'sequence'} and
                                value['config_sha256'] == self.config['config_sha256'] and
                                type(value['sequence']) is int and 0 < value['sequence'] < 2**63-1,
                                'HOST_RPC_CONTROLLER_COUNTER')
                    sequence = value['sequence']+1
                else:
                    sequence = 1
                rpc.atomic(path, rpc.canonical(dict(config_sha256=self.config['config_sha256'], sequence=sequence)))
            finally:
                os.close(descriptor)
        return rpc.signed(dict(purpose=rpc.PURPOSE, id=os.urandom(32).hex(),
            controller=self.config['controller'], target=self.config['target'],
            generation=self.config['generation'], config_sha256=self.config['config_sha256'],
            boot_id=boot_id, issued_at=now, deadline=now+90, action=action, payload=payload, sequence=sequence), self.key)

    def call(self, action, payload, boot_id):
        with rpc.failure_stage('lock_acquisition'):
            descriptor = os.open(self.root/'dispatch.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            with rpc.failure_stage('lock_acquisition'):
                rpc.private(self.root/'dispatch.lock')
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return self.exchange(self.request(action, payload, boot_id))
        finally:
            os.close(descriptor)

    def exchange(self, envelope):
        from scripts.mesh_rpc_outbound import Outbound
        with Outbound(self).session(envelope['body']['id']) as root:
            return self._exchange(envelope, root)

    def _exchange(self, envelope, root):
        request = envelope['body']
        root.mkdir(mode=0o700)
        rpc.sync(root.parent)
        rpc.atomic(root/'request.json', rpc.canonical(envelope))
        route = self.config['ssh']
        options = ['IdentitiesOnly=yes', 'BatchMode=yes', 'StrictHostKeyChecking=yes',
                   'IdentityAgent=none', 'ForwardAgent=no', 'ClearAllForwardings=yes',
                   'ControlMaster=no', 'ControlPath=none', 'ProxyCommand=none',
                   'PasswordAuthentication=no', 'KbdInteractiveAuthentication=no',
                   'GlobalKnownHostsFile=/dev/null', 'UpdateHostKeys=no',
                   'ConnectTimeout=5', 'ConnectionAttempts=1', 'CanonicalizeHostname=no',
                   'UserKnownHostsFile='+route['known_hosts']['path']]
        command = [route['executable']['path'], '-F', '/dev/null', '-T', '-i', route['key']['path'],
                   '-p', str(route['port'])]
        for option in options:
            command.extend(['-o', option])
        command.extend(['root@'+route['host'], 'mesh-host-v2'])
        action = dict(argv=command, pins=[route['executable'], route['key'], route['known_hosts']],
                      mutating=False, timeout=85)
        host = object.__new__(rpc.Host)
        host.root = root
        try:
            with rpc.failure_stage('transport'):
                response = host.invoke(action, envelope)
            with rpc.failure_stage('result_validation'):
                body = rpc.verified(response, self.config['receipt_public'])
                identity = body['identity']
                rpc.require(body['purpose'] == rpc.PURPOSE and body['request_id'] == request['id'] and
                            body['request_sha256'] == rpc.digest(rpc.canonical(request)) and
                            identity['machine_id'] == self.config['target'] and identity['role'] == self.config['role'] and
                            identity['generation'] == self.config['generation'] and
                            identity['config_sha256'] == self.config['config_sha256'] and
                            (request['boot_id'] is None or identity['boot_id'] == request['boot_id']),
                            'HOST_RPC_PEER_RESPONSE_BINDING')
            rpc.atomic(root/'response.json', rpc.canonical(response))
            return response
        except BaseException as error:
            if isinstance(error, subprocess.CalledProcessError) and error.stderr:
                rpc.atomic(root/'transport.stderr', error.stderr[:rpc.LIMIT])
                error.add_note('HOST_RPC_REFUSED:' + rpc.refusal_reason(error))
            rpc.atomic(root/'unknown.json', rpc.canonical(dict(result='UNKNOWN_NO_REPLAY',
                       error_type=type(error).__name__, request_id=request['id'])))
            raise


def main():
    def expired(signum, frame):
        raise TimeoutError('HOST_RPC_ENDPOINT_DEADLINE')

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(110)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'serve', 'wrapper', 'call', 'readback'))
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--rpc-action')
    parser.add_argument('--boot-id')
    parser.add_argument('--request-id')
    arguments = parser.parse_args()
    rpc.require(os.geteuid() == 0, 'HOST_RPC_ROOT_REQUIRED')
    config = load(arguments.config, arguments.sha256)
    if arguments.action == 'wrapper':
        sys.stdout.buffer.write(wrapper(arguments.config, arguments.sha256))
        return
    if arguments.action in ('call', 'readback'):
        peer = Peer(config)
        if arguments.action == 'readback':
            rpc.require(rpc.hex_value(arguments.request_id), 'HOST_RPC_RESULT_ID')
            result = peer.call('result', arguments.request_id, None)
        else:
            payload = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
            result = peer.call(arguments.rpc_action, payload, arguments.boot_id)
    else:
        host = rpc.Host(config, arguments.sha256)
        if arguments.action == 'prepare':
            rpc.require(not os.environ.get('SSH_CONNECTION'), 'HOST_RPC_PREPARE_LOCAL_ONLY')
            result = host.prepare()
        else:
            rpc.require(os.environ.get('SSH_CONNECTION') and
                        os.environ.get('SSH_ORIGINAL_COMMAND') == 'mesh-host-v2', 'HOST_RPC_FORCED_COMMAND_ONLY')
            result = host.dispatch(rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1)))
    sys.stdout.buffer.write(rpc.canonical(result))


def entrypoint():
    try:
        main()
    except Exception as error:
        try:
            print('HOST_RPC_DIAGNOSTIC:' + rpc.canonical(rpc.failure_diagnostic(error)).decode(), file=sys.stderr)
        except Exception:
            pass
        try:
            print('HOST_RPC_REFUSED:' + rpc.refusal_reason(error), file=sys.stderr)
        except Exception:
            pass
        raise SystemExit(75)


if __name__ == '__main__':
    entrypoint()
