"""Wire forms of the v2 core: the cipher, text coding, the LXMF form that old applications read, compact frames."""
import hashlib
import os
from pathlib import Path
import random

import pytest
import RNS
import RNS.vendor.umsgpack as msgpack

from messenger import codec
from messenger.v2 import aead, cform, lform, model, ogg, textcode


def test_cipher_matches_the_standard_vectors_and_the_portable_code_matches_the_native():
    # RFC 8439, section 2.8.2.
    key, nonce = bytes(range(0x80, 0xa0)), bytes.fromhex('070000004041424344454647')
    aad = bytes.fromhex('50515253c0c1c2c3c4c5c6c7')
    plain = (b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, "
             b"sunscreen would be it.")
    sealed = bytes.fromhex(
        'd31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d63dbea45e8ca9671282fafb69da92728b'
        '1a71de0a9e060b2905d6a5b67ecd3b3692ddbd7f2d778b8c9803aee328091b58fab324e4fad675945585808b4831d7bc'
        '3ff4def08e4b7a9de576d26586cec64b61161ae10b594f09e26a7e902ecbd0600691')
    assert aead.seal_portable(key, nonce, plain, aad) == sealed == aead.seal(key, nonce, plain, aad)
    assert aead.open_portable(key, nonce, sealed, aad) == plain == aead.open_sealed(key, nonce, sealed, aad)
    assert aead.NATIVE, 'the test environment has the native cipher to compare with'
    for size in (0, 1, 15, 16, 17, 63, 64, 65, 200, 1000, 4097):
        key, nonce, plain, aad = os.urandom(32), os.urandom(12), os.urandom(size), os.urandom(size % 23)
        sealed = aead.seal(key, nonce, plain, aad)
        assert sealed == aead.seal_portable(key, nonce, plain, aad) and len(sealed) == size + aead.TAG
        assert aead.open_portable(key, nonce, sealed, aad) == plain
        for position in (0, len(sealed) - 1):
            damaged = bytearray(sealed)
            damaged[position] ^= 1
            for opener in (aead.open_sealed, aead.open_portable):
                with pytest.raises(ValueError):
                    opener(key, nonce, bytes(damaged), aad)
        for opener in (aead.open_sealed, aead.open_portable):
            with pytest.raises(ValueError):
                opener(key, nonce, sealed, aad + b'x')
            with pytest.raises(ValueError):
                opener(key, nonce, sealed[:15], aad)
    # RFC 5869, test case 1.
    assert aead.hkdf(bytes.fromhex('0b' * 22), salt=bytes.fromhex('000102030405060708090a0b0c'),
                     info=bytes.fromhex('f0f1f2f3f4f5f6f7f8f9'), length=42).hex() == (
        '3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865')
    for bad in (dict(key=bytes(31)), dict(nonce=bytes(11)), dict(plain='text'), dict(aad=None)):
        arguments = dict(dict(key=bytes(32), nonce=bytes(12), plain=b'', aad=b''), **bad)
        with pytest.raises(ValueError):
            aead.seal(arguments['key'], arguments['nonce'], arguments['plain'], arguments['aad'])


def test_text_coding_is_lossless_short_for_cyrillic_and_has_one_form_per_text():
    samples = ['', 'ok', 'Привет', 'Ёжик и ґанок', 'Мама, я на даче. Буду к 8 вечера!', 'emoji 🙂 и текст', '日本語のテキスト',
               'x' * 4096, 'Привет! ' * 250, 'A\u047e\u047f\u0400\u03ff', '\x00\x7f', 'я' * 2048]
    rng = random.Random(5)
    samples += [''.join(chr(rng.choice((rng.randrange(32, 127), rng.randrange(0x400, 0x480), rng.randrange(0x4e00, 0x4e80),
                                        0x1f600 + rng.randrange(40)))) for _ in range(rng.randrange(1, 200)))
                for _ in range(300)]
    for text in samples:
        coding, data = textcode.encode(text)
        assert textcode.decode(coding, data) == text
        assert len(data) <= len(text.encode('utf-8'))
    assert textcode.encode('Привет') == (textcode.WINDOW, bytes((0x9f, 0xc0, 0xb8, 0xb2, 0xb5, 0xc2)))
    assert textcode.encode('hello') == (textcode.UTF8, b'hello')
    assert textcode.encode('Привет! ' * 250)[0] in (textcode.DEFLATE_UTF8, textcode.DEFLATE_WINDOW)
    assert len(textcode.encode('Привет! ' * 250)[1]) < 60
    for coding, data in ((textcode.WINDOW, b'\xff'), (textcode.WINDOW, b'\xff\xd0\x9f'), (textcode.WINDOW, b'\xffA'),
                         (textcode.UTF8, b'\xff'), (9, b'a'), (textcode.DEFLATE_UTF8, b'\x00'),
                         (textcode.DEFLATE_UTF8, textcode._deflate(b'a' * 4097)),
                         (textcode.DEFLATE_UTF8, textcode._deflate(b'a') + b'x')):
        with pytest.raises(ValueError):
            textcode.decode(coding, data)
    for bad in (None, b'bytes', 'x' * 4097, '\ud800'):
        with pytest.raises(ValueError):
            textcode.encode(bad)


