"""Python side of the real Android source on the second core; device/JNI acceptance is separate."""
import array
import ast
import base64
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import sys
import threading
import time

import pytest
import RNS
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from messenger.v2.errors import LocalError
from messenger.v2.local import LocalChat, contact_card
from messenger.v2.store import DATABASE

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'clients/android/app/src/main/python'


@pytest.fixture
def bridge(monkeypatch, chat_runtime):
    monkeypatch.syspath_prepend(str(SOURCE))
    module = importlib.import_module('fc_chat_store')
    # The suite already owns RNS; Android's real singleton is checked on-device.
    monkeypatch.setattr(module, 'initialize', lambda _: None)
    return module


def invoke(session, operation, **arguments):
    return json.loads(session.invoke(operation, json.dumps(arguments)))


def value(session, operation, **arguments):
    result = invoke(session, operation, **arguments)
    assert result['ok'], result
    return result['value']


def test_java_callback_store_format_matches_desktop(tmp_path, bridge):
    key = bytes(range(32))
    cipher = AESGCM(key)  # Implements the Java callback shape without its key getter.
    assert cipher.encrypt(bytes(range(12)), 'Привет 🙂'.encode(), b'fc-chat-v1:meta').hex() == \
        '979d079b155d12a95df446099119e7f401122ae76e1ee9b7a79a9727cca64570f5'
    session = bridge.Session(str(tmp_path/'chat'), str(tmp_path/'runtime'), cipher, True, platform='android', version=119)
    peer = contact_card(RNS.Identity().get_public_key().hex())
    try:
        profile = value(session, 'profile')
        assert invoke(session, 'trust_contact', public=peer['public'], fingerprint=peer['fingerprint'])['ok']
        assert invoke(session, 'queue', address=peer['address'], text='Private 🙂')['ok']
        before = value(session, 'history', address=peer['address'], offset=0, limit=50)
        assert len(before['messages']) == 1 and before['total'] == 1 and before['next_offset'] is None
        assert set(before['messages'][0]) == {'id', 'peer', 'text', 'timestamp', 'outgoing', 'status', 'kind', 'seq'}
        assert before['messages'][0]['status'] == 'queued'
    finally:
        session.close()
    # An account that starts on this core has the store of format 2 only, and nothing readable in it.
    assert sorted(path.name for path in (tmp_path/'chat').iterdir() if not path.name.startswith('.')) == [DATABASE]
    assert 'Private'.encode() not in (tmp_path/'chat'/DATABASE).read_bytes()
    with pytest.raises(LocalError):
        LocalChat(tmp_path/'chat', b'x'*32, create=False)
    desktop = LocalChat(tmp_path/'chat', key, create=False)
    try:
        assert desktop.profile() == profile
        assert desktop.history(peer['address']) == before
    finally:
        desktop.close()
    session.close()
    assert invoke(session, 'profile') == {'ok': False, 'error': 'closed'}


@pytest.mark.parametrize('operation,payload', [
    ('close', '{}'), ('__getattribute__', '{}'), ('profile', '{"key":1}'),
    ('configure_delivery', '{}'), ('delivery_update', '{}'),
    ('enrollment_proof', '{}'), ('watch', '{}'), ('wait', '{}'), ('changes', '{}'), ('attach_radio', '{}'),
    ('pin_service_publisher', '{}'), ('accept_support_role', '{}'), ('save_setting', '{}'),
    ('queue', '{"address":1,"address":2,"text":"x"}'), ('history', '[]'),
    ('queue', '{'), ('profile', 'x'*32769), ('profile', '\ud800'),
    ('view', '{"address":null}'), ('view', '{"address":1,"end":null,"pages":1}'),
    ('view', '{"address":null,"end":"7","pages":1}'), ('view', '{"address":null,"end":null,"pages":0}'),
    ('view', '{"address":null,"end":null,"pages":9}'), ('view', '{"address":null,"end":null,"pages":true}'),
    ('page', '{"address":"00","before":null,"limit":50}'),
])
def test_bridge_rejects_non_api_requests_without_tracebacks(tmp_path, bridge, operation, payload):
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=119)
    try:
        assert json.loads(session.invoke(operation, payload)) == {'ok': False, 'error': 'invalid_input'}
        assert invoke(session, 'profile')['ok']
    finally:
        session.close()


