"""The applications' door to the v2 core, and the one-time move of an account from the first core."""
import base64
import hashlib
import os
from pathlib import Path
import threading
import time

import pytest
import RNS

from messenger.v2 import lform, migrate
from messenger.v2.local import LocalChat, LocalError, contact_card
from messenger.v2.store import DATABASE

VOICE = (Path(__file__).parent / 'fixtures/voice-tone.opus').read_bytes()


def b64(raw):
    return base64.b64encode(raw).decode()


def carry(source, target):
    """What a mailbox does, without a network: every pending ciphertext goes over once. Returns them."""
    core, blobs = source._core, []
    for ident in core.server_pending():
        if core.store.outbox_entry(ident) is None:
            continue
        token = core.begin_attempt(ident)
        blobs.append(core.blob(ident, token))
        core.finish_attempt(ident, token, relayed=True)
        target._core.receive(blobs[-1])
    return blobs


@pytest.fixture
def pair(tmp_path):
    chats = [LocalChat(tmp_path / name, os.urandom(32), create=True, audio_modes=(16, 3, 4, 7, 8, 9)) for name in 'ab']
    cards = [chat.profile() for chat in chats]
    chats[0].trust_contact(cards[1]['public'], cards[1]['fingerprint'])
    chats[1].trust_contact(cards[0]['public'], cards[0]['fingerprint'])
    yield chats[0], chats[1], cards[0]['address'], cards[1]['address']
    for chat in chats:
        chat.close()


def test_account_contacts_and_error_codes(tmp_path, pair):
    alice, bob, a, b = pair
    card = alice.profile()
    assert card == contact_card(card['public']) and card['fingerprint'] == hashlib.sha256(bytes.fromhex(card['public'])).hexdigest()
    other = bob.profile()
    assert alice.contacts() == [other]
    assert alice.rename_contact(b, '  Мама ')['name'] == 'Мама' and alice.contacts()[0]['name'] == 'Мама'
    assert 'name' not in alice.rename_contact(b, '')
    for call, code in ((lambda: alice.trust_contact(other['public'], 'ab' * 32), 'fingerprint_mismatch'),
                       (lambda: alice.trust_contact(card['public'], card['fingerprint']), 'own_contact'),
                       (lambda: alice.trust_contact('zz', 'ab' * 32), 'invalid_input'),
                       (lambda: alice.rename_contact(b, 'a\u202eb'), 'invalid_input'),
                       (lambda: alice.rename_contact('cd' * 16, 'x'), 'unverified_contact'),
                       (lambda: alice.queue('cd' * 16, 'x'), 'unverified_contact'),
                       (lambda: alice.queue(b, ''), 'invalid_input'), (lambda: alice.queue(b, 'x' * 4097), 'invalid_input'),
                       (lambda: alice.queue(b, 'x', radio='yes'), 'invalid_input'),
                       (lambda: alice.queue_audio(b, 'not base64!'), 'invalid_input'),
                       (lambda: alice.queue_audio(b, b64(b'not ogg')), 'invalid_input'),
                       (lambda: alice.queue_radio(b, b64(bytes(8)), 7, False), 'invalid_input'),
                       (lambda: alice.queue_radio(b, b64(bytes(7)), 7, True), 'invalid_input'),
                       (lambda: alice.queue_file(b, 'a/b', b64(b'x')), 'invalid_input'),
                       (lambda: alice.queue_file(b, 'a', b64(bytes(120001))), 'invalid_input'),
                       (lambda: alice.edit_message(b, 'ab' * 32, 'x'), 'invalid_input'),
                       (lambda: alice.history(b, limit=0), 'invalid_input'), (lambda: alice.page(b, before=0), 'invalid_input'),
                       (lambda: alice.audio('ab' * 32), 'invalid_input'), (lambda: alice.mark_inbox(['x'], 'read'), 'invalid_input'),
                       (lambda: alice.mark_inbox([], 'starred'), 'invalid_input'), (lambda: alice.capabilities('cd' * 16), 'unverified_contact'),
                       (lambda: alice.request_sync(), 'delivery_unavailable'), (lambda: alice.radio_tick(), 'radio_unavailable'),
                       (lambda: alice.changes(0, 61), 'invalid_input')):
        with pytest.raises(LocalError, match=code):
            call()
    proof = alice.enrollment_proof('ab' * 16, b64(os.urandom(32)))
    assert proof['chat_public'] == card['public'] and len(proof['chat_signature']) == 128
    assert alice.delivery_state() == dict(attached=False) and alice.radio_status() == dict(attached=False)
    with pytest.raises(LocalError, match='store_unavailable'):
        LocalChat(tmp_path / 'a', os.urandom(32), create=True)          # An account already lives there.
    with pytest.raises(LocalError, match='store_unavailable'):
        LocalChat(tmp_path / 'nowhere', os.urandom(32), create=False)
    with pytest.raises(LocalError, match='invalid_input'):
        LocalChat(tmp_path / 'x', os.urandom(32), create='yes')


