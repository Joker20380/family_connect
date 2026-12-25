"""Real Android Python carrier on the second core; OS/JNI socket binding remains device acceptance."""
import base64
import importlib
import json
import os
import socket
import threading
import time

import pytest
import RNS
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from messenger.v2.mailbox import MailboxError, SessionLock
from messenger.tests.test_android_bridge import bridge, invoke, value  # noqa: F401
from messenger.tests.test_offline import Peer
from messenger.tests.test_v2_live import Stand, wait_for


class Bindings:
    """``ChatCarrier`` as the Python side sees it; no channel of the native carrier here."""

    def __init__(self, allowed=True):
        self.fds, self.allowed = [], allowed

    def bindSocket(self, fd):
        self.fds.append(fd)
        return self.allowed


@pytest.fixture
def transport(bridge, monkeypatch):
    """The control channel's module as a process starts it: a plain lock, replaced once by the mailbox."""
    module = importlib.import_module('fc_rns_transport')
    monkeypatch.setattr(module, '_session_lock', threading.Lock())
    return module


def configure(session, callbacks, port=4243):
    public = RNS.Identity().get_public_key().hex()
    session.configure_delivery('127.0.0.1', port, public, callbacks)


def test_carrier_requires_binding_and_shares_control_lease(tmp_path, bridge, transport, monkeypatch):
    monkeypatch.setattr(transport, '_runtime', object())
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=119)
    callbacks = Bindings(False)
    baseline = list(RNS.Transport.destinations)
    try:
        configure(session, callbacks)
        assert not callbacks.fds  # Configure alone never opens a socket.
        assert list(RNS.Transport.destinations) == baseline     # Nor does the mailbox announce or listen.
        plain = transport._session_lock
        assert plain.acquire(False)     # A control session is running.
        try:
            with pytest.raises(MailboxError, match='^busy$'): session.carrier.exchange()
            assert not callbacks.fds and transport._session_lock is plain
        finally: plain.release()
        with pytest.raises(MailboxError, match='^unavailable$'): session.carrier.exchange()
        assert len(callbacks.fds) == 1
        # The lock of the control channel is now one that an idle mailbox gives up; the plain one stays taken
        # for good, so a session that had just read it cannot run beside the mailbox.
        shared = transport._session_lock
        assert isinstance(shared, SessionLock) and plain.locked()
        assert shared.acquire(False)
        try:
            with pytest.raises(MailboxError, match='^busy$'): session.carrier.exchange()
            assert len(callbacks.fds) == 1
        finally: shared.release()
        with pytest.raises(MailboxError, match='^unavailable$'): session.carrier.exchange()
        assert len(callbacks.fds) == 2 and transport._session_lock is shared and not shared.locked()
        carrier = session.carrier
    finally: session.close()
    with pytest.raises(MailboxError, match='^access_denied$'): carrier.exchange()     # Closed with its session.
    assert len(callbacks.fds) == 2
    reopened = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), False, platform='android', version=119)
    try: configure(reopened, Bindings(False))
    finally: reopened.close()


@pytest.mark.parametrize('host,port,public', [('example.com',4243,'00'*64),
    ('127.0.0.1',True,'00'*64), ('127.0.0.1',0,'00'*64), ('127.0.0.1',4243,'00')])
def test_invalid_bootstrap_attaches_nothing(tmp_path, bridge, transport, monkeypatch, host, port, public):
    monkeypatch.setattr(transport, '_runtime', object())
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=119)
    before = list(RNS.Transport.destinations)
    try:
        with pytest.raises(ValueError): session.configure_delivery(host,port,public,Bindings())
        assert list(RNS.Transport.destinations) == before
        assert value(session, 'delivery_state') == dict(attached=False)
        assert invoke(session,'profile')['ok']
        # A good bootstrap is still accepted afterwards, and a second one for the same session is refused.
        configure(session, Bindings())
        with pytest.raises(bridge.LocalError, match='delivery_already_attached'): configure(session, Bindings())
    finally: session.close()


def test_without_a_runtime_nothing_is_attached(tmp_path, bridge, transport, monkeypatch):
    monkeypatch.setattr(transport, '_runtime', None)
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=119)
    try:
        with pytest.raises(ValueError): configure(session, Bindings())
        assert value(session, 'delivery_state') == dict(attached=False)
    finally: session.close()


