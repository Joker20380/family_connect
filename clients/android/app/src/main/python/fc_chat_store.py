"""Android chat owner on the second messenger core. Private keys and bootstrap are never exposed by JSON API.

An account that the first core created is moved to the store of the second one
when it is opened here for the first time; the old file stays as it was.
"""
import json
import operator

from messenger.v2.core import LEGACY_MODES
from messenger.v2.errors import LocalError
from messenger.v2.local import LocalChat, contact_card
from messenger.v2.model import OPUS, RADIO_FRAMES, safe_name
from fc_rns_transport import initialize

# What the application may ask for by name, and the fields of each request.
SIGNATURES = {
    'profile': (), 'contacts': (), 'preview_contact': ('public',),
    'trust_contact': ('public', 'fingerprint'), 'queue': ('address', 'text'),
    'history': ('address', 'offset', 'limit'), 'delivery_state': (), 'request_sync': (), 'inbox': (),
    'mark_inbox': ('ids', 'flag'), 'rename_contact': ('address', 'name'), 'service_events': (),
    'edit_message': ('address', 'message_id', 'text'), 'queue_audio': ('address', 'audio'), 'audio': ('message_id',),
    'queue_radio': ('address', 'audio', 'mode', 'confirmed'),
    'import_events': ('feed',), 'mark_events': ('ids', 'flag'),
    'subscription_status': ('device',),
    # What came with the second core.
    'revision': (), 'view': ('address', 'end', 'pages'), 'conversations': (), 'page': ('address', 'before', 'limit'),
    'capabilities': ('address',), 'mark_conversation': ('address', 'flag'),
    'queue_file': ('address', 'name', 'data', 'text'), 'file': ('message_id',),
    'delete_message': ('message_id',), 'delete_conversation': ('address',),
}
# The largest request, in bytes of JSON: a feed of notices, a minute of voice or a file, and everything else.
LIMITS = {'import_events': 1048608, 'queue_audio': 180000, 'queue_radio': 180000, 'queue_file': 180000}
ERRORS = frozenset(('closed', 'closing', 'close_pending', 'delivery_unavailable', 'invalid_input', 'fingerprint_mismatch',
                    'own_contact', 'contact_not_saved', 'contact_changed', 'store_unavailable', 'unverified_contact',
                    'message_not_saved'))
PAGE = 50
WINDOW = 8      # The most pages of a conversation that one request of the screen brings.


class _JavaCipher:
    def __init__(self, callback):
        self.callback = callback

    def encrypt(self, nonce, data, aad):
        return bytes(self.callback.encrypt(nonce, data, aad))

    def decrypt(self, nonce, data, aad):
        return bytes(self.callback.decrypt(nonce, data, aad))


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise LocalError('invalid_input')
        result[key] = value
    return result


def voice_modes(modes):
    """The voice modes that the application says it plays, as the core takes them.

    The application names them as an array of Java numbers. Every application plays Opus and Codec2 at
    1600, 2400 and 3200 bit/s, so a list without one of them is a mistake of the caller and not a fact
    about the device; so is a number that is no voice mode, and a number named twice.
    """
    if modes is None:
        return tuple(sorted(LEGACY_MODES))
    try:
        named = [operator.index(mode) for mode in modes]
    except Exception:
        raise LocalError('runtime_context_unavailable') from None
    if (any(mode != OPUS and mode not in RADIO_FRAMES for mode in named) or len(set(named)) != len(named)
            or not set(LEGACY_MODES) <= set(named)):
        raise LocalError('runtime_context_unavailable')
    return tuple(sorted(named))


