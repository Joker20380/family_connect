"""The compact wire form: what two contacts with this core exchange, on any carrier.

A message is sealed once for one contact. A narrow link (Meshtastic, about 200
bytes a packet) carries it as frames, the mailbox as one padded envelope:

    single    C0 tag(4) nonce(8) sealed-body
    fragment  C1 tag(4) ref(4) index(1) count(1) chunk
    envelope  recipient(16) pad(1) single-frame zero-bytes(pad)

(``pad`` is zero for a node of format 2 and fills up to 112 bytes for a node
of the first format, which refuses anything shorter.)

``nonce(8) sealed-body`` is what the fragments of one message carry in order;
``ref`` is the first four bytes of SHA-256 over the tag and those bytes.
The body is sealed with ChaCha20-Poly1305 under a key that only the two
contacts can derive (X25519 of their chat identities, one key per direction),
so a frame needs no signature. ``tag`` names the directed pair without naming
either identity. The nonce is the time in 1/65536 of a second, moved forward
when needed so that it strictly increases for a pair, which also makes it the
timestamp of the message.
One nonce seals one plaintext only: a retry and the other carrier repeat the
same sealed bytes, and padding stays outside them.

Message kinds map one to one onto the LXMF form, so the same message has the
same id on either path and a copy that arrives twice is recognised.
"""
import hashlib
import hmac

from . import aead, lform, model, textcode

SINGLE, FRAGMENT = 0xc0, 0xc1
TEXT, EDIT, VOICE, FILE, ACK, REPORT, HELLO = range(7)
TAG = 4
NONCE = 8
MIN_MTU = 64
MAX_FRAGMENTS = 64
ID_PREFIX = 8
_SALT = b'family-connect/chat/compact/v1'


class PairKeys:
    """Directional keys and tags for one verified contact."""

    def __init__(self, identity, own_address, peer_public):
        if type(peer_public) is not bytes or len(peer_public) != 64:
            raise ValueError('Invalid contact public key')
        from RNS.Cryptography import X25519PublicKey
        peer_address = lform.address(peer_public)
        if peer_address == own_address:
            raise ValueError('Own contact')
        secret = identity.prv.exchange(X25519PublicKey.from_public_bytes(peer_public[:32]))
        if not any(secret):
            raise ValueError('Invalid contact public key')
        self.own_address, self.peer_address, self.peer_public = own_address, peer_address, peer_public
        outgoing = aead.hkdf(secret, salt=_SALT, info=own_address + peer_address, length=36)
        incoming = aead.hkdf(secret, salt=_SALT, info=peer_address + own_address, length=36)
        self.send_key, self.send_tag = outgoing[:32], outgoing[32:]
        self.receive_key, self.receive_tag = incoming[:32], incoming[32:]


def _varint(value):
    if type(value) is not int or not 0 <= value < 1 << 32:
        raise ValueError('Invalid length')
    output = bytearray()
    while True:
        output.append(value & 0x7f | (0x80 if value > 0x7f else 0))
        value >>= 7
        if not value:
            return bytes(output)


def _read_varint(data, offset):
    value = shift = 0
    while True:
        if offset >= len(data) or shift > 28:
            raise ValueError('Invalid length')
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7f) << shift
        if not byte & 0x80:
            if shift and not byte:
                raise ValueError('Invalid length')  # One encoding per value.
            return value, offset
        shift += 7


TICKS = 65536


def timestamp(nonce):
    """Seconds as the LXMF form carries them for this nonce.

    A nonce counts 1/65536 of a second, which a float holds exactly, so two
    messages never share a timestamp and equal texts never share an id.
    """
    return nonce / TICKS


