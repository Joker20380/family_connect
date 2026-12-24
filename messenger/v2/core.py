"""Messages, contacts and the outbox of the v2 core. No sockets, threads or timers.

Carriers call in: the mailbox with ciphertexts from the node, the radio with
link frames. Both end in ``_accept``, so one message has one id and one history
row whichever way it came, and a copy from the second path is a duplicate.

Two wire forms carry the same messages. A contact that is known to run this
core gets the compact form on every carrier. Everyone else gets the LXMF form
of the first core, which released applications read; kinds that they would
reject (files, low Codec2 modes) wait until the contact has said hello.

Status of an outgoing message, named as the first core named them: ``queued``
(saved), ``sending`` (a carrier holds it), ``relayed`` (left the device: on the
node or on the air), ``recipient_stored`` (the other side confirmed that it
saved it), ``expired`` (nobody confirmed within a week).
"""
import hashlib
import os
import threading
import time

from . import aead, cform, lform, model
from .store import StoreFull

HELLO = 'fc2:hello'
HELLO_REVISION = 1000000
HELLO_EVERY = 86400         # The first wait before a contact that never answered is asked again; it doubles...
HELLO_SLOWEST = 30 * 86400  # ...up to this.
HELLO_AGAIN = 600           # A contact that has this core answers in one small message.
LIFETIME = 7 * 86400
RADIO_PAST = 30 * 86400
RADIO_FUTURE = 86400
RADIO_ATTEMPTS = 4
RADIO_AFTER_RELAY = 600
FINAL = ('recipient_stored', 'delivered', 'expired')
# What every released application plays: Opus and the three Codec2 "radio" modes.
LEGACY_MODES = (model.OPUS, 0x07, 0x08, 0x09)


class CoreError(Exception):
    """Stable codes for callers; never a storage path or message text."""


class _Guard:
    """The core lock. Observers run after the outermost holder released it."""

    def __init__(self, core):
        self.core = core

    def __enter__(self):
        core = self.core
        core._lock.acquire()
        core._depth += 1

    def __exit__(self, kind, value, trace):
        core = self.core
        core._depth -= 1
        events = []
        if not core._depth:
            events, core._events = core._events, []
        core._lock.release()
        for event in events:
            core._deliver(event)
        return False


