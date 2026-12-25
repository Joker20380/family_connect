"""The Python of the Android application as it runs on a phone: no ``cryptography``, an RNS runtime of its own.

Synthetic keys only, never production configuration. The real source of the
application is loaded and starts its runtime by itself. Two things stand in for
Java: the cipher of the store, and the object that binds a socket to the
underlying network or opens a channel of the native carrier.
"""
import json
import os
from pathlib import Path
import socket
import sys
import threading

# The Android package has no ``cryptography``: RNS uses its own ciphers and the compact form its portable one.
sys.modules['cryptography'] = None
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'clients/android/app/src/main/python'))

from RNS.Cryptography import Provider  # noqa: E402

from messenger.v2 import aead  # noqa: E402
import fc_chat_store as bridge  # noqa: E402
import fc_rns_transport as transport  # noqa: E402

role, directory, port, allowfile = sys.argv[1:]
os.umask(0o077)
root = Path(directory)
root.mkdir(mode=0o700, exist_ok=True)
keyfile = root / 'synthetic.key'
if not keyfile.exists():
    keyfile.write_bytes(os.urandom(32))


class JavaCipher:
    """The shape of the Java callback: one key, with a nonce and associated data for every record."""

    def __init__(self, key):
        self.key = key

    def encrypt(self, nonce, data, aad):
        return aead.seal_portable(self.key, bytes(nonce), bytes(data), bytes(aad))

    def decrypt(self, nonce, data, aad):
        return aead.open_portable(self.key, bytes(nonce), bytes(data), bytes(aad))


class Network:
    """What ``ChatCarrier`` is to the Python side."""

    def __init__(self):
        self.underlay, self.bound, self.opened, self.live = True, 0, [], []

    def bindSocket(self, descriptor):
        self.bound += 1
        return self.underlay

    def openMailbox(self, millis):
        """As the native carrier: a stream of its own to the node behind a socket pair, for ``millis`` at most."""
        self.opened.append(millis)
        try:
            remote = socket.create_connection(('127.0.0.1', int(port)), timeout=2)
        except OSError:
            return -1
        remote.settimeout(None)     # The time to connect is not a limit on silence: a channel ends by its timer.
        ours, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)

        def end():
            for item in (ours, remote):
                try:
                    item.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        def pump(source, target):
            try:
                while True:
                    data = source.recv(65536)
                    if not data:
                        break
                    target.sendall(data)
            except OSError:
                pass
            finally:
                end()

        for pair in ((ours, remote), (remote, ours)):
            threading.Thread(target=pump, args=pair, daemon=True).start()
        timer = threading.Timer(millis / 1000, end)
        timer.daemon = True
        timer.start()
        self.live.append((ours, remote, timer))
        return theirs.detach()


def emit(value):
    print(json.dumps(value), flush=True)


network = Network()
store = root / 'chat-store'
session = bridge.Session(str(store), str(root / 'rns-control'), JavaCipher(keyfile.read_bytes()), not store.exists(),
                         'android', 131)
emit(dict(public=json.loads(session.invoke('profile', '{}'))['value']['public'], provider=Provider.backend(),
          native=aead.NATIVE, python=list(sys.version_info[:2]), lxmf='LXMF' in sys.modules,
          first_core=any(name in sys.modules for name in ('messenger.local', 'messenger.chat', 'messenger.codec'))))
held = []
for line in sys.stdin:
    request = json.loads(line)
    op = request.pop('op')
    try:
        if op == 'invoke':
            result = json.loads(session.invoke(request['operation'], json.dumps(request.get('arguments', {}))))
        elif op == 'configure':
            network.underlay = request.get('underlay', True)
            session.configure_delivery('127.0.0.1', int(port), request['public'], network, request.get('expires'))
            result = True
        elif op == 'lifecycle':
            result = session.delivery_update(request['online'], request['foreground'])
        elif op == 'network':
            if 'underlay' in request:
                network.underlay = request['underlay']
            result = dict(bound=network.bound, opened=network.opened, route=session.carrier.route,
                          lock=type(transport._session_lock).__name__)
        elif op == 'control':
            # What the control channel does: it asks for the one session of the runtime and holds it for a while.
            if request['hold']:
                result = transport._session_lock.acquire(blocking=False)
                if result:
                    held.append(transport._session_lock)
            else:
                held.pop().release()
                result = True
        elif op == 'wait':
            result = session.wait(request['revision'], request['timeout'])
        elif op == 'close':
            session.close()
            result = True
        else:
            raise ValueError('Unknown fixture operation')
        emit(result)
    except Exception as error:     # A fixture: the test reads what went wrong.
        emit({'error': type(error).__name__ + ':' + str(error)})
