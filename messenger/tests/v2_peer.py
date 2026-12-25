"""Synthetic peer for the v2 core over a real local RNS link. Test keys only, never production configuration.

Roles: ``node`` is the closed relay as it is now; ``node1`` answers like a node
released before format 2; ``held`` is ``node`` that stops between the start of
RNS and the registration of its mailbox until the test sends a line; ``client``
reaches the node through an RNS interface of its own; ``routed`` has no
interface and hands the mailbox a socket, as the applications do. Clients go
through ``LocalChat``, the door that applications use.
"""
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

import RNS

import base64

from messenger.relay import ClosedRelay, Spool
from messenger.v2.local import LocalChat, LocalError, contact_card
from messenger.v2.mailbox import Mailbox, MailboxError, SessionLock

role, directory, port, allowfile = sys.argv[1:]
os.umask(0o077)
root = Path(directory)
root.mkdir(mode=0o700, exist_ok=True)
config = root / 'rns'
config.mkdir(mode=0o700, exist_ok=True)
listener = f'[[link]]\nenabled = Yes\ntype = TCPServerInterface\nlisten_ip = 127.0.0.1\nlisten_port = {port}\n'
interface = {'node': listener, 'node1': listener, 'held': listener,
             'client': f'[[link]]\nenabled = Yes\ntype = TCPClientInterface\ntarget_host = 127.0.0.1\ntarget_port = {port}\n',
             'routed': ''}[role]
(config / 'config').write_text('[reticulum]\nshare_instance = No\nenable_transport = No\n[logging]\nloglevel = 0\n'
                               '[interfaces]\n' + interface)
runtime = RNS.Reticulum(configdir=str(config), loglevel=0)
if role == 'held':
    # Every start of a node passes through this state: RNS listens, and the mailbox is not registered yet.
    print(json.dumps(dict(listening=True)), flush=True)
    sys.stdin.readline()
    role = 'node'
keyfile = root / 'synthetic.key'
if not keyfile.exists():
    keyfile.write_bytes(os.urandom(32))
events = []
relay = spool = local = core = mailbox = None
lock = SessionLock()
if role in ('node', 'node1'):
    identity_file = root / 'node.identity'
    if not identity_file.exists():
        identity_file.write_bytes(RNS.Identity().get_private_key())
    identity = RNS.Identity.from_bytes(identity_file.read_bytes())
    spool = Spool(root / 'spool')
    allowed = [bytes.fromhex(value) for value in json.loads(Path(allowfile).read_text())]
    if role == 'node':
        relay = ClosedRelay(identity, spool, allowed_public=allowed)
    else:
        class FirstFormatSpool:
            """What a node released before format 2 has: no ``held`` and no ``sync``."""
            def __init__(self, inner):
                self.put, self.get, self.stats = inner.put, inner.get, inner.stats

        class FirstFormatRelay(ClosedRelay):
            def request(self, path, data, request_id, link_id, remote_identity, requested_at):
                return self.respond(path, data, request_id, remote_identity, requested_at)

            def hint(self, recipient):
                pass
        relay = FirstFormatRelay(identity, FirstFormatSpool(spool), allowed_public=allowed)
    public = identity.get_public_key()
else:
    # The applications' door to the core; the test made the account beforehand.
    local = LocalChat(root / 'chat', keyfile.read_bytes(), create=False, audio_modes=(16, 3, 4, 7, 8, 9))
    core = local._core
    core.subscribe(lambda event: events.append(event))
    public = core.public


def connect(deadline, cancel):
    connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        connection.settimeout(min(2, max(.001, deadline - time.monotonic())))
        connection.connect(('127.0.0.1', int(port)))
        return connection
    except BaseException:
        connection.close()
        raise


def unreachable(deadline, cancel):
    raise OSError('synthetic route failure')


def emit(value):
    print(json.dumps(value), flush=True)