def test_every_named_operation_is_a_public_method_of_the_account(bridge):
    for operation in bridge.SIGNATURES:
        if operation not in ('preview_contact', 'view'):
            assert callable(getattr(LocalChat, operation)) and not operation.startswith('_')
    # What only the trusted Java owner may call never has a name in the JSON API.
    assert not set(bridge.SIGNATURES) & {'configure_delivery', 'pin_publisher', 'accept_support', 'accept_subscription',
                                           'enrollment_proof', 'delivery_update', 'close', 'watch'}


def test_the_application_carries_every_module_that_its_messenger_imports():
    """The application is built from the files that ``chat-python.gradle`` names one by one, RNS and pyserial."""
    gradle = (ROOT / 'clients/android/chat-python.gradle').read_text()

    def named(variable):
        return re.findall(r"'([^']+)'", re.search(r'def %s = \[(.*?)\]' % variable, gradle, re.S).group(1))

    carried = ({'messenger/' + name for name in named('chatShared')}
               | {'messenger/v2/' + name for name in named('chatCore')})
    assert all((ROOT / name).is_file() for name in carried)
    # The first core and the library of its message form stay out of the application: the acceptance app alone asks
    # for them, to make an account as an earlier version left it.
    assert not carried & {'messenger/' + name for name in ('codec.py', 'chat.py', 'store.py', 'local.py', 'mailbox.py',
                                                           'delivery.py', 'routed.py')}
    assert [line.strip() for line in gradle.splitlines() if 'lxmf==' in line] == [
        "if (chatFirstCore) pip { install 'lxmf==1.1.1' }"]
    application = (ROOT / 'clients/android/app/build.gradle').read_text()
    assert 'chatFirstCore' not in application
    assert [item.split('==')[0] for item in re.findall(r"install '([^']+)'", application)] == ['rns', 'pyserial']
    assert 'ext.chatFirstCore = true' in (ROOT / 'clients/android/chat-runtime/app/build.gradle').read_text()

    def file_of(parts):
        base = ROOT.joinpath(*parts)
        if base.with_suffix('.py').is_file():
            return '/'.join(parts) + '.py'
        return '/'.join(parts) + '/__init__.py' if (base / '__init__.py').is_file() else None

    own = {item.stem for item in SOURCE.glob('*.py')}
    missing, libraries = set(), set()
    for name in sorted(carried) + sorted(str(item.relative_to(ROOT)) for item in SOURCE.glob('*.py')):
        package = name.split('/')[:-1] if name.startswith('messenger/') else []
        for node in ast.walk(ast.parse((ROOT / name).read_text())):
            if isinstance(node, ast.Import):
                found = [alias.name.split('.') for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = (package[:len(package) - node.level + 1] if node.level else []) + (
                    node.module.split('.') if node.module else [])
                found = [base] + [base + [alias.name] for alias in node.names if file_of(base + [alias.name])]
                if file_of(base) == 'messenger/support.py':
                    # ``contacts`` there serves the first core alone and reads its codec.
                    assert {alias.name for alias in node.names} <= {'accept', 'active'}
            else:
                continue
            for parts in found:
                if parts[0] == 'messenger':
                    if file_of(parts) not in carried:
                        missing.add((name, '.'.join(parts)))
                elif parts[0] not in sys.stdlib_module_names and parts[0] not in own:
                    libraries.add(parts[0])
    assert missing == {('messenger/support.py', 'messenger.codec')}
    # ``cryptography`` is used where a system has it. A phone has none: the store gets the cipher of the Java key
    # store, and messages are sealed by the portable code of the core.
    assert libraries == {'RNS', 'cryptography'}


def test_cipher_injection_does_not_import_python_cryptography(tmp_path, bridge, monkeypatch):
    cipher = AESGCM(b'x'*32)
    # Force the same missing-module condition as the Android package.
    monkeypatch.setitem(sys.modules, 'cryptography', None)
    monkeypatch.setitem(sys.modules, 'cryptography.hazmat.primitives.ciphers.aead', None)
    session = bridge.Session(str(tmp_path/'chat'), 'unused', cipher, True, platform='android', version=119)
    try:
        assert invoke(session, 'profile')['ok']
    finally:
        session.close()


def test_native_enrollment_proof_is_domain_separated_and_uses_persisted_identity(tmp_path, bridge):
    from messenger.admission import message
    device = 'ab' * 16
    nonce = base64.b64encode(b'n' * 32).decode()
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=119)
    try:
        card = value(session, 'profile')
        result = json.loads(session.enrollment_proof(device, nonce))
        assert set(result) == {'chat_public', 'chat_signature'}
        assert result['chat_public'] == card['public']
        identity = RNS.Identity(create_keys=False); identity.load_public_key(bytes.fromhex(card['public']))
        signature = bytes.fromhex(result['chat_signature'])
        assert identity.validate(signature, message(card['public'], device, nonce))
        assert not identity.validate(signature, message(card['public'], 'cd'*16, nonce))
    finally: session.close()
    resumed = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), False, platform='android', version=119)
    try: assert json.loads(resumed.enrollment_proof(device, nonce)) == result
    finally: resumed.close()