def test_the_underlying_network_goes_first_and_a_route_that_failed_waits_a_minute(tmp_path, bridge, transport, monkeypatch):
    class Closed(Bindings):
        def openMailbox(self, millis):
            self.fds.append(millis)
            return -1

    monkeypatch.setattr(transport, '_runtime', object())
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=131)
    callbacks = Closed(False)
    try:
        session.configure_delivery('127.0.0.1', 4243, RNS.Identity().get_public_key().hex(), callbacks, int(time.time()) + 120)
        carrier = session.carrier
        names = lambda: [name for name, _ in carrier._order()]
        assert names() == ['DIRECT', 'SERVICE_ONLY']
        with pytest.raises(MailboxError, match='^unavailable$'): carrier.exchange(timeout=30)
        # Both were tried, in this order; the channel of the carrier was asked for what was left of the exchange.
        assert carrier.attempted == ['DIRECT', 'SERVICE_ONLY'] and len(callbacks.fds) == 2
        assert 14000 < callbacks.fds[1] <= 30000
        assert names() == ['DIRECT', 'SERVICE_ONLY']
        del carrier._failed['SERVICE_ONLY']                 # As after an exchange that went through the carrier.
        assert names() == ['SERVICE_ONLY', 'DIRECT']
        real = time.monotonic
        monkeypatch.setattr(time, 'monotonic', lambda: real() + 61)
        assert names() == ['DIRECT', 'SERVICE_ONLY']        # A minute later the underlying network is asked first again.
        monkeypatch.setattr(time, 'monotonic', real)
        assert names() == ['SERVICE_ONLY', 'DIRECT']
        carrier.reset()                                     # Another network: nothing is remembered.
        assert names() == ['DIRECT', 'SERVICE_ONLY']
        # A lease that is over opens nothing.
        carrier.expires = time.time() - 1
        with pytest.raises(MailboxError, match='^access_denied$'): carrier.exchange()
        assert len(callbacks.fds) == 2
    finally: session.close()


def test_the_carrier_is_not_asked_for_a_channel_that_would_have_no_time(tmp_path, bridge, transport, monkeypatch):
    class Slow(Bindings):
        """The underlying network refuses the binding only after the whole exchange has passed."""

        def __init__(self):
            super().__init__(False)
            self.opened = []

        def bindSocket(self, fd):
            time.sleep(1.2)
            return super().bindSocket(fd)

        def openMailbox(self, millis):
            self.opened.append(millis)
            return -1

    monkeypatch.setattr(transport, '_runtime', object())
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=131)
    callbacks = Slow()
    try:
        session.configure_delivery('127.0.0.1', 4243, RNS.Identity().get_public_key().hex(), callbacks, int(time.time()) + 120)
        carrier = session.carrier
        with pytest.raises(MailboxError, match='^unavailable$'): carrier.exchange(timeout=1)
        # Neither a channel of a millisecond nor a mark against the carrier: it was not tried at all.
        assert carrier.attempted == ['DIRECT'] and callbacks.opened == [] and set(carrier._failed) == {'DIRECT'}
        assert [name for name, _ in carrier._order()] == ['SERVICE_ONLY', 'DIRECT']
    finally: session.close()


def history(session, address):
    return [(item['text'], item['status']) for item in value(session, 'page', address=address, before=None, limit=50)['messages']]