def test_conversation_from_the_applications_side(pair):
    alice, bob, a, b = pair
    revision = bob.changes(0, 0)
    first = alice.queue(b, 'Привет')
    assert alice.page(b)['messages'][0]['status'] == 'queued' and alice.conversations()[0]['last']['text'] == 'Привет'
    waiter = []
    thread = threading.Thread(target=lambda: waiter.append(bob.changes(revision, 10)))
    thread.start()
    carry(alice, bob)
    thread.join(5)
    assert waiter and waiter[0] > revision, 'a screen is woken by the change instead of asking again and again'
    carry(bob, alice)
    assert alice.page(b)['messages'][0]['status'] == 'recipient_stored'
    listing, = bob.conversations()
    assert (listing['address'], listing['unread'], listing['total'], listing['last']['text']) == (a, 1, 1, 'Привет')
    # The first message showed that the other application has this core; what voice it plays, it says when asked.
    assert listing['files'] is True and listing['audio_modes'] == [7, 8, 9, 16] and listing['radio'] is False
    assert alice.capabilities(b)['audio_modes'] == [3, 4, 7, 8, 9, 16]
    carry(alice, bob)
    assert bob.capabilities(a) == dict(files=True, audio_modes=[3, 4, 7, 8, 9, 16], radio=False)
    inbox, = bob.inbox()
    assert inbox == dict(id=first, peer=a, text='Привет', timestamp=inbox['timestamp'], read=False, notified=False, kind='text')
    assert bob.mark_inbox([first], 'notified') and bob.inbox()[0]['notified'] is True and bob.conversations()[0]['unread'] == 1
    assert bob.mark_conversation(a) == 1 and bob.inbox() == [] and bob.conversations()[0]['unread'] == 0
    # Voice in both kinds, a file, an edit.
    voice = os.urandom(4 * 50)
    radio_voice = alice.queue_radio(b, b64(voice), 3, True)
    opus = alice.queue_audio(b, b64(VOICE))
    document = alice.queue_file(b, 'список.txt', b64('молоко, хлеб'.encode()), 'купи')
    edited = alice.edit_message(b, first, 'Привет!')
    assert edited != first
    sent = carry(alice, bob)
    carry(bob, alice)
    messages = bob.page(a)['messages']
    assert [(message['kind'], message['text']) for message in messages] == [
        ('text', 'Привет!'), ('audio', ''), ('audio', ''), ('file', 'купи')]
    assert messages[0]['edited'] is True and messages[0]['revision'] == 1 and messages[1]['duration_ms'] == 2000
    assert bob.audio(radio_voice) == dict(audio=b64(voice), duration_ms=2000, mode=3)
    assert bob.audio(opus)['mode'] == 16 and base64.b64decode(bob.audio(opus)['audio'])[:4] == b'OggS'
    assert bob.file(document) == dict(name='список.txt', size=22, text='купи', data=b64('молоко, хлеб'.encode()))
    with pytest.raises(LocalError, match='invalid_input'):
        bob.file(opus)
    assert all(message['status'] == 'recipient_stored' for message in alice.page(b)['messages'])
    assert [item['id'] for item in bob.inbox()] == [first, radio_voice, opus, document]      # The edit reopened the first.
    # Paging: from the newest backwards for a chat screen, from the oldest as the first core did.
    for index in range(60):
        alice.queue(b, 'сообщение %d' % index)
    newest = alice.page(b, limit=50)
    assert len(newest['messages']) == 50 and newest['messages'][-1]['text'] == 'сообщение 59' and newest['before']
    older = alice.page(b, before=newest['before'], limit=50)
    assert len(older['messages']) == 14 and older['before'] is None and older['messages'][0]['text'] == 'Привет!'
    oldest = alice.history(b, offset=0, limit=50)
    assert oldest['total'] == 64 and oldest['next_offset'] == 50 and oldest['messages'][0]['id'] == first
    assert alice.history(b, offset=50, limit=50)['next_offset'] is None and alice.history('cd' * 16)['total'] == 0
    # Deleting is local and final: a copy that the node still holds does not bring the message back.
    revision = bob.changes(0, 0)
    assert bob.delete_message(document) is True and bob.delete_message(document) is False
    assert bob.changes(revision, 0) > revision
    assert [message['kind'] for message in bob.page(a)['messages']] == ['text', 'audio', 'audio']
    assert len(sent) == 4 and [bob._core.receive(blob) for blob in sent] == [False] * 4
    assert [message['kind'] for message in bob.page(a)['messages']] == ['text', 'audio', 'audio']
    # What has not left the device yet is not sent after it was deleted, and neither is its edit.
    core = alice._core
    unsent = alice.queue(b, 'не отправляй')
    alice.edit_message(b, unsent, 'совсем не отправляй')
    before = len(core.server_pending())
    assert alice.delete_message(unsent) is True and len(core.server_pending()) == before - 2
    assert len(carry(alice, bob)) == before - 2
    assert all(message['id'] != unsent for message in bob.page(a, limit=100)['messages'])
    assert bob.delete_conversation(a) == 63 and bob.page(a)['messages'] == [] and bob.conversations()[0]['total'] == 0
    assert bob.conversations()[0]['last'] is None and bob.contacts()[0]['address'] == a and bob.inbox() == []