@pytest.fixture
def earlier(monkeypatch, bridge):
    """The account that the acceptance application makes on a phone with the first core (see its source)."""
    monkeypatch.syspath_prepend(str(SOURCE.parents[3] / 'chat-runtime/app/src/main/python'))
    module = importlib.import_module('fc_earlier_account')
    monkeypatch.setattr(module, 'initialize', lambda _: None)
    return module


def test_account_of_the_first_core_opens_with_its_conversation_and_contacts(tmp_path, bridge, earlier):
    key = os.urandom(32)
    cipher = AESGCM(key)
    root = tmp_path / 'chat-store'
    made = json.loads(earlier.make(str(root), 'unused', cipher, str(tmp_path / 'other'), 129))
    address, profile, contacts, history = (made[name] for name in ('address', 'profile', 'contacts', 'history'))
    unread, voice, waiting = (made[name] for name in ('unread', 'voice', 'waiting'))
    assert [item['text'] for item in history['messages']] == [
        'Отправлено до обновления', 'Прочитанное входящее', 'Новое входящее', '', 'Ещё не ушло']
    assert [item['status'] for item in history['messages']] == ['recipient_stored', 'received', 'received', 'queued', 'queued']
    first = root / 'history.sqlite'
    before = hashlib.sha256(first.read_bytes()).hexdigest()

    # A resume with another key moves nothing and leaves no half-made store.
    with pytest.raises(LocalError, match='store_unavailable'):
        bridge.Session(str(root), 'unused', AESGCM(os.urandom(32)), False, platform='android', version=131)
    assert not (root / DATABASE).exists()
    # Enrollment never replaces an account that is already there.
    with pytest.raises(LocalError, match='store_unavailable'):
        bridge.Session(str(root), 'unused', cipher, True, platform='android', version=131)
    assert not (root / DATABASE).exists()

    session = bridge.Session(str(root), 'unused', cipher, False, platform='android', version=131)
    try:
        # Five visible messages; still to send: the voice message, the last text and two receipts for what came in.
        assert session.local.migrated == dict(contacts=1, messages=5, voice=1, pending=4, skipped=0)
        assert value(session, 'profile') == profile
        assert value(session, 'contacts') == contacts and contacts[0]['name'] == 'Подруга'
        moved = value(session, 'history', address=address, offset=0, limit=100)
        assert [(item['id'], item['text'], item['outgoing'], item['status']) for item in moved['messages']] == \
            [(item['id'], item['text'], item['outgoing'], item['status']) for item in history['messages']]
        assert [item['id'] for item in value(session, 'inbox') if not item['read']] == [unread]
        audio = value(session, 'audio', message_id=voice)
        assert audio['mode'] == 7 and len(base64.b64decode(audio['audio'])) == 200
        conversation, = value(session, 'conversations')
        assert conversation['name'] == 'Подруга' and conversation['unread'] == 1 and conversation['total'] == 5
        assert conversation['last']['id'] == waiting
        # The account goes on working: a new message is saved in the new store alone.
        new = value(session, 'queue', address=address, text='После обновления')
        assert value(session, 'history', address=address, offset=0, limit=100)['total'] == 6
    finally:
        session.close()
    assert hashlib.sha256(first.read_bytes()).hexdigest() == before, 'the store of the first core is only read'

    again = bridge.Session(str(root), 'unused', cipher, False, platform='android', version=131)
    try:
        assert again.local.migrated is None                     # Moved once.
        messages = value(again, 'history', address=address, offset=0, limit=100)['messages']
        assert [item['id'] for item in messages][-2:] == [waiting, new]
    finally:
        again.close()


