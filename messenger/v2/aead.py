"""ChaCha20-Poly1305 (RFC 8439) and HKDF-SHA256 for the compact wire form.

PyCA ``cryptography`` is used when it can be imported. The Android runtime ships
RNS without it, so a pure-Python fallback produces identical bytes; it is not
constant time and is meant for the short radio frames of this core only.
Key agreement and signatures stay with the RNS identity.
"""
import hashlib
import hmac
import struct

try:  # pragma: no cover - exercised through both branches in the tests
    from cryptography.exceptions import InvalidTag as _InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305 as _Native
except Exception:  # ImportError, or a broken native wheel
    _Native = None

KEY = 32
NONCE = 12
TAG = 16
MAX_PLAINTEXT = 1 << 20
_MASK = 0xffffffff
_P1305 = (1 << 130) - 5


def hkdf(secret, *, salt, info, length=32):
    if not all(type(value) is bytes for value in (secret, salt, info)) or not 0 < length <= 255 * 32:
        raise ValueError('Invalid key derivation input')
    pseudo = hmac.new(salt or bytes(32), secret, hashlib.sha256).digest()
    output, block, counter = b'', b'', 1
    while len(output) < length:
        block = hmac.new(pseudo, block + info + bytes([counter]), hashlib.sha256).digest()
        output += block
        counter += 1
    return output[:length]


def _block(key_words, counter, nonce_words):
    state = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574, *key_words, counter, *nonce_words]
    x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15 = state
    for _ in range(10):
        x0 = (x0 + x4) & _MASK; x12 ^= x0; x12 = ((x12 << 16) | (x12 >> 16)) & _MASK
        x8 = (x8 + x12) & _MASK; x4 ^= x8; x4 = ((x4 << 12) | (x4 >> 20)) & _MASK
        x0 = (x0 + x4) & _MASK; x12 ^= x0; x12 = ((x12 << 8) | (x12 >> 24)) & _MASK
        x8 = (x8 + x12) & _MASK; x4 ^= x8; x4 = ((x4 << 7) | (x4 >> 25)) & _MASK
        x1 = (x1 + x5) & _MASK; x13 ^= x1; x13 = ((x13 << 16) | (x13 >> 16)) & _MASK
        x9 = (x9 + x13) & _MASK; x5 ^= x9; x5 = ((x5 << 12) | (x5 >> 20)) & _MASK
        x1 = (x1 + x5) & _MASK; x13 ^= x1; x13 = ((x13 << 8) | (x13 >> 24)) & _MASK
        x9 = (x9 + x13) & _MASK; x5 ^= x9; x5 = ((x5 << 7) | (x5 >> 25)) & _MASK
        x2 = (x2 + x6) & _MASK; x14 ^= x2; x14 = ((x14 << 16) | (x14 >> 16)) & _MASK
        x10 = (x10 + x14) & _MASK; x6 ^= x10; x6 = ((x6 << 12) | (x6 >> 20)) & _MASK
        x2 = (x2 + x6) & _MASK; x14 ^= x2; x14 = ((x14 << 8) | (x14 >> 24)) & _MASK
        x10 = (x10 + x14) & _MASK; x6 ^= x10; x6 = ((x6 << 7) | (x6 >> 25)) & _MASK
        x3 = (x3 + x7) & _MASK; x15 ^= x3; x15 = ((x15 << 16) | (x15 >> 16)) & _MASK
        x11 = (x11 + x15) & _MASK; x7 ^= x11; x7 = ((x7 << 12) | (x7 >> 20)) & _MASK
        x3 = (x3 + x7) & _MASK; x15 ^= x3; x15 = ((x15 << 8) | (x15 >> 24)) & _MASK
        x11 = (x11 + x15) & _MASK; x7 ^= x11; x7 = ((x7 << 7) | (x7 >> 25)) & _MASK
        x0 = (x0 + x5) & _MASK; x15 ^= x0; x15 = ((x15 << 16) | (x15 >> 16)) & _MASK
        x10 = (x10 + x15) & _MASK; x5 ^= x10; x5 = ((x5 << 12) | (x5 >> 20)) & _MASK
        x0 = (x0 + x5) & _MASK; x15 ^= x0; x15 = ((x15 << 8) | (x15 >> 24)) & _MASK
        x10 = (x10 + x15) & _MASK; x5 ^= x10; x5 = ((x5 << 7) | (x5 >> 25)) & _MASK
        x1 = (x1 + x6) & _MASK; x12 ^= x1; x12 = ((x12 << 16) | (x12 >> 16)) & _MASK
        x11 = (x11 + x12) & _MASK; x6 ^= x11; x6 = ((x6 << 12) | (x6 >> 20)) & _MASK
        x1 = (x1 + x6) & _MASK; x12 ^= x1; x12 = ((x12 << 8) | (x12 >> 24)) & _MASK
        x11 = (x11 + x12) & _MASK; x6 ^= x11; x6 = ((x6 << 7) | (x6 >> 25)) & _MASK
        x2 = (x2 + x7) & _MASK; x13 ^= x2; x13 = ((x13 << 16) | (x13 >> 16)) & _MASK
        x8 = (x8 + x13) & _MASK; x7 ^= x8; x7 = ((x7 << 12) | (x7 >> 20)) & _MASK
        x2 = (x2 + x7) & _MASK; x13 ^= x2; x13 = ((x13 << 8) | (x13 >> 24)) & _MASK
        x8 = (x8 + x13) & _MASK; x7 ^= x8; x7 = ((x7 << 7) | (x7 >> 25)) & _MASK
        x3 = (x3 + x4) & _MASK; x14 ^= x3; x14 = ((x14 << 16) | (x14 >> 16)) & _MASK
        x9 = (x9 + x14) & _MASK; x4 ^= x9; x4 = ((x4 << 12) | (x4 >> 20)) & _MASK
        x3 = (x3 + x4) & _MASK; x14 ^= x3; x14 = ((x14 << 8) | (x14 >> 24)) & _MASK
        x9 = (x9 + x14) & _MASK; x4 ^= x9; x4 = ((x4 << 7) | (x4 >> 25)) & _MASK
    mixed = (x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15)
    return struct.pack('<16I', *((a + b) & _MASK for a, b in zip(mixed, state)))