def test_file_to_an_application_of_the_first_core_waits_and_says_why(pair):
    alice, bob, a, b = pair
    document = alice.queue_file(b, 'a.txt', b64(b'x'))
    low = alice.queue_radio(b, b64(bytes(4)), 3, True)
    normal = alice.queue_radio(b, b64(bytes(8)), 7, True)
    by_id = {message['id']: message for message in alice.page(b)['messages']}
    assert by_id[document]['hold'] == by_id[low]['hold'] == 'contact_update' and 'hold' not in by_id[normal]
    assert alice.capabilities(b) == dict(files=False, audio_modes=[7, 8, 9, 16], radio=False)
    carry(alice, bob)
    carry(bob, alice)
    carry(alice, bob)
    assert alice.capabilities(b) == dict(files=True, audio_modes=[3, 4, 7, 8, 9, 16], radio=False)
    assert all('hold' not in message for message in alice.page(b)['messages'])
    assert [message['kind'] for message in bob.page(a)['messages']] == ['audio', 'file', 'audio']
    assert alice.greet() == 0


def test_radio_and_carrier_are_attached_through_the_door(pair):
    alice, bob, a, b = pair
    written = []
    alice.attach_radio(written.append)
    with pytest.raises(LocalError, match='radio_already_attached'):
        alice.attach_radio(written.append)
    assert written[0] == b'\xc3' * 32 and alice.radio_status()['attached'] and not alice.radio_status()['ready']
    alice.radio_feed(b'device log line\r\n')
    alice.radio_tick()
    with pytest.raises(LocalError, match='invalid_input'):
        alice.radio_feed('text')
    alice.detach_radio()
    assert alice.radio_status() == dict(attached=False)

    class Carrier:
        on_hint = on_drop = None
        connected = watching = False
        route = None
        closed = 0

        def exchange(self, **options):
            from messenger.v2.mailbox import MailboxError
            raise MailboxError('unavailable')

        def release(self, timeout=5):
            self.closed += 1
            return True

        close = reset = release
    carrier = Carrier()
    assert alice.attach_carrier(lambda core: carrier, retry=.05, max_retries=0) is carrier
    with pytest.raises(LocalError, match='delivery_already_attached'):
        alice.attach_carrier(lambda core: carrier)
    assert alice.delivery_update(online=True, foreground=True) is True and alice.request_sync() is True
    deadline = time.monotonic() + 5
    while alice.delivery_state()['error'] != 'unavailable' and time.monotonic() < deadline:
        time.sleep(.02)
    state = alice.delivery_state()
    assert state['attached'] and state['error'] == 'unavailable' and state['failures'] >= 1
    alice.detach_carrier()
    assert alice.delivery_state() == dict(attached=False) and carrier.closed >= 1
    alice.close()
    for call in (alice.profile, alice.contacts, lambda: alice.queue(b, 'x')):
        with pytest.raises(LocalError, match='closed'):
            call()
    alice.close()