def test_the_screens_of_the_application_get_answers_in_the_shape_they_read(tmp_path, bridge):
    """The Java of the application asks as it did with the first core. Whatever that core answered is
    still in the answer, under the same name and of the same type; the second core only adds fields."""
    from messenger.local import LocalChat as FirstLocal, LocalError as FirstError
    cipher = AESGCM(os.urandom(32))
    first = FirstLocal(str(tmp_path / 'first'), create=True, cipher=cipher, platform='android', version=131)
    first._chat.durable_delivery = True
    session = bridge.Session(str(tmp_path / 'second'), 'unused', cipher, True, platform='android', version=131)
    other = FirstLocal(str(tmp_path / 'other'), os.urandom(32), create=True)
    other._chat.durable_delivery = True
    card = other.profile()
    address = card['address']
    frames = base64.b64encode(os.urandom(8 * 25)).decode()
    opus = base64.b64encode((Path(__file__).parent / 'fixtures/voice-tone.opus').read_bytes()).decode()

    def was(operation, **arguments):
        try:
            return json.loads(json.dumps(dict(ok=True, value=getattr(first, operation)(**arguments))))
        except FirstError as error:
            return dict(ok=False, error=str(error))

    def covers(now, before):
        if isinstance(before, dict):
            return isinstance(now, dict) and all(name in now and covers(now[name], item) for name, item in before.items())
        if isinstance(before, list):
            return isinstance(now, list) and len(now) == len(before) and all(map(covers, now, before))
        return type(now) is type(before)

    def same(operation, **arguments):
        before, now = was(operation, **arguments), invoke(session, operation, **arguments)
        assert before['ok'] == now['ok'] and before.get('error') == now.get('error'), (operation, before, now)
        assert covers(now.get('value'), before.get('value')), (operation, before, now)
        return before.get('value'), now.get('value')

    def each(operation, old, new):
        """The same request about the message of each account: the names of messages differ."""
        before, now = was(operation, **old), invoke(session, operation, **new)
        assert before['ok'] == now['ok'] and before.get('error') == now.get('error'), (operation, before, now)
        assert covers(now.get('value'), before.get('value')), (operation, before, now)
        return before.get('value'), now.get('value')

    accounts = [(first.profile(), first._chat.receive), (value(session, 'profile'), session.local._core.receive_lxmf)]

    def incoming(make):
        """The other side sends the same to each account, in the form that released applications write."""
        made = []
        for own, receive in accounts:
            made.append(make(own['address'], len(made)))
            token, raw = other._store.begin_attempt(made[-1])
            other._store.finish_attempt(made[-1], token, delivered=False, relayed=True)
            receive(raw)
        return made

    try:
        for own, _ in accounts:
            other.trust_contact(own['public'], own['fingerprint'])
        assert same('profile')[0].keys() == {'address', 'public', 'fingerprint'}
        assert same('contacts') == ([], [])
        same('trust_contact', public=card['public'], fingerprint=card['fingerprint'])
        same('rename_contact', address=address, name='Подруга')
        assert same('contacts')[1][0]['name'] == 'Подруга'
        same('queue', address=address, text='Привет')
        got = incoming(lambda to, _: other.queue(to, 'Входящее с опечаткой'))
        incoming(lambda to, index: other.edit_message(to, got[index], 'Входящее'))
        incoming(lambda to, _: other.queue_radio(to, frames, 7, True))
        incoming(lambda to, _: other.queue_audio(to, opus))
        # Everything that came in is unread: the answers have the same messages in the same order.
        before, now = same('inbox')
        assert [item['text'] for item in now] == [item['text'] for item in before] == ['Входящее', '', '']
        assert all(not item['read'] and not item['notified'] for item in now)
        each('mark_inbox', dict(ids=[before[0]['id']], flag='notified'), dict(ids=[now[0]['id']], flag='notified'))
        before, now = same('inbox')
        assert [item['notified'] for item in now] == [item['notified'] for item in before] == [True, False, False]
        voices = same('queue_radio', address=address, audio=frames, mode=7, confirmed=True)
        tones = same('queue_audio', address=address, audio=opus)
        for ids in (voices, tones):
            each('audio', dict(message_id=ids[0]), dict(message_id=ids[1]))
        typo = same('queue', address=address, text='Опечатка')
        each('edit_message', dict(address=address, message_id=typo[0], text='Исправлено'),
             dict(address=address, message_id=typo[1], text='Исправлено'))
        before, now = same('history', address=address, offset=0, limit=50)
        assert [(item['text'], item['outgoing'], item['status'], item.get('kind', 'text'), item.get('duration_ms'),
                 item.get('edited')) for item in now['messages']] == \
            [(item['text'], item['outgoing'], item['status'], item.get('kind', 'text'), item.get('duration_ms'),
              item.get('edited')) for item in before['messages']]
        assert [item.get('kind', 'text') for item in before['messages']] == ['text', 'text', 'audio', 'audio', 'audio', 'audio', 'text']
        same('history', address=address, offset=5, limit=1)         # As the list of conversations asks for the last one.
        # What was read: the first core went on returning it, this one returns what is still unread, which is
        # all that the application counts and notifies about.
        each('mark_inbox', dict(ids=[before['messages'][1]['id']], flag='read'), dict(ids=[now['messages'][1]['id']], flag='read'))
        before, now = was('inbox')['value'], value(session, 'inbox')
        assert [item['text'] for item in before if not item['read']] == [item['text'] for item in now] == ['', '']
        assert all(covers(item, before[0]) for item in now)
        same('service_events')
        same('subscription_status', device='ab' * 16)
        assert same('delivery_state') == (dict(attached=False), dict(attached=False))
        # Refusals have the same names.
        for operation, arguments in (
                ('request_sync', {}), ('queue', dict(address='00' * 16, text='x')), ('queue', dict(address=address, text='')),
                ('queue', dict(address=address, text='x' * 5000)), ('history', dict(address='zz', offset=0, limit=50)),
                ('history', dict(address=address, offset=0, limit=500)), ('history', dict(address='00' * 16, offset=0, limit=50)),
                ('history', dict(address=address, offset=1000, limit=50)),
                ('trust_contact', dict(public=card['public'], fingerprint='00' * 32)),
                ('rename_contact', dict(address='00' * 16, name='x')), ('audio', dict(message_id='00' * 32)),
                ('edit_message', dict(address=address, message_id='00' * 32, text='x')),
                ('mark_inbox', dict(ids=['00' * 32], flag='read')), ('mark_inbox', dict(ids=[], flag='bad')),
                ('mark_events', dict(ids=['00' * 16], flag='read')), ('mark_events', dict(ids=[], flag='bad')),
                ('queue_radio', dict(address=address, audio=frames, mode=7, confirmed=False)),
                ('queue_radio', dict(address=address, audio=frames, mode=16, confirmed=True)),
                ('queue_audio', dict(address=address, audio=frames)), ('subscription_status', dict(device='wrong'))):
            same(operation, **arguments)
        own = [dict(public=profile['public'], fingerprint=profile['fingerprint']) for profile, _ in accounts]
        assert each('trust_contact', *own) == (None, None) and invoke(session, 'trust_contact', **own[1])['error'] == 'own_contact'

        # With a mailbox attached and nothing allowed yet, the state has every field that the application reads.
        class Idle:
            connected = watching = False
            route = None

            def exchange(self, *args, **options):
                raise AssertionError('Nothing may be exchanged while the application is offline')

            def release(self, timeout=None):
                return True

            close = reset = release
        first.attach_carrier(lambda chat: Idle())
        session.local.attach_carrier(lambda core: Idle())
        for online in (False, True):
            first.delivery_update(online=online, foreground=False)
            session.delivery_update(online, False)
            before, now = same('delivery_state')
            assert {name: now[name] for name in before} == before
            # Coming online leaves a check to do; it starts once the application may use the network.
            assert before == dict(attached=True, online=online, foreground=False, pending=online, running=False,
                                  closed=False, attempts=0, failures=0, result=None, error=None)
        assert same('request_sync') == (True, True)
    finally:
        first.close()
        session.close()
        other.close()