class Core:
    def __init__(self, store, *, create_identity, durable=True, platform='android', version=0, clock=time.time,
                 audio_modes=LEGACY_MODES, compact_mailbox=True):
        """``audio_modes`` are the LXMF audio modes that this application can play.

        ``compact_mailbox=False`` keeps the LXMF form on the mailbox even between
        two cores of this version; the compact form then travels by radio only.
        """
        self.store = store
        self.identity = store.chat_identity(create=create_identity)
        self.public = self.identity.get_public_key()
        self.address = lform.address(self.public)
        self.durable, self.platform, self.version, self.clock = durable, platform, version, clock
        self.audio_modes = sorted({mode for mode in audio_modes if mode == model.OPUS or mode in model.RADIO_FRAMES})
        self.compact_mailbox = compact_mailbox
        self._lock = threading.RLock()
        self._depth = 0
        self._events = []
        self._pairs = {}
        self._tags = None
        self._changed = threading.Condition()
        self.revision = 0
        self._listeners = []
        self.reassembly = cform.Reassembly()

    def guard(self):
        return _Guard(self)

    # Change notification -----------------------------------------------------

    def subscribe(self, listener):
        """listener(event: dict) is called without the core lock, on the thread that made the change."""
        self._listeners.append(listener)

    def _emit(self, kind, **details):
        with self._lock:
            self._events.append(dict(details, event=kind))
            flush = not self._depth
            if flush:
                events, self._events = self._events, []
        if flush:
            for event in events:
                self._deliver(event)

    def _deliver(self, event):
        with self._changed:
            self.revision += 1
            event['revision'] = self.revision
            self._changed.notify_all()
        for listener in list(self._listeners):
            try:
                listener(event)
            except Exception:
                pass  # A broken observer must not lose a message.

    def wait(self, revision, timeout):
        """Blocks until something changed after ``revision``; returns the current revision."""
        with self._changed:
            self._changed.wait_for(lambda: self.revision != revision, timeout)
            return self.revision

    # Contacts ----------------------------------------------------------------

    def trust_contact(self, public):
        """Explicit trust in a full public key that the caller verified out of band."""
        address = lform.address(public)
        if address == self.address:
            raise CoreError('own_contact')
        with self.guard():
            try:
                added = self.store.save_contact(address.hex(), public.hex())
            except StoreFull:
                raise CoreError('contact_not_saved') from None
            except ValueError:
                raise CoreError('contact_changed') from None
            self._tags = None
            if added:
                self._emit('contact', peer=address.hex())
        return address.hex()

    def publishers(self):
        return self.store.get('service-publishers') or {}

    def pin_service_publisher(self, public):
        address = lform.address(public).hex()
        with self.guard(), self.store.transaction():
            publishers = self.publishers()
            if address not in publishers and len(publishers) >= 4:
                raise CoreError('publisher_quota')
            publishers[address] = public.hex()
            self.store.put('service-publishers', publishers)

    def support(self):
        return self.store.get('support-role')

    def contact_keys(self):
        """Verified addresses that may exchange messages now, as hex address -> hex public key.

        The official support sender is a contact only while its signed binding is live.
        """
        from ..support import active
        keys = {address: contact['public'] for address, contact in self.store.contacts().items()}
        role = self.support()
        if role is not None:
            address = lform.address(bytes.fromhex(role['sender_public'])).hex()
            keys.pop(address, None)
            if active(role):
                keys[address] = role['sender_public']
        return keys

    def _contact(self, peer):
        """The contact row of an address that may exchange messages; made on first use for support."""
        public = self.contact_keys().get(peer)
        if public is None:
            return None
        contact = self.store.contact(peer)
        if contact is None:
            try:
                self.store.save_contact(peer, public, limit=501)
            except ValueError:
                return None
            self._tags = None
            contact = self.store.contact(peer)
        return contact

    def _sender_keys(self):
        keys = {bytes.fromhex(address): bytes.fromhex(public) for address, public in self.contact_keys().items()}
        keys.update({bytes.fromhex(address): bytes.fromhex(public) for address, public in self.publishers().items()})
        return keys

    def _public(self, peer):
        public = self.contact_keys().get(peer) or self.publishers().get(peer)
        if public is None:
            contact = self.store.contact(peer)
            if contact is None:
                raise CoreError('unverified_contact')
            public = contact['public']
        return bytes.fromhex(public)

    def _pair(self, address):
        keys = self._pairs.get(address)
        if keys is None:
            contact = self.store.contact(address)
            if contact is None:
                raise CoreError('unverified_contact')
            keys = self._pairs[address] = cform.PairKeys(self.identity, self.address, bytes.fromhex(contact['public']))
        return keys

    def capabilities(self, peer):
        """What may be sent to this contact now without waiting for it: files and which voice modes."""
        contact = self.store.contact(peer)
        if contact is None:
            raise CoreError('unverified_contact')
        modes = sorted(set(contact.get('modes') or ()) | set(LEGACY_MODES)) if contact['v2'] else sorted(LEGACY_MODES)
        return dict(v2=contact['v2'], files=contact['v2'], audio_modes=modes,
                    radio=(contact.get('radio') or {}).get('node'))

    # Sending -----------------------------------------------------------------

    @staticmethod
    def needs(content):
        """What the peer's application must be able to do before this content may be sent to it."""
        if content['kind'] == 'file':
            return 'v2'
        if content['kind'] == 'audio' and content['audio_mode'] not in LEGACY_MODES:
            return 'mode:%d' % content['audio_mode']
        return None

    def _met(self, need, contact):
        if need is None:
            return True
        if contact is None or not contact['v2']:
            return False
        return need == 'v2' or int(need[5:]) in (contact.get('modes') or ())

    def queue(self, peer, content, *, radio=False):
        """Saves one outgoing message durably and returns its id; delivery is a carrier's job.

        ``radio=True`` asks for the radio path as well, even while the mailbox works.
        """
        try:
            content = model.validate(content)
        except ValueError:
            raise CoreError('invalid_input') from None
        if content['kind'] not in ('text', 'edit', 'audio', 'file'):
            raise CoreError('invalid_input')
        with self.guard():
            contact = self._contact(peer)
            if contact is None:
                raise CoreError('unverified_contact')
            original = None
            if content['kind'] == 'edit':
                original = self.store.message(content['target'])
                if (original is None or not original['outgoing'] or original['peer'] != peer
                        or original['kind'] != 'text' or content['revision'] != original.get('revision', 0) + 1):
                    raise CoreError('invalid_input')
            try:
                with self.store.transaction():
                    ident = self._enqueue(peer, content, radio=radio)
                    if original is not None:
                        self.store.update_message(original['id'], text=content['text'], revision=content['revision'],
                                                  edited=True, status='queued')
                    if not self._met(self.needs(content), contact):
                        self._hello(peer, ask=True, radio=radio)
            except StoreFull:
                raise CoreError('message_not_saved') from None
            self._emit('queued', peer=peer, id=ident)
        return ident

    def _enqueue(self, peer, content, *, radio=False, require_stored=None):
        contact = self.store.contact(peer)
        if contact is not None:
            nonce = self.store.next_nonce(peer, self.clock())
            stamp = cform.timestamp(nonce)
        else:  # A pinned service publisher: the LXMF form only.
            nonce, stamp = None, int(self.clock() * 1000) / 1000
        kind = content['kind']
        ident, raw = lform.pack(self.identity, self._public(peer), stamp, self._lxmf(content))
        ident = ident.hex()
        visible = kind in ('text', 'audio', 'file')
        body = content.get('audio') if kind == 'audio' else content.get('data')
        if visible:
            head = dict(id=ident, peer=peer, outgoing=True, kind=kind, text=content['text'],
                        timestamp=stamp, status='queued')
            if kind == 'audio':
                head.update(duration_ms=content['duration_ms'], audio_mode=content['audio_mode'])
            if kind == 'file':
                head.update(name=content['name'], size=len(body))
            self.store.add_message(head, body)
        durable = self.durable if require_stored is None else require_stored
        small = {name: value for name, value in content.items() if name not in ('audio', 'data', 'duration_ms')}
        # Bytes of the sealed compact form; None for what has no compact form of its own.
        size = None
        if nonce is not None and kind != 'stored':
            size = cform.NONCE + aead.TAG + len(cform.encode_body(content))
        self.store.put_outbox(dict(
            id=ident, peer=peer, nonce=nonce, timestamp=stamp, content=small, visible=visible,
            size=size, weight=len(raw), status='queued', attempt=None, resume=None, transient=None,
            require_stored=durable and kind not in ('stored', 'hello'),
            expires_at=self.clock() + LIFETIME, relay_attempts=0, retry_at=0, relayed_at=None,
            not_before=0, deferred=0, needs=self.needs(content) if visible else None,
            radio=dict(wanted=bool(radio) and size is not None, attempts=0, retry_at=0, sent=False, ref=None,
                       mtu=None)))
        return ident

    @staticmethod
    def _lxmf(content):
        """How content travels in the LXMF form. A hello is an edit of a message that does not exist:
        released applications keep it out of sight, and its header says which core wrote it."""
        if content['kind'] != 'hello':
            return content
        return dict(kind='edit', text=HELLO + ' ' + bytes(content['audio_modes']).hex(), target=content['target'],
                    revision=HELLO_REVISION)

    def _hello(self, peer, *, ask, radio=False):
        """Queues a statement of what this application can do, as a question when ``ask``.

        An application of the first core keeps every question as two hidden records
        of its small history, so a contact that never answered is asked again after
        a day, then after two, four and so on up to thirty; the header of its next
        message after an update tells the same without being asked.
        """
        contact = self.store.contact(peer)
        now = self.clock()
        if contact is None:
            return False
        asks = contact.get('asks') or 0     # Questions that a contact without this core left unanswered.
        if ask:
            wait = HELLO_AGAIN if contact['v2'] or not asks else min(HELLO_EVERY << min(asks - 1, 5), HELLO_SLOWEST)
            if now - (contact.get('hello') or 0) < wait:
                return False
        if any(entry['peer'] == peer and entry['content']['kind'] == 'hello' for entry in self.store.outbox().values()):
            return False
        self._enqueue(peer, dict(kind='hello', text='', audio_modes=self.audio_modes, ask=ask,
                                 target=os.urandom(32).hex()), radio=radio)
        if ask:
            self.store.update_contact(peer, hello=now, asks=0 if contact['v2'] else asks + 1)
        return True

    def _introduce(self, peer, via):
        """A contact's application has this core and has not said what voice it plays: ask.

        The question also tells it what this application plays, so both sides can
        choose the lightest voice mode without trying first. It is asked the way
        the contact was heard, and not again for ten minutes.
        """
        if self.store.contact(peer).get('modes') is not None:
            return
        with self.store.transaction():
            if self._hello(peer, ask=True, radio=via == 'radio'):
                self._emit('queued', peer=peer)

    def greet(self, limit=8):
        """Asks the contacts of the most recent conversations, once each, whether they run this core.

        Every ordinary message carries the same sign, so this only shortens the
        wait before a first file. The limit keeps the sender's share of the node free.
        """
        count = 0
        with self.guard():
            usable = self.contact_keys()
            contacts = self.store.contacts()
            recent = sorted(contacts, key=lambda peer: (contacts[peer]['last'] or {}).get('timestamp', 0), reverse=True)
            for peer in recent:
                if count >= limit:
                    break
                contact = contacts[peer]
                if peer in usable and contact['last'] and not contact['v2'] and not contact.get('hello'):
                    with self.store.transaction():
                        count += self._hello(peer, ask=True)
            if count:
                self._emit('queued')
        return count

    def delete(self, ident):
        """Removes one message from this device only; a copy that arrives later is not shown again.

        One that has not left the device yet is not sent, and neither is an edit of it.
        """
        with self.guard():
            head = self.store.message(ident)
            if head is None:
                return False
            with self.store.transaction():
                entry = self.store.outbox_entry(ident)
                if (entry is not None and entry['status'] == 'queued' and not entry['relay_attempts']
                        and not entry['radio']['sent']):
                    for other, item in self.store.outbox().items():
                        if item['content']['kind'] == 'edit' and item['content']['target'] == ident:
                            self.store.drop_outbox(other)
                self.store.delete_message(ident)
            self._emit('deleted', peer=head['peer'], id=ident)
            return True

    def delete_conversation(self, peer):
        """Removes every message with one contact from this device; the contact stays. Returns the count."""
        count = 0
        with self.guard():
            while True:
                heads = self.store.page(peer, limit=100)
                if not heads:
                    return count
                with self.store.transaction():
                    for head in heads:
                        count += self.delete(head['id'])

    def content(self, entry):
        """Full content of an outbox entry, bytes included."""
        content = dict(entry['content'])
        if content['kind'] == 'hello':
            return content
        if content['kind'] == 'audio':
            content['audio'] = self.store.body(entry['id'])
        elif content['kind'] == 'file':
            content['data'] = self.store.body(entry['id'])
        return model.validate(content)

    def packed(self, entry):
        """The signed LXMF form; identical bytes on every call."""
        kept = self.store.signed(entry['id'])
        if kept is not None:
            return kept         # Queued by the first core: its bytes and its id stay.
        ident, raw = lform.pack(self.identity, self._public(entry['peer']), entry['timestamp'],
                                self._lxmf(self.content(entry)))
        if ident.hex() != entry['id']:
            raise ValueError('Outgoing message changed')
        return raw

    def _compact(self, entry):
        """True when this entry travels in the compact form on the mailbox."""
        if not self.compact_mailbox or entry['nonce'] is None:
            return False
        contact = self.store.contact(entry['peer'])
        return bool(contact and contact['v2'])

    def blob(self, ident, token, *, short=False):
        """The ciphertext of one attempt for the node: ``recipient(16)`` and what only the recipient opens.

        ``short`` is for a node of format 2, which takes a compact envelope without padding.
        """
        with self.guard():
            entry = self.store.outbox_entry(ident)
            if entry is None or entry['attempt'] != token:
                raise ValueError('Message is not in flight')
            recipient = bytes.fromhex(entry['peer'])
            if not self._compact(entry):
                raw = self.packed(entry)
                # Encrypted once and kept: the node recognises a repeat by its bytes.
                blob = self.store.relay_blob(ident, lambda: recipient + lform.identity(self._public(entry['peer']))
                                             .encrypt(raw[16:]))
            else:
                keys = self._pair(entry['peer'])
                if entry['content']['kind'] == 'stored':
                    # One acknowledgement for every receipt that waits for this contact.
                    covered = [ident] + [other for other, item in self.store.outbox().items()
                                         if other != ident and item['peer'] == entry['peer']
                                         and item['content']['kind'] == 'stored' and item['status'] == 'queued'
                                         and item['not_before'] <= self.clock()][:15]
                    with self.store.transaction():
                        for other in covered[1:]:
                            self.store.put_outbox(dict(self.store.outbox_entry(other), status='sending', attempt=token,
                                                       resume='queued'))
                        prefixes = [bytes.fromhex(self.store.outbox_entry(other)['content']['target'])[:cform.ID_PREFIX]
                                    for other in covered]
                        sealed = cform.seal(keys, self.store.next_nonce(entry['peer'], self.clock()),
                                            dict(kind='ack', ids=prefixes))
                else:
                    sealed = cform.seal(keys, entry['nonce'], self.content(entry))
                blob = cform.envelope(recipient, keys.send_tag, sealed, pad=not short)
            transient = hashlib.sha256(blob).hexdigest()
            if entry['transient'] != transient:
                self.store.put_outbox(dict(self.store.outbox_entry(ident), transient=transient))
            return blob

    # Outbox state ------------------------------------------------------------

    def _show(self, entry, status):
        """History shows the state of a message, or of its latest edit."""
        content = entry['content']
        if entry['visible']:
            head = self.store.message(entry['id'])
            if head is not None and not head.get('edited'):
                self.store.update_message(entry['id'], status=status)
        elif content['kind'] == 'edit':
            head = self.store.message(content['target'])
            if head is not None and head['outgoing'] and head.get('revision') == content['revision']:
                self.store.update_message(content['target'], status=status)

    def _set_status(self, ident, status, **changes):
        entry = self.store.outbox_entry(ident)
        if entry is None:
            return None
        entry.update(status=status, **changes)
        # Without a receipt to wait for, leaving the device ends the work.
        done = status in FINAL or (status == 'relayed' and not entry['require_stored'])
        with self.store.transaction():
            self._show(entry, status)
            if done:
                self.store.drop_outbox(ident)
            else:
                self.store.put_outbox(entry)
        self._emit('status', id=ident, peer=entry['peer'], status=status)
        return None if done else entry

    def expire(self):
        with self.guard():
            now = self.clock()
            for ident, entry in self.store.outbox().items():
                if now >= entry['expires_at']:
                    self._set_status(ident, 'expired')

    def _blocked_support(self):
        from ..support import active
        role = self.support()
        if role is None or active(role):
            return None
        return lform.address(bytes.fromhex(role['sender_public'])).hex()

    def held(self, entry):
        """A message that the peer's application cannot take yet waits for it to say so."""
        return not self._met(entry['needs'], self.store.contact(entry['peer']))

    def server_pending(self):
        """Ids for the mailbox, oldest first: new messages and those due for another relay."""
        with self.guard():
            self.expire()
            now, blocked, result = self.clock(), self._blocked_support(), []
            for ident, entry in self.store.outbox().items():
                if entry['peer'] == blocked or now < entry['not_before'] or self.held(entry):
                    continue
                current = (entry['attempt'] or '').startswith(self.store.epoch + ':')
                if (entry['status'] == 'queued' or (entry['status'] == 'sending' and not current)
                        or (entry['status'] == 'relayed' and (entry['relayed_at'] is None or now >= entry['retry_at']))):
                    result.append(ident)
            return result

    def begin_attempt(self, ident):
        """Marks one outbox entry as being relayed and returns the token of this attempt."""
        with self.guard():
            entry = self.store.outbox_entry(ident)
            if entry is None:
                raise ValueError('Message is not pending')
            if entry['status'] == 'sending' and (entry['attempt'] or '').startswith(self.store.epoch + ':'):
                raise ValueError('Message is already in flight')
            token = self.store.epoch + ':' + os.urandom(16).hex()
            resume = entry['status'] if entry['status'] != 'sending' else entry['resume']
            self._set_status(ident, 'sending', attempt=token, resume=resume)
            return token

    def finish_attempt(self, ident, token, *, relayed, defer=False):
        """Ends an attempt and everything that rode along with it.

        ``defer`` is for a message that the node refuses for this recipient: it
        waits longer each time and does not hold up the others.
        """
        with self.guard():
            covered = [other for other, entry in self.store.outbox().items()
                       if entry['status'] == 'sending' and entry['attempt'] == token]
            if ident not in covered:
                return False
            now = self.clock()
            with self.store.transaction():
                for other in covered:
                    entry = self.store.outbox_entry(other)
                    if relayed:
                        attempts = min(entry['relay_attempts'] + 1, 7)
                        self._set_status(other, 'relayed', attempt=None, relay_attempts=attempts, relayed_at=now,
                                         retry_at=now + min(3600, 60 * 2 ** (attempts - 1)), deferred=0)
                    else:
                        # Back to where it was: a radio copy may already be on the air.
                        changes = dict(attempt=None)
                        if defer:
                            deferred = min(entry['deferred'] + 1, 8)
                            changes.update(deferred=deferred, not_before=now + min(3600, 30 * 2 ** (deferred - 1)))
                        self._set_status(other, 'relayed' if entry['resume'] == 'relayed' else 'queued', **changes)
            return True

    # Receiving ---------------------------------------------------------------

    def receive(self, blob):
        """One ciphertext from the mailbox. True when it added something new.

        ValueError means: leave it on the node (not for this device, unknown
        sender, bad signature, unsupported content, full history).
        """
        if type(blob) is not bytes or len(blob) <= 16 or blob[:16] != self.address:
            raise ValueError('Not for this device')
        with self.guard():
            opened = cform.open_envelope(blob)
            if opened is not None:
                for peer in self._tag_table().get(opened[0], ()):
                    try:
                        nonce, content = cform.open_sealed(self._pair(peer), opened[1])
                    except ValueError:
                        continue
                    result = self._compact_accept(peer, nonce, content, via='server', node=None)
                    if result is None:
                        raise ValueError('Contact verification required')
                    return bool(result.get('added'))
            plaintext = self.identity.decrypt(blob[16:])
            if plaintext is None:
                raise ValueError('Not for this device')
            return self.receive_lxmf(blob[:16] + plaintext)

    def receive_lxmf(self, raw):
        """One signed message in the LXMF form, as the first core and released applications write it."""
        with self.guard():
            message = lform.unpack(raw, recipient_public=self.public, contacts=self._sender_keys())
            peer = message['peer']
            contact = self._contact(peer)
            if contact is not None and contact['v2'] != message['marker']:
                changes = dict(v2=message['marker'])
                if not message['marker']:
                    changes['modes'] = None     # An application of the first core again: nothing is assumed.
                self.store.update_contact(peer, **changes)
                self._emit('contact', peer=peer)
            content = {name: value for name, value in message.items() if name not in ('id', 'peer', 'timestamp', 'marker')}
            if (content['kind'] == 'edit' and content['revision'] == HELLO_REVISION and message['marker']
                    and (content['text'] == HELLO or content['text'].startswith(HELLO + ' '))):
                try:
                    modes = list(bytes.fromhex(content['text'][len(HELLO) + 1:]))[:16]
                except ValueError:
                    modes = []
                content = dict(kind='hello', audio_modes=modes, ask=True)
            added = self._accept(peer, message['id'], message['timestamp'], content, via='server')
            if contact is not None and message['marker'] and content['kind'] not in ('hello', 'service'):
                self._introduce(peer, 'server')
            return added

    def _accept(self, peer, ident, stamp, content, *, via):
        kind = content['kind']
        if kind == 'stored':
            self._confirmed(peer, content['target'])
            return False
        if kind == 'service':
            from ..notices import applicable
            if peer not in self.publishers():
                raise ValueError('Service publisher not pinned')
            if not applicable(content['event'], self.platform, self.version, self.clock()):
                raise ValueError('Service event not applicable')
        elif self._contact(peer) is None:
            raise ValueError('Contact verification required')
        added, event = False, None
        try:
            with self.store.transaction():
                if kind == 'hello':
                    self._greeted(peer, content, via)
                elif not self.store.known(ident):
                    if kind == 'service':
                        self._notice(peer, ident, content['event'])
                        self.store.remember(ident, self.clock())
                        added, event = True, dict(event='notice', peer=peer)
                    elif kind == 'edit':
                        self.store.remember(ident, self.clock())
                        added = self._edit(peer, content)
                        event = dict(event='message', peer=peer, id=content['target']) if added else None
                    else:
                        head = dict(id=ident, peer=peer, outgoing=False, kind=kind, text=content['text'],
                                    timestamp=stamp, status='received', via=via, received=self.clock())
                        if kind == 'audio':
                            head.update(duration_ms=content['duration_ms'], audio_mode=content['audio_mode'])
                        if kind == 'file':
                            head.update(name=content['name'], size=len(content['data']))
                        added = self.store.add_message(head, content.get('audio') if kind == 'audio' else content.get('data'))
                        if added:
                            self._apply_waiting_edit(ident)
                            event = dict(event='message', peer=peer, id=ident)
                if kind != 'hello' and self.durable:
                    # Also for a repeated copy: the sender has not seen our receipt yet.
                    self._receipt(peer, ident)
        except StoreFull as full:
            raise ValueError(str(full)) from None
        if event is not None:
            self._emit(event.pop('event'), **event)
        return added

    def _greeted(self, peer, content, via):
        """The peer said what its application can do; answer once if it asked, the way the question came."""
        contact = self.store.contact(peer)
        modes = sorted({mode for mode in content['audio_modes'] if mode == model.OPUS or mode in model.RADIO_FRAMES})
        changes = dict(v2=True, modes=modes)
        for entry in self.store.outbox().values():
            if (entry['peer'] == peer and entry['content']['kind'] == 'hello' and entry['content']['ask']
                    and entry['status'] == 'queued' and not entry['relay_attempts'] and not entry['radio']['sent']):
                # Our own question has not left yet and is answered already: it goes as a statement.
                self.store.put_outbox(dict(entry, content=dict(entry['content'], ask=False)))
        if (content.get('ask') and self.clock() - (contact.get('answered') or 0) >= 60
                and self._hello(peer, ask=False, radio=via == 'radio')):
            changes['answered'] = self.clock()
            self._emit('queued', peer=peer)
        if self.store.update_contact(peer, **changes):
            self._emit('contact', peer=peer)

    def _receipt(self, peer, ident):
        for entry in self.store.outbox().values():
            if entry['peer'] == peer and entry['content'] == dict(kind='stored', text='', target=ident):
                return
        self._enqueue(peer, model.validate(dict(kind='stored', target=ident)), require_stored=False)
        self._emit('queued', peer=peer)

    def _confirmed(self, peer, target):
        """A storage receipt or acknowledgement for one of our messages."""
        entry = self.store.outbox_entry(target)
        if entry is None or entry['peer'] != peer or entry['content']['kind'] in ('stored', 'hello'):
            return False
        self._set_status(target, 'recipient_stored')
        return True

    def _edit(self, peer, content):
        original = self.store.message(content['target'])
        if original is None:
            waiting = self.store.get('waiting-edits') or {}
            known = waiting.get(content['target'])
            if known is None or content['revision'] > known['revision']:
                waiting[content['target']] = dict(peer=peer, text=content['text'], revision=content['revision'],
                                                  at=self.clock())
                for target in sorted(waiting, key=lambda item: waiting[item]['at'])[:-64]:
                    del waiting[target]
                self.store.put('waiting-edits', waiting)
            return False
        if (original['outgoing'] or original['peer'] != peer or original['kind'] != 'text'
                or content['revision'] <= original.get('revision', 0)):
            return False
        self.store.update_message(original['id'], text=content['text'], revision=content['revision'], edited=True)
        self.store.reopen(original['id'])
        return True

    def _apply_waiting_edit(self, ident):
        waiting = self.store.get('waiting-edits')
        if waiting and ident in waiting:
            edit = waiting.pop(ident)
            self.store.put('waiting-edits', waiting)
            self._edit(edit['peer'], dict(kind='edit', target=ident, text=edit['text'], revision=edit['revision']))

    def _notice(self, peer, ident, event):
        """A signed service notice from a pinned publisher, kept as the first core kept it."""
        name = 'notice:' + peer + ':' + event['event_id']
        previous = self.store.get(name)
        if previous is not None:
            if event['revision'] < previous['revision']:
                raise ValueError('Stale service revision')
            if event['revision'] == previous['revision'] and event != previous['signed_event']:
                raise ValueError('Conflicting service revision')
        elif len(self.store.names('notice:')) >= 1000:
            raise ValueError('Service history quota reached')
        if previous is None or event['revision'] > previous['revision']:
            self.store.put(name, dict(event, id='lxmf:' + name[7:], author=peer, publisher=peer, lxmf_id=ident,
                                      signed_event=event, read=False, notified=False,
                                      notification_suppressed=self.clock() - event['created'] > 86400))

    # The compact form, from either carrier -----------------------------------

    def _tag_table(self):
        if self._tags is None:
            table = {}
            for address in self.store.contacts():
                table.setdefault(self._pair(address).receive_tag, []).append(address)
            self._tags = table
        return self._tags

    def _compact_accept(self, peer, nonce, content, *, via, node):
        """What an authenticated compact message did: a dict for the carrier, None when it is not accepted."""
        contact = self.store.contact(peer)
        changes = {}
        if not contact['v2']:
            changes['v2'] = True
        if type(node) is int and (contact.get('radio') or {}).get('node') != node:
            changes['radio'] = dict(node=node, at=self.clock())
        if changes and self.store.update_contact(peer, **changes):
            self._emit('contact', peer=peer)
        kind = content['kind']
        if kind != 'hello' and peer in self.contact_keys():
            self._introduce(peer, via)
        if kind == 'ack':
            confirmed = [ident for ident, entry in self.store.outbox().items()
                         if entry['peer'] == peer and bytes.fromhex(ident)[:cform.ID_PREFIX] in content['ids']
                         and self._confirmed(peer, ident)]
            return dict(kind='ack', peer=peer, ids=confirmed)
        if kind == 'report':
            return dict(content, peer=peer)
        stamp = cform.timestamp(nonce)
        now = self.clock()
        if peer not in self.contact_keys() or (via == 'radio' and not now - RADIO_PAST <= stamp <= now + RADIO_FUTURE):
            return None
        if kind == 'hello':
            self._accept(peer, None, stamp, content, via=via)
            return dict(kind='hello', peer=peer)
        ident = cform.canonical_id(bytes.fromhex(peer), self.address, nonce, content).hex()
        added = self._accept(peer, ident, stamp, content, via=via)
        return dict(kind='message', peer=peer, id=ident, added=added)

    # Radio -------------------------------------------------------------------

    def radio_pending(self, *, mtu, max_frames, server_ok):
        """Ids due on the radio now, oldest first.

        The radio carries what the mailbox cannot deliver: everything while the
        mailbox is unreachable, and a message that sits on the node unconfirmed
        for ten minutes, in case the other side has only the radio.
        """
        with self.guard():
            self.expire()
            now, usable, result = self.clock(), self.contact_keys(), []
            for ident, entry in self.store.outbox().items():
                radio = entry['radio']
                if (entry['size'] is None or entry['peer'] not in usable or entry['status'] == 'sending'
                        or radio['attempts'] >= RADIO_ATTEMPTS or now < radio['retry_at'] or self.held(entry)
                        or cform.frame_count(entry['size'], radio['mtu'] or mtu) > max_frames):
                    continue
                waiting = (entry['status'] == 'relayed' and entry['relayed_at'] is not None
                           and now - entry['relayed_at'] >= RADIO_AFTER_RELAY)
                if radio['wanted'] or radio['sent'] or not server_ok or waiting:
                    result.append(ident)
            return result

    def radio_frames(self, ident, mtu, *, only=None):
        """(peer, frames) of one outbox entry for a link with ``mtu`` bytes a frame."""
        with self.guard():
            entry = self.store.outbox_entry(ident)
            if entry is None or entry['size'] is None:
                raise ValueError('Message is not pending')
            keys = self._pair(entry['peer'])
            sealed = cform.seal(keys, entry['nonce'], self.content(entry))
            ref = cform.reference(keys.send_tag, sealed).hex()
            # Fragments of one message keep their boundaries on every attempt.
            mtu = entry['radio']['mtu'] or mtu
            if entry['radio']['ref'] != ref or entry['radio']['mtu'] != mtu:
                self.store.put_outbox(dict(entry, radio=dict(entry['radio'], ref=ref, mtu=mtu)))
            return entry['peer'], cform.frames(keys.send_tag, sealed, mtu, only=only)

    def radio_sent(self, ident, wait):
        """The link took the frames of one message; expect an acknowledgement within ``wait`` seconds."""
        with self.guard():
            entry = self.store.outbox_entry(ident)
            if entry is None:
                return
            radio = dict(entry['radio'], attempts=entry['radio']['attempts'] + 1, sent=True,
                         retry_at=self.clock() + wait * 2 ** entry['radio']['attempts'])
            status = 'relayed' if entry['status'] == 'queued' else entry['status']
            with self.store.transaction():
                if entry['visible']:
                    self.store.update_message(ident, via='radio')
                self._set_status(ident, status, radio=radio)

    def radio_report(self, peer, ref, count, have):
        """The peer holds ``have`` of ``count`` fragments: returns (id, missing indexes) to resend."""
        with self.guard():
            for ident, entry in self.store.outbox().items():
                if entry['peer'] == peer and entry['radio']['ref'] == ref.hex():
                    missing = [index for index in range(count) if index not in have]
                    return (ident, missing) if missing else None
            return None

    def radio_control(self, peer, content, mtu):
        """Frames for an acknowledgement or a fragment report; nothing is stored."""
        with self.guard():
            keys = self._pair(peer)
            return cform.frames(keys.send_tag, cform.seal(keys, self.store.next_nonce(peer, self.clock()), content), mtu)

    def radio_reports(self, quiet):
        """Fragment reports to send for messages that stopped arriving: [(peer, report content)]."""
        with self.guard():
            result = []
            for tag, ref, count, have in self.reassembly.incomplete(self.clock(), quiet):
                for peer in self._tag_table().get(tag, []):
                    result.append((peer, dict(kind='report', ref=ref, count=count, have=have)))
            return result

    def radio_receive(self, frame, node=None):
        """One link frame from radio node ``node``. Returns None or what the carrier should do next:

        ``message``: peer and id of a stored (or repeated) message to acknowledge;
        ``ack``: ids of our messages that the peer confirmed; ``report``: the
        fragments it already holds of one of our messages; ``hello``.
        """
        try:
            parsed = cform.parse_frame(frame)
        except ValueError:
            return None
        with self.guard():
            candidates = self._tag_table().get(parsed[1])
            if not candidates:
                return None
            if parsed[0] == 'fragment':
                sealed = self.reassembly.add(*parsed[1:], self.clock())
                if sealed is None:
                    return None
            else:
                sealed = parsed[2]
            for peer in candidates:
                try:
                    nonce, content = cform.open_sealed(self._pair(peer), sealed)
                except ValueError:
                    continue
                try:
                    result = self._compact_accept(peer, nonce, content, via='radio', node=node)
                except ValueError:
                    return None  # Full history: no acknowledgement, the sender tries again later.
                if result is not None:
                    self._heard(peer)
                return result
            return None

    def _heard(self, peer):
        """The contact is on the air now: what the radio gave up on gets one more attempt."""
        now = self.clock()
        for entry in self.store.outbox().values():
            radio = entry['radio']
            if (entry['peer'] == peer and radio['sent'] and radio['attempts'] >= RADIO_ATTEMPTS
                    and now - radio['retry_at'] >= 60):
                self.store.put_outbox(dict(entry, radio=dict(radio, attempts=RADIO_ATTEMPTS - 1, retry_at=now)))