@pytest.mark.parametrize('failure,again', [(RuntimeError('nobody foresaw this'), True), ('access_denied', False)])
def test_after_an_error_nobody_foresaw_delivery_looks_again_by_itself(pair, failure, again):
    from messenger.v2.mailbox import ExchangeResult, MailboxError
    alice = pair[0]

    class Carrier:
        on_hint = on_drop = None
        connected = watching = False
        route = None

        def __init__(self):
            self.calls = 0

        def exchange(self, **options):
            self.calls += 1
            if self.calls == 1:
                raise failure if isinstance(failure, Exception) else MailboxError(failure)
            return ExchangeResult(0, 0, 0, 0, 0, False, False, False, 'ROUTE')

        def release(self, timeout=5):
            return True

        close = reset = release
    carrier = Carrier()
    alice.attach_carrier(lambda core: carrier, retry=.05, idle_poll=.1)
    try:
        assert alice.delivery_update(online=True, foreground=True) is True
        deadline = time.monotonic() + 5
        while alice.delivery_state()['error'] is None and time.monotonic() < deadline:
            time.sleep(.01)
        assert alice.delivery_state()['error'] == ('exchange_failed' if again else failure)
        # Nobody asks from here on. What the node refused waits for the owner; the unforeseen is tried again.
        deadline = time.monotonic() + (5 if again else .6)
        while carrier.calls < 2 and time.monotonic() < deadline:
            time.sleep(.01)
        state = alice.delivery_state()
        if again:
            assert carrier.calls >= 2 and state['error'] is None and state['result']['route'] == 'ROUTE'
        else:
            assert carrier.calls == 1 and state['error'] == failure and not state['pending']
    finally:
        alice.detach_carrier()


def test_signed_notices_of_a_pinned_publisher_and_the_support_sender(tmp_path):
    from messenger.chat import Chat
    from messenger.store import Store as FirstStore
    alice = LocalChat(tmp_path / 'alice', os.urandom(32), create=True, platform='android', version=71)
    core = alice._core
    me = alice.profile()
    stores = [FirstStore(tmp_path / name, os.urandom(32)) for name in ('publisher', 'friend')]
    publisher, friend = [Chat(store, durable_delivery=True, version=71) for store in stores]
    try:
        for chat in (publisher, friend):
            chat.trust_contact(bytes.fromhex(me['public']))
        card = contact_card(friend.public.hex())
        alice.trust_contact(card['public'], card['fingerprint'])
        now = int(time.time())

        def notice(sender=publisher, **changes):
            event = dict(dict(event_id='ab' * 16, revision=2, kind='update', title='Обновление', body='Вышла новая версия',
                              created=now, expires=now + 3600, platforms=['android'], min_version=1, max_version=99), **changes)
            ident = sender.queue_service(core.address, event)
            raw = bytes.fromhex(next(m['packed'] for m in sender.store.messages() if m['id'] == ident))
            return ident, core.address + lform.identity(core.public).encrypt(raw[16:])
        ident, blob = notice()
        with pytest.raises(ValueError):
            core.receive(blob)                                  # It stays on the node until the key is pinned.
        with pytest.raises(ValueError, match='not pinned'):
            core.receive(notice(friend)[1])                     # A contact is not a publisher.
        with pytest.raises(LocalError, match='invalid_input'):
            alice.pin_service_publisher('zz')
        assert alice.pin_service_publisher(publisher.public.hex()) is True
        assert core.receive(blob) is True and core.receive(blob) is False
        assert alice.inbox() == [] and alice.contacts() == [card]     # A publisher is not a contact.
        saved, = alice.service_events()
        address = publisher.address.hex()
        assert (saved['id'], saved['event_id'], saved['lxmf_id'], saved['publisher'], saved['title']) == (
            'lxmf:' + address + ':' + 'ab' * 16, 'ab' * 16, ident, address, 'Обновление')
        assert not saved['read'] and not saved['notified'] and not saved['notification_suppressed']
        # The publisher's first core gets its receipt in the form that it reads.
        receipt, = core.server_pending()
        token = core.begin_attempt(receipt)
        raw = core.blob(receipt, token)
        core.finish_attempt(receipt, token, relayed=True)
        publisher.receive(raw[:16] + publisher.identity.decrypt(raw[16:]))
        assert next(m for m in publisher.store.messages() if m['id'] == ident)['status'] == 'recipient_stored'
        assert core.server_pending() == []
        # An older or a changed copy, and one for another platform or version.
        for changes in (dict(revision=1), dict(body='Другой текст'), dict(platforms=['linux']),
                        dict(min_version=100, max_version=101)):
            with pytest.raises(ValueError):
                core.receive(notice(**changes)[1])
        assert alice.mark_events([saved['id']], 'read') and alice.service_events()[0]['read'] is True
        assert core.receive(notice(revision=3, body='Вышла версия новее')[1]) is True
        saved, = alice.service_events()
        assert (saved['revision'], saved['body'], saved['read']) == (3, 'Вышла версия новее', False)

        # The support sender: a contact by its signed binding only, and only while the binding lives.
        device = 'cd' * 16
        support = RNS.Identity()
        binding = dict(schema=1, device=device, chat_public=me['public'], sender_public=support.get_public_key().hex(),
                       revision=1, expires_at=now + 100, enabled=True)
        with pytest.raises(LocalError, match='invalid_input'):
            alice.accept_support_role(dict(binding, expires_at=now + 1000), device)
        assert alice.accept_support_role(binding, device) is True
        first, second = alice.contacts()
        helper = first['address']
        assert first['official_support'] is True and first['support_unavailable'] is False and second == card
        assert helper == lform.address(support.get_public_key()).hex()
        from messenger import codec
        greeting = codec.pack(support, core.public, 'Здравствуйте, это поддержка')
        assert core.receive(core.address + lform.identity(core.public).encrypt(greeting[16:])) is True
        listing = alice.conversations()
        assert listing[0]['address'] == helper and listing[0]['unread'] == 1 and listing[0]['official_support'] is True
        answer = alice.queue(helper, 'Спасибо')
        waiting = {core.store.outbox_entry(item)['peer'] for item in core.server_pending()}
        assert answer in core.server_pending() and waiting == {helper, address}     # And a receipt for the publisher.
        assert alice.capabilities(helper)['files'] is False
        # Revoked: the conversation stays readable, nothing more is sent to or taken from that sender.
        assert alice.accept_support_role(dict(binding, revision=2, enabled=False), device) is True
        first = alice.contacts()[0]
        assert first['official_support'] is False and first['support_unavailable'] is True
        assert {core.store.outbox_entry(item)['peer'] for item in core.server_pending()} == {address}
        assert alice.history(helper)['total'] == 2
        with pytest.raises(LocalError, match='unverified_contact'):
            alice.queue(helper, 'ещё вопрос')
        again = codec.pack(support, core.public, 'после отзыва')
        with pytest.raises(ValueError):
            core.receive(core.address + lform.identity(core.public).encrypt(again[16:]))
        with pytest.raises(LocalError, match='invalid_input'):
            alice.accept_support_role(dict(binding, revision=3, enabled=True), device)      # A revoked role does not return.
    finally:
        alice.close()
        for store in stores:
            store.close()