def test_the_screen_gets_everything_in_one_request_and_is_told_about_a_change(tmp_path, bridge):
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=131)
    peer = contact_card(RNS.Identity().get_public_key().hex())
    other = contact_card(RNS.Identity().get_public_key().hex())
    try:
        empty = value(session, 'view', address=None, end=None, pages=1)
        assert empty['conversations'] == [] and empty['page'] is None and set(empty) == {'revision', 'conversations', 'page'}
        assert value(session, 'revision') == empty['revision']
        for card in (peer, other):
            value(session, 'trust_contact', public=card['public'], fingerprint=card['fingerprint'])
        first = value(session, 'queue', address=peer['address'], text='Первое')
        second = value(session, 'queue', address=peer['address'], text='Второе')
        chats = value(session, 'view', address=None, end=None, pages=1)
        assert chats['revision'] > empty['revision'] and chats['page'] is None
        assert [item['address'] for item in chats['conversations']] == [peer['address'], other['address']]
        assert chats['conversations'][0]['last']['id'] == second and chats['conversations'][0]['total'] == 2
        assert chats['conversations'][1]['last'] is None
        # An open conversation gets its own card alone: the name, what the contact's application can take, and
        # how much is unread, by which the screen marks the conversation read.
        view = value(session, 'view', address=peer['address'], end=None, pages=1)
        assert view['conversations'] == chats['conversations'][:1] and view['conversations'][0]['unread'] == 0
        assert [item['id'] for item in view['page']['messages']] == [first, second]
        assert view['page']['before'] is None and set(view['page']) == {'messages', 'before'}
        assert value(session, 'view', address='00' * 16, end=None, pages=1)['conversations'] == []
        assert value(session, 'page', address=peer['address'], before=view['page']['messages'][1]['seq'], limit=50)[
            'messages'][0]['id'] == first

        # The store tells about every change by itself, on the thread that made it: nobody asks every two seconds.
        class Listener:
            def __init__(self):
                self.heard = []

            def changed(self, revision):
                self.heard.append((revision, threading.get_ident()))

        listener = Listener()
        session.watch(listener)
        assert listener.heard == []
        third = value(session, 'queue', address=other['address'], text='Третье')
        assert [revision for revision, _ in listener.heard] == [value(session, 'revision')] and listener.heard[0][
            0] > view['revision']
        assert listener.heard[0][1] == threading.get_ident()
        # A listener that fails loses nothing: the message is saved and the next change is told again.
        failing = type('Failing', (), {'changed': lambda self, revision: 1 / 0})()
        session.watch(failing)
        fourth = value(session, 'queue', address=other['address'], text='Четвёртое')
        assert len(listener.heard) == 2 and value(session, 'delete_message', message_id=fourth) is True
        assert len(listener.heard) == 3

        # A small file, with its name and caption, and what the contact's application can take.
        data = os.urandom(3000)
        assert value(session, 'capabilities', address=other['address'])['files'] is False
        ident = value(session, 'queue_file', address=other['address'], name='схема.pdf',
                      data=base64.b64encode(data).decode(), text='Подпись')
        saved = value(session, 'file', message_id=ident)
        assert saved['name'] == 'схема.pdf' and saved['size'] == 3000 and saved['text'] == 'Подпись'
        assert base64.b64decode(saved['data']) == data
        # A name as a file manager gives it: what the core does not take in a display name is replaced, not refused.
        named = value(session, 'queue_file', address=other['address'], name=' отчёт/2026\\12\u202e:1.pdf\n',
                      data=base64.b64encode(b'x').decode(), text='')
        assert value(session, 'file', message_id=named)['name'] == 'отчёт_2026_12_:1.pdf_'
        assert value(session, 'delete_message', message_id=named) is True
        for name in (7, None, ['a.txt']):
            assert invoke(session, 'queue_file', address=other['address'], name=name,
                          data=base64.b64encode(b'x').decode(), text='') == {'ok': False, 'error': 'invalid_input'}
        assert invoke(session, 'queue_file', address=other['address'], name='big.bin',
                      data=base64.b64encode(bytes(120001)).decode(), text='') == {'ok': False, 'error': 'invalid_input'}
        assert invoke(session, 'file', message_id=third) == {'ok': False, 'error': 'invalid_input'}
        # A screen that still asks for the conversation as the first core gave it shows the file by its name.
        shown = value(session, 'history', address=other['address'], offset=1, limit=50)['messages'][0]
        assert shown['id'] == ident and shown['kind'] == 'file' and shown['text'] == '\U0001F4CE схема.pdf\nПодпись'
        newest = value(session, 'page', address=other['address'], before=None, limit=50)['messages'][-1]
        assert (newest['id'], newest['name'], newest['size'], newest['text']) == (ident, 'схема.pdf', 3000, 'Подпись')

        # Deleting touches this device only: one message, then the whole conversation; the contact stays.
        assert value(session, 'delete_message', message_id=first) is True
        assert [item['id'] for item in value(session, 'page', address=peer['address'], before=None, limit=50)[
            'messages']] == [second]
        assert value(session, 'delete_conversation', address=other['address']) == 2
        after = value(session, 'view', address=None, end=None, pages=1)
        assert {item['address']: item['total'] for item in after['conversations']} == {peer['address']: 1,
                                                                                       other['address']: 0}
        assert value(session, 'mark_conversation', address=peer['address'], flag='read') == 0
    finally:
        session.close()
    with pytest.raises(LocalError, match='closed'):
        session.watch(listener)