def test_ogg_checks_equal_those_of_the_first_core():
    from messenger.tests.test_edits_voice import long_voice_fixture
    fixture = (Path(__file__).parent / 'fixtures/voice-tone.opus').read_bytes()
    minute = long_voice_fixture()
    assert ogg.duration(fixture) == codec.opus_duration(fixture) and ogg.duration(minute) == 60000
    assert ogg.finalize(fixture) == codec.finalize_recorded_opus(fixture)
    rng = random.Random(11)
    for _ in range(400):
        damaged = bytearray(fixture)
        for _ in range(rng.randrange(1, 4)):
            damaged[rng.randrange(len(damaged))] = rng.randrange(256)
        cut = bytes(damaged[:rng.randrange(len(damaged) + 1)]) if rng.random() < .3 else bytes(damaged)
        for mine, first in ((ogg.duration, codec.opus_duration), (ogg.finalize, codec.finalize_recorded_opus)):
            try:
                expected = first(cut)
            except ValueError as error:
                with pytest.raises(ValueError) as caught:
                    mine(cut)
                assert str(caught.value) == str(error)
            else:
                assert mine(cut) == expected


def contents():
    voice = (Path(__file__).parent / 'fixtures/voice-tone.opus').read_bytes()
    target = 'ab' * 32
    return [dict(kind='text', text='Привет, как дела?'), dict(kind='text', text='x'),
            dict(kind='edit', text='исправлено', target=target, revision=3),
            dict(kind='audio', audio=voice, audio_mode=model.OPUS),
            dict(kind='audio', audio=os.urandom(4 * 25), audio_mode=3),
            dict(kind='audio', audio=os.urandom(8 * 25), audio_mode=7),
            dict(kind='file', name='карта.gpx', data=os.urandom(900), text='маршрут'),
            dict(kind='file', name='a.bin', data=b'\x00'),
            dict(kind='stored', target=target)]


def test_lxmf_form_is_the_first_cores_bytes_and_the_marker_is_invisible_to_it():
    alice, bob = RNS.Identity(), RNS.Identity()
    contacts = {lform.address(alice.get_public_key()): alice.get_public_key()}
    stamp = 1798000000.25
    for content in contents():
        normal = model.validate(content)
        ident, raw = lform.pack(alice, bob.get_public_key(), stamp, content)
        again, plain = lform.pack(alice, bob.get_public_key(), stamp, content, marker=False)
        assert lform.pack(alice, bob.get_public_key(), stamp, content) == (ident, raw), 'a retry is the same bytes'
        assert ident != again and raw[lform.HEADER:lform.HEADER + 3] == lform.MARKER and plain[lform.HEADER] == 0x94
        assert msgpack.unpackb(raw[lform.HEADER:]) == msgpack.unpackb(plain[lform.HEADER:])
        for packed, marker in ((raw, True), (plain, False)):
            opened = lform.unpack(packed, recipient_public=bob.get_public_key(), contacts=contacts)
            assert opened.pop('marker') is marker and opened.pop('timestamp') == stamp
            assert opened.pop('peer') == lform.address(alice.get_public_key()).hex()
            assert opened.pop('id') == (ident if marker else again).hex() and opened == normal
        if content['kind'] in ('text', 'edit', 'stored') or content.get('audio_mode') in (model.OPUS, 7):
            # What released applications run: the first core reads both, with the same id.
            for packed, expected in ((raw, ident), (plain, again)):
                first = codec.unpack(packed, recipient=bob.get_public_key(), contacts=contacts)
                assert first['id'] == expected.hex() and first['text'] == normal['text']
        damaged = bytearray(raw)
        damaged[-1] ^= 1
        with pytest.raises(ValueError):
            lform.unpack(bytes(damaged), recipient_public=bob.get_public_key(), contacts=contacts)
        with pytest.raises(ValueError):
            lform.unpack(raw, recipient_public=alice.get_public_key(), contacts=contacts)
        with pytest.raises(ValueError):
            lform.unpack(raw, recipient_public=bob.get_public_key(), contacts={})
    # And the other way: what the first core writes is read here, without the marker.
    raw = codec.pack(alice, bob.get_public_key(), 'из первого ядра')
    opened = lform.unpack(raw, recipient_public=bob.get_public_key(), contacts=contacts)
    assert (opened['id'], opened['text'], opened['kind'], opened['marker']) == (
        hashlib.sha256(raw[:32] + raw[lform.HEADER:]).hexdigest(), 'из первого ядра', 'text', False)
    assert opened['id'] == codec.unpack(raw, recipient=bob.get_public_key(), contacts=contacts)['id']