def _stream(key, nonce, data, counter):
    key_words = struct.unpack('<8I', key)
    nonce_words = struct.unpack('<3I', nonce)
    blocks = b''.join(_block(key_words, counter + index, nonce_words)
                      for index in range((len(data) + 63) // 64))
    return (int.from_bytes(data, 'little') ^ int.from_bytes(blocks[:len(data)], 'little')).to_bytes(len(data), 'little')


def _tag(key, nonce, aad, ciphertext):
    one_time = _block(struct.unpack('<8I', key), 0, struct.unpack('<3I', nonce))[:32]
    r = int.from_bytes(one_time[:16], 'little') & 0x0ffffffc0ffffffc0ffffffc0fffffff
    s = int.from_bytes(one_time[16:], 'little')
    message = (aad + bytes(-len(aad) % 16) + ciphertext + bytes(-len(ciphertext) % 16)
               + struct.pack('<QQ', len(aad), len(ciphertext)))
    accumulator = 0
    for offset in range(0, len(message), 16):
        accumulator = (accumulator + int.from_bytes(message[offset:offset + 16] + b'\x01', 'little')) * r % _P1305
    return ((accumulator + s) & ((1 << 128) - 1)).to_bytes(16, 'little')


def _check(key, nonce, data, aad):
    if (type(key) is not bytes or len(key) != KEY or type(nonce) is not bytes or len(nonce) != NONCE
            or type(data) is not bytes or type(aad) is not bytes or len(data) > MAX_PLAINTEXT + TAG):
        raise ValueError('Invalid sealed-frame input')


def seal_portable(key, nonce, plaintext, aad=b''):
    _check(key, nonce, plaintext, aad)
    ciphertext = _stream(key, nonce, plaintext, 1)
    return ciphertext + _tag(key, nonce, aad, ciphertext)


def open_portable(key, nonce, sealed, aad=b''):
    _check(key, nonce, sealed, aad)
    if len(sealed) < TAG:
        raise ValueError('Authentication failed')
    ciphertext, tag = sealed[:-TAG], sealed[-TAG:]
    if not hmac.compare_digest(tag, _tag(key, nonce, aad, ciphertext)):
        raise ValueError('Authentication failed')
    return _stream(key, nonce, ciphertext, 1)


def seal(key, nonce, plaintext, aad=b''):
    """Returns ciphertext followed by the 16-byte tag."""
    if _Native is None:
        return seal_portable(key, nonce, plaintext, aad)
    _check(key, nonce, plaintext, aad)
    return _Native(key).encrypt(nonce, plaintext, aad)


def open_sealed(key, nonce, sealed, aad=b''):
    """Returns the plaintext; ValueError on any authentication failure."""
    if _Native is None:
        return open_portable(key, nonce, sealed, aad)
    _check(key, nonce, sealed, aad)
    try:
        return _Native(key).decrypt(nonce, sealed, aad)
    except _InvalidTag:
        raise ValueError('Authentication failed') from None


NATIVE = _Native is not None