def test_a_long_conversation_comes_to_the_screen_as_a_window_of_pages(tmp_path, bridge):
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, platform='android', version=131)
    peer = contact_card(RNS.Identity().get_public_key().hex())
    try:
        value(session, 'trust_contact', public=peer['public'], fingerprint=peer['fingerprint'])
        sent = [value(session, 'queue', address=peer['address'], text='Сообщение %d' % number) for number in range(120)]

        def window(end, pages):
            page = value(session, 'view', address=peer['address'], end=end, pages=pages)['page']
            return [item['id'] for item in page['messages']], page

        # The newest page, then as many more as the person asked for by going back; all of them oldest first.
        ids, page = window(None, 1)
        assert ids == sent[70:] and page['before'] == page['messages'][0]['seq']
        ids, page = window(None, 2)
        assert ids == sent[20:] and page['before'] == page['messages'][0]['seq']
        ids, page = window(None, 3)
        assert ids == sent and page['before'] is None
        assert window(None, bridge.WINDOW)[0] == sent
        # A window that ends before a message: what the screen shows after it went far back.
        newest = window(None, 1)[1]['messages']
        ids, page = window(newest[0]['seq'], 1)
        assert ids == sent[20:70] and page['before'] == page['messages'][0]['seq']
        ids, page = window(newest[0]['seq'], 2)
        assert ids == sent[:70] and page['before'] is None
        # A message that is deleted leaves no hole in a page: the page is filled from further back.
        assert value(session, 'delete_message', message_id=sent[100]) is True
        ids, page = window(None, 1)
        assert ids == sent[69:100] + sent[101:] and len(ids) == 50
        assert invoke(session, 'view', address=peer['address'], end=0, pages=1) == {'ok': False, 'error': 'invalid_input'}
    finally:
        session.close()