def pair():
    alice, bob = RNS.Identity(), RNS.Identity()
    a, b = lform.address(alice.get_public_key()), lform.address(bob.get_public_key())
    return (cform.PairKeys(alice, a, bob.get_public_key()), cform.PairKeys(bob, b, alice.get_public_key()), a, b)


def test_compact_form_round_trip_one_id_for_both_forms_and_strict_decoding():
    alice, bob = RNS.Identity(), RNS.Identity()
    a, b = lform.address(alice.get_public_key()), lform.address(bob.get_public_key())
    ab, ba = cform.PairKeys(alice, a, bob.get_public_key()), cform.PairKeys(bob, b, alice.get_public_key())
    assert (ab.send_key, ab.send_tag) == (ba.receive_key, ba.receive_tag) and ab.send_key != ab.receive_key
    assert ab.send_tag != ab.receive_tag
    nonce = int(1798000000.25 * cform.TICKS)
    for content in contents():
        if content['kind'] == 'stored':
            continue
        sealed = cform.seal(ab, nonce, content)
        assert cform.seal(ab, nonce, content) == sealed
        assert cform.open_sealed(ba, sealed) == (nonce, model.validate(content))
        with pytest.raises(ValueError):
            cform.open_sealed(ab, sealed)           # A message cannot be reflected to its sender.
        # The same message in the LXMF form has the same id, so a copy by the other path is recognised.
        ident, _ = lform.pack(alice, bob.get_public_key(), cform.timestamp(nonce), content)
        assert cform.canonical_id(a, b, nonce, model.validate(content)) == ident
        body = cform.encode_body(content)
        for size in range(len(body) if len(body) < 80 else 40):
            try:
                cform.decode_body(body[:size])
            except ValueError:
                pass
    assert cform.timestamp(nonce) == 1798000000.25 and cform.timestamp(nonce + 1) != cform.timestamp(nonce)
    controls = [dict(kind='ack', ids=[os.urandom(8) for _ in range(16)]), dict(kind='ack', ids=[bytes(8)]),
                dict(kind='report', ref=b'abcd', count=11, have=[0, 3, 10]), dict(kind='report', ref=b'abcd', count=2, have=[]),
                dict(kind='hello', audio_modes=[3, 16], ask=True), dict(kind='hello', audio_modes=[], ask=False)]
    for content in controls:
        assert cform.decode_body(cform.encode_body(content)) == content
    for bad in (dict(kind='ack', ids=[]), dict(kind='ack', ids=[bytes(8)] * 17), dict(kind='ack', ids=[bytes(7)]),
                dict(kind='report', ref=b'abcd', count=1, have=[]), dict(kind='report', ref=b'abcd', count=4, have=[4]),
                dict(kind='hello', audio_modes=list(range(17))), dict(kind='stored', target='ab' * 32)):
        with pytest.raises(ValueError):
            cform.encode_body(bad)
    for bad in (b'', b'\x0f', bytes([cform.ACK]), bytes([cform.ACK]) + bytes(9), bytes([cform.REPORT]) + b'abcd\x09\xff\xff',
                bytes([cform.HELLO, 2, 3]), bytes([cform.HELLO | 0x20, 0]), bytes([cform.VOICE | 0x10, 7]) + bytes(8),
                bytes([cform.EDIT]) + bytes(32) + b'\x80\x00' + b'x', bytes([cform.FILE, 1]) + b'a' + b'\x00'):
        with pytest.raises(ValueError):
            cform.decode_body(bad)
    for bad in (0, -1, 1 << 53, 1.5):
        with pytest.raises(ValueError):
            cform.seal(ab, bad, dict(kind='text', text='x'))
    with pytest.raises(ValueError):
        cform.PairKeys(alice, a, alice.get_public_key())


