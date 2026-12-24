"""The first core against this one on the same account: how long an application waits and what a message weighs.

    python -m messenger.v2.bench [records]

Builds an account with the first core in a temporary directory (``records``
history records with one contact, 1000 by default: that is where the first
core stops accepting messages), times the calls an application makes, moves
the account to format 2 and times the same calls again. Then it grows the
history to nineteen thousand messages, which only this core can hold, and
times it once more. Nothing leaves the machine and nothing is kept.

The times are those of this machine. What matters is how they compare and how
they grow with the length of the history.
"""
import base64
import os
import statistics
import sys
import tempfile
import time


def _time(call, repeat=7):
    """Median milliseconds of one call."""
    samples = []
    for _ in range(repeat):
        started = time.perf_counter()
        call()
        samples.append((time.perf_counter() - started) * 1000)
    return statistics.median(samples)


def _size(path):
    return sum(os.path.getsize(path + suffix) for suffix in ('', '-wal') if os.path.exists(path + suffix))


def _incoming(core, peer, parent, count=40):
    """Ciphertexts of new messages from the contact, as its application with this core writes them."""
    from .core import Core
    from .store import Store
    store = Store(os.path.join(parent, 'peer'), os.urandom(32), create=True)
    store.put('identity', peer.get_private_key().hex())
    other = Core(store, create_identity=False)
    other.trust_contact(core.public)

    def carry(source, target):
        blobs = []
        for ident in source.server_pending():
            if source.store.outbox_entry(ident) is not None:
                token = source.begin_attempt(ident)
                blobs.append(source.blob(ident, token, short=True))
                source.finish_attempt(ident, token, relayed=True)
        for blob in blobs:
            target.receive(blob)
    account = core.address.hex()
    other.queue(account, dict(kind='text', text='Привет'))
    for source, target in ((other, core), (core, other), (other, core), (core, other)):
        carry(source, target)       # After this both sides write the compact form.
    blobs = []
    for index in range(count):
        ident = other.queue(account, dict(kind='text', text='Ответ номер %d, тоже обычной длины' % index))
        token = other.begin_attempt(ident)
        blobs.append(other.blob(ident, token, short=True))
        other.finish_attempt(ident, token, relayed=True)
    store.close()
    return blobs


def _first_account(root, key, records):
    """Seven visible messages of every ten records: four of ours, three incoming with their receipts."""
    import RNS
    from messenger import codec
    from messenger.local import LocalChat, contact_card
    local = LocalChat(root, key, create=True)
    chat = local._chat
    chat.durable_delivery = True        # As the applications set it.
    peer = RNS.Identity()
    card = contact_card(peer.get_public_key().hex())
    local.trust_contact(card['public'], card['fingerprint'])
    count = 0
    while count + 10 <= records:
        for index in range(4):
            ident = local.queue(card['address'], 'Сообщение номер %d, обычной длины для переписки' % (count + index))
            token, _ = chat.store.begin_attempt(ident)
            chat.store.finish_attempt(ident, token, delivered=False, relayed=True)
            chat.receive(codec.pack(peer, chat.public, '', codec.fields_for(dict(kind='stored', target=ident))))
        for index in range(3):
            chat.receive(codec.pack(peer, chat.public, 'Ответ номер %d, тоже обычной длины' % (count + index)))
        for ident in chat.store.pending_outbox():
            token, _ = chat.store.begin_attempt(ident)
            chat.store.finish_attempt(ident, token, delivered=False, relayed=True)
        count += 10
    # As a chat usually looks: everything read except the last few.
    incoming = [item['id'] for item in local.inbox()]
    local.mark_inbox(incoming[:-5], 'read')
    return local, peer, card['address']