def first_account(root, key, *, durable=True):
    """An account as an application on the first core leaves it."""
    from messenger.chat import Chat
    from messenger.local import LocalChat as FirstLocal
    local = FirstLocal(root, key, create=True)
    local._chat.durable_delivery = durable
    return local, local._chat


def test_account_of_the_first_core_moves_once_with_everything_and_keeps_working(tmp_path):
    import LXMF
    from messenger.chat import Chat
    from messenger.store import Store as FirstStore
    from messenger.local import LocalChat as FirstLocal
    key = os.urandom(32)
    root = tmp_path / 'account'
    local, chat = first_account(root, key)
    peers = {}
    for name in ('bob', 'carol'):
        store = FirstStore(tmp_path / name, os.urandom(32))
        peers[name] = Chat(store, durable_delivery=True)
        card = contact_card(peers[name].public.hex())
        local.trust_contact(card['public'], card['fingerprint'])
        peers[name].trust_contact(chat.public)
    bob, carol = peers['bob'], peers['carol']
    b, c = bob.address.hex(), carol.address.hex()
    local.rename_contact(b, 'Боб')

    def deliver(sender, receiver, ident, *, relayed=True):
        token, raw = sender.store.begin_attempt(ident)
        sender.store.finish_attempt(ident, token, delivered=False, relayed=relayed)
        return receiver.receive(raw)

    confirmed = local.queue(b, 'доставлено и подтверждено')
    deliver(chat, bob, confirmed)
    for receipt in bob.store.pending_outbox():
        deliver(bob, chat, receipt)
    relayed = local.queue(b, 'на сервере, без подтверждения')
    token, _ = chat.store.begin_attempt(relayed)
    chat.store.relay_blob(relayed, lambda: bytes.fromhex(b) + os.urandom(150))
    chat.store.finish_attempt(relayed, token, delivered=False, relayed=True)
    waiting = local.queue(b, 'ещё в очереди')
    edited = local.queue(b, 'с опечаткой')
    deliver(chat, bob, edited)
    edit = local.edit_message(b, edited, 'без опечатки')
    voice_out = local.queue_radio(c, b64(os.urandom(8 * 25)), 7, True)
    incoming = bob.queue(chat.address, 'входящее прочитанное')
    deliver(bob, chat, incoming)
    local.mark_inbox([incoming], 'read')
    unread = bob.queue(chat.address, 'входящее непрочитанное')
    deliver(bob, chat, unread)
    changed = bob.queue(chat.address, 'исправят')
    deliver(bob, chat, changed)
    local.mark_inbox([changed], 'read')
    deliver(bob, chat, bob.queue(chat.address, 'исправлено', fields={LXMF.FIELD_CUSTOM_DATA: dict(
        fc=1, type='edit', target=changed, revision=2)}))
    orphan = 'ef' * 32
    deliver(bob, chat, bob.queue(chat.address, 'правка без оригинала', fields={LXMF.FIELD_CUSTOM_DATA: dict(
        fc=1, type='edit', target=orphan, revision=1)}))
    voice_in = carol.queue(chat.address, '', fields={LXMF.FIELD_AUDIO: [LXMF.AM_OPUS_OGG, VOICE]})
    deliver(carol, chat, voice_in)
    now = int(time.time())
    feed = dict(version=1, events=[dict(id='ab' * 16, kind='information', title='Новости', body='Текст', author='Служба',
                                        created=now - 10, expires=now + 3600, platforms=['android', 'linux'])])
    local.import_events(feed)
    expected = {address: local.history(address, limit=100) for address in (b, c)}
    expected_inbox = [item for item in local.inbox() if not item['read'] or not item['notified']]
    expected_events = local.service_events()
    expected_profile, expected_contacts = local.profile(), local.contacts()
    pending_receipts = [m['id'] for m in chat.store.messages() if m.get('kind') == 'stored' and m['status'] == 'queued']
    assert len(pending_receipts) == 6 and len(expected_inbox) == 3      # The first core confirms edits as well.
    local.close()
    before = (root / migrate.FIRST).read_bytes()

    with pytest.raises(LocalError, match='store_unavailable'):
        LocalChat(root, os.urandom(32), create=False)                   # A wrong key moves nothing...
    assert not (root / DATABASE).exists()                               # ...and leaves nothing behind.
    with pytest.raises(LocalError, match='store_unavailable'):
        LocalChat(root, key, create=True)                               # Enrollment never replaces an account.
    moved = LocalChat(root, key, create=False)
    # Nine visible messages; waiting: five of ours (two of them on the node without a receipt) and six receipts.
    assert moved.migrated == dict(contacts=2, messages=9, voice=2, pending=11, skipped=0)
    assert (root / migrate.FIRST).read_bytes() == before, 'the first store is only read'
    assert moved.profile() == expected_profile and moved.contacts() == expected_contacts
    for address in (b, c):
        got = moved.history(address, limit=100)
        assert got['total'] == expected[address]['total'] and got['next_offset'] is None
        for mine, first in zip(got['messages'], expected[address]['messages']):
            assert {name: mine.get(name) for name in first} == first and mine['kind'] == first.get('kind', 'text')
    assert [{name: item[name] for name in ('id', 'peer', 'text', 'timestamp', 'read', 'notified')} for item in moved.inbox()] == [
        {name: item[name] for name in ('id', 'peer', 'text', 'timestamp', 'read', 'notified')} for item in expected_inbox]
    assert moved.service_events() == expected_events
    assert moved.audio(voice_in) == dict(audio=b64(VOICE), duration_ms=moved.audio(voice_in)['duration_ms'], mode=16)
    listing = {item['address']: item for item in moved.conversations()}
    assert listing[b]['name'] == 'Боб' and listing[b]['unread'] == 2 and listing[c]['unread'] == 1
    assert moved._store.get('waiting-edits')[orphan]['text'] == 'правка без оригинала'

    # What the first core had queued goes out with its own signed bytes, so its id and receipts still match.
    core = moved._core
    pending = core.server_pending()
    assert relayed not in pending and {waiting, edit, voice_out} <= set(pending)
    sent = {}
    for ident in pending:
        entry = core.store.outbox_entry(ident)
        token = core.begin_attempt(ident)
        blob = core.blob(ident, token)
        core.finish_attempt(ident, token, relayed=True)
        target = bob if entry['peer'] == b else carol
        plain = target.identity.decrypt(blob[16:])
        assert plain is not None
        sent[ident] = target.receive(blob[:16] + plain)
    assert sent[waiting] is True and sent[voice_out] is True and sent[edit] is True
    assert {m['id']: m['text'] for m in bob.store.visible_messages() if m['id'] in (waiting, edited)} == {
        waiting: 'ещё в очереди', edited: 'без опечатки'}
    for peer in (bob, carol):
        for receipt in peer.store.pending_outbox():
            token, raw = peer.store.begin_attempt(receipt)
            peer.store.finish_attempt(receipt, token, delivered=False, relayed=True)
            core.receive(core.address + lform.identity(core.public).encrypt(raw[16:]))
    statuses = {message['id']: message['status'] for message in moved.history(b, limit=100)['messages']}
    assert statuses[waiting] == 'recipient_stored' and statuses[edited] == 'recipient_stored'
    assert moved.history(c)['messages'][0]['status'] == 'recipient_stored'
    assert statuses[relayed] == 'relayed' and core.store.outbox_entry(relayed)['retry_at'] > time.time()
    # Copies of old mail that the node still holds are recognised: nothing is shown twice or changed back.
    for record in bob.store.messages():
        if record['outgoing']:
            raw = bytes.fromhex(record['packed'])
            assert core.receive(core.address + lform.identity(core.public).encrypt(raw[16:])) is False
    after = moved.history(b, limit=100)
    assert after['total'] == expected[b]['total']
    assert [message['text'] for message in after['messages']] == [message['text'] for message in expected[b]['messages']]
    moved.queue(b, 'первое сообщение после переезда')
    moved.close()
    again = LocalChat(root, key, create=False)
    assert again.migrated is None and again.history(b, limit=100)['total'] == expected[b]['total'] + 1
    assert again._store.get('migrated')['messages'] == 9
    again.close()
    # The first core still opens its own file, as a rolled-back application would.
    old = FirstLocal(root, key, create=False)
    assert old.history(b, limit=100)['total'] == expected[b]['total']
    old.close()
    for store in (bob.store, carol.store):
        store.close()


