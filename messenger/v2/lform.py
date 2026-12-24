"""The LXMF-compatible wire form: what the mailbox carries and old clients read.

Bytes are ``destination(16) source(16) signature(64) payload``; the payload is
msgpack ``[timestamp, b'', content, fields]`` and the message id is
SHA-256(destination + source + payload), exactly as in LXMF 1.1.1.

This core writes the four-element array with the three-byte ``array 16`` header
instead of the one-byte ``fixarray``. Every msgpack reader, the released
applications included, decodes both the same way, and the header is covered by
the signature, so it tells a peer with this core that its correspondent has it
too. Kinds that old applications reject (files, low Codec2 modes) are only sent
to a contact whose latest message carried that header.
"""
import hashlib
import math

import RNS
import RNS.vendor.umsgpack as msgpack

from . import model

FIELD_FILE_ATTACHMENTS = 0x05
FIELD_AUDIO = 0x07
FIELD_CUSTOM_DATA = 0xfc
MARKER = b'\xdc\x00\x04'
PLAIN = b'\x94'
HEADER = 96


def identity(public):
    if type(public) is not bytes or len(public) != 64:
        raise ValueError('Invalid contact public key')
    result = RNS.Identity(create_keys=False)
    result.load_public_key(public)
    return result


def address(public):
    return RNS.Destination.hash(identity(public), 'lxmf', 'delivery')


def fields_of(content):
    kind = content['kind']
    if kind == 'edit':
        return {FIELD_CUSTOM_DATA: dict(fc=1, type='edit', target=content['target'], revision=content['revision'])}
    if kind == 'audio':
        return {FIELD_AUDIO: [content['audio_mode'], content['audio']]}
    if kind == 'file':
        return {FIELD_FILE_ATTACHMENTS: [[content['name'], content['data']]]}
    if kind == 'stored':
        return {FIELD_CUSTOM_DATA: dict(fc=1, type='stored', target=content['target'])}
    if kind == 'service':
        return {FIELD_CUSTOM_DATA: dict(fc=1, type='service', event=content['event'])}
    return {}


def content_of(text, fields):
    """The inverse of fields_of for a decoded payload; strict about every key."""
    if not fields:
        return model.validate(dict(kind='text', text=text))
    if set(fields) == {FIELD_CUSTOM_DATA}:
        custom = fields[FIELD_CUSTOM_DATA]
        if type(custom) is not dict or type(custom.get('fc')) is not int or custom['fc'] != 1:
            raise ValueError('Unsupported operation')
        kind = custom.get('type')
        if kind == 'edit' and set(custom) == {'fc', 'type', 'target', 'revision'}:
            return model.validate(dict(kind='edit', text=text, target=custom['target'], revision=custom['revision']))
        if kind == 'stored' and set(custom) == {'fc', 'type', 'target'} and not text:
            return model.validate(dict(kind='stored', target=custom['target']))
        if kind == 'service' and set(custom) == {'fc', 'type', 'event'} and not text:
            return model.validate(dict(kind='service', event=custom['event']))
        raise ValueError('Unsupported operation')
    if set(fields) == {FIELD_AUDIO}:
        audio = fields[FIELD_AUDIO]
        if type(audio) is not list or len(audio) != 2 or text:
            raise ValueError('Unsupported audio')
        return model.validate(dict(kind='audio', audio_mode=audio[0], audio=audio[1]))
    if set(fields) == {FIELD_FILE_ATTACHMENTS}:
        files = fields[FIELD_FILE_ATTACHMENTS]
        if (type(files) is not list or len(files) != 1 or type(files[0]) is not list or len(files[0]) != 2):
            raise ValueError('Unsupported attachment')
        return model.validate(dict(kind='file', text=text, name=files[0][0], data=files[0][1]))
    raise ValueError('Unsupported fields')


def payload(timestamp, content, *, marker=True):
    """Deterministic payload bytes for content that model.validate accepted."""
    if type(timestamp) not in (int, float) or not math.isfinite(timestamp) or timestamp < 0:
        raise ValueError('Invalid timestamp')
    return ((MARKER if marker else PLAIN) + msgpack.packb(float(timestamp)) + msgpack.packb(b'')
            + msgpack.packb(content['text'].encode('utf-8')) + msgpack.packb(fields_of(content)))


def identify(destination, source, body):
    return hashlib.sha256(destination + source + body).digest()


def pack(sender, recipient_public, timestamp, content, *, marker=True):
    """Returns (message id, signed bytes). Signing is deterministic, so a retry is byte-identical."""
    content = model.validate(content)
    destination = address(recipient_public)
    source = RNS.Destination.hash(sender, 'lxmf', 'delivery')
    body = payload(timestamp, content, marker=marker)
    ident = identify(destination, source, body)
    raw = destination + source + sender.sign(destination + source + body + ident) + body
    if len(raw) > model.MAX_PACKED:
        raise ValueError('Message too large')
    return ident, raw


def unpack(raw, *, recipient_public, contacts):
    """contacts maps verified delivery addresses to full public keys.

    Returns the content with ``id``, ``peer`` (hex), ``timestamp`` and ``marker``.
    """
    if type(raw) is not bytes or not HEADER < len(raw) <= model.MAX_PACKED:
        raise ValueError('Invalid message size')
    destination, source, signature, body = raw[:16], raw[16:32], raw[32:HEADER], raw[HEADER:]
    if destination != address(recipient_public) or source not in contacts:
        raise ValueError('Wrong recipient or unknown contact')
    public = contacts[source]
    if address(public) != source:
        raise ValueError('Contact address mismatch')
    ident = identify(destination, source, body)
    if not identity(public).validate(signature, destination + source + body + ident):
        raise ValueError('Invalid message signature')
    try:
        decoded = msgpack.unpackb(body)
        if type(decoded) is not list or len(decoded) != 4:
            raise ValueError()
        timestamp, title, text, fields = decoded
        if (type(timestamp) not in (int, float) or not math.isfinite(timestamp) or timestamp < 0
                or title != b'' or type(fields) is not dict or type(text) is not bytes
                or len(text) > model.MAX_TEXT):
            raise ValueError()
        content = content_of(text.decode('utf-8'), fields)
    except (ValueError, TypeError, IndexError, KeyError, RecursionError, msgpack.UnpackException):
        raise ValueError('Unsupported LXMF payload') from None
    return dict(content, id=ident.hex(), peer=source.hex(), timestamp=timestamp, marker=body.startswith(MARKER))
