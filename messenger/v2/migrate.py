"""History, contacts and the queue of the first core, carried into the store of this one.

The first core keeps everything in ``history.sqlite`` as sealed JSON records
and reads all of it for every screen. This module reads that file once, with
the same key, and writes format 2 beside it in a single commit: either the
whole account is there afterwards or nothing changed. The old file is only
read, never written, so an application that is rolled back still finds what
it had; messages that arrive after the move exist in format 2 alone.

What moves: the chat identity, contacts and their names, every visible message
with its edits applied, voice bytes, read and notification flags, service
notices, pinned publishers, the support role, the subscription view, and what
was still waiting to be sent. A message that the first core queued keeps its
signed bytes and therefore its id, so a receipt for it still matches.
"""
import base64
import json
import os
import sqlite3
import stat
import time

from . import model
from .core import LIFETIME
from .store import StoreFull

FIRST = 'history.sqlite'
_FINAL = ('recipient_stored', 'delivered', 'expired')
_COPIED = ('service-publishers', 'support-role', 'subscription-view', 'service-events')


class _First:
    """Read access to a store of format 1."""

    def __init__(self, path, cipher):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600
                    or info.st_nlink != 1):
                raise ValueError('Unsafe chat file')
        finally:
            os.close(fd)
        self._cipher = cipher
        # Opened for writing only so that SQLite can finish an interrupted commit of the first core.
        self._db = sqlite3.connect(path)
        self._db.execute('PRAGMA query_only=ON')
        if self.get('meta') != {'format': 1}:
            self.close()
            raise ValueError('Invalid chat store')

    def get(self, ident):
        row = self._db.execute('SELECT sealed FROM records WHERE id=?', (ident,)).fetchone()
        if row is None:
            return None
        sealed = bytes(row[0])
        return json.loads(self._cipher.decrypt(sealed[:12], sealed[12:], b'fc-chat-v1:' + ident.encode()))

    def ids(self, prefix):
        return [row[0] for row in self._db.execute(
            'SELECT id FROM records WHERE id >= ? AND id < ? ORDER BY rowid', (prefix, prefix + '\uffff'))]

    def close(self):
        self._db.close()


def available(directory):
    """True when the directory holds a store of the first core."""
    return os.path.isfile(os.path.join(directory, FIRST))


def run(store, directory, *, clock=time.time, settings=()):
    """Fills the empty format 2 ``store`` from the first core's file in ``directory``.

    ``settings`` names the application's own records that move as they are.
    Returns the counts of what moved. Any failure leaves the store empty, so
    the caller can report it and nothing is half done.
    """
    if store.get('identity') is not None or store.contacts() or store.stats()['messages']:
        raise ValueError('The chat store is not empty')
    first = _First(os.path.join(directory, FIRST), store._cipher)
    try:
        with store.transaction():
            return _move(first, store, clock(), tuple(settings))
    except StoreFull as full:
        raise ValueError(str(full)) from None
    finally:
        first.close()