def test_mailbox_envelope_pads_only_for_the_first_node_format_and_is_parsed_strictly():
    ab, ba, a, b = pair()
    short = cform.seal(ab, 5, dict(kind='text', text='да'))
    padded, plain = cform.envelope(b, ab.send_tag, short), cform.envelope(b, ab.send_tag, short, pad=False)
    assert len(padded) == cform.ENVELOPE_MIN == 112 and len(plain) == 16 + 2 + 4 + len(short) == 49
    assert cform.open_envelope(padded) == cform.open_envelope(plain) == (ab.send_tag, short)
    long = cform.seal(ab, 6, dict(kind='text', text=os.urandom(80).hex()))
    assert cform.envelope(b, ab.send_tag, long) == cform.envelope(b, ab.send_tag, long, pad=False)
    assert len(cform.envelope(b, ab.send_tag, long)) > 112
    for damaged in (padded[:-1], padded + b'\x00', padded[:-1] + b'\x01', padded[:16] + b'\xff' + padded[17:],
                    padded[:17] + b'\xc1' + padded[18:], plain[:16] + b'\x01' + plain[17:], plain[:46], b'', None):
        assert cform.open_envelope(damaged) is None
    # An LXMF ciphertext is never mistaken for an envelope by its shape alone and then accepted:
    # the pair key decides, and random bytes do not open.
    for _ in range(200):
        blob = b + bytes([0, cform.SINGLE]) + ab.send_tag + os.urandom(40)
        opened = cform.open_envelope(blob)
        assert opened is not None
        with pytest.raises(ValueError):
            cform.open_sealed(ba, opened[1])


def test_frames_fit_the_link_and_reassemble_in_any_order():
    ab, ba, a, b = pair()
    rng = random.Random(3)
    for size in (1, 150, 170, 171, 172, 400, 1000, 5000, 11000):
        content = dict(kind='file', name='f', data=os.urandom(size))
        sealed = cform.seal(ab, 1000 + size, content)
        for mtu in (64, 100, 200, 233):
            count = cform.frame_count(len(sealed), mtu)
            if count > cform.MAX_FRAGMENTS:
                with pytest.raises(ValueError):
                    cform.frames(ab.send_tag, sealed, mtu)
                continue
            frames = cform.frames(ab.send_tag, sealed, mtu)
            assert len(frames) == count and all(len(frame) <= mtu for frame in frames)
            if count == 1:
                assert cform.parse_frame(frames[0]) == ('single', ab.send_tag, sealed)
                continue
            assert cform.frames(ab.send_tag, sealed, mtu, only=[1]) == [frames[1]]
            buffer = cform.Reassembly()
            order = frames + frames[:2]
            rng.shuffle(order)
            results = [buffer.add(*cform.parse_frame(frame)[1:], 100.0) for frame in order]
            done = [result for result in results if result is not None]
            assert done and done[0] == sealed and cform.open_sealed(ba, done[0])[1]['data'] == content['data']
    with pytest.raises(ValueError):
        cform.frames(ab.send_tag, bytes(100), 63)
    for bad in (b'', b'\xc0' + bytes(11), b'\xc1' + bytes(8) + b'\x00\x01' + b'x', b'\xc1' + bytes(8) + b'\x05\x05' + b'x',
                b'\xc2' + bytes(40), 'text'):
        with pytest.raises(ValueError):
            cform.parse_frame(bad)