@pytest.mark.parametrize('node_role', ['node', 'node1'])
def test_android_carrier_real_exchange_keeps_the_link_and_gives_way_to_the_control_channel(
        tmp_path, bridge, transport, monkeypatch, chat_runtime, node_role):
    monkeypatch.setattr(transport, '_runtime', chat_runtime)
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=131)
    stand = Stand(tmp_path, ['bob'])
    baseline = list(RNS.Transport.interfaces)
    callbacks = Bindings()
    try:
        profile = value(session, 'profile')
        stand.allow.write_text(json.dumps([*stand.public.values(), profile['public']]))
        node = stand.start(node_role, 'node')
        bob = stand.client('bob', node)
        bob.call('trust', public=profile['public'])
        card = value(session, 'preview_contact', public=stand.public['bob'])
        value(session, 'trust_contact', public=card['public'], fingerprint=card['fingerprint'])
        session.configure_delivery('127.0.0.1', stand.port, node.info['public'], callbacks)
        assert not callbacks.fds and value(session, 'delivery_state')['attempts'] == 0
        ident = value(session, 'queue', address=card['address'], text='Android source test')
        session.delivery_update(True, True)
        wait_for(lambda: history(session, card['address']) == [('Android source test', 'recipient_stored')])
        assert bob.call('history', peer=profile['address'])[0]['id'] == ident
        # The route is that of an exchange that has ended.
        wait_for(lambda: value(session, 'delivery_state')['result'] is not None)
        state = value(session, 'delivery_state')
        assert state['error'] is None and state['failures'] == 0 and state['route'] == 'DIRECT'
        # One socket, bound before it connected, and the link over it stays between exchanges.
        assert len(callbacks.fds) == 1 and state['connected'] and len(RNS.Transport.interfaces) == len(baseline) + 1
        assert state['watching'] is (node_role == 'node')
        assert transport._session_lock.locked()

        # An answer comes over the same link: at once where the node hints, by the next check otherwise.
        started = time.monotonic()
        bob.call('queue', peer=profile['address'], text='reply')
        wait_for(lambda: history(session, card['address'])[-1] == ('reply', 'received'), timeout=20, pause=.01)
        if node_role == 'node':
            assert time.monotonic() - started < 1.9, 'a hinted message must not wait for a mailbox poll'
        assert len(callbacks.fds) == 1
        wait_for(lambda: not value(session, 'delivery_state')['running'] and bob.call('history', peer=profile['address'])[-1]['status'] == 'recipient_stored')

        # The control channel asks for the session: an idle mailbox lets go of its link at once. A check of the
        # mailbox that is under way is finished first, as before, and the session is free right after it.
        wait_for(lambda: transport._session_lock.acquire(False), timeout=5, pause=.02)
        try:
            assert RNS.Transport.interfaces == baseline
            assert not value(session, 'delivery_state')['connected']
            value(session, 'queue', address=card['address'], text='while control works')
            time.sleep(2.5)
            state = value(session, 'delivery_state')
            # Waiting for the session is no failure of the path, and nothing was opened meanwhile.
            assert state['failures'] == 0 and len(callbacks.fds) == 1 and RNS.Transport.interfaces == baseline
            assert history(session, card['address'])[-1] == ('while control works', 'queued')
        finally:
            transport._session_lock.release()
        wait_for(lambda: history(session, card['address'])[-1] == ('while control works', 'recipient_stored'), timeout=20)
        assert len(callbacks.fds) == 2 and value(session, 'delivery_state')['connected']

        # The underlying network is gone: the link is closed and nothing is tried until it is back.
        session.delivery_update(False, True)
        wait_for(lambda: RNS.Transport.interfaces == baseline, timeout=10)
        assert not transport._session_lock.locked()
        value(session, 'queue', address=card['address'], text='offline')
        time.sleep(1)
        assert len(callbacks.fds) == 2 and history(session, card['address'])[-1] == ('offline', 'queued')
        session.delivery_update(True, True)
        wait_for(lambda: history(session, card['address'])[-1] == ('offline', 'recipient_stored'), timeout=20)
        assert len(callbacks.fds) == 3
    finally:
        session.close()
        stand.close()
    assert RNS.Transport.interfaces == baseline
    assert not transport._session_lock.locked()


class Carrier(Bindings):
    """The underlying network does not reach the node; the native carrier opens channels that live a set time."""

    def __init__(self, port):
        super().__init__(False)
        self.port, self.opened, self.ends = port, [], []

    def openMailbox(self, millis):
        self.opened.append(millis)
        remote = socket.create_connection(('127.0.0.1', self.port), timeout=2)
        remote.settimeout(None)     # The time to connect is not a limit on silence: a channel ends by its timer.
        ours, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)

        def end():
            for item in (ours, remote):
                try: item.shutdown(socket.SHUT_RDWR)
                except OSError: pass

        def pump(source, target):
            try:
                while True:
                    data = source.recv(65536)
                    if not data: break
                    target.sendall(data)
            except OSError: pass
            finally: end()

        for pair in ((ours, remote), (remote, ours)):
            threading.Thread(target=pump, args=pair, daemon=True).start()
        timer = threading.Timer(millis / 1000, end)
        timer.daemon = True
        timer.start()
        self.ends.append(end)
        return theirs.detach()