def _move(first, store, now, settings=()):
    identity = first.get('identity')
    if type(identity) is not str:
        raise ValueError('Chat identity unavailable')
    store.put('identity', identity)
    contacts = first.get('contacts') or {}
    names = first.get('contact-names') or {}
    for address, public in contacts.items():
        store.save_contact(address, public)
        if names.get(address):
            store.update_contact(address, name=names[address])
    for name in _COPIED + settings:
        value = first.get(name)
        if value is not None:
            store.put(name, value)
    for name in first.ids('notice:'):
        store.put(name, first.get(name))
    # The support sender is a contact while its binding lives; its conversation moves with the rest.
    role = first.get('support-role')
    messages = [first.get(name) for name in first.ids('message:')]
    visible = {message['id']: message for message in messages
               if message.get('kind') not in ('edit', 'stored', 'service')}
    flags = first.get('inbox')
    edits, waiting = {}, {}
    for message in messages:
        if message.get('kind') != 'edit':
            continue
        original = visible.get(message['target'])
        if original is None:
            if not message['outgoing']:
                known = waiting.get(message['target'])
                if known is None or message['revision'] > known['revision']:
                    waiting[message['target']] = dict(peer=message['peer'], text=message['text'],
                                                      revision=message['revision'], at=now)
            continue
        if (original.get('kind') == 'audio' or original['peer'] != message['peer']
                or original['outgoing'] != message['outgoing']):
            continue
        current = edits.get(original['id'])
        if message['revision'] > (current['revision'] if current else original.get('revision', 0)):
            edits[original['id']] = message
    counts = dict(contacts=len(contacts), messages=0, voice=0, pending=0, skipped=0)
    for message in messages:
        kind, ident, peer = message.get('kind', 'text'), message['id'], message['peer']
        if kind in ('edit', 'stored', 'service'):
            if message['outgoing'] and message['status'] not in _FINAL:
                counts['pending'] += _pending(store, message, kind, now)
            else:
                store.remember(ident, now)
            continue
        if store.contact(peer) is None:
            if role is None or not _support(role, peer):
                counts['skipped'] += 1      # A conversation without a contact cannot be shown or answered.
                continue
            store.save_contact(peer, role['sender_public'], limit=501)
        edit = edits.get(ident)
        head = dict(id=ident, peer=peer, outgoing=message['outgoing'], kind=kind,
                    text=edit['text'] if edit else message['text'], timestamp=message['timestamp'],
                    status=message['status'])
        if edit:
            head.update(revision=edit['revision'], edited=True)
            if message['outgoing']:
                head['status'] = edit['status']
        if head['status'] == 'sending':
            head['status'] = 'queued'           # An attempt of a process that is gone.
        body = None
        if kind == 'audio':
            body = base64.b64decode(message['audio'], validate=True)
            mode = message.get('audio_mode', model.OPUS)
            head.update(duration_ms=model.audio_duration(body, mode), audio_mode=mode)
            counts['voice'] += 1
        if not message['outgoing']:
            state = dict(read=True, notified=True) if flags is None else flags.get(ident, dict(read=False, notified=False))
            head.update(read=bool(state.get('read')), notified=bool(state.get('notified')) or bool(state.get('read')),
                        via='server')
        store.add_message(head, body)
        counts['messages'] += 1
        if message['outgoing'] and message['status'] not in _FINAL:
            counts['pending'] += _pending(store, message, kind, now)
    if waiting:
        store.put('waiting-edits', dict(sorted(waiting.items(), key=lambda item: item[1]['revision'])[-64:]))
    store.put('migrated', dict(counts, format=1, at=int(now)))
    return counts


def _support(role, peer):
    from . import lform
    return lform.address(bytes.fromhex(role['sender_public'])).hex() == peer


def _pending(store, message, kind, now):
    """An outgoing record of the first core that still has work to do becomes an outbox entry."""
    durable = bool(message.get('require_stored'))
    status = message['status']
    if status == 'relayed' and not durable:
        return 0        # The first core never repeated it either.
    if kind == 'stored':
        content = dict(kind='stored', text='', target=message['target'])
    elif kind == 'edit':
        content = dict(kind='edit', text=message['text'], target=message['target'], revision=message['revision'])
    elif kind == 'audio':
        content = dict(kind='audio', text='', audio_mode=message.get('audio_mode', model.OPUS))
    elif kind == 'service':
        return 0        # A publisher's own queue is not an application's business.
    else:
        content = dict(kind='text', text=message['text'])
    ident = message['id']
    relayed = status == 'relayed' or (status == 'sending' and message.get('relay_attempts', 0) > 0)
    store.put_outbox(dict(
        id=ident, peer=message['peer'], nonce=None, timestamp=message['timestamp'], content=content,
        visible=kind in ('text', 'audio'), size=None, weight=len(message['packed']) // 2,
        status='relayed' if relayed else 'queued', attempt=None, resume=None, transient=None,
        require_stored=durable, expires_at=message.get('expires_at', now + LIFETIME),
        relay_attempts=message.get('relay_attempts', 0), retry_at=message.get('retry_at', 0),
        relayed_at=now if relayed else None, not_before=0, deferred=0, needs=None,
        radio=dict(wanted=False, attempts=0, retry_at=0, sent=False, ref=None, mtu=None)))
    # Its signed bytes and, if it was already offered to the node, the very ciphertext: a repeat is recognised.
    store.put_signed(ident, bytes.fromhex(message['packed']))
    if message.get('relay_blob'):
        store.relay_blob(ident, lambda: bytes.fromhex(message['relay_blob']))
    return 1
