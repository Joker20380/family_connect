"""Lossless short-text coding for the compact wire form.

Cyrillic costs two bytes a letter in UTF-8. Coding 1 keeps ASCII as it is, maps
U+0400..U+047E to one byte (0x80..0xFE) and escapes any other character with
0xFF before its UTF-8 bytes. Codings 2 and 3 are raw DEFLATE over codings 0
and 1. The encoder returns the shortest candidate, the lowest number on a tie.
"""
import zlib

UTF8, WINDOW, DEFLATE_UTF8, DEFLATE_WINDOW = range(4)
MAX_TEXT = 4096
_BASE, _LAST, _ESCAPE = 0x0400, 0x047e, 0xff


def _window(text):
    output = bytearray()
    for char in text:
        point = ord(char)
        if point < 0x80:
            output.append(point)
        elif _BASE <= point <= _LAST:
            output.append(0x80 + point - _BASE)
        else:
            output.append(_ESCAPE)
            output += char.encode('utf-8')
    return bytes(output)


def _unwindow(data):
    output, index, size = [], 0, len(data)
    while index < size:
        byte = data[index]
        if byte < 0x80:
            output.append(chr(byte))
            index += 1
        elif byte != _ESCAPE:
            output.append(chr(_BASE + byte - 0x80))
            index += 1
        else:
            lead = data[index + 1] if index + 1 < size else 0
            length = 2 if 0xc2 <= lead <= 0xdf else 3 if 0xe0 <= lead <= 0xef else 4 if 0xf0 <= lead <= 0xf4 else 0
            char = data[index + 1:index + 1 + length].decode('utf-8') if length else ''
            # The escape is only for characters without a one-byte form, so
            # every text has exactly one window encoding.
            if len(char) != 1 or _BASE <= ord(char) <= _LAST:
                raise ValueError('Invalid text escape')
            output.append(char)
            index += 1 + length
    return ''.join(output)


def _deflate(data):
    worker = zlib.compressobj(9, zlib.DEFLATED, -15)
    return worker.compress(data) + worker.flush()


def _inflate(data, limit):
    worker = zlib.decompressobj(-15)
    output = worker.decompress(data, limit + 1)
    if len(output) > limit or not worker.eof or worker.unused_data or worker.unconsumed_tail:
        raise ValueError('Invalid compressed text')
    return output


def encode(text):
    """Returns (coding, bytes) for 1..4096 UTF-8 bytes of text; empty text is (0, b'')."""
    if type(text) is not str:
        raise ValueError('Text required')
    try:
        plain = text.encode('utf-8')
    except UnicodeEncodeError:
        raise ValueError('Text is not valid Unicode') from None
    if len(plain) > MAX_TEXT:
        raise ValueError('Text too long')
    window = _window(text)
    candidates = [(len(plain), UTF8, plain), (len(window), WINDOW, window)]
    if len(plain) > 24:
        for coding, source in ((DEFLATE_UTF8, plain), (DEFLATE_WINDOW, window)):
            packed = _deflate(source)
            candidates.append((len(packed), coding, packed))
    _, coding, data = min(candidates)
    return coding, data


def decode(coding, data):
    if type(coding) is not int or type(data) is not bytes:
        raise ValueError('Invalid text coding')
    try:
        if coding == UTF8:
            text = data.decode('utf-8')
        elif coding == WINDOW:
            text = _unwindow(data)
        elif coding == DEFLATE_UTF8:
            text = _inflate(data, MAX_TEXT).decode('utf-8')
        elif coding == DEFLATE_WINDOW:
            text = _unwindow(_inflate(data, MAX_TEXT))
        else:
            raise ValueError('Unknown text coding')
    except (UnicodeDecodeError, zlib.error, IndexError):
        raise ValueError('Invalid coded text') from None
    if len(text.encode('utf-8')) > MAX_TEXT:
        raise ValueError('Text too long')
    return text