class Session:
    def __init__(self, directory, runtime_directory, cipher, create, platform, version, audio_modes=None):
        """``audio_modes`` are the voice modes that the application plays; without them, those of every application."""
        self.local = None
        self.carrier = None
        if platform != 'android' or type(version) is not int or not 0 <= version <= 2147483647:
            raise LocalError('runtime_context_unavailable')
        voice = voice_modes(audio_modes)
        try:
            initialize(str(runtime_directory))
            self.local = LocalChat(str(directory), create=create, cipher=_JavaCipher(cipher),
                                   platform=platform, version=version, audio_modes=voice)
        except Exception:
            raise LocalError('store_unavailable') from None

    def invoke(self, operation, payload):
        try:
            if self.local is None:
                raise LocalError('closed')
            if type(payload) is not str or len(payload.encode('utf-8')) > LIMITS.get(operation, 32768):
                raise LocalError('invalid_input')
            data = json.loads(payload, object_pairs_hook=_object)
            if operation not in SIGNATURES or type(data) is not dict or set(data) != set(SIGNATURES[operation]):
                raise LocalError('invalid_input')
            if operation == 'preview_contact':
                value = contact_card(data['public'])
            elif operation == 'view':
                value = self.view(**data)
            else:
                if operation == 'queue_file' and type(data['name']) is str:
                    # A file is called on this device as its owner pleased; the core takes a display name only.
                    data['name'] = safe_name(data['name'])
                value = getattr(self.local, operation)(**data)
            if operation == 'history':
                # A screen that asks this way knows text and voice alone: a file is shown there by its name.
                for item in value['messages']:
                    if item['kind'] == 'file':
                        item['text'] = '\U0001F4CE ' + item['name'] + ('\n' + item['text'] if item['text'] else '')
            return json.dumps(dict(ok=True, value=value), ensure_ascii=False, separators=(',', ':'))
        except LocalError as error:
            code = str(error)
            if code not in ERRORS:
                code = 'store_unavailable'
        except (ValueError, TypeError, RecursionError):
            code = 'invalid_input'
        except Exception:
            code = 'store_unavailable'
        return json.dumps(dict(ok=False, error=code), separators=(',', ':'))

    def view(self, address, end=None, pages=1):
        """What the messenger screen shows, in one request: the conversations with their last message and
        unread count, or for an open conversation its own card alone and a window of its messages.

        The window is ``pages`` pages of messages, oldest first: the newest ones, or with ``end`` (a ``seq``)
        those before that message. ``before`` in the answer is where an earlier page would begin, or None.
        """
        if ((address is not None and type(address) is not str) or (end is not None and type(end) is not int)
                or type(pages) is not int or not 1 <= pages <= WINDOW):
            raise LocalError('invalid_input')
        local = self.local
        # The revision is read before the data: a change in between costs the screen one more request,
        # and the screen never takes older data for a newer revision.
        result = dict(revision=local.revision(), conversations=local.conversations(), page=None)
        if address is not None:
            result['conversations'] = [card for card in result['conversations'] if card['address'] == address]
            messages, before = [], end
            with local.exclusive():     # One step: a message that arrives meanwhile cannot fall between two pages.
                for _ in range(pages):
                    part = local.page(address, before=before, limit=PAGE)
                    messages[:0] = part['messages']
                    before = part['before']
                    if before is None:
                        break
            result['page'] = dict(messages=messages, before=before)
        return result

    def watch(self, listener):
        """``listener.changed(revision)`` is called after every change that a screen may show.

        It is called on the thread that made the change, which may still hold the lock of the store:
        the listener takes note and returns, and never asks the store for anything.
        """
        if self.local is None:
            raise LocalError('closed')
        self.local.subscribe(lambda revision: listener.changed(revision))

    def accept_subscription(self, raw, device):
        if self.local is None:
            raise LocalError('closed')
        return json.dumps(self.local.accept_subscription_response(raw, device), ensure_ascii=False, separators=(',', ':'))

    def configure_delivery(self, host, port, public_hex, callbacks, expires=None):
        if self.local is None:
            raise LocalError('closed')
        if self.carrier is not None:
            if expires is None:
                raise LocalError('delivery_already_attached')
            if self.configuration == (host, port, public_hex):
                self.carrier.callbacks = callbacks
                self.carrier.expires = expires
                return
            self.local.detach_carrier()
            self.carrier.close()
            self.carrier = None
        from fc_chat_transport import CarrierMailbox, ServiceMailbox
        public = bytes.fromhex(public_hex)
        self.configuration = (host, port, public_hex)
        # Thirty seconds for one exchange, as before: a mobile network and the carrier of closed networks are slow.
        self.carrier = self.local.attach_carrier(
            lambda core: CarrierMailbox(core, host, port, public, callbacks) if expires is None else
            ServiceMailbox(core, host, port, public, callbacks, expires), timeout=30)

    def pin_publisher(self, public_hex):
        if self.local is None:
            raise LocalError('closed')
        self.local.pin_service_publisher(public_hex)

    def accept_support(self, payload, device):
        if self.local is None:
            raise LocalError('closed')
        self.local.accept_support_role(json.loads(payload, object_pairs_hook=_object), device)

    def enrollment_proof(self, device, challenge):
        if self.local is None:
            raise LocalError('closed')
        return json.dumps(self.local.enrollment_proof(device, challenge), separators=(',', ':'))

    def delivery_update(self, online, foreground):
        if self.local is None:
            raise LocalError('closed')
        return self.local.delivery_update(online=online, foreground=foreground)

    def close(self):
        if self.local is not None:
            self.local.close()
            if self.carrier is not None:
                self.carrier.close()
                self.carrier = None
            self.local = None