def test_closed_network_uses_the_native_carrier_and_follows_the_life_of_its_channels(
        tmp_path, bridge, transport, monkeypatch, chat_runtime):
    carrier_module = importlib.import_module('fc_chat_transport')
    monkeypatch.setattr(transport, '_runtime', chat_runtime)
    monkeypatch.setattr(carrier_module, 'CHANNEL', 6)       # Thirty seconds on a phone.
    monkeypatch.setattr(carrier_module, 'MARGIN', 2)
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=131)
    stand = Stand(tmp_path, ['bob'])
    baseline = list(RNS.Transport.interfaces)
    callbacks = Carrier(stand.port)
    try:
        profile = value(session, 'profile')
        stand.allow.write_text(json.dumps([*stand.public.values(), profile['public']]))
        node = stand.start('node', 'node')
        bob = stand.client('bob', node)
        bob.call('trust', public=profile['public'])
        card = value(session, 'preview_contact', public=stand.public['bob'])
        value(session, 'trust_contact', public=card['public'], fingerprint=card['fingerprint'])
        session.configure_delivery('127.0.0.1', stand.port, node.info['public'], callbacks, int(time.time()) + 120)
        value(session, 'queue', address=card['address'], text='through the carrier')
        session.delivery_update(True, True)
        wait_for(lambda: history(session, card['address']) == [('through the carrier', 'recipient_stored')])
        wait_for(lambda: value(session, 'delivery_state')['result'] is not None)
        state = value(session, 'delivery_state')
        assert state['route'] == 'SERVICE_ONLY' and state['error'] is None and state['failures'] == 0
        # The underlying network was tried first and refused the binding; the channel was asked for its whole life.
        assert len(callbacks.fds) == 1 and callbacks.opened and 1 <= callbacks.opened[0] <= 6000
        assert state['connected'] and state['watching']

        # The channel ends by itself; the next link is made at once and the end counts as no failure.
        wait_for(lambda: len(callbacks.opened) >= 3, timeout=30)
        state = value(session, 'delivery_state')
        assert state['failures'] == 0 and state['error'] is None
        started = time.monotonic()
        bob.call('queue', peer=profile['address'], text='reply')
        wait_for(lambda: history(session, card['address'])[-1] == ('reply', 'received'), timeout=20, pause=.01)
        assert time.monotonic() - started < 4, 'a hint over the carrier, or the link that follows at once'

        # The lease of the node ends: nothing more is opened, and a new lease starts the delivery again.
        session.carrier.expires = time.time() - 1
        opened = len(callbacks.opened)
        value(session, 'queue', address=card['address'], text='after the lease')
        wait_for(lambda: value(session, 'delivery_state')['error'] == 'access_denied', timeout=20)
        assert len(callbacks.opened) == opened
        session.configure_delivery('127.0.0.1', stand.port, node.info['public'], callbacks, int(time.time()) + 120)
        value(session, 'request_sync')
        wait_for(lambda: history(session, card['address'])[-1] == ('after the lease', 'recipient_stored'), timeout=20)
    finally:
        session.close()
        stand.close()
        for end in callbacks.ends: end()
    wait_for(lambda: RNS.Transport.interfaces == baseline, timeout=10)
    assert not transport._session_lock.locked()


def android(stand, name):
    return Peer('android', stand.root / name, stand.port, script='android_peer.py', extra=[str(stand.allow)])


def call(peer, operation, **arguments):
    result = peer.call('invoke', operation=operation, arguments=arguments)
    assert result.get('ok'), result
    return result['value']


