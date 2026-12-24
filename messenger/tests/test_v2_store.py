"""The history store of the v2 core: sealed rows, small reads, one owner, nothing half-written."""
import os
import sqlite3

import pytest

from messenger.v2.store import DATABASE, Store, StoreFull

PEER, OTHER = 'aa' * 16, 'bb' * 16


def head(index, peer=PEER, *, outgoing=False, kind='text', text=None, **extra):
    return dict(id='%064x' % index, peer=peer, outgoing=outgoing, kind=kind, text='сообщение %d' % index if text is None else text,
                timestamp=1798000000.0 + index, status='queued' if outgoing else 'received', **extra)


@pytest.fixture
def store(tmp_path):
    result = Store(tmp_path / 'chat', os.urandom(32), create=True)
    result.save_contact(PEER, 'cc' * 64)
    yield result
    result.close()


def test_one_owner_safe_files_and_a_key_that_must_match(tmp_path):
    key = os.urandom(32)
    with pytest.raises(ValueError):
        Store(tmp_path / 'missing', key, create=False)
    for bad in (dict(key=b'short'), dict(key=None), dict(key=key, cipher=object())):
        with pytest.raises(ValueError):
            Store(tmp_path / 'bad', bad.get('key'), create=True, cipher=bad.get('cipher'))
    with pytest.raises(ValueError):
        Store(tmp_path / 'chat', key, create='yes')
    store = Store(tmp_path / 'chat', key, create=True)
    assert (tmp_path / 'chat').stat().st_mode & 0o777 == 0o700 and (tmp_path / 'chat' / DATABASE).stat().st_mode & 0o777 == 0o600
    with pytest.raises(BlockingIOError):
        Store(tmp_path / 'chat', key, create=False)          # The first core's lock: one process at a time.
    store.save_contact(PEER, 'cc' * 64)
    store.add_message(head(1, text='СЕКРЕТНЫЙ-ТЕКСТ'), None)
    store.add_message(head(2, kind='file', text='', name='секрет.pdf', size=9), b'FILEBYTES')
    store.put('note', dict(value='ЗАПИСЬ'))
    store.close()
    raw = b''.join(path.read_bytes() for path in (tmp_path / 'chat').iterdir())
    for secret in ('СЕКРЕТНЫЙ-ТЕКСТ'.encode(), 'секрет.pdf'.encode(), b'FILEBYTES', 'ЗАПИСЬ'.encode(), bytes.fromhex(PEER)):
        assert secret not in raw
    with pytest.raises(Exception):
        Store(tmp_path / 'chat', os.urandom(32), create=False)     # Another key opens nothing.
    os.chmod(tmp_path / 'chat', 0o755)
    with pytest.raises(ValueError):
        Store(tmp_path / 'chat', key, create=False)
    os.chmod(tmp_path / 'chat', 0o700)
    again = Store(tmp_path / 'chat', key, create=False)
    assert again.message('%064x' % 1)['text'] == 'СЕКРЕТНЫЙ-ТЕКСТ' and again.body('%064x' % 2) == b'FILEBYTES'
    assert again.get('note') == dict(value='ЗАПИСЬ') and again.stats() == dict(messages=2, contacts=1, outbox=0, body_bytes=9)
    again.close()


def test_pages_summaries_and_unread_counters_without_reading_the_history(store):
    for index in range(1, 121):
        assert store.add_message(head(index, outgoing=index % 3 == 0), None) is True
    assert store.add_message(head(5), None) is False
    contact = store.contact(PEER)
    assert contact['total'] == 120 and len(contact['unread']) == 80 == len(contact['unnotified'])
    assert contact['last']['text'] == 'сообщение 120' and contact['last']['outgoing'] is True
    newest = store.page(PEER, limit=50)
    assert [message['text'] for message in newest] == ['сообщение %d' % index for index in range(71, 121)]
    older = store.page(PEER, before=newest[0]['seq'], limit=50)
    assert [message['text'] for message in older] == ['сообщение %d' % index for index in range(21, 71)]
    assert len(store.page(PEER, before=older[0]['seq'], limit=50)) == 20 and store.page(OTHER) == []
    assert [message['text'] for message in store.window(PEER, offset=118, limit=10)] == ['сообщение 119', 'сообщение 120']
    assert store.flag(PEER, ['%064x' % 1, '%064x' % 2, '%064x' % 3, 'ee' * 32], 'notified') == 2
    assert len(store.contact(PEER)['unnotified']) == 78 and len(store.contact(PEER)['unread']) == 80
    assert store.flag(PEER, ['%064x' % 1], 'read') == 1 and store.flag(PEER, ['%064x' % 1], 'read') == 0
    assert [message['id'] for message in store.pending(PEER, 'unread')][:2] == ['%064x' % 2, '%064x' % 4]
    assert store.flag_all(PEER, 'read') == 79 and store.contact(PEER)['unread'] == [] == store.contact(PEER)['unnotified']
    assert store.message('%064x' % 2)['read'] is True and store.flag_all(OTHER, 'read') == 0
    store.reopen('%064x' % 2)
    store.reopen('%064x' % 3)                                # Outgoing: nothing to reopen.
    assert len(store.contact(PEER)['unread']) == 1
    long = store.add_message(head(500, text='я' * 400), None)
    assert long and len(store.contact(PEER)['last']['text']) == 160
    store.update_message('%064x' % 500, text='коротко', status='received')
    assert store.contact(PEER)['last']['text'] == 'коротко' and store.update_message('ee' * 32, text='x') is None
    with pytest.raises(ValueError):
        store.add_message(head(600, peer=OTHER), None)
    with pytest.raises(ValueError):
        store.add_message(head(601, kind='edit'), None)
    with pytest.raises(ValueError):
        store.flag(PEER, [], 'starred')