def carry(source, target):
    """What a mailbox does, without a network: everything that one account has for the other reaches it once."""
    core = source._core
    for ident in core.server_pending():
        entry = core.store.outbox_entry(ident)
        if entry is None or entry['peer'] != target._core.address.hex():
            continue
        token = core.begin_attempt(ident)
        blob = core.blob(ident, token)
        core.finish_attempt(ident, token, relayed=True)
        target._core.receive(blob)


def test_the_application_tells_its_contacts_which_voice_modes_it_plays(tmp_path, bridge):
    """The application names the voice modes that its codec really makes, the light ones among them. The
    application of a contact learns them in the first exchange, and the screen reads from the card of the
    conversation which mode it may record for this contact."""
    played = array.array('i', [16, 7, 8, 9, 3, 4])      # As the application names them: an array of Java, not a list.
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, 'android', 131, played)
    plain = bridge.Session(str(tmp_path/'plain'), 'unused', AESGCM(b'y'*32), True, platform='android', version=131)
    contact = LocalChat(tmp_path/'contact', os.urandom(32), create=True, audio_modes=(16, 3, 4, 7, 8, 9))
    light = base64.b64encode(os.urandom(4 * 25)).decode()       # A second at 700 bit/s: 25 frames, a hundred bytes.
    try:
        assert session.local._core.audio_modes == [3, 4, 7, 8, 9, 16]
        assert plain.local._core.audio_modes == [7, 8, 9, 16]
        card = contact.profile()
        accounts = [(account, value(account, 'profile')) for account in (session, plain)]
        for account, own in accounts:
            value(account, 'trust_contact', public=card['public'], fingerprint=card['fingerprint'])
            contact.trust_contact(own['public'], own['fingerprint'])
            # Nothing is known about an application that has not written yet: only what every application plays.
            before = value(account, 'view', address=card['address'], end=None, pages=1)['conversations'][0]
            assert before['files'] is False and before['audio_modes'] == [7, 8, 9, 16]
            contact.queue(own['address'], 'Привет')
        for account, own in accounts:
            carry(contact, account.local)       # The first message says that the contact has the new messenger...
            carry(account.local, contact)       # ...so this application asks and says what it plays itself...
            carry(contact, account.local)       # ...and the contact answers.
            after = value(account, 'view', address=card['address'], end=None, pages=1)['conversations'][0]
            assert after['files'] is True and after['audio_modes'] == [3, 4, 7, 8, 9, 16]
        # The contact was told exactly what each application named.
        assert contact.capabilities(accounts[0][1]['address'])['audio_modes'] == [3, 4, 7, 8, 9, 16]
        assert contact.capabilities(accounts[1][1]['address'])['audio_modes'] == [7, 8, 9, 16]

        # A light recording for a contact that plays it leaves at once and is played back from the store as it is.
        ident = value(session, 'queue_radio', address=card['address'], audio=light, mode=3, confirmed=True)
        sent = value(session, 'view', address=card['address'], end=None, pages=1)['page']['messages'][-1]
        assert sent['id'] == ident and sent['kind'] == 'audio' and 'hold' not in sent
        assert value(session, 'audio', message_id=ident) == dict(audio=light, mode=3, duration_ms=1000)
        carry(session.local, contact)
        heard = contact.page(accounts[0][1]['address'])['messages'][-1]
        assert heard['kind'] == 'audio' and contact.audio(heard['id']) == dict(audio=light, mode=3, duration_ms=1000)
        # The other way: this application plays what it named.
        back = contact.queue_radio(accounts[0][1]['address'], light, 3, True)
        assert 'hold' not in contact.page(accounts[0][1]['address'])['messages'][-1]
        carry(contact, session.local)
        assert value(session, 'audio', message_id=back) == dict(audio=light, mode=3, duration_ms=1000)
        # An application that named no light mode is not sent one: the recording waits for its update.
        contact.queue_radio(accounts[1][1]['address'], light, 3, True)
        assert contact.page(accounts[1][1]['address'])['messages'][-1]['hold'] == 'contact_update'
    finally:
        session.close()
        plain.close()
        contact.close()