def test_move_keeps_an_account_without_flags_read_and_the_support_conversation(tmp_path):
    from messenger.chat import Chat
    from messenger.store import Store as FirstStore
    key = os.urandom(32)
    root = tmp_path / 'account'
    store = FirstStore(root, key)
    chat = Chat(store)
    sender_store = FirstStore(tmp_path / 'support', os.urandom(32))
    sender = Chat(sender_store)
    sender.trust_contact(chat.public)
    # The support sender is a contact by its binding, not by the contact list.
    binding = dict(schema=1, device='ab' * 16, chat_public=chat.public.hex(), sender_public=sender.public.hex(), revision=1,
                   expires_at=int(time.time()) + 100, enabled=True)
    from messenger.support import accept
    accept(store, binding, 'ab' * 16, chat.public.hex())
    ident = sender.queue(chat.address, 'Здравствуйте, это поддержка')
    token, raw = sender.store.begin_attempt(ident)
    assert chat.receive(raw) is True
    with store._lock, store._db:
        store._db.execute("DELETE FROM records WHERE id='inbox'")      # As a history older than the flags.
    store.close()
    sender_store.close()
    moved = LocalChat(root, key, create=False)
    try:
        address = sender.address.hex()
        assert moved.migrated == dict(contacts=0, messages=1, voice=0, pending=0, skipped=0)
        card, = moved.contacts()
        assert card['address'] == address and card['official_support'] is True
        assert moved.history(address)['messages'][0]['text'] == 'Здравствуйте, это поддержка' and moved.inbox() == []
        reply = moved.queue(address, 'Спасибо')
        assert moved._core.server_pending() == [reply]
    finally:
        moved.close()