def test_deleted_message_never_comes_back(store):
    for index in (1, 2, 3):
        store.add_message(head(index, kind='audio' if index == 2 else 'text'), b'voice' if index == 2 else None)
    store.put_outbox(dict(id='%064x' % 3, peer=PEER, status='queued'))
    assert store.delete_message('%064x' % 3) is True and store.delete_message('%064x' % 3) is False
    assert store.contact(PEER)['last']['id'] == '%064x' % 2 and store.contact(PEER)['total'] == 2
    assert store.outbox() == {} and len(store.contact(PEER)['unread']) == 2
    assert store.delete_message('%064x' % 2) and store.body('%064x' % 2) is None and store.stats()['body_bytes'] == 0
    assert store.add_message(head(3), None) is False and store.known('%064x' % 3)
    # Ids of receipts and edits are remembered for a month; deleted messages for good.
    store.remember('%064x' % 9, 1000)
    store.remember('%064x' % 10, 1000 + 40 * 86400)
    assert not store.known('%064x' % 9) and store.known('%064x' % 10) and store.known('%064x' % 3)
    store.delete_message('%064x' % 1)
    assert store.contact(PEER)['last'] is None and store.contact(PEER)['total'] == 0


def test_failed_group_of_changes_leaves_no_trace(store):
    store.add_message(head(1), None)
    before = store.contact(PEER), store.outbox(), store.stats()
    with pytest.raises(RuntimeError):
        with store.transaction():
            store.add_message(head(2), b'body')
            store.put_outbox(dict(id='%064x' % 2, peer=PEER, status='queued'))
            store.update_contact(PEER, name='Мама')
            store.put('note', 1)
            raise RuntimeError('power cut')
    assert (store.contact(PEER), store.outbox(), store.stats()) == before
    assert store.message('%064x' % 2) is None and store.get('note') is None and store.body('%064x' % 2) is None
    with store.transaction():
        with store.transaction():
            store.add_message(head(2), b'body')
        store.put('note', 2)
    assert store.message('%064x' % 2) is not None and store.get('note') == 2


def test_quotas_contacts_and_named_records(tmp_path):
    store = Store(tmp_path / 'chat', os.urandom(32), create=True, max_messages=3, max_body_bytes=10)
    try:
        assert store.save_contact(PEER, 'cc' * 64) is True and store.save_contact(PEER, 'cc' * 64) is False
        with pytest.raises(ValueError):
            store.save_contact(PEER, 'dd' * 64)             # A known address never changes its key.
        with pytest.raises(StoreFull):
            store.save_contact(OTHER, 'dd' * 64, limit=1)
        with pytest.raises(ValueError):
            store.update_contact(OTHER, name='x')
        assert store.update_contact(PEER, name='Мама') is True and store.update_contact(PEER, name='Мама') is False
        store.add_message(head(1, kind='file', name='a', size=6), b'123456')
        with pytest.raises(StoreFull):
            store.add_message(head(2, kind='file', name='b', size=6), b'123456')
        store.add_message(head(2), None)
        store.add_message(head(3), None)
        with pytest.raises(StoreFull):
            store.add_message(head(4), None)
        store.delete_message('%064x' % 1)
        assert store.add_message(head(5, kind='file', name='b', size=10), b'1234567890') is True
        for name in ('notice:b', 'notice:a', 'other'):
            store.put(name, name)
        assert store.names('notice:') == ['notice:b', 'notice:a']
        store.delete('notice:b')
        assert store.names('notice:') == ['notice:a'] and store._get('other') == 'other'
        first = store.next_nonce(PEER, 1000.0)
        assert first == 1000 * 65536 and store.next_nonce(PEER, 1000.0) == first + 1
        assert store.next_nonce(PEER, 900.0) == first + 2 and store.next_nonce(PEER, 1001.0) == 1001 * 65536
        blob = store.relay_blob('%064x' % 5, lambda: bytes(200))
        assert store.relay_blob('%064x' % 5, lambda: bytes(300)) == blob
        store.drop_relay_blob('%064x' % 5)
        assert len(store.relay_blob('%064x' % 5, lambda: bytes(300))) == 300
        with pytest.raises(ValueError):
            store.relay_blob('%064x' % 2, lambda: bytes(10))
    finally:
        store.close()
    rows = sqlite3.connect(tmp_path / 'chat' / DATABASE).execute('SELECT count(*) FROM messages').fetchone()[0]
    assert rows == 3
