"""The bounded Ogg/Opus envelope of a voice message; the decoder validates the codec itself.

The same checks as the first core, kept here so that this package needs no LXMF.
"""
import struct

MAX_AUDIO = 131072
_TABLE = []
for _index in range(256):
    _crc = _index << 24
    for _ in range(8):
        _crc = ((_crc << 1) ^ 0x04c11db7 if _crc & 0x80000000 else _crc << 1) & 0xffffffff
    _TABLE.append(_crc)


def crc(page):
    value = 0
    for byte in page:
        value = (value << 8 & 0xffffffff) ^ _TABLE[value >> 24 ^ byte]
    return value


def duration(raw):
    """Milliseconds of one finalized mono Opus stream of at most a minute."""
    if type(raw) is not bytes or not 64 <= len(raw) <= MAX_AUDIO:
        raise ValueError('Invalid audio size')
    offset = sequence = last = 0
    serial = skip = None
    eos = False
    while offset < len(raw):
        if offset + 27 > len(raw) or raw[offset:offset + 5] != b'OggS\x00':
            raise ValueError('Invalid Ogg page')
        count = raw[offset + 26]
        header = offset + 27 + count
        if header > len(raw):
            raise ValueError('Invalid Ogg segments')
        end = header + sum(raw[offset + 27:header])
        if end > len(raw):
            raise ValueError('Truncated audio')
        page_serial, number = struct.unpack_from('<II', raw, offset + 14)
        if serial is None:
            serial = page_serial
        if page_serial != serial or number != sequence:
            raise ValueError('Invalid Ogg sequence')
        if sequence == 0:
            packet = raw[header:end]
            if (not packet.startswith(b'OpusHead') or len(packet) != 19 or packet[8] != 1 or packet[9] != 1
                    or packet[18] != 0):
                raise ValueError('Mono Opus required')
            skip = struct.unpack_from('<H', packet, 10)[0]
        granule = struct.unpack_from('<Q', raw, offset + 6)[0]
        if granule != 2 ** 64 - 1:
            if granule < last:
                raise ValueError('Invalid audio duration')
            last = granule
        eos = bool(raw[offset + 5] & 4)
        offset = end
        sequence += 1
        if eos and offset != len(raw):
            raise ValueError('Chained audio not supported')
    seconds = (last - skip) / 48000
    if not eos or not 0 < seconds <= 61:
        raise ValueError('Voice limit is 60 seconds')
    return round(seconds * 1000)


def finalize(raw):
    """Marks the last complete page of a recording as the end of the stream.

    A recorder may stop without writing that flag. Nothing missing is repaired:
    every page checksum must hold and the last packet must be complete.
    """
    if type(raw) is not bytes or not 64 <= len(raw) <= MAX_AUDIO:
        raise ValueError('Invalid audio size')
    offset = 0
    last_offset = header = None
    while offset < len(raw):
        if offset + 27 > len(raw) or raw[offset:offset + 5] != b'OggS\x00':
            raise ValueError('Invalid Ogg page')
        count = raw[offset + 26]
        header = offset + 27 + count
        if not count or header > len(raw):
            raise ValueError('Invalid Ogg segments')
        end = header + sum(raw[offset + 27:header])
        if end > len(raw):
            raise ValueError('Truncated audio')
        page = bytearray(raw[offset:end])
        expected = struct.unpack_from('<I', page, 22)[0]
        page[22:26] = bytes(4)
        if crc(page) != expected:
            raise ValueError('Invalid Ogg checksum')
        if raw[offset + 5] & 4 and end != len(raw):
            raise ValueError('Chained audio not supported')
        last_offset = offset
        offset = end
    if raw[header - 1] == 255:
        raise ValueError('Incomplete Opus packet')
    if not raw[last_offset + 5] & 4:
        page = bytearray(raw[last_offset:])
        page[5] |= 4
        page[22:26] = bytes(4)
        struct.pack_into('<I', page, 22, crc(page))
        raw = raw[:last_offset] + bytes(page)
    duration(raw)
    return raw
