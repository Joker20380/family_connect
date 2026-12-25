"""Encrypted, indexed history for the v2 core. Key or cipher supplied by the application.

Format 2 lives beside the format 1 file of the first core and shares its owner
lock, so the two never run on one directory at the same time. Every value is
sealed with AES-256-GCM exactly as before; what stays readable on disk is the
number, order and size of rows, message ids, and an HMAC of the conversation.

What changed is the shape. A history page, the conversation list and the unread
counters each read a handful of small rows instead of decrypting the whole
history, and voice or file bytes are stored once, raw, outside those rows.
"""
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import stat
import threading
import time

FORMAT = 2
DATABASE = 'history2.sqlite'
_AAD = b'fc-chat-v2:'
VISIBLE = ('text', 'audio', 'file')
PREVIEW = 160
_FOREVER = 1 << 40


class StoreFull(ValueError):
    pass


class Store:
    def __init__(self, directory, key=None, *, create, cipher=None, max_messages=20000, max_body_bytes=268435456):
        if type(create) is not bool:
            raise ValueError('Explicit store creation mode required')
        if cipher is None:
            if type(key) is not bytes or len(key) != 32:
                raise ValueError('A 32-byte external storage key is required')
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            cipher = AESGCM(key)
        elif key is not None or not all(callable(getattr(cipher, name, None)) for name in ('encrypt', 'decrypt')):
            raise ValueError('Exactly one storage cipher is required')
        root = Path(directory)
        if create:
            root.mkdir(mode=0o700, parents=False, exist_ok=True)
        try:
            info = root.lstat()
        except FileNotFoundError:
            raise ValueError('Chat store unavailable') from None
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError('Unsafe chat directory')
        self.max_messages, self.max_body_bytes = max_messages, max_body_bytes
        self._lock = threading.RLock()
        self._cipher = cipher
        self._owner = self._db = None
        self._contacts = {}
        self._outbox = {}
        self._depth = 0
        self._failed = False
        try:
            self._owner = self._open(root / '.lock', create=True)
            fcntl.flock(self._owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fresh = not (root / DATABASE).exists()
            if fresh and not create:
                raise ValueError('Chat store unavailable')
            os.close(self._open(root / DATABASE, create=create))
            self._db = sqlite3.connect(root / DATABASE, check_same_thread=False)
            # One fsync of the log per commit; a crash keeps every acknowledged write.
            if self._db.execute('PRAGMA journal_mode=WAL').fetchone()[0].lower() != 'wal':
                self._db.execute('PRAGMA journal_mode=DELETE')
            self._db.execute('PRAGMA synchronous=FULL')
            self._db.execute('PRAGMA temp_store=MEMORY')
            if fresh:
                with self._db:
                    self._db.executescript('''
                        CREATE TABLE records (id TEXT PRIMARY KEY, sealed BLOB NOT NULL);
                        CREATE TABLE contacts (conv BLOB PRIMARY KEY, sealed BLOB NOT NULL);
                        CREATE TABLE messages (seq INTEGER PRIMARY KEY AUTOINCREMENT, id BLOB NOT NULL UNIQUE,
                                               conv BLOB NOT NULL, sealed BLOB NOT NULL);
                        CREATE INDEX messages_by_conv ON messages (conv, seq);
                        CREATE TABLE bodies (id BLOB NOT NULL, part INTEGER NOT NULL, sealed BLOB NOT NULL,
                                             PRIMARY KEY (id, part));
                        CREATE TABLE outbox (id BLOB PRIMARY KEY, sealed BLOB NOT NULL);
                        CREATE TABLE seen (id BLOB PRIMARY KEY, at INTEGER NOT NULL);
                    ''')
                    self.put('meta', dict(format=FORMAT, blind=os.urandom(32).hex(), body_bytes=0))
            meta = self.get('meta')
            if type(meta) is not dict or meta.get('format') != FORMAT:
                raise ValueError('Invalid chat store')
            self._blind = bytes.fromhex(meta['blind'])
            self._load()
            self.epoch = os.urandom(16).hex()
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _open(path, *, create):
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(path, flags | (os.O_CREAT if create else 0), 0o600)
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
            os.close(fd)
            raise ValueError('Unsafe chat file')
        return fd

    # Sealing -----------------------------------------------------------------

    def _seal(self, table, key, raw):
        nonce = os.urandom(12)
        return nonce + self._cipher.encrypt(nonce, raw, _AAD + table.encode() + b':' + key)

    def _unseal(self, table, key, sealed):
        sealed = bytes(sealed)
        return self._cipher.decrypt(sealed[:12], sealed[12:], _AAD + table.encode() + b':' + key)

    @staticmethod
    def _json(value):
        return json.dumps(value, separators=(',', ':'), ensure_ascii=False).encode()

    def conversation(self, address):
        """Blinded conversation key: equal addresses map to equal rows, nothing else leaks."""
        return hmac.new(self._blind, bytes.fromhex(address), hashlib.sha256).digest()[:16]

    def _load(self):
        """Contacts, the outbox and the byte counter are small and mirrored in memory."""
        contacts, outbox = {}, {}
        for conv, sealed in self._db.execute('SELECT conv, sealed FROM contacts').fetchall():
            contact = json.loads(self._unseal('contacts', conv, sealed))
            if self.conversation(contact['address']) != bytes(conv):
                raise ValueError('Invalid chat store')
            contacts[contact['address']] = contact
        for ident, sealed in self._db.execute('SELECT id, sealed FROM outbox ORDER BY rowid').fetchall():
            outbox[bytes(ident).hex()] = json.loads(self._unseal('outbox', ident, sealed))
        self._contacts, self._outbox = contacts, outbox
        self._body_bytes = self.get('meta')['body_bytes']

    def transaction(self):
        """``with store.transaction():`` makes every call inside one durable commit.

        Blocks nest; the outermost one commits. Any failure inside rolls the whole
        group back and reloads the in-memory mirrors, so a caller must not catch
        an error from an inner call and carry on within the same block.
        """
        return _Transaction(self)

    # Small named records -----------------------------------------------------

    def put(self, name, value):
        with self.transaction():
            self._db.execute('INSERT INTO records VALUES (?,?) ON CONFLICT(id) DO UPDATE SET sealed=excluded.sealed',
                             (name, self._seal('records', name.encode(), self._json(value))))

    def get(self, name):
        with self._lock:
            row = self._db.execute('SELECT sealed FROM records WHERE id=?', (name,)).fetchone()
            return None if row is None else json.loads(self._unseal('records', name.encode(), row[0]))

    def delete(self, name):
        with self.transaction():
            self._db.execute('DELETE FROM records WHERE id=?', (name,))

    def names(self, prefix):
        with self._lock:
            return [row[0] for row in self._db.execute(
                "SELECT id FROM records WHERE id >= ? AND id < ? ORDER BY rowid", (prefix, prefix + '\uffff'))]

    def chat_identity(self, *, create):
        import RNS
        with self.transaction():
            saved = self.get('identity')
            if saved is None:
                if not create:
                    raise ValueError('Chat identity unavailable')
                result = RNS.Identity()
                self.put('identity', result.get_private_key().hex())
                return result
            result = RNS.Identity.from_bytes(bytes.fromhex(saved))
            if result is None:
                raise ValueError('Invalid chat identity')
            return result

    # Contacts ----------------------------------------------------------------

    def contacts(self):
        with self._lock:
            return {address: dict(contact) for address, contact in self._contacts.items()}

    def contact(self, address):
        with self._lock:
            contact = self._contacts.get(address)
            return None if contact is None else dict(contact)

    def _write_contact(self, contact):
        conv = self.conversation(contact['address'])
        self._db.execute('INSERT INTO contacts VALUES (?,?) ON CONFLICT(conv) DO UPDATE SET sealed=excluded.sealed',
                         (conv, self._seal('contacts', conv, self._json(contact))))

    def save_contact(self, address, public, *, limit=500):
        with self._lock:
            known = self._contacts.get(address)
            if known is not None:
                if known['public'] != public:
                    raise ValueError('Contact key changed')
                return False
            if len(self._contacts) >= limit:
                raise StoreFull('Contact quota reached')
            contact = dict(address=address, public=public, name=None, v2=False, nonce=0, total=0,
                           unread=[], unnotified=[], last=None, radio=None)
            with self.transaction():
                self._write_contact(contact)
            self._contacts[address] = contact
            return True

    def update_contact(self, address, **changes):
        """Replaces whole fields of a contact; unknown contacts are an error."""
        with self._lock:
            if address not in self._contacts:
                raise ValueError('Unknown contact')
            contact = dict(self._contacts[address], **changes)
            if contact == self._contacts[address]:
                return False
            with self.transaction():
                self._write_contact(contact)
            self._contacts[address] = contact
            return True

    def next_nonce(self, address, now=None):
        """A compact-form nonce that never repeats for this contact, even across restarts."""
        with self._lock:
            contact = self._contacts[address]
            nonce = max(int((time.time() if now is None else now) * 65536), contact['nonce'] + 1)
            self.update_contact(address, nonce=nonce)
            return nonce

    # Messages ----------------------------------------------------------------

    def _head(self, ident):
        row = self._db.execute('SELECT seq, conv, sealed FROM messages WHERE id=?', (ident,)).fetchone()
        if row is None:
            return None
        head = json.loads(self._unseal('messages', ident, row[2]))
        head.update(id=ident.hex(), seq=row[0])
        return head

    def _write_head(self, head):
        ident = bytes.fromhex(head['id'])
        stored = {name: value for name, value in head.items() if name not in ('id', 'seq')}
        self._db.execute('UPDATE messages SET sealed=? WHERE id=?',
                         (self._seal('messages', ident, self._json(stored)), ident))

    @staticmethod
    def _summary(head):
        text = head['text'] if len(head['text']) <= PREVIEW else head['text'][:PREVIEW]
        return {name: head[name] for name in ('id', 'seq', 'timestamp', 'outgoing', 'kind', 'status')} | dict(text=text)

    def message(self, ident):
        with self._lock:
            return self._head(bytes.fromhex(ident))

    def known(self, ident):
        """True for a message in history and for an id seen within the replay window."""
        with self._lock:
            raw = bytes.fromhex(ident)
            return (self._db.execute('SELECT 1 FROM messages WHERE id=?', (raw,)).fetchone() is not None
                    or self._db.execute('SELECT 1 FROM seen WHERE id=?', (raw,)).fetchone() is not None)

    def remember(self, ident, now=None, *, keep=31 * 86400, permanent=False):
        """Records an id that is not kept as a history row (receipts, edits, deleted messages).

        A deleted message stays known for good, so a late or replayed copy never
        brings it back; the oldest of those go only after a hundred thousand.
        """
        now = int(time.time() if now is None else now)
        with self.transaction():
            self._db.execute('DELETE FROM seen WHERE at < ?', (now - keep,))
            self._db.execute('INSERT INTO seen VALUES (?,?) ON CONFLICT(id) DO UPDATE SET at=max(at, excluded.at)',
                             (bytes.fromhex(ident), _FOREVER + now if permanent else now))
            if permanent:
                self._db.execute('DELETE FROM seen WHERE at >= ? AND id NOT IN '
                                 '(SELECT id FROM seen WHERE at >= ? ORDER BY at DESC LIMIT 100000)',
                                 (_FOREVER, _FOREVER))

    def add_message(self, head, body=None):
        """Inserts one visible message with its raw body bytes; False for a duplicate.

        ``head`` needs id, peer, outgoing, kind, text, timestamp and status. The
        conversation summary and unread lists change in the same commit.
        """
        if head['kind'] not in VISIBLE or (body is not None and type(body) is not bytes):
            raise ValueError('Invalid message')
        with self._lock:
            contact = self._contacts.get(head['peer'])
            if contact is None:
                raise ValueError('Unknown contact')
            ident = bytes.fromhex(head['id'])
            if self.known(head['id']):
                return False
            if self._db.execute('SELECT count(*) FROM messages').fetchone()[0] >= self.max_messages:
                raise StoreFull('History quota reached')
            size = len(body) if body is not None else 0
            if self._body_bytes + size > self.max_body_bytes:
                raise StoreFull('History quota reached')
            stored = {name: value for name, value in head.items() if name not in ('id', 'seq')}
            stored.setdefault('read', head['outgoing'])
            stored.setdefault('notified', head['outgoing'])
            contact = dict(contact)
            with self.transaction():
                seq = self._db.execute('INSERT INTO messages (id, conv, sealed) VALUES (?,?,?)',
                                       (ident, self.conversation(head['peer']),
                                        self._seal('messages', ident, self._json(stored)))).lastrowid
                if body is not None:
                    self._put_body(ident, 0, body)
                contact['total'] += 1
                contact['last'] = self._summary(dict(stored, id=head['id'], seq=seq))
                if not stored['read']:
                    contact['unread'] = contact['unread'] + [seq]
                if not stored['notified']:
                    contact['unnotified'] = contact['unnotified'] + [seq]
                self._write_contact(contact)
                self._account(size)
            self._contacts[head['peer']] = contact
            return True

    def update_message(self, ident, **changes):
        """Rewrites fields of one head and keeps the conversation summary in step."""
        with self._lock:
            head = self._head(bytes.fromhex(ident))
            if head is None:
                return None
            updated = dict(head, **changes)
            if updated == head:
                return head
            contact = dict(self._contacts[head['peer']])
            with self.transaction():
                self._write_head(updated)
                if contact['last'] is not None and contact['last']['id'] == ident:
                    contact['last'] = self._summary(updated)
                    self._write_contact(contact)
            self._contacts[head['peer']] = contact
            return updated

    def flag(self, address, ids, name):
        """Marks incoming messages read or notified; read implies notified. Returns how many changed."""
        if name not in ('read', 'notified'):
            raise ValueError('Invalid flag')
        with self._lock:
            contact = self._contacts.get(address)
            if contact is None:
                return 0
            contact = dict(contact)
            lists = ('unread', 'unnotified') if name == 'read' else ('unnotified',)
            pending = set(contact['unread']) | set(contact['unnotified'])
            changed = 0
            with self.transaction():
                for ident in ids:
                    head = self._head(bytes.fromhex(ident))
                    if head is None or head['peer'] != address or head['seq'] not in pending:
                        continue
                    before = (head['read'], head['notified'])
                    head[name] = True
                    if name == 'read':
                        head['notified'] = True
                    if (head['read'], head['notified']) != before:
                        self._write_head(head)
                        changed += 1
                    for field in lists:
                        contact[field] = [seq for seq in contact[field] if seq != head['seq']]
                if changed:
                    self._write_contact(contact)
            if changed:
                self._contacts[address] = contact
            return changed

    def flag_all(self, address, name):
        """Marks every pending incoming message of one conversation; no history scan."""
        with self._lock:
            contact = self._contacts.get(address)
            if contact is None:
                return 0
            pending = sorted(set(contact['unread']) | set(contact['unnotified'])) if name == 'read' else contact['unnotified']
            ids = []
            for seq in pending:
                row = self._db.execute('SELECT id FROM messages WHERE seq=?', (seq,)).fetchone()
                if row is not None:
                    ids.append(row[0].hex())
            return self.flag(address, ids, name)

    def reopen(self, ident):
        """An edited incoming message becomes unread and unnotified again."""
        with self._lock:
            head = self._head(bytes.fromhex(ident))
            if head is None or head['outgoing']:
                return
            contact = dict(self._contacts[head['peer']])
            head.update(read=False, notified=False)
            for field in ('unread', 'unnotified'):
                if head['seq'] not in contact[field]:
                    contact[field] = sorted(contact[field] + [head['seq']])
            with self.transaction():
                self._write_head(head)
                self._write_contact(contact)
            self._contacts[head['peer']] = contact

    def page(self, address, *, before=None, limit=50):
        """Newest ``limit`` messages older than sequence ``before``, returned oldest first."""
        with self._lock:
            conv = self.conversation(address)
            rows = self._db.execute(
                'SELECT seq, id, sealed FROM messages WHERE conv=? AND seq<? ORDER BY seq DESC LIMIT ?',
                (conv, before if before is not None else 1 << 62, limit)).fetchall()
            return [self._row(row) for row in reversed(rows)]

    def window(self, address, *, offset, limit):
        """Oldest-first slice for the offset API of the first core."""
        with self._lock:
            rows = self._db.execute('SELECT seq, id, sealed FROM messages WHERE conv=? ORDER BY seq LIMIT ? OFFSET ?',
                                    (self.conversation(address), limit, offset)).fetchall()
            return [self._row(row) for row in rows]

    def _row(self, row):
        head = json.loads(self._unseal('messages', row[1], row[2]))
        head.update(id=bytes(row[1]).hex(), seq=row[0])
        return head

    def pending(self, address, name):
        """Heads of the unread or unnotified incoming messages of one conversation."""
        with self._lock:
            contact = self._contacts.get(address)
            result = []
            for seq in (contact or {}).get(name, []):
                row = self._db.execute('SELECT seq, id, sealed FROM messages WHERE seq=?', (seq,)).fetchone()
                if row is not None:
                    result.append(self._row(row))
            return result

    def delete_message(self, ident):
        """Local removal. The id stays in the replay window so a late copy is not shown again."""
        with self._lock:
            raw = bytes.fromhex(ident)
            head = self._head(raw)
            if head is None:
                return False
            contact = dict(self._contacts[head['peer']])
            conv = self.conversation(head['peer'])
            with self.transaction():
                self._drop_bodies(raw)
                self._db.execute('DELETE FROM messages WHERE id=?', (raw,))
                self._db.execute('DELETE FROM outbox WHERE id=?', (raw,))
                self.remember(ident, permanent=True)
                contact['total'] -= 1
                for field in ('unread', 'unnotified'):
                    contact[field] = [seq for seq in contact[field] if seq != head['seq']]
                if contact['last'] is not None and contact['last']['id'] == ident:
                    row = self._db.execute('SELECT seq, id, sealed FROM messages WHERE conv=? ORDER BY seq DESC LIMIT 1',
                                           (conv,)).fetchone()
                    contact['last'] = None if row is None else self._summary(self._row(row))
                self._write_contact(contact)
            self._contacts[head['peer']] = contact
            self._outbox.pop(ident, None)
            return True

    # Bodies ------------------------------------------------------------------

    def _account(self, delta):
        if delta:
            self._body_bytes += delta
            meta = self.get('meta')
            meta['body_bytes'] = self._body_bytes
            self.put('meta', meta)

    def _put_body(self, ident, part, raw):
        self._db.execute('INSERT INTO bodies VALUES (?,?,?) ON CONFLICT(id, part) DO UPDATE SET sealed=excluded.sealed',
                         (ident, part, self._seal('bodies', ident + bytes([part]), raw)))

    def _drop_bodies(self, ident):
        size = self._db.execute('SELECT coalesce(sum(length(sealed) - 28), 0) FROM bodies WHERE id=? AND part=0',
                                (ident,)).fetchone()[0]
        self._db.execute('DELETE FROM bodies WHERE id=?', (ident,))
        self._account(-size)

    def body(self, ident, part=0):
        with self._lock:
            raw = bytes.fromhex(ident)
            row = self._db.execute('SELECT sealed FROM bodies WHERE id=? AND part=?', (raw, part)).fetchone()
            return None if row is None else self._unseal('bodies', raw + bytes([part]), row[0])

    def relay_blob(self, ident, create):
        """One persisted mailbox envelope per message, so a lost acknowledgement repeats the same bytes."""
        with self._lock:
            blob = self.body(ident, 1)
            if blob is None:
                blob = create()
                if type(blob) is not bytes or not 112 <= len(blob) <= 131840:
                    raise ValueError('Invalid relay ciphertext')
                with self.transaction():
                    self._put_body(bytes.fromhex(ident), 1, blob)
            return blob

    def drop_relay_blob(self, ident):
        with self.transaction():
            self._db.execute('DELETE FROM bodies WHERE id=? AND part=1', (bytes.fromhex(ident),))

    def put_signed(self, ident, raw):
        """The signed bytes of a message that the first core queued, to be sent exactly as they are."""
        with self.transaction():
            self._put_body(bytes.fromhex(ident), 2, raw)

    def signed(self, ident):
        return self.body(ident, 2)

    # Outbox ------------------------------------------------------------------

    def outbox(self):
        with self._lock:
            return {ident: dict(entry) for ident, entry in self._outbox.items()}

    def outbox_entry(self, ident):
        with self._lock:
            entry = self._outbox.get(ident)
            return None if entry is None else dict(entry)

    def put_outbox(self, entry):
        with self._lock:
            raw = bytes.fromhex(entry['id'])
            with self.transaction():
                self._db.execute('INSERT INTO outbox VALUES (?,?) ON CONFLICT(id) DO UPDATE SET sealed=excluded.sealed',
                                 (raw, self._seal('outbox', raw, self._json(entry))))
            self._outbox[entry['id']] = dict(entry)

    def drop_outbox(self, ident):
        with self._lock:
            raw = bytes.fromhex(ident)
            with self.transaction():
                self._db.execute('DELETE FROM outbox WHERE id=?', (raw,))
                self._db.execute('DELETE FROM bodies WHERE id=? AND part IN (1, 2)', (raw,))
            self._outbox.pop(ident, None)

    def stats(self):
        with self._lock:
            return dict(messages=self._db.execute('SELECT count(*) FROM messages').fetchone()[0],
                        contacts=len(self._contacts), outbox=len(self._outbox), body_bytes=self._body_bytes)

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None
            if self._owner is not None:
                os.close(self._owner)
                self._owner = None


class _Transaction:
    def __init__(self, store):
        self.store = store

    def __enter__(self):
        self.store._lock.acquire()
        self.store._depth += 1
        return self.store

    def __exit__(self, kind, value, trace):
        store = self.store
        try:
            store._depth -= 1
            store._failed = store._failed or kind is not None
            if store._depth:
                return False
            failed, store._failed = store._failed, False
            if not failed:
                store._db.commit()
                return False
            store._db.rollback()
            store._load()
            if kind is None:
                raise RuntimeError('An inner chat store operation failed')
            return False
        finally:
            store._lock.release()


# The service helpers of the first core (support role, subscription view) read
# and write named records through these names.
Store._get = Store.get
Store._put = Store.put


def discard_unsettled(directory):
    """Removes a store that holds no account, so that it can be made again. True when one was removed.

    The identity is the first thing an account writes, in the same commit as the
    rest of it. A process that stopped before that commit left an empty file or
    empty tables, which an opening would refuse for good. Whether the identity is
    there is read without the key: the names of records are not secret.

    A store that another process has open is left alone, and so is one that
    cannot be read for any other reason: only a store that is known to be empty
    is removed.
    """
    root = Path(directory)
    path = root / DATABASE
    try:
        owner = Store._open(root / '.lock', create=True)
    except (OSError, ValueError):
        return False
    try:
        try:
            fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            os.close(Store._open(path, create=False))
        except (OSError, ValueError):
            return False
        db = sqlite3.connect(path)
        try:
            if db.execute("SELECT 1 FROM records WHERE id='identity'").fetchone() is not None:
                return False
        except sqlite3.OperationalError as failure:
            if 'no such table' not in str(failure):
                return False
        except sqlite3.Error:
            return False
        finally:
            db.close()
        # The database itself goes last: stopped in between, this leaves a store that is removed the next time.
        for suffix in ('-wal', '-shm', '-journal', ''):
            try:
                os.unlink(str(path) + suffix)
            except OSError:
                pass
        return True
    finally:
        os.close(owner)
