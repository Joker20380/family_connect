"""Existing-input, closed-first mailbox with a bounded local root-only control socket."""
import json
import os
from pathlib import Path
import signal
import socket
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.control_ha_initial import require
from scripts.control_ha_initial_inputs import mailbox
from scripts.control_ha_initial_mailbox import InitialStartup
from scripts.control_ha_mailbox_startup import encoded, unique


def serve(manifest, data, endpoint):
    import RNS
    from messenger.relay import Spool

    mailbox(data,os.geteuid())
    active = InitialStartup(manifest)
    RNS.Reticulum(configdir=str(data/'rns'),loglevel=-1)
    peer = RNS.Identity.from_file(str(data/'relay.identity'))
    spool = Spool(data/'spool')
    active.create(peer,spool,allowed_public=[bytes.fromhex(active.manifest['support_public'])])
    stopped = False

    def stop(signum, frame):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    require(not endpoint.exists() and not endpoint.is_symlink(),'INITIAL_MAILBOX_ENDPOINT_EXISTS')
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(endpoint))
        endpoint.chmod(0o600)
        listener.listen(4)
        listener.settimeout(.2)
        try:
            while not stopped:
                try:
                    connection,_address = listener.accept()
                except TimeoutError:
                    continue
                with connection:
                    connection.settimeout(2)
                    try:
                        _pid,uid,_gid = struct.unpack('3i',connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                        require(uid == 0,'INITIAL_CONTROLLER_UID')
                        raw = connection.makefile('rb').readline(16385)
                        require(len(raw)<=16384 and raw.endswith(b'\n'),'INITIAL_CONTROL_REQUEST_SIZE')
                        request = json.loads(raw,object_pairs_hook=unique)
                        require(set(request)=={'action','value'},'INITIAL_CONTROL_REQUEST')
                        if request['action']=='observe':
                            require(request['value'] is None,'INITIAL_CONTROL_REQUEST')
                            observed = active.observe()
                        elif request['action']=='consume':
                            observed = active.consume_value(request['value'])
                        else:
                            raise ValueError('INITIAL_CONTROL_ACTION')
                        response = dict(ok=True,observed=observed)
                    except Exception as error:
                        reason = str(error)
                        if not reason.startswith('INITIAL_') or len(reason)>100 or not reason.replace('_','').isalnum():
                            reason = type(error).__name__
                        response = dict(ok=False,reason=reason)
                    connection.sendall(encoded(response)+b'\n')
        finally:
            endpoint.unlink()
            spool.close()


if __name__ == '__main__':
    serve(*(Path(value) for value in sys.argv[1:]))