def test_reassembly_is_bounded_reports_gaps_once_and_rejects_a_wrong_whole():
    ab, ba, a, b = pair()
    sealed = cform.seal(ab, 77, dict(kind='file', name='f', data=os.urandom(900)))
    frames = [cform.parse_frame(frame)[1:] for frame in cform.frames(ab.send_tag, sealed, 200)]
    buffer = cform.Reassembly(limit=2, lifetime=100, max_bytes=2000)
    assert buffer.add(*frames[0], 0.0) is None and buffer.add(*frames[2], 1.0) is None
    assert buffer.incomplete(5.0, 10) == [] and buffer.incomplete(11.0, 10) == [(ab.send_tag, frames[0][1], len(frames), [0, 2])]
    assert buffer.incomplete(12.0, 10) == [] and len(buffer.incomplete(21.5, 10)) == 1
    other = list(frames[1])
    other[4] = bytes(len(other[4]))
    assert buffer.add(*other, 22.0) is None                     # A wrong fragment: the whole does not match.
    for frame in frames[3:]:
        assert buffer.add(*frame, 23.0) is None
    assert buffer.pending == {}
    for index in range(3):                                      # Only two messages are kept at a time.
        buffer.add(ab.send_tag, bytes([index]) * 4, 0, 3, b'x', 30.0 + index)
    assert sorted(key[1][0] for key in buffer.pending) == [1, 2]
    buffer.add(ab.send_tag, b'zzzz', 0, 2, bytes(1500), 40.0)
    assert buffer.add(ab.send_tag, b'zzzz', 1, 2, bytes(600), 41.0) is None and (ab.send_tag, b'zzzz') not in buffer.pending
    buffer.expire(500.0)
    assert buffer.pending == {}


def test_content_limits():
    voice = os.urandom(8 * 25)
    assert model.validate(dict(kind='audio', audio=voice, audio_mode=7))['duration_ms'] == 1000
    assert model.validate(dict(kind='audio', audio=os.urandom(4 * 1500), audio_mode=3))['duration_ms'] == 60000
    assert model.validate(dict(kind='file', name='  отчёт.pdf ', data=b'x'))['name'] == 'отчёт.pdf'
    for bad in (dict(kind='text', text=''), dict(kind='text', text='x' * 4097), dict(kind='text'), dict(kind='nope', text='x'),
                dict(kind='edit', text='x', target='zz', revision=1), dict(kind='edit', text='x', target='ab' * 32, revision=0),
                dict(kind='audio', audio=os.urandom(7), audio_mode=7), dict(kind='audio', audio=os.urandom(4 * 1501), audio_mode=3),
                dict(kind='audio', audio=b'not ogg', audio_mode=model.OPUS), dict(kind='audio', audio=voice, audio_mode=1),
                dict(kind='file', name='a/b', data=b'x'), dict(kind='file', name='..', data=b'x'),
                dict(kind='file', name='a\u202eb', data=b'x'), dict(kind='file', name='x' * 121, data=b'x'),
                dict(kind='file', name='a', data=b''), dict(kind='file', name='a', data=bytes(model.MAX_FILE + 1)),
                dict(kind='file', name='a\x00', data=b'x'), None, 'text'):
        with pytest.raises(ValueError):
            model.validate(bad)


def test_a_local_file_name_is_made_fit_to_travel():
    assert model.safe_name('отчёт за май.pdf') == 'отчёт за май.pdf'
    assert model.safe_name(' ../etc/passwd ') == '.._etc_passwd'
    assert model.safe_name('a\\b\x00c\u202edoc.exe') == 'a_b_c_doc.exe'
    for empty in ('', '   ', '.', '..', None, 7, b'name'):
        assert model.safe_name(empty) == 'file'
    long = model.safe_name('я' * 200 + '.tar.gz')
    assert long.endswith('.gz') and len(long.encode()) <= model.MAX_NAME and long.startswith('я' * 50)
    assert len(model.safe_name('x' * 300).encode()) == model.MAX_NAME
    assert model.safe_name('x' * 300 + '.' + 'y' * 40) == 'x' * model.MAX_NAME      # Not an extension: cut as a whole.
    assert model.safe_name('\udcff.txt') == '?.txt'                                 # A name that is not Unicode.
    for name in ('отчёт за май.pdf', ' ../etc/passwd ', 'a\\b\x00c\u202edoc.exe', '', 'я' * 200 + '.tar.gz', 'x' * 300,
                 '.' * 5, '\udcff.txt', ' .hidden', 'a' * 119 + '. ' + 'b'):
        assert model.file_name(model.safe_name(name)) == model.safe_name(name)
