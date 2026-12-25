"""The application's door to the v2 core: one object, plain data in and out, stable error codes.

It offers what ``messenger.local.LocalChat`` of the first core offers, under the
same names and with the same shapes, so an application moves over call by
call, and adds what the first core could not do: the conversation list in one
call, paging from the newest message, files, deleting, waiting for a change
instead of asking every two seconds, what a contact's application can take,
and the radio.

Opening an account that the first core created moves it to format 2 once (see
``migrate``). The owner supplies its storage key or cipher and explicitly
chooses enrollment (``create=True``) or resume. Never retry a failed resume
with ``create=True``. Nothing here returns signed bytes, private keys or
attempt tokens.
"""
import base64
import hashlib
import os
from pathlib import Path
import threading
import time

from . import lform, migrate, model, ogg
from .core import Core, CoreError, LEGACY_MODES
from .store import DATABASE, Store

_CONTROL = '\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069'
# Names of the core's own records: an application's setting never takes one of them.
_RESERVED = ('meta', 'identity', 'migrated', 'waiting-edits', 'service-', 'support-', 'subscription-', 'notice:')


class LocalError(Exception):
    """Stable codes only: safe for a native UI, never the text of an underlying exception."""


def _hex(value, size):
    if type(value) is not str or len(value) != size * 2:
        raise LocalError('invalid_input')
    try:
        raw = bytes.fromhex(value)
    except ValueError:
        raise LocalError('invalid_input') from None
    if raw.hex() != value:
        raise LocalError('invalid_input')
    return raw


def _base64(value, limit):
    if type(value) is not str or len(value) > limit:
        raise LocalError('invalid_input')
    try:
        return base64.b64decode(value, validate=True)
    except ValueError:
        raise LocalError('invalid_input') from None


def contact_card(public):
    """Preview only. The caller must arrange an independent check of the fingerprint."""
    raw = _hex(public, 64)
    try:
        address = lform.address(raw).hex()
    except Exception:
        raise LocalError('invalid_input') from None
    return dict(address=address, public=public, fingerprint=hashlib.sha256(raw).hexdigest())