@pytest.mark.parametrize('stopped', ['file', 'tables', 'meta', 'cleanup', 'log'])
def test_a_move_that_was_cut_short_starts_again_at_the_next_opening(tmp_path, stopped):
    """An application is stopped at any moment. Whatever the first opening after an update left
    behind, the next one finds the account of the first core and moves it."""
    import sqlite3
    from messenger.v2.store import DATABASE, Store, discard_unsettled
    key = os.urandom(32)
    root = tmp_path / 'account'
    local, chat = first_account(root, key)
    card = contact_card(RNS.Identity().get_public_key().hex())
    local.trust_contact(card['public'], card['fingerprint'])
    sent = local.queue(card['address'], 'До обновления')
    profile = local.profile()
    local.close()
    second = root / DATABASE
    if stopped == 'file':                   # The file was made and nothing else.
        os.close(os.open(second, os.O_CREAT | os.O_RDWR, 0o600))
    elif stopped == 'tables':               # Some of the tables, and no record at all.
        os.close(os.open(second, os.O_CREAT | os.O_RDWR, 0o600))
        db = sqlite3.connect(second)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE contacts (conv BLOB PRIMARY KEY, sealed BLOB NOT NULL)')
        db.commit()
        db.close()
    elif stopped == 'meta':                 # A complete empty store: the move itself did not commit.
        Store(root, key, create=True).close()
    elif stopped == 'cleanup':              # The move failed and the process stopped before it cleared up.
        Store(root, os.urandom(32), create=True).close()
    else:                                   # The clearing up itself stopped: the database is gone, its log is not.
        other = tmp_path / 'other'
        stray = Store(other, os.urandom(32), create=True)
        stray.put('identity', 'of another account')
        (root / (DATABASE + '-wal')).write_bytes((other / (DATABASE + '-wal')).read_bytes())
        os.chmod(root / (DATABASE + '-wal'), 0o600)
        stray.close()
    assert second.exists() or stopped == 'log'
    moved = LocalChat(root, key, create=False)
    try:
        assert moved.migrated == dict(contacts=1, messages=1, voice=0, pending=1, skipped=0)
        assert moved.profile() == profile
        assert [item['id'] for item in moved.history(card['address'])['messages']] == [sent]
        after = moved.queue(card['address'], 'После обновления')
    finally:
        moved.close()
    # What was moved is an account now, and nothing removes it: neither this check nor another opening.
    assert discard_unsettled(root) is False
    again = LocalChat(root, key, create=False)
    try:
        assert again.migrated is None
        assert [item['id'] for item in again.history(card['address'])['messages']] == [sent, after]
    finally:
        again.close()