@pytest.mark.parametrize('underlay', [True, False])
def test_the_application_as_on_a_phone_talks_to_one_with_system_cryptography(tmp_path, underlay):
    stand = Stand(tmp_path, ['bob'])
    phone = None
    try:
        phone = android(stand, 'phone')
        # As packaged for Android: the ciphers of RNS itself, the portable cipher of the compact form,
        # and neither LXMF nor the first core in the process.
        assert phone.info['provider'] == 'internal' and phone.info['native'] is False
        assert phone.info['lxmf'] is False and phone.info['first_core'] is False
        stand.allow.write_text(json.dumps([*stand.public.values(), phone.info['public']]))
        node = stand.start('node', 'node')
        bob = stand.client('bob', node)
        own = call(phone, 'profile')
        bob.call('trust', public=own['public'])
        card = call(phone, 'preview_contact', public=stand.public['bob'])
        call(phone, 'trust_contact', public=card['public'], fingerprint=card['fingerprint'])
        assert phone.call('configure', public=node.info['public'], underlay=underlay,
                          expires=int(time.time()) + 120) is True
        assert phone.call('lifecycle', online=True, foreground=True) is True

        def texts():
            return [(item['text'], item['status'], item['kind']) for item in
                    call(phone, 'page', address=card['address'], before=None, limit=50)['messages']]

        def theirs():
            return [(item['text'], item['status'], item['kind']) for item in bob.call('history', peer=own['address'])]

        # The first message goes in the form of the first core: neither side knows the other's application yet.
        first = call(phone, 'queue', address=card['address'], text='Привет с телефона 🙂')
        wait_for(lambda: texts() == [('Привет с телефона 🙂', 'recipient_stored', 'text')])
        assert theirs() == [('Привет с телефона 🙂', 'received', 'text')]
        bob.call('queue', peer=own['address'], text='Ответ с компьютера')
        wait_for(lambda: texts()[-1] == ('Ответ с компьютера', 'received', 'text'))
        wait_for(lambda: theirs()[-1] == ('Ответ с компьютера', 'recipient_stored', 'text'))
        # Now both know: the compact form, sealed by the portable cipher on one side and the system one on the other.
        wait_for(lambda: call(phone, 'capabilities', address=card['address'])['files'] is True)
        wait_for(lambda: bob.call('contact', peer=own['address'])['v2'] is True)
        call(phone, 'queue', address=card['address'], text='Коротко')
        wait_for(lambda: texts()[-1] == ('Коротко', 'recipient_stored', 'text'))
        assert theirs()[-1] == ('Коротко', 'received', 'text')

        # Voice of the "radio" and a small file, both ways.
        voice = os.urandom(8 * 50)
        sent = call(phone, 'queue_radio', address=card['address'], audio=base64.b64encode(voice).decode(), mode=7,
                    confirmed=True)
        wait_for(lambda: texts()[-1][1:] == ('recipient_stored', 'audio'))
        assert bytes.fromhex(bob.call('body', id=sent)) == voice
        data = os.urandom(20000)
        document = bob.call('queue', peer=own['address'], kind='file', name='план.pdf', data=data.hex(), text='Подпись')
        wait_for(lambda: texts()[-1] == ('Подпись', 'received', 'file'), timeout=40)
        saved = call(phone, 'file', message_id=document)
        assert saved['name'] == 'план.pdf' and base64.b64decode(saved['data']) == data
        back = call(phone, 'queue_file', address=card['address'], name='ответ.bin', data=base64.b64encode(data[::-1]).decode(),
                    text='')
        wait_for(lambda: texts()[-1][1:] == ('recipient_stored', 'file'), timeout=40)
        assert bytes.fromhex(bob.call('body', id=back)) == data[::-1]

        network = phone.call('network')
        state = call(phone, 'delivery_state')
        assert state['error'] is None and state['failures'] == 0
        assert network['lock'] == 'SessionLock'
        if underlay:
            assert state['route'] == network['route'] == 'DIRECT' and network['opened'] == [] and network['bound'] == 1
        else:
            assert state['route'] == network['route'] == 'SERVICE_ONLY' and network['opened']
            assert all(1 <= millis <= 30000 for millis in network['opened'])

        # The control channel of the application takes the session and gives it back; the messenger goes on.
        wait_for(lambda: phone.call('control', hold=True) is True, timeout=5)
        assert call(phone, 'delivery_state')['connected'] is False
        assert phone.call('control', hold=False) is True
        bob.call('queue', peer=own['address'], text='после управления')
        wait_for(lambda: texts()[-1] == ('после управления', 'received', 'text'), timeout=20)

        # A restart of the application: the same account, the same conversation.
        total = len(texts())
        assert phone.call('close') is True
        phone.close()
        phone = android(stand, 'phone')
        assert phone.info['public'] == own['public'] and len(texts()) == total
        assert texts()[0] == ('Привет с телефона 🙂', 'recipient_stored', 'text') and first
    finally:
        if phone is not None:
            phone.close()
        stand.close()