def _sizes(peer):
    """Bytes that the node stores for one message, by content and core."""
    import RNS
    from messenger import codec
    from . import cform, lform
    from .core import Core
    from .store import Store
    rows = []
    with tempfile.TemporaryDirectory() as root:
        cores = []
        for name in 'ab':
            cores.append(Core(Store(os.path.join(root, name), os.urandom(32), create=True), create_identity=True,
                              audio_modes=(16, 3, 4, 7, 8, 9)))
        alice, bob = cores
        alice.trust_contact(bob.public)
        bob.trust_contact(alice.public)
        a, b = alice.address.hex(), bob.address.hex()

        def carry(source, target):
            sizes = {}
            for ident in source.server_pending():
                if source.store.outbox_entry(ident) is None:
                    continue
                kind = source.store.outbox_entry(ident)['content']['kind']
                token = source.begin_attempt(ident)
                blob = source.blob(ident, token, short=True)
                source.finish_attempt(ident, token, relayed=True)
                target.receive(blob)
                sizes[kind] = len(blob)
            return sizes
        # The first exchange is in the form that every application reads; after it both sides know each other.
        alice.queue(b, dict(kind='text', text='Привет'))
        opening = carry(alice, bob)['text']
        carry(bob, alice)
        carry(alice, bob)
        carry(bob, alice)
        sender = RNS.Identity()
        public = peer.get_public_key()

        def first(text, fields=None):
            raw = codec.pack(sender, public, text, fields)
            return 16 + len(peer.encrypt(raw[16:]))
        import LXMF
        voice = {mode: os.urandom(size * (2000 // step)) for mode, (size, step) in (
            (3, (4, 40)), (4, (6, 40)), (7, (8, 40)))}
        long = ('Мы выезжаем завтра около семи утра, чтобы успеть до пробок. Возьми, пожалуйста, зарядку, документы '
                'на машину и тёплую куртку: вечером обещают дождь. Бабушка просила привезти лекарства из списка, '
                'я его скину отдельно. Если что-то изменится, напишу до восьми вечера, а позвонить смогу только после работы.')
        samples = (('Текст «Привет»', dict(kind='text', text='Привет'), lambda: first('Привет')),
                   ('Текст длиной %d зн.' % len(long), dict(kind='text', text=long), lambda: first(long)),
                   ('Голос 2 с, Codec2 1600 (режим 7)', dict(kind='audio', audio=voice[7], audio_mode=7),
                    lambda: first('', {LXMF.FIELD_AUDIO: [7, voice[7]]})),
                   ('Голос 2 с, Codec2 1200 (режим 4)', dict(kind='audio', audio=voice[4], audio_mode=4), None),
                   ('Голос 2 с, Codec2 700C (режим 3)', dict(kind='audio', audio=voice[3], audio_mode=3), None))
        for title, content, old in samples:
            alice.queue(b, content)
            sent = carry(alice, bob)
            receipt = carry(bob, alice)
            rows.append((title, old() if old else None, sent[content['kind']], receipt.get('stored')))
        receipt_old = first('', codec.fields_for(dict(kind='stored', target='ab' * 32)))
        for core in cores:
            core.store.close()
    return rows, opening, receipt_old, cform.ENVELOPE_MIN


def main(records=1000):
    from .local import LocalChat
    key = os.urandom(32)
    print('Первое ядро и новое ядро на одной и той же переписке. Время: медиана, миллисекунды, эта машина.\n')
    with tempfile.TemporaryDirectory() as parent:
        root = os.path.join(parent, 'account')      # The first core makes the directory of a new account itself.
        started = time.perf_counter()
        first, peer, address = _first_account(root, key, records)
        built = time.perf_counter() - started
        total = first.history(address)['total']
        print('Переписка первого ядра: %d записей, из них %d видимых сообщений (собрана за %.1f с).' % (
            records, total, built))
        old = dict(
            chats=_time(lambda: (first.contacts(), first.inbox())),
            page=_time(lambda: first.history(address, offset=max(0, total - 50), limit=50)),
            unread=_time(first.inbox),
        )
        first.close()
        size_old = _size(os.path.join(root, 'history.sqlite'))
        started = time.perf_counter()
        second = LocalChat(root, key, create=False)
        moved = (time.perf_counter() - started) * 1000
        assert second.history(address)['total'] == total
        size_new = _size(os.path.join(root, 'history2.sqlite'))
        incoming = _incoming(second._core, peer, parent)
        new = dict(
            chats=_time(second.conversations),
            page=_time(lambda: second.page(address)),
            unread=_time(second.inbox),
            send=_time(lambda: second.queue(address, 'Сообщение обычной длины для переписки'), repeat=20),
            receive=_time(lambda: second._core.receive(incoming.pop()), repeat=20),
        )
        # Far more history than the first core can hold; this one stops at twenty thousand messages.
        core = second._core
        with core.store.transaction():
            for index in range(total, min(19 * records, 19000)):
                core.store.add_message(dict(id=os.urandom(32).hex(), peer=address, outgoing=bool(index % 2), kind='text',
                                            text='Сообщение номер %d, обычной длины для переписки' % index,
                                            timestamp=time.time(), status='recipient_stored', read=True, notified=True))
        fresh = [item['id'] for item in second.inbox()]
        second.mark_inbox(fresh[5:], 'read')        # The same five unread messages as before.
        large = dict(
            chats=_time(second.conversations),
            page=_time(lambda: second.page(address)),
            unread=_time(second.inbox),
            send=_time(lambda: second.queue(address, 'Сообщение обычной длины для переписки'), repeat=20),
            receive=_time(lambda: second._core.receive(incoming.pop()), repeat=20),
        )
        grown = second.history(address)['total']
        second.close()
    # Sending and receiving with the first core, measured apart: they need room in its history.
    with tempfile.TemporaryDirectory() as parent:
        from messenger import codec
        first, peer, address = _first_account(os.path.join(parent, 'account'), key, records - 70)
        chat = first._chat
        old['send'] = _time(lambda: first.queue(address, 'Сообщение обычной длины для переписки'), repeat=20)
        packed = [codec.pack(peer, chat.public, 'Ответ номер %d, тоже обычной длины' % index) for index in range(20)]
        old['receive'] = _time(lambda: chat.receive(packed.pop()), repeat=20)
        first.close()
    names = (('chats', 'Список чатов с непрочитанными'), ('page', 'Открыть чат (последние 50 сообщений)'),
             ('unread', 'Что нового (опрос непрочитанного)'), ('send', 'Поставить сообщение в очередь'),
             ('receive', 'Принять входящее сообщение'))
    print('\n%-40s %12s %12s %18s' % ('', 'первое ядро', 'новое ядро', 'новое, %d сообщ.' % grown))
    for name, title in names:
        print('%-40s %12.2f %12.2f %18.2f' % (title, old[name], new[name], large[name]))
    print('\nПеренос переписки в новый формат: %.0f мс, один раз. Файл истории на %d записей: %d КБ было, %d КБ стало.' % (
        moved, records, size_old // 1024, size_new // 1024))
    rows, opening, receipt_old, padded = _sizes(peer)
    print('\nСколько байт сервер хранит на одно сообщение (между двумя приложениями с новым ядром; в скобках узел,\n'
          'который ещё не обновлён: он принимает не меньше %d байт).\n' % padded)
    print('%-36s %12s %12s %14s' % ('', 'первое ядро', 'новое ядро', 'подтверждение'))
    for title, before, after, receipt in rows:
        print('%-36s %12s %12s %14s' % (title, before if before else 'не умеет',
                                        '%d (%d)' % (after, max(after, padded)), '%d было %d' % (receipt, receipt_old)))
    print('\nПервое сообщение новому контакту идёт в старом формате (%d байт), чтобы его прочло любое приложение.' % opening)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)