def test_only_a_store_without_an_account_is_ever_removed(tmp_path):
    from messenger.v2.store import DATABASE, Store, discard_unsettled
    key = os.urandom(32)
    # No store at all, and a directory that is not there.
    assert discard_unsettled(tmp_path / 'nothing') is False
    root = tmp_path / 'account'
    local, _ = first_account(root, key)
    local.close()
    assert discard_unsettled(root) is False and not (root / DATABASE).exists()
    # A store that another owner has open is that owner's to finish.
    held = Store(root, key, create=True)
    try:
        assert discard_unsettled(root) is False and (root / DATABASE).exists()
        # The opening that finds it busy fails without touching it, and leaves the account of the first core.
        with pytest.raises(LocalError, match='store_unavailable'):
            LocalChat(root, key, create=False)
        assert (root / DATABASE).exists()
    finally:
        held.close()
    # Bytes that are not a store are not known to be empty: they stay, and the opening refuses them as before.
    assert discard_unsettled(root) is True
    (root / DATABASE).write_bytes(b'not a database' * 400)
    os.chmod(root / DATABASE, 0o600)
    assert discard_unsettled(root) is False
    with pytest.raises(LocalError, match='store_unavailable'):
        LocalChat(root, key, create=False)
    assert (root / DATABASE).read_bytes() == b'not a database' * 400
    # An enrollment that was cut short has no account of the first core behind it: it is not made again silently.
    fresh = tmp_path / 'fresh'
    Store(fresh, key, create=True).close()
    with pytest.raises(LocalError, match='store_unavailable'):
        LocalChat(fresh, key, create=False)
    assert (fresh / DATABASE).exists()
    with pytest.raises(LocalError, match='store_unavailable'):
        LocalChat(fresh, key, create=True)
    assert (fresh / DATABASE).exists()


def test_benchmark_against_the_first_core_runs(capsys):
    from messenger.v2 import bench
    bench.main(50)
    lines = capsys.readouterr().out.splitlines()
    table = {line[:40].strip(): line[40:].split() for line in lines if line.startswith(('Список', 'Открыть', 'Принять'))}
    assert len(table) == 3 and all(len(cells) == 3 and all(float(cell) > 0 for cell in cells) for cells in table.values())
    sizes = [line.split() for line in lines if line.startswith('Текст «Привет»')]
    assert sizes and sizes[0][2:5] == ['208', '53', '(112)']