def encode_body(content):
    """Body bytes for message content or a control dict (ack, report, hello)."""
    kind = content.get('kind')
    if kind == 'ack':
        prefixes = content['ids']
        if (type(prefixes) is not list or not 1 <= len(prefixes) <= 16
                or any(type(item) is not bytes or len(item) != ID_PREFIX for item in prefixes)):
            raise ValueError('Invalid acknowledgement')
        return bytes([ACK]) + b''.join(prefixes)
    if kind == 'report':
        ref, count, have = content['ref'], content['count'], content['have']
        if (type(ref) is not bytes or len(ref) != 4 or type(count) is not int or not 2 <= count <= MAX_FRAGMENTS
                or type(have) is not list or any(type(index) is not int or not 0 <= index < count for index in have)):
            raise ValueError('Invalid fragment report')
        bitmap = bytearray((count + 7) // 8)
        for index in have:
            bitmap[index // 8] |= 1 << index % 8
        return bytes([REPORT]) + ref + bytes([count]) + bytes(bitmap)
    if kind == 'hello':
        modes = content.get('audio_modes', [])
        if (type(modes) is not list or len(modes) > 16 or type(content.get('ask', False)) is not bool
                or any(type(mode) is not int or not 0 <= mode <= 255 for mode in modes)):
            raise ValueError('Invalid hello')
        return bytes([HELLO | (0x10 if content.get('ask') else 0), len(modes)]) + bytes(modes)
    content = model.validate(content)
    kind = content['kind']
    if kind in ('text', 'edit', 'file'):
        coding, coded = textcode.encode(content['text'])
    if kind == 'text':
        return bytes([TEXT | coding << 4]) + coded
    if kind == 'edit':
        return bytes([EDIT | coding << 4]) + bytes.fromhex(content['target']) + _varint(content['revision']) + coded
    if kind == 'audio':
        return bytes([VOICE, content['audio_mode']]) + content['audio']
    if kind == 'file':
        name = content['name'].encode('utf-8')
        return bytes([FILE | coding << 4, len(name)]) + name + _varint(len(coded)) + coded + content['data']
    raise ValueError('Content has no compact form')


def decode_body(body):
    """Returns validated message content or a control dict."""
    if type(body) is not bytes or not body:
        raise ValueError('Empty body')
    kind, coding = body[0] & 0x0f, body[0] >> 4
    try:
        if kind == TEXT:
            return model.validate(dict(kind='text', text=textcode.decode(coding, body[1:])))
        if kind == EDIT:
            revision, offset = _read_varint(body, 33)
            return model.validate(dict(kind='edit', target=body[1:33].hex(), revision=revision,
                                       text=textcode.decode(coding, body[offset:])))
        if kind == HELLO:
            if coding > 1 or len(body) != 2 + body[1] or body[1] > 16:
                raise ValueError('Invalid hello')
            return dict(kind='hello', audio_modes=list(body[2:]), ask=bool(coding))
        if coding and kind != FILE:
            raise ValueError('Unexpected flags')
        if kind == VOICE:
            return model.validate(dict(kind='audio', audio_mode=body[1], audio=body[2:]))
        if kind == FILE:
            name_end = 2 + body[1]
            caption_size, offset = _read_varint(body, name_end)
            if offset + caption_size >= len(body):
                raise ValueError('Truncated file')
            return model.validate(dict(kind='file', name=body[2:name_end].decode('utf-8'),
                                       text=textcode.decode(coding, body[offset:offset + caption_size]),
                                       data=body[offset + caption_size:]))
        if kind == ACK:
            if len(body) < 1 + ID_PREFIX or (len(body) - 1) % ID_PREFIX or len(body) > 1 + 16 * ID_PREFIX:
                raise ValueError('Invalid acknowledgement')
            return dict(kind='ack', ids=[body[offset:offset + ID_PREFIX] for offset in range(1, len(body), ID_PREFIX)])
        if kind == REPORT:
            count = body[5]
            if not 2 <= count <= MAX_FRAGMENTS or len(body) != 6 + (count + 7) // 8:
                raise ValueError('Invalid fragment report')
            have = [index for index in range(count) if body[6 + index // 8] >> index % 8 & 1]
            if any(body[6 + index // 8] >> index % 8 & 1 for index in range(count, 8 * ((count + 7) // 8))):
                raise ValueError('Invalid fragment report')
            return dict(kind='report', ref=body[1:5], count=count, have=have)
    except (IndexError, UnicodeDecodeError):
        raise ValueError('Truncated body') from None
    raise ValueError('Unknown body kind')


def seal(keys, nonce, content):
    """``nonce(8) sealed-body`` for the peer of ``keys``; nonce must never repeat for it."""
    if type(nonce) is not int or not 0 < nonce < 1 << 53:
        raise ValueError('Invalid nonce')
    raw = nonce.to_bytes(NONCE, 'big')
    return raw + aead.seal(keys.send_key, bytes(4) + raw, encode_body(content), keys.send_tag + bytes([SINGLE]))


def open_sealed(keys, sealed):
    """Returns (nonce, content) of a message that the peer of ``keys`` sealed for us."""
    if type(sealed) is not bytes or len(sealed) < NONCE + aead.TAG + 1:
        raise ValueError('Invalid sealed message')
    raw = sealed[:NONCE]
    body = aead.open_sealed(keys.receive_key, bytes(4) + raw, sealed[NONCE:], keys.receive_tag + bytes([SINGLE]))
    return int.from_bytes(raw, 'big'), decode_body(body)


ENVELOPE_MIN = 112      # A node of the first format refuses a shorter ciphertext.
ENVELOPE_SHORTEST = 17 + 1 + TAG + NONCE + aead.TAG + 1
ENVELOPE_PAD = ENVELOPE_MIN - ENVELOPE_SHORTEST


def envelope(recipient, tag, sealed, *, pad=True):
    """The mailbox form of one sealed message: the same sealed bytes, with any padding outside them.

    Padding only exists for a node of the first format; a node of format 2 takes the short form.
    """
    extra = max(0, ENVELOPE_MIN - 17 - 1 - TAG - len(sealed)) if pad else 0
    return recipient + bytes([extra, SINGLE]) + tag + sealed + bytes(extra)


def open_envelope(blob):
    """(tag, sealed) when ``blob`` has the shape of a compact envelope, else None."""
    if (type(blob) is not bytes or len(blob) < ENVELOPE_SHORTEST or blob[16] > ENVELOPE_PAD or blob[17] != SINGLE
            or (blob[16] and len(blob) != ENVELOPE_MIN)):
        return None
    end = len(blob) - blob[16]
    if end - 22 < NONCE + aead.TAG + 1 or any(blob[end:]):
        return None
    return blob[18:22], blob[22:end]


def canonical_id(source, destination, nonce, content):
    """The LXMF id of this message: one identity for both wire forms."""
    return lform.identify(destination, source, lform.payload(timestamp(nonce), content, marker=True))


def reference(tag, sealed):
    return hashlib.sha256(tag + sealed).digest()[:4]


def frames(tag, sealed, mtu, *, only=None):
    """Link frames for one sealed message. ``only`` selects fragment indexes to resend."""
    if type(mtu) is not int or mtu < MIN_MTU:
        raise ValueError('Link frames are too small')
    if len(sealed) <= mtu - 1 - TAG:
        return [bytes([SINGLE]) + tag + sealed]
    size = mtu - 11
    count = (len(sealed) + size - 1) // size
    if count > MAX_FRAGMENTS:
        raise ValueError('Message too large for this link')
    ref = reference(tag, sealed)
    return [bytes([FRAGMENT]) + tag + ref + bytes([index, count]) + sealed[index * size:(index + 1) * size]
            for index in range(count) if only is None or index in only]


def frame_count(sealed_size, mtu):
    return 1 if sealed_size <= mtu - 1 - TAG else (sealed_size + mtu - 12) // (mtu - 11)


def parse_frame(frame):
    """('single', tag, sealed) or ('fragment', tag, ref, index, count, chunk)."""
    if type(frame) is not bytes or len(frame) < 1 + TAG + NONCE:
        raise ValueError('Not a chat frame')
    if frame[0] == SINGLE:
        return 'single', frame[1:5], frame[5:]
    if frame[0] == FRAGMENT and len(frame) > 11:
        index, count = frame[9], frame[10]
        if 2 <= count <= MAX_FRAGMENTS and index < count:
            return 'fragment', frame[1:5], frame[5:9], index, count, frame[11:]
    raise ValueError('Not a chat frame')


class Reassembly:
    """Bounded fragment buffers. Not thread safe: the owner serializes calls."""

    def __init__(self, *, limit=16, lifetime=900, max_bytes=262144):
        self.limit, self.lifetime, self.max_bytes = limit, lifetime, max_bytes
        self.pending = {}

    def expire(self, now):
        for key in [key for key, entry in self.pending.items() if now - entry['touched'] > self.lifetime]:
            del self.pending[key]

    def add(self, tag, ref, index, count, chunk, now):
        """Returns the sealed message when the last missing fragment arrives, else None."""
        self.expire(now)
        key = (tag, ref)
        entry = self.pending.get(key)
        if entry is None:
            if len(self.pending) >= self.limit:
                oldest = min(self.pending, key=lambda item: self.pending[item]['touched'])
                del self.pending[oldest]
            entry = self.pending[key] = dict(count=count, chunks={}, started=now, touched=now, reported=0)
        if entry['count'] != count or (index in entry['chunks'] and entry['chunks'][index] != chunk):
            return None  # A different message under the same short reference; let both time out.
        if sum(map(len, entry['chunks'].values())) + len(chunk) > self.max_bytes:
            del self.pending[key]
            return None
        entry['chunks'][index] = chunk
        entry['touched'] = now
        if len(entry['chunks']) < count:
            return None
        del self.pending[key]
        sealed = b''.join(entry['chunks'][position] for position in range(count))
        return sealed if hmac.compare_digest(reference(tag, sealed), ref) else None

    def incomplete(self, now, quiet):
        """Messages that stopped arriving: [(tag, ref, count, have)] once per quiet period."""
        result = []
        for (tag, ref), entry in self.pending.items():
            if now - entry['touched'] >= quiet and now - entry['reported'] >= quiet:
                entry['reported'] = now
                result.append((tag, ref, entry['count'], sorted(entry['chunks'])))
        return result