@pytest.mark.parametrize('named', [
    [], [16, 3, 4], [16, 7, 8], [3, 4, 7, 8, 9], [16, 7, 8, 9, 5], [16, 7, 8, 9, 0], [16, 7, 8, 9, 9], [16, 7, 8, 9, '3'],
    [16, 7, 8, 9, 3.0], [16, 7, 8, 9, True], [16, 7, 8, 9, None], [16, 7, 8, 9, -1], [16, 7, 8, 9, 48], [16, 7, 8, 9] + [3] * 13,
    16, 'x', '16,7,8,9', b'\x10\x07\x08', object(),
])
def test_a_wrong_list_of_voice_modes_does_not_open_the_account(tmp_path, bridge, named):
    """Every application plays Opus and Codec2 at 1600, 2400 and 3200 bit/s. A list without one of them, with a
    number that is no voice mode, or one that is not a list of numbers is a mistake in the application: the
    account is not opened with it and nothing is written."""
    with pytest.raises(LocalError, match='runtime_context_unavailable'):
        bridge.voice_modes(named)
    with pytest.raises(LocalError, match='runtime_context_unavailable'):
        bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, 'android', 131, named)
    assert not (tmp_path/'chat').exists()


class JavaNumber:
    """A whole number that is not Python's own, as one that comes from another runtime may be."""

    def __init__(self, number):
        self.number = number

    def __index__(self):
        return self.number


@pytest.mark.parametrize('named,taken', [
    (None, [7, 8, 9, 16]), ((16, 7, 8, 9), [7, 8, 9, 16]), ([9, 8, 7, 16], [7, 8, 9, 16]), ([16, 7, 8, 9, 4], [4, 7, 8, 9, 16]),
    (array.array('i', [16, 7, 8, 9, 3]), [3, 7, 8, 9, 16]), (b'\x10\x07\x08\x09\x03\x04', [3, 4, 7, 8, 9, 16]),
    ([JavaNumber(mode) for mode in (16, 7, 8, 9, 3, 4)], [3, 4, 7, 8, 9, 16]),
])
def test_a_list_of_voice_modes_is_taken_in_any_order_and_from_any_sequence_of_whole_numbers(tmp_path, bridge, named, taken):
    assert bridge.voice_modes(named) == tuple(taken)
    session = bridge.Session(str(tmp_path/'chat'), 'unused', AESGCM(b'x'*32), True, 'android', 131, named)
    try:
        assert session.local._core.audio_modes == taken
        assert value(session, 'profile')['address']
    finally:
        session.close()
