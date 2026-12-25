"""Message content shared by both wire forms, with the limits of the core.

Content is a plain dict: ``kind`` plus the keys of that kind. Text and edits carry
``text``; an edit and a storage receipt carry ``target`` (64 hex of the message
id); voice carries ``audio`` bytes and ``audio_mode`` (an LXMF audio mode); a
file carries ``name``, ``data`` and an optional caption in ``text``.
"""
import re

from . import ogg, textcode

MAX_TEXT = textcode.MAX_TEXT
MAX_AUDIO = 131072
MAX_FILE = 120000
MAX_NAME = 120
MAX_PACKED = 131584
MAX_VOICE_MS = 60000
OPUS = 0x10
# LXMF audio mode: (bytes in a frame, milliseconds in a frame).
RADIO_FRAMES = {0x03: (4, 40), 0x04: (6, 40), 0x07: (8, 40), 0x08: (6, 20), 0x09: (8, 20)}
# What every released application decodes; lower modes need a peer with this core.
LEGACY_RADIO = frozenset((0x07, 0x08, 0x09))
KINDS = ('text', 'edit', 'audio', 'file', 'stored', 'service')
_ID = re.compile('[0-9a-f]{64}')
_FORBIDDEN = set('/\\\x7f') | {chr(code) for code in range(32)} | set('\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069')


def message_id(value):
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError('Invalid message id')
    return value


def radio_duration(raw, mode):
    if type(mode) is not int or mode not in RADIO_FRAMES or type(raw) is not bytes:
        raise ValueError('Unsupported audio mode')
    size, millis = RADIO_FRAMES[mode]
    if not raw or len(raw) % size or len(raw) // size * millis > MAX_VOICE_MS:
        raise ValueError('Invalid Codec2 frames')
    return len(raw) // size * millis


def audio_duration(raw, mode):
    """Milliseconds of a voice message; the decoder validates the codec itself."""
    if mode == OPUS:
        return ogg.duration(raw)
    return radio_duration(raw, mode)


def file_name(value):
    """A display name, never a path: one component without control characters."""
    if type(value) is not str:
        raise ValueError('Invalid file name')
    name = value.strip()
    if (not name or name in ('.', '..') or len(name.encode('utf-8')) > MAX_NAME
            or any(char in _FORBIDDEN for char in name)):
        raise ValueError('Invalid file name')
    return name


def safe_name(value):
    """A name that ``file_name`` takes, made from what a file is called on this device: a forbidden
    character becomes ``_`` and a name over the limit is cut, with its extension kept."""
    if type(value) is not str:
        return 'file'
    value = value.encode('utf-8', 'replace').decode('utf-8', 'replace')
    name = ''.join('_' if char in _FORBIDDEN else char for char in value).strip()
    if not name or name in ('.', '..'):
        return 'file'
    stem, dot, suffix = name.rpartition('.')
    if not dot or not stem or len(suffix.encode('utf-8')) > 16:
        stem, suffix = name, ''
    tail = '.' + suffix if suffix else ''
    while len((stem + tail).encode('utf-8')) > MAX_NAME:
        stem = stem[:-1]
    return (stem + tail).strip() or 'file'


def text_value(value, *, required):
    if type(value) is not str:
        raise ValueError('Invalid text')
    try:
        size = len(value.encode('utf-8'))
    except UnicodeEncodeError:
        raise ValueError('Invalid text') from None
    if size > MAX_TEXT or (required and not size):
        raise ValueError('Text must contain 1..4096 UTF-8 bytes')
    return value


def validate(content):
    """Returns a normalized copy; ValueError for anything outside the bounded subset."""
    if type(content) is not dict or content.get('kind') not in KINDS:
        raise ValueError('Unsupported content')
    kind = content['kind']
    if kind == 'text':
        return dict(kind='text', text=text_value(content.get('text'), required=True))
    if kind == 'edit':
        revision = content.get('revision')
        if type(revision) is not int or not 1 <= revision <= 1000000:
            raise ValueError('Invalid edit')
        return dict(kind='edit', text=text_value(content.get('text'), required=True),
                    target=message_id(content.get('target')), revision=revision)
    if kind == 'audio':
        raw, mode = content.get('audio'), content.get('audio_mode', OPUS)
        if type(raw) is not bytes or not 0 < len(raw) <= MAX_AUDIO or type(mode) is not int:
            raise ValueError('Unsupported audio')
        return dict(kind='audio', text='', audio=raw, audio_mode=mode, duration_ms=audio_duration(raw, mode))
    if kind == 'file':
        data = content.get('data')
        if type(data) is not bytes or not 0 < len(data) <= MAX_FILE:
            raise ValueError('Invalid file')
        return dict(kind='file', text=text_value(content.get('text', ''), required=False),
                    name=file_name(content.get('name')), data=data)
    if kind == 'stored':
        return dict(kind='stored', text='', target=message_id(content.get('target')))
    from ..notices import validate_notice
    return dict(kind='service', text='', event=validate_notice(content.get('event')))