emit(dict(public=public.hex()))
for line in sys.stdin:
    request = json.loads(line)
    op = request['op']
    try:
        if op == 'announce':
            relay.destination.announce()
            result = True
        elif op == 'busy':
            # RNS receives a packet in one thread and works on it in another. On a machine that has much to do the
            # second one comes late; here it comes late once, by what the test says.
            def late(packet, inner=RNS.Transport._inbound, seconds=request['seconds']):
                RNS.Transport._inbound = inner
                time.sleep(seconds)
                return inner(packet)
            RNS.Transport._inbound = late
            result = True
        elif op == 'stats':
            result = dict(spool.stats(), watchers=sum(map(len, relay.watchers.values())), links=len(relay.links))
        elif op == 'relay':
            routes = None
            if role == 'routed':
                routes = [(name, unreachable if name == 'BROKEN' else connect) for name in request.get('routes', ['DIRECT'])]
            mailbox = Mailbox(core, bytes.fromhex(request['public']), runtime=runtime if routes else None,
                              routes=routes, session_lock=lock if routes else None,
                              lifetimes=request.get('lifetimes'))
            result = True
        elif op == 'trust':
            result = local.trust_contact(request['public'], contact_card(request['public'])['fingerprint'])['address']
        elif op == 'queue':
            kind = request.get('kind', 'text')
            if kind == 'audio':
                result = local.queue_radio(request['peer'], base64.b64encode(bytes.fromhex(request['audio'])).decode(),
                                           request['mode'], True)
            elif kind == 'file':
                result = local.queue_file(request['peer'], request['name'],
                                          base64.b64encode(bytes.fromhex(request['data'])).decode(), request.get('text', ''))
            elif kind == 'edit':
                result = local.edit_message(request['peer'], request['target'], request['text'])
            else:
                result = local.queue(request['peer'], request['text'])
        elif op == 'exchange':
            result = dict(mailbox.exchange(timeout=request.get('timeout', 12), keep=request.get('keep', False)).__dict__)
        elif op == 'release':
            result = mailbox.release()
        elif op == 'lock':
            # What a control channel does: ask for the one session of the runtime.
            result = lock.acquire(blocking=False)
            if result:
                lock.release()
        elif op == 'delivery':
            local.attach_carrier(lambda _: mailbox, **request.get('limits', {}))
            result = True
        elif op == 'lifecycle':
            result = local.delivery_update(online=request.get('online'), foreground=request.get('foreground'),
                                           keep=request.get('keep'), hinted_only=request.get('hinted_only'))
        elif op == 'state':
            result = local.delivery_state()
        elif op == 'close':
            local.close()
            result = True
        elif op == 'history':
            result = [{name: message.get(name) for name in ('id', 'text', 'status', 'outgoing', 'kind', 'via', 'name',
                                                              'size', 'duration_ms', 'edited')}
                      for message in local.page(request['peer'], limit=request.get('limit', 100))['messages']]
        elif op == 'body':
            message = core.store.message(request['id'])
            item = local.audio(request['id']) if message['kind'] == 'audio' else local.file(request['id'])
            result = base64.b64decode(item['audio' if message['kind'] == 'audio' else 'data']).hex()
        elif op == 'contact':
            result = dict(local.capabilities(request['peer']), v2=core.capabilities(request['peer'])['v2'])
        elif op == 'outbox':
            result = [dict(id=ident, kind=entry['content']['kind'], status=entry['status'])
                      for ident, entry in core.store.outbox().items()]
        elif op == 'events':
            result, events[:] = [event['event'] for event in events], []
        elif op == 'metrics':
            result = dict(tx=sum(item.txb for item in RNS.Transport.interfaces),
                          rx=sum(item.rxb for item in RNS.Transport.interfaces), interfaces=len(RNS.Transport.interfaces))
        else:
            raise ValueError('Unknown fixture operation')
        emit(result)
    except (MailboxError, LocalError) as error:
        emit({'error': str(error)})