class LocalChat:
    def __init__(self, directory, key=None, *, create, cipher=None, platform='android', version=0,
                 audio_modes=LEGACY_MODES, durable=True, compact_mailbox=True, settings=()):
        """``audio_modes`` are the voice modes that this application plays (see ``queue_radio``).

        ``compact_mailbox=False`` keeps every message on the server in the signed
        form of the first core, at four times the size of a short text.
        ``settings`` names the application's own small records in the encrypted
        store (see ``setting``); they move with an account of the first core.
        """
        if (type(create) is not bool or type(settings) not in (tuple, list)
                or any(type(name) is not str or not name or name.startswith(_RESERVED) for name in settings)):
            raise LocalError('invalid_input')
        self._settings = tuple(settings)
        self._lock = threading.RLock()
        self._store = self._core = self._delivery = self._radio = None
        self._closing = False
        self.migrated = None        # Counts of what was moved from the first core in this opening.
        root = Path(directory)
        second, first = root / DATABASE, root / migrate.FIRST
        made = False
        try:
            if create:
                if second.exists() or first.exists():
                    raise ValueError('An account already lives here')
                self._store = Store(root, key, create=True, cipher=cipher)
            else:
                if not second.exists() and not first.exists():
                    raise ValueError('Chat store unavailable')
                made = not second.exists()
                self._store = Store(root, key, create=made, cipher=cipher)
                if self._store.get('identity') is None:
                    self.migrated = migrate.run(self._store, root, settings=self._settings)
            self._core = Core(self._store, create_identity=create, durable=durable, platform=platform,
                              version=version, audio_modes=audio_modes, compact_mailbox=compact_mailbox)
        except Exception:
            self.close()
            if made:
                # The move did not happen: leave no empty store that a later opening could mistake for the account.
                for suffix in ('', '-wal', '-shm'):
                    try:
                        os.unlink(str(second) + suffix)
                    except OSError:
                        pass
            raise LocalError('store_unavailable') from None

    def _require_open(self):
        if self._core is None:
            raise LocalError('closed')
        if self._closing:
            raise LocalError('closing')

    def _address(self, address):
        _hex(address, 16)
        return address

    def subscribe(self, listener):
        """``listener(revision)`` is called after every change that a screen may show, on the thread
        that made the change. It must return at once and leave the work to its own thread: the caller
        may still hold the lock of this object."""
        with self._lock:
            self._require_open()
            self._core.subscribe(lambda event: listener(event['revision']))

    def revision(self):
        """The number of the last change, as ``subscribe`` and ``changes`` give it. Never waits for the
        lock, so the owner of a main loop may call it; 0 once the account is closed."""
        core = self._core
        return 0 if core is None else core.revision

    def exclusive(self):
        """``with chat.exclusive():`` makes several calls one step: no other caller gets in between."""
        return self._lock

    def setting(self, name):
        """One of the application's own records, None before it was saved."""
        if name not in self._settings:
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            return self._store.get(name)

    def save_setting(self, name, value):
        """Replaces one of the application's own records; durable when this returns."""
        if name not in self._settings:
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            try:
                self._store.put(name, value)
            except (TypeError, ValueError):
                raise LocalError('invalid_input') from None

    # Account and contacts ------------------------------------------------------

    def profile(self):
        with self._lock:
            self._require_open()
            return contact_card(self._core.public.hex())

    def enrollment_proof(self, device, challenge):
        from ..admission import message
        with self._lock:
            self._require_open()
            public = self._core.public.hex()
            try:
                return dict(chat_public=public,
                            chat_signature=self._core.identity.sign(message(public, device, challenge)).hex())
            except Exception:
                raise LocalError('invalid_input') from None

    def trust_contact(self, public, fingerprint):
        # A pasted address alone is not enough: the full verified key is kept.
        card = contact_card(public)
        _hex(fingerprint, 32)
        if fingerprint != card['fingerprint']:
            raise LocalError('fingerprint_mismatch')
        with self._lock:
            self._require_open()
            try:
                self._core.trust_contact(bytes.fromhex(public))
            except CoreError as error:
                raise LocalError(str(error)) from None
            except Exception:
                raise LocalError('contact_not_saved') from None
            return card

    def pin_service_publisher(self, public):
        """Trusted platform code pins a key that signs service notices. Not a caller-controlled operation."""
        raw = _hex(public, 64)
        with self._lock:
            self._require_open()
            try:
                self._core.pin_service_publisher(raw)
            except CoreError as error:
                raise LocalError(str(error)) from None
            return True

    def accept_support_role(self, value, device):
        """Authenticated enrollment's support binding; see ``messenger.support``."""
        from ..support import accept
        with self._lock:
            self._require_open()
            try:
                accept(self._store, value, device, self._core.public.hex())
            except ValueError:
                raise LocalError('invalid_input') from None
            self._core._tags = None
            return True

    def _cards(self):
        from ..support import active
        rows = self._store.contacts()
        cards = []
        for address, row in rows.items():
            card = contact_card(row['public'])
            if row['name']:
                card['name'] = row['name']
            cards.append(card)
        support = self._core.support()
        if support is not None:
            card = contact_card(support['sender_public'])
            cards = [item for item in cards if item['address'] != card['address']]
            card.update(official_support=active(support), support_unavailable=not active(support))
            cards.insert(0, card)
        return cards, rows

    def contacts(self):
        with self._lock:
            self._require_open()
            try:
                return self._cards()[0]
            except Exception:
                raise LocalError('store_unavailable') from None

    def conversations(self):
        """Every contact with its last message and unread count, most recent first. One small read."""
        with self._lock:
            self._require_open()
            try:
                cards, rows = self._cards()
                for card in cards:
                    row = rows.get(card['address'])
                    card.update(total=row['total'] if row else 0, unread=len(row['unread']) if row else 0,
                                last=row['last'] if row else None, **self._abilities(row))
                # Stable: the support sender first among conversations without messages.
                return sorted(cards, key=lambda card: -(card['last'] or {}).get('timestamp', 0))
            except Exception:
                raise LocalError('store_unavailable') from None

    @staticmethod
    def _abilities(row):
        modes = sorted(set(LEGACY_MODES) | set((row or {}).get('modes') or ())) if row and row['v2'] else sorted(LEGACY_MODES)
        return dict(files=bool(row and row['v2']), audio_modes=modes, radio=bool(row and row.get('radio')))

    def capabilities(self, address):
        """What may be sent to this contact now without waiting: files, voice modes, and whether a radio is known."""
        self._address(address)
        with self._lock:
            self._require_open()
            row = self._store.contact(address)
            if row is None and address not in self._core.contact_keys():
                raise LocalError('unverified_contact')
            return self._abilities(row)

    def rename_contact(self, address, name):
        self._address(address)
        if type(name) is not str or len(name) > 80 or any(ord(char) < 32 or char in _CONTROL for char in name):
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            if self._core._contact(address) is None:
                raise LocalError('unverified_contact')
            self._store.update_contact(address, name=name.strip() or None)
            card = next(card for card in self.contacts() if card['address'] == address)
        self._core._emit('contact', peer=address)
        return card

    # Sending -------------------------------------------------------------------

    def _queue(self, address, content, radio=False):
        self._address(address)
        if type(radio) is not bool:
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            try:
                return self._core.queue(address, content, radio=radio)
            except CoreError as error:
                raise LocalError(str(error)) from None
            except Exception:
                raise LocalError('message_not_saved') from None

    def queue(self, address, text, *, radio=False):
        """Saves a text for delivery and returns its id. ``radio=True`` also asks for the radio path."""
        return self._queue(address, dict(kind='text', text=text), radio)

    def edit_message(self, address, message_id, text):
        self._address(address)
        _hex(message_id, 32)
        with self._lock:
            self._require_open()
            original = self._store.message(message_id)
            if original is None:
                raise LocalError('invalid_input')
            return self._queue(address, dict(kind='edit', text=text, target=message_id,
                                             revision=original.get('revision', 0) + 1))

    def queue_audio(self, address, audio):
        """A recorded Opus voice message, base64."""
        try:
            raw = ogg.finalize(_base64(audio, 175000))
        except ValueError:
            raise LocalError('invalid_input') from None
        return self._queue(address, dict(kind='audio', audio=raw, audio_mode=model.OPUS))

    def queue_radio(self, address, audio, mode, confirmed, *, radio=False):
        """Codec2 frames, base64: the voice that sounds like a radio set and weighs next to nothing.

        Modes 7, 8 and 9 play in every released application; 3 and 4 (700C and
        1200) wait until the contact's application said that it plays them. The
        name is the first core's and means the sound; ``radio=True``, here as in
        ``queue``, asks to send it over a connected Meshtastic device as well.
        """
        if confirmed is not True:
            raise LocalError('invalid_input')
        raw = _base64(audio, 32000)
        try:
            model.radio_duration(raw, mode)
        except ValueError:
            raise LocalError('invalid_input') from None
        return self._queue(address, dict(kind='audio', audio=raw, audio_mode=mode), radio)

    def queue_file(self, address, name, data, text='', *, radio=False):
        """A small file (up to 120 000 bytes), base64, with an optional caption."""
        return self._queue(address, dict(kind='file', name=name, data=_base64(data, 160004), text=text), radio)

    # Reading -------------------------------------------------------------------

    def _item(self, head):
        item = {name: head[name] for name in ('id', 'peer', 'text', 'timestamp', 'outgoing', 'status', 'kind', 'seq')}
        item.update({name: head[name] for name in ('duration_ms', 'audio_mode', 'edited', 'revision', 'name', 'size', 'via')
                     if name in head})
        if head['outgoing'] and head['status'] in ('queued', 'sending'):
            entry = self._store.outbox_entry(head['id'])
            if item['status'] == 'sending' and (entry is None or not (entry['attempt'] or '').startswith(
                    self._store.epoch + ':')):
                item['status'] = 'queued'       # An attempt of a process that is gone.
            if entry is not None and self._core.held(entry):
                item['hold'] = 'contact_update'     # Waits until the contact's application can take it.
        return item

    def history(self, address, *, offset=0, limit=50):
        """Oldest first from ``offset``, as the first core paged. ``page`` is cheaper for a chat screen."""
        self._address(address)
        if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 100:
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            try:
                row = self._store.contact(address)
                total = row['total'] if row else 0
                messages = [self._item(head) for head in self._store.window(address, offset=offset, limit=limit)]
                following = offset + len(messages)
                return dict(messages=messages, total=total, next_offset=following if following < total else None)
            except Exception:
                raise LocalError('store_unavailable') from None

    def page(self, address, *, before=None, limit=50):
        """The newest ``limit`` messages, or those older than ``before`` (a ``seq``); oldest first within the page."""
        self._address(address)
        if (before is not None and (type(before) is not int or before < 1)) or type(limit) is not int or not 1 <= limit <= 100:
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            try:
                heads = self._store.page(address, before=before, limit=limit + 1)
                more = len(heads) > limit
                messages = [self._item(head) for head in heads[-limit:]]
                return dict(messages=messages, before=messages[0]['seq'] if more else None)
            except Exception:
                raise LocalError('store_unavailable') from None

    def _body(self, message_id, kind):
        _hex(message_id, 32)
        with self._lock:
            self._require_open()
            head = self._store.message(message_id)
            raw = self._store.body(message_id) if head is not None and head['kind'] == kind else None
            if raw is None:
                raise LocalError('invalid_input')
            return head, raw

    def audio(self, message_id):
        head, raw = self._body(message_id, 'audio')
        return dict(audio=base64.b64encode(raw).decode(), duration_ms=head['duration_ms'], mode=head['audio_mode'])

    def file(self, message_id):
        head, raw = self._body(message_id, 'file')
        return dict(name=head['name'], size=len(raw), text=head['text'], data=base64.b64encode(raw).decode())

    def inbox(self):
        """Incoming messages that are unread or not yet notified. The first core returned every incoming message."""
        with self._lock:
            self._require_open()
            result = {}
            for address, row in self._store.contacts().items():
                for name in ('unread', 'unnotified'):
                    if row[name]:
                        for head in self._store.pending(address, name):
                            result[head['seq']] = {key: head[key] for key in
                                                   ('id', 'peer', 'text', 'timestamp', 'read', 'notified', 'kind',
                                                    'revision') if key in head}
            return [result[seq] for seq in sorted(result)]

    def mark_inbox(self, ids, flag):
        if (flag not in ('read', 'notified') or type(ids) is not list or len(ids) > 1000
                or any(type(ident) is not str for ident in ids)):
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            groups = {}
            for ident in ids:
                try:
                    head = self._store.message(ident)
                except ValueError:
                    raise LocalError('invalid_input') from None
                if head is not None:
                    groups.setdefault(head['peer'], []).append(ident)
            changed = 0
            with self._store.transaction():
                for address, members in groups.items():
                    changed += self._store.flag(address, members, flag)
            core = self._core
        if changed:
            core._emit('flags')     # Another window shows the same counters.
        return True

    def mark_conversation(self, address, flag='read'):
        """Everything in one conversation is read (or notified): what opening a chat does."""
        self._address(address)
        if flag not in ('read', 'notified'):
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            changed = self._store.flag_all(address, flag)
            core = self._core
        if changed:
            core._emit('flags', peer=address)
        return changed

    def delete_message(self, message_id):
        """Removes one message from this device only. A copy that arrives later is not shown again,
        and a message that has not left the device yet is not sent."""
        _hex(message_id, 32)
        with self._lock:
            self._require_open()
            return self._core.delete(message_id)

    def delete_conversation(self, address):
        """Removes every message with this contact from this device; the contact stays."""
        self._address(address)
        with self._lock:
            self._require_open()
            return self._core.delete_conversation(address)

    def changes(self, revision=0, timeout=25):
        """Blocks until something changed after ``revision`` and returns the new revision.

        A screen calls it in a loop instead of asking for the history every two seconds.
        """
        if type(revision) is not int or type(timeout) not in (int, float) or not 0 <= timeout <= 60:
            raise LocalError('invalid_input')
        with self._lock:
            self._require_open()
            core = self._core
        return core.wait(revision, timeout)

    # Service notices and the subscription view ---------------------------------

    def _events(self, incoming=None):
        store = self._store
        with store.transaction():
            events = store.get('service-events') or []
            if incoming is not None:
                known = {event['id']: event for event in events}
                for event in incoming:
                    if event['id'] not in known:
                        value = dict(event, read=False, notified=False)
                        events.append(value)
                        known[event['id']] = value
                        continue
                    original = {name: value for name, value in known[event['id']].items() if name not in ('read', 'notified')}
                    revision, previous = event.get('revision', 1), original.get('revision', 1)
                    if revision < previous:
                        continue
                    if revision > previous:
                        if any(event[name] != original[name] for name in ('created', 'expires', 'author', 'kind', 'platforms')):
                            raise ValueError('Changed service identity')
                        known[event['id']].clear()
                        known[event['id']].update(event, read=False, notified=False)
                    else:
                        skip = ('revision', 'updated', 'editor')
                        if ({name: value for name, value in original.items() if name not in skip}
                                != {name: value for name, value in event.items() if name not in skip}):
                            raise ValueError('Changed service event')
                        if 'revision' in original and 'revision' in event and original != event:
                            raise ValueError('Changed service revision')
                        if 'revision' in event:
                            known[event['id']].update(event)
                if len(events) > 1000:
                    raise ValueError('Service history quota reached')
                store.put('service-events', events)
            notices = [store.get(name) for name in store.names('notice:')]
            return [event for event in events + notices if event['expires'] > time.time()]

    def service_events(self):
        with self._lock:
            self._require_open()
            return self._events()

    def import_events(self, feed):
        from ..service_events import validate_feed
        try:
            events = validate_feed(feed, platform=self._core.platform)
        except (ValueError, RuntimeError):
            raise LocalError('invalid_input') from None
        return self.accept_events(events)

    def accept_events(self, events):
        """Events that trusted platform code already took through ``service_events.validate_feed``."""
        with self._lock:
            self._require_open()
            before = self._store.get('service-events')
            try:
                result = self._events(events)
            except (ValueError, RuntimeError, KeyError, TypeError):
                raise LocalError('invalid_input') from None
            changed = self._store.get('service-events') != before
            core = self._core
        if changed:
            core._emit('notice')
        return result

    def mark_events(self, ids, flag):
        if (flag not in ('read', 'notified') or type(ids) is not list or len(ids) > 1000
                or any(type(ident) is not str for ident in ids)):
            raise LocalError('invalid_input')
        changed = []

        def mark(event):
            if event['id'] not in ids:
                return False
            before = (event.get('read'), event.get('notified'))
            event[flag] = True
            if flag == 'read':
                event['notified'] = True
            if (event['read'], event['notified']) != before:
                changed.append(event['id'])
            return True
        with self._lock:
            self._require_open()
            store = self._store
            with store.transaction():
                events = store.get('service-events') or []
                if any([mark(event) for event in events]):
                    store.put('service-events', events)
                subscription = store.get('subscription-view')
                if subscription is not None and subscription['notice'] is not None and mark(subscription['notice']):
                    store.put('subscription-view', subscription)
                for name in store.names('notice:'):
                    event = store.get(name)
                    if mark(event):
                        store.put(name, event)
            core = self._core
        if changed:
            core._emit('flags')
        return True

    def subscription_status(self, device):
        from ..subscription_view import view
        with self._lock:
            self._require_open()
            try:
                return view(self._store.get('subscription-view'), device, time.time())
            except ValueError:
                raise LocalError('invalid_input') from None

    def accept_subscription_response(self, raw, device):
        """Only for the authenticated subscription adapter, never for a caller-controlled request."""
        from ..subscription_view import accept, decode_response, view
        with self._lock:
            self._require_open()
            status, confirmed_at, event = decode_response(raw, device)
            with self._store.transaction():
                previous = self._store.get('subscription-view')
                current = accept(previous, status, device=device, confirmed_at=confirmed_at, event=event)
                if current is not previous:
                    self._store.put('subscription-view', current)
            return dict(accepted=current is not previous, view=view(current, device, time.time()))

    # Carriers ------------------------------------------------------------------

    def attach_carrier(self, factory, **limits):
        """Trusted platform code builds the mailbox for this account: ``factory(core)`` returns a
        ``messenger.v2.mailbox.Mailbox``. Nothing opens before the lifecycle allows it."""
        from .delivery import Delivery
        with self._lock:
            self._require_open()
            if self._delivery is not None:
                raise LocalError('delivery_already_attached')
            carrier = factory(self._core)
            try:
                self._delivery = Delivery(self._core, carrier, **limits)
            except BaseException:
                carrier.close()
                raise
            if self._radio is not None:
                self._radio.server_ok = self._delivery.healthy
            return carrier

    def delivery_update(self, *, online=None, foreground=None, keep=None, hinted_only=None):
        with self._lock:
            self._require_open()
            if self._delivery is None:
                raise LocalError('delivery_unavailable')
            return self._delivery.update(online=online, foreground=foreground, keep=keep, hinted_only=hinted_only)

    def request_sync(self):
        with self._lock:
            self._require_open()
            if self._delivery is None:
                raise LocalError('delivery_unavailable')
            return self._delivery.request_sync(now=True)

    def delivery_state(self):
        with self._lock:
            self._require_open()
            if self._delivery is None:
                return dict(attached=False)
            return dict(attached=True, **self._delivery.snapshot())

    def detach_carrier(self):
        with self._lock:
            self._require_open()
            if self._delivery is not None:
                if not self._delivery.close():
                    raise LocalError('close_pending')
                self._delivery = None
                if self._radio is not None:
                    self._radio.server_ok = lambda: False

    def greet(self):
        """Asks the contacts of recent conversations, once each, whether their application has this core."""
        with self._lock:
            self._require_open()
            return self._core.greet()

    # Radio (Meshtastic) ----------------------------------------------------------

    def attach_radio(self, write, *, stream=True, channel=0):
        """A Meshtastic device is connected. ``write(data)`` hands bytes to it; ``stream=False`` for Bluetooth.

        Afterwards pass what the device sends to ``radio_feed`` and call ``radio_tick`` about once a second.
        """
        from .radio import Radio
        with self._lock:
            self._require_open()
            if self._radio is not None:
                raise LocalError('radio_already_attached')
            delivery = self._delivery
            self._radio = Radio(self._core, write, stream=stream, channel=channel,
                                server_ok=delivery.healthy if delivery is not None else None)
            self._radio.start()

    def _attached_radio(self):
        with self._lock:
            self._require_open()
            if self._radio is None:
                raise LocalError('radio_unavailable')
            return self._radio

    def radio_feed(self, data):
        """Bytes from the device: a chunk of a serial or TCP stream, or one Bluetooth FromRadio value."""
        if type(data) is not bytes:
            raise LocalError('invalid_input')
        radio = self._attached_radio()
        (radio.feed if radio.client.stream else radio.receive)(data)

    def radio_tick(self):
        self._attached_radio().tick()

    def radio_status(self):
        with self._lock:
            self._require_open()
            radio = self._radio
        if radio is None:
            return dict(attached=False)
        return dict(attached=True, **radio.status())

    def detach_radio(self):
        with self._lock:
            self._require_open()
            radio, self._radio = self._radio, None
        if radio is not None:
            radio.stop()

    def close(self, *, timeout=31):
        with self._lock:
            self._closing = True
            if self._delivery is not None and not self._delivery.close(timeout=timeout):
                # A live worker may still be committing. Keep the store, refuse new work, let the caller retry.
                raise LocalError('close_pending')
            if self._radio is not None:
                self._radio.stop()
            if self._store is not None:
                self._store.close()
            self._store = self._core = self._delivery = self._radio = None
