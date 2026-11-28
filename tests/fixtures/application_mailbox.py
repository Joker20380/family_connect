"""Disposable VM remote participant: native startup/generation protocol over local IPC."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import socketserver
import struct
import subprocess
import sys


class Channel:
    def __init__(self, path):
        self.path = str(path)

    def call(self, action, payload=None):
        nonce = secrets.token_hex(32)
        properties = subprocess.check_output(['systemctl', 'show', 'fc-lab-mailbox.service',
            '--property=MainPID,ActiveState,SubState,CPUQuotaPerSecUSec,MemoryMax,Restart'], timeout=5).decode()
        state = dict(line.split('=', 1) for line in properties.splitlines())
        if (state['ActiveState'], state['SubState'], state['CPUQuotaPerSecUSec'], state['MemoryMax'],
                state['Restart']) != ('active', 'running', '1s', '805306368', 'no'):
            raise ValueError('LAB_MAILBOX_UNIT')
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(15)
            connection.connect(self.path)
            pid, uid, gid = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != 0 or str(pid) != state['MainPID'] or Path(f'/proc/{pid}/cgroup').read_text().strip() != (
                    '0::/system.slice/fc-lab-mailbox.service'):
                raise ValueError('LAB_MAILBOX_PEER')
            connection.sendall(json.dumps(dict(action=action, payload=payload, nonce=nonce)).encode() + b'\n')
            result = json.loads(connection.makefile('rb').readline(131073))
        if 'error' in result:
            raise ValueError(result['error'])
        if result.get('nonce') != nonce:
            raise ValueError('LAB_MAILBOX_RESPONSE_BINDING')
        result.update(controller_uid=0, unit_verified=True, restart_guard_verified=True)
        return result


def serve(root, endpoint):
    import RNS
    from messenger.codec import identity
    from messenger.relay import Spool
    from scripts import control_ha_mailbox_startup as startup
    from scripts import control_ha_mailbox_generation as generation

    root = Path(root)
    config = root / 'rns'
    config.mkdir(mode=0o700, exist_ok=True)
    (config / 'config').write_text('[reticulum]\nshare_instance = No\nenable_transport = No\n'
                                 '[logging]\nloglevel = -1\n[interfaces]\n[[loopback]]\n'
                                 'type = TCPServerInterface\nenabled = Yes\nlisten_ip = 127.0.0.1\nlisten_port = 41990\n')
    RNS.Reticulum(configdir=str(config), loglevel=-1)
    manifest = Path(json.loads((root / 'selected.json').read_bytes())['manifest'])
    active = startup.Startup(manifest)
    spool = Spool(root / 'spool')
    public = identity(bytes.fromhex(active.manifest['support_public']))
    identity_path = root / 'relay.identity'
    if not identity_path.exists():
        RNS.Identity().to_file(str(identity_path))
        identity_path.chmod(0o600)
    peer = RNS.Identity.from_file(str(identity_path))
    active.create(peer, spool, allowed_public=[public.get_public_key()])
    startup.ACTIVE = active

    def save(path, value):
        raw = startup.encoded(value)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            nonlocal active
            try:
                request = json.loads(self.rfile.readline(131073))
                action, payload = request['action'], request['payload']
                nonce = secrets.token_hex(16)
                request_path = root / (nonce + '.json')
                if action == 'observe':
                    observed = active.observe()
                elif action == 'reclose':
                    if not active.seal.exists():
                        save(active.seal, dict(schema=1, generation=active.manifest['generation'],
                             manifest_sha256=active.digest, opening_invalidated=True))
                    save(request_path, payload)
                    observed = active.reclose(request_path)
                elif action == 'advance':
                    destination = root / (payload['generation'] + '.manifest.json')
                    if not destination.exists():
                        save(destination, payload)
                    if active.manifest == payload:
                        observed = active.observe()
                    else:
                        save(request_path, dict(action='ADVANCE_CLOSED_GENERATION', ticket=active.ticket(),
                             manifest=str(destination), manifest_sha256=hashlib.sha256(destination.read_bytes()).hexdigest()))
                        observed = generation.advance(active, request_path)
                        active = startup.ACTIVE
                        temporary = root / (nonce + '.selected')
                        save(temporary, dict(manifest=str(destination)))
                        os.replace(temporary, root / 'selected.json')
                elif action in ('consume', 'resume'):
                    save(request_path, payload)
                    observed = (generation.consume(active, request_path) if action == 'resume'
                                else active.consume(request_path))
                else:
                    raise ValueError('LAB_MAILBOX_ACTION')
                result = dict(observed=observed, nonce=request['nonce'])
            except Exception as error:
                result = dict(error=str(error) if str(error).isupper() else type(error).__name__)
            self.wfile.write(json.dumps(result).encode() + b'\n')

    endpoint = Path(endpoint)
    endpoint.unlink(missing_ok=True)
    with socketserver.UnixStreamServer(str(endpoint), Handler) as server:
        endpoint.chmod(0o600)
        server.serve_forever(poll_interval=.1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--root', required=True)
    parser.add_argument('--socket', required=True)
    args = parser.parse_args()
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    sys.path.insert(0, args.source)
    serve(args.root, args.socket)
