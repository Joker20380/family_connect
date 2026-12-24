"""Meshtastic in the v2 core: the device protocol against the official package's bytes, and a simulated mesh."""
import os
import struct

import pytest

from messenger.v2 import cform, meshtastic
from messenger.v2.core import Core
from messenger.v2.meshtastic import _bytes, _fields, _fixed32, _message, _uint
from messenger.v2.radio import Radio
from messenger.v2.store import Store

# Serialized by the official Python package (meshtastic 2.7.11 on protobuf 7.37.1); regenerate with it
# when the protocol definitions change. Nothing in this repository depends on that package.
GOLDEN = dict(
    want_config='18ac9e04',
    heartbeat='3a00',
    disconnect='2001',
    broadcast=(
        '0a4015ffffffff2232088002122d000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f2021'
        '22232425262728292a2b2c35cdab34124803'),
    unicast=(
        '0ae10115d4c3b2a1180222ce0108800212c8010000000000000000000000000000000000000000000000000000000000'
        '000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'
        '000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'
        '000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'
        '000000000000000000000000000000000000000000000000000000350700000048055001'),
    my_info='08011a0c08effdb6f50d400458f8eb01',
    node_info='0802222808effdb6f50d121b0a092164656164626565661208d094d0b0d187d0b01a04d094d0a7250000d040',
    lora='08032a0e320c08011004380340044801501b',
    lora_custom='08042a0a3208187d200928064003',
    other_config='08052a040a020801',
    complete='080638ac9e04',
    queue_ok='08075a0a100f181020cdd7d29101',
    queue_refused='08085a0f08ffffffffffffffffff0118102063',
    packet=(
        '080912690dfecaad0b15ffffffff18012234088002122dc0000102030405060708090a0b0c0d0e0f1011121314151617'
        '18191a1b1c1d1e1f202122232425262728292a2b480135887766553d804d2b6b450000e8c04802608fffffffffffffff'
        'ff01700178039001039801fe01'),
    routing_ack='080a121e0dd4c3b2a115efbeadde220b080512021800350700000035040302015878',
    routing_nak='080b121c0defbeadde15efbeadde220b08051202180535070000003505030201',
    encrypted=(
        '080c12390dfecaad0b15ffffffff2a280000000000000000000000000000000000000000000000000000000000000000'
        '00000000000000003505000000'),
    rebooted='080d4001',
    text='080e12210dfecaad0b15ffffffff22100801120cd0bfd180d0b8d0b2d0b5d1823506000000',
)


def golden(name):
    return bytes.fromhex(GOLDEN[name])


def test_requests_are_the_bytes_the_official_client_writes():
    assert meshtastic.to_radio_want_config(meshtastic.CONFIG_ONLY) == golden('want_config')
    assert meshtastic.to_radio_heartbeat() == golden('heartbeat')
    assert meshtastic.to_radio_disconnect() == golden('disconnect')
    assert meshtastic.to_radio_packet(0x1234abcd, bytes(range(45)), hop_limit=3) == golden('broadcast')
    assert meshtastic.to_radio_packet(7, bytes(200), 0xa1b2c3d4, want_ack=True, channel=2,
                                      hop_limit=5) == golden('unicast')
    for payload in (b'', bytes(234), 'text'):
        with pytest.raises(ValueError):
            meshtastic.to_radio_packet(1, payload)


def test_answers_of_a_device_are_read_as_the_official_client_reads_them():
    assert meshtastic.from_radio(golden('my_info')) == [('my_info', 0xdeadbeef)]
    assert meshtastic.from_radio(golden('node_info')) == [
        ('node', 0xdeadbeef, dict(id='!deadbeef', long_name='Дача', short_name='ДЧ'))]
    assert meshtastic.from_radio(golden('lora')) == [
        ('lora', dict(use_preset=1, preset=4, region=3, hop_limit=4, tx_enabled=1))]
    assert meshtastic.from_radio(golden('lora_custom')) == [
        ('lora', dict(bandwidth=125, spread_factor=9, coding_rate=6, hop_limit=3))]
    assert meshtastic.from_radio(golden('other_config')) == []
    assert meshtastic.from_radio(golden('complete')) == [('config_complete', 69420)]
    assert meshtastic.from_radio(golden('queue_ok')) == [('queue', 0x1234abcd, 0, 15, 16)]
    assert meshtastic.from_radio(golden('queue_refused')) == [('queue', 99, -1, 0, 16)]
    assert meshtastic.from_radio(golden('rebooted')) == [('rebooted',)]
    assert meshtastic.from_radio(golden('encrypted')) == []
    (kind, packet), = meshtastic.from_radio(golden('packet'))
    assert kind == 'packet' and packet == dict(
        sender=0x0badcafe, to=0xffffffff, channel=1, id=0x55667788, port=256, payload=b'\xc0' + bytes(range(44)),
        request_id=0, snr=-7.25, rssi=-113, hop_limit=2, hop_start=3, want_ack=False, via_mqtt=True)
    (kind, packet), = meshtastic.from_radio(golden('text'))
    assert packet['port'] == meshtastic.TEXT_MESSAGE_APP and packet['payload'].decode() == 'привет'
    assert packet['snr'] is None and packet['rssi'] is None
    for name in GOLDEN:        # Cut anywhere, a message is refused or understood, never a crash of another kind.
        raw = golden(name)
        for size in range(len(raw)):
            try:
                meshtastic.from_radio(raw[:size])
            except ValueError:
                pass


def test_stream_framing_survives_log_text_splits_and_damage():
    deframer = meshtastic.Deframer()
    first, second = golden('my_info'), golden('complete')
    stream = (b'INFO  | boot \x94 text\r\n' + meshtastic.frame(first) + b'\x94\xc3\xff\xff' + b'log\n'
              + meshtastic.frame(second) + b'\x94\xc3\x00\x00' + meshtastic.frame(first))
    assert deframer.feed(stream) == [first, second, first]
    pieces = []
    for byte in stream:
        pieces += deframer.feed(bytes([byte]))
    assert pieces == [first, second, first]
    assert deframer.feed(meshtastic.frame(first)[:-1]) == [] and deframer.feed(first[-1:]) == [first]
    with pytest.raises(ValueError):
        meshtastic.frame(bytes(513))


def test_airtime_follows_the_device_settings():
    long_fast = meshtastic.airtime(200)
    assert 1.7 < long_fast < 2.1 and meshtastic.airtime(45) < long_fast
    assert meshtastic.airtime(200, dict(use_preset=1, preset=6)) < .25 < meshtastic.airtime(200, dict(use_preset=1, preset=4))
    assert meshtastic.airtime(200, dict(use_preset=1, preset=1)) > 8
    assert meshtastic.airtime(200, dict(use_preset=1, preset=99)) == long_fast
    assert meshtastic.airtime(200, dict(bandwidth=250, spread_factor=11, coding_rate=5)) == long_fast
    assert meshtastic.airtime(200, dict(bandwidth=62, spread_factor=12, coding_rate=8)) > 15
    assert meshtastic.airtime(200, dict(bandwidth=0)) == long_fast


# A device and a mesh, as far as the client API shows them ------------------------

def from_radio_packet(sender, to, port, payload, ident, *, request_id=0):
    data = _uint(1, port) + _bytes(2, payload) + (_fixed32(6, request_id) if request_id else b'')
    return _bytes(2, _fixed32(1, sender) + _fixed32(2, to) + _bytes(4, data) + _fixed32(6, ident)
                  + _fixed32(8, struct.unpack('<I', struct.pack('<f', 5.5))[0]) + _uint(9, 3))


class Device:
    """The device's side of the client API on a simulated mesh."""

    def __init__(self, air, node, *, preset=6, stream=True):
        self.air, self.node, self.preset, self.stream = air, node, preset, stream
        self.deframer = meshtastic.Deframer()
        self.to_app = []            # FromRadio protobufs that the application has not read yet.
        self.sent = []              # What the application asked to transmit: (time, to, payload, want_ack).
        self.config_requests = self.heartbeats = 0
        self.duty_limited = self.refuse = False
        self.free = 16
        air.devices[node] = self

    def write(self, data):
        for protobuf in (self.deframer.feed(data) if self.stream else [data]):
            for number, wire, value in _fields(protobuf):
                if number == 3:
                    self.config_requests += 1
                    self.to_app += [_bytes(3, _uint(1, self.node)),
                                    _bytes(4, _uint(1, self.node) + _bytes(2, _bytes(2, 'Узел'.encode()))),
                                    _bytes(5, _bytes(1, _uint(1, 1))),
                                    _bytes(5, _bytes(6, _uint(1, 1) + _uint(2, self.preset) + _uint(7, 3)
                                                     + _uint(8, 3) + _uint(9, 1))),
                                    _uint(7, value)]
                elif number == 7:
                    self.heartbeats += 1
                elif number == 1:
                    self.transmit(value)

    def transmit(self, raw):
        packet = _message(raw, {2: ('to', 5), 3: ('channel', 0), 4: ('decoded', 2), 6: ('id', 5), 9: ('hop_limit', 0),
                                10: ('want_ack', 0)})
        data = _message(packet['decoded'], {1: ('port', 0), 2: ('payload', 2)})
        assert data['port'] == meshtastic.PRIVATE_APP and 0 < len(data['payload']) <= 219 and packet['hop_limit'] == 3
        if self.refuse:
            self.to_app.append(_bytes(11, _uint(1, (1 << 64) - 1) + _uint(4, packet['id'])))
            return
        self.to_app.append(_bytes(11, _uint(2, self.free) + _uint(3, 16) + _uint(4, packet['id'])))
        if self.duty_limited:
            self.to_app.append(from_radio_packet(self.node, self.node, meshtastic.ROUTING_APP,
                                                 _uint(3, meshtastic.DUTY_CYCLE_LIMIT), 1, request_id=packet['id']))
            return
        self.sent.append((self.air.now(), packet['to'], data['payload'], bool(packet.get('want_ack'))))
        self.air.carry(self, packet['to'], data['payload'], packet['id'], bool(packet.get('want_ack')))


class Air:
    def __init__(self, now):
        self.now, self.devices = now, {}
        self.lose = lambda sender, receiver, payload: False
        self.copies = 1
        self.held = []          # Deliveries kept back by a test that reorders them.
        self.hold = False

    def carry(self, sender, to, payload, ident, want_ack):
        receivers = [device for node, device in self.devices.items()
                     if device is not sender and to in (meshtastic.BROADCAST, node)]
        reached = False
        for device in receivers:
            if self.lose(sender.node, device.node, payload):
                continue
            reached = True
            for _ in range(self.copies):
                delivery = (device, from_radio_packet(sender.node, to, meshtastic.PRIVATE_APP, payload, ident))
                if self.hold:
                    self.held.append(delivery)
                else:
                    device.to_app.append(delivery[1])
        if want_ack and to != meshtastic.BROADCAST:
            # The destination's device confirms; otherwise the sender's own device gives up.
            origin, error = (to, 0) if reached else (sender.node, 5)
            sender.to_app.append(from_radio_packet(origin, sender.node, meshtastic.ROUTING_APP, _uint(3, error) if error
                                                   else b'', 2, request_id=ident))

    def release(self, *, reverse=False):
        for device, protobuf in (reversed(self.held) if reverse else self.held):
            device.to_app.append(protobuf)
        self.held = []


class Bench:
    def __init__(self, tmp_path):
        self.time = 1798000000.0
        self.air = Air(lambda: self.time)
        self.root = tmp_path
        self.parties = {}

    def party(self, name, node, **device):
        store = Store(self.root / name, os.urandom(32), create=True)
        core = Core(store, create_identity=True, clock=lambda: self.time, audio_modes=(16, 3, 4, 7, 8, 9))
        unit = Device(self.air, node, **device)
        radio = Radio(core, unit.write, stream=unit.stream, clock=lambda: self.time)
        radio.start()
        self.parties[name] = (core, radio, unit)
        return core, radio, unit

    def run(self, seconds, until=None, step=.5):
        end = self.time + seconds
        while self.time < end:
            self.time += step
            for core, radio, unit in self.parties.values():
                waiting, unit.to_app = unit.to_app, []
                for protobuf in waiting:
                    if unit.stream:
                        radio.feed(meshtastic.frame(protobuf))
                    else:
                        radio.receive(protobuf)
                radio.tick()
            if until is not None and until():
                return True
        assert until is None, 'The simulated mesh did not get there in time'

    def close(self):
        for core, _, _ in self.parties.values():
            core.store.close()


@pytest.fixture
def bench(tmp_path):
    result = Bench(tmp_path)
    yield result
    result.close()


def pair(bench, **device):
    alice, alice_radio, alice_unit = bench.party('alice', 0xa11ce, **device)
    bob, bob_radio, bob_unit = bench.party('bob', 0xb0b, **device)
    alice.trust_contact(bob.public)
    bob.trust_contact(alice.public)
    bench.run(2)
    assert alice_radio.status()['ready'] and bob_radio.status()['ready']
    return alice, alice_unit, bob, bob_unit


def history(core, other):
    return [(message['text'] or message['kind'], message['status']) for message in core.store.page(other.address.hex())]


def acquainted(first, second):
    """True once both applications know what voice the other one plays."""
    return (first.store.contact(second.address.hex()).get('modes') is not None
            and second.store.contact(first.address.hex()).get('modes') is not None)


def test_text_goes_by_radio_is_confirmed_and_then_addressed_to_the_contacts_device(bench):
    alice, alice_unit, bob, bob_unit = pair(bench)
    status = bench.parties['alice'][1].status()
    assert status == dict(ready=True, node=0xa11ce, name='Узел', transmits=True, queued=0, frames=12, paused=0,
                          heard=None)
    first = alice.queue(bob.address.hex(), dict(kind='text', text='Приём'))
    bench.run(30, lambda: history(alice, bob) == [('Приём', 'recipient_stored')] and acquainted(alice, bob))
    assert history(bob, alice) == [('Приём', 'received')]
    assert bob.store.message(first)['via'] == 'radio' and alice.store.message(first)['via'] == 'radio'
    # Nobody knew anybody's device: the message went to the channel, the confirmation back to its sender.
    assert (alice_unit.sent[0][1], alice_unit.sent[0][3]) == (meshtastic.BROADCAST, False)
    assert len(alice_unit.sent[0][2]) == 5 + 8 + 16 + 1 + 5    # Header, nonce, seal, kind, one byte a letter.
    assert {to for _, to, _, _ in bob_unit.sent} == {0xa11ce}
    # Having heard each other, the applications said what voice they play: one 37-byte frame each way, once.
    assert sorted(len(payload) for _, _, payload, _ in alice_unit.sent) == [35, 37]
    assert sorted(len(payload) for _, _, payload, _ in bob_unit.sent) == [37, 38]
    assert alice.capabilities(bob.address.hex())['radio'] == 0xb0b
    before = len(alice_unit.sent)
    alice.queue(bob.address.hex(), dict(kind='text', text='Как слышно?'))
    bob.queue(alice.address.hex(), dict(kind='text', text='Слышу хорошо'))
    bench.run(40, lambda: history(alice, bob)[1:] == [('Как слышно?', 'recipient_stored'), ('Слышу хорошо', 'received')]
              and history(bob, alice)[1:] == [('Слышу хорошо', 'recipient_stored'), ('Как слышно?', 'received')])
    assert len(alice_unit.sent) == before + 2                   # Her message and her confirmation, nothing else.
    assert any(item[1:] == (0xb0b, item[2], True) for item in alice_unit.sent[before:])    # Addressed, each hop confirmed.
    assert not alice.store.outbox() or all(entry['content']['kind'] == 'stored' for entry in alice.store.outbox().values())
    assert bench.parties['bob'][1].status()['heard'] is not None


def test_voice_with_lost_fragments_is_completed_by_resending_only_those(bench):
    alice, alice_unit, bob, bob_unit = pair(bench)
    voice = os.urandom(4 * 250)                 # Ten seconds of Codec2 700C.
    lost = []

    def lose(sender, receiver, payload):
        # The second and fifth fragments of the first transmission never arrive.
        if payload[0] == cform.FRAGMENT and payload[9] in (1, 4) and (payload[9], 'first') not in lost:
            lost.append((payload[9], 'first'))
            return True
        return False
    bench.air.lose = lose
    ident = alice.queue(bob.address.hex(), dict(kind='audio', audio=voice, audio_mode=3), radio=True)
    assert alice.held(alice.store.outbox_entry(ident))      # Not until Bob said that he plays this mode.
    bench.run(240, lambda: history(alice, bob) == [('audio', 'recipient_stored')])
    assert bob.store.body(ident) == voice and bob.store.message(ident)['duration_ms'] == 10000
    fragments = [payload[9] for _, _, payload, _ in alice_unit.sent if payload[0] == cform.FRAGMENT]
    assert fragments == [0, 1, 2, 3, 4, 5, 1, 4]
    assert all(len(payload) <= 200 for _, _, payload, _ in alice_unit.sent + bob_unit.sent)
    times = [at for at, _, _, _ in alice_unit.sent]
    assert all(later - earlier >= 1 for earlier, later in zip(times, times[1:])), 'frames keep their distance'
    assert alice.capabilities(bob.address.hex())['audio_modes'] == [3, 4, 7, 8, 9, 16]


def test_copies_disorder_and_strangers_change_nothing(bench):
    alice, alice_unit, bob, bob_unit = pair(bench)
    eve, _, eve_unit = bench.party('eve', 0xe7e)
    bench.air.copies = 2
    bench.air.hold = True
    text = ''.join(chr(0x430 + byte % 32) for byte in os.urandom(700))     # Does not compress into one frame.
    ident = alice.queue(bob.address.hex(), dict(kind='text', text=text))
    count = cform.frame_count(alice.store.outbox_entry(ident)['size'], 200)
    assert count >= 3
    bench.run(30, lambda: len(alice_unit.sent) == count)
    bench.air.release(reverse=True)
    bench.air.hold = False
    bench.run(60, lambda: history(alice, bob) == [(text, 'recipient_stored')])
    assert history(bob, alice) == [(text, 'received')]
    assert eve_unit.sent == [] and eve.store.stats()['messages'] == 0
    # The same frames again, as a repeater that woke up late would send them: confirmed again, stored once.
    for _, _, payload, _ in list(alice_unit.sent):
        bob_unit.to_app.append(from_radio_packet(0xa11ce, meshtastic.BROADCAST, meshtastic.PRIVATE_APP, payload, 77))
    confirmations = len(bob_unit.sent)
    bench.run(10)
    assert len(bob_unit.sent) == confirmations + 1 and bob.store.stats()['messages'] == 1
    for garbage in (b'', b'\xc0', os.urandom(40), b'\xc1' + os.urandom(60), alice_unit.sent[0][2][:-1] + b'\x00'):
        if garbage:
            bob_unit.to_app.append(from_radio_packet(0xbad, meshtastic.BROADCAST, meshtastic.PRIVATE_APP, garbage, 78))
    bench.run(5)
    assert bob.store.stats()['messages'] == 1 and bob.capabilities(alice.address.hex())['radio'] == 0xa11ce


def test_device_that_may_not_transmit_or_does_not_reach_the_contact(bench):
    alice, alice_unit, bob, bob_unit = pair(bench)
    alice.queue(bob.address.hex(), dict(kind='text', text='раз'))
    bench.run(30, lambda: history(alice, bob) == [('раз', 'recipient_stored')] and acquainted(alice, bob))
    bench.run(10)
    radio = bench.parties['alice'][1]
    before = len(alice_unit.sent)
    # The regulator's duty cycle: the device says so, and the carrier keeps quiet for a while.
    alice_unit.duty_limited = True
    alice.queue(bob.address.hex(), dict(kind='text', text='два'))
    bench.run(5)
    assert radio.status()['paused'] > 20 and len(alice_unit.sent) == before     # Nothing more went on the air.
    alice_unit.duty_limited = False
    bench.run(120, lambda: history(alice, bob)[-1] == ('два', 'recipient_stored'))
    # The contact took another device: the addressed packet is not confirmed by the mesh, the channel is used.
    del bench.air.devices[0xb0b]
    bench.air.devices[0xb0b2] = bob_unit
    bob_unit.node = 0xb0b2
    alice.queue(bob.address.hex(), dict(kind='text', text='три'))
    bench.run(240, lambda: history(alice, bob)[-1] == ('три', 'recipient_stored'))
    assert [to for _, to, _, _ in alice_unit.sent][-2:] == [0xb0b, meshtastic.BROADCAST]
    assert alice.capabilities(bob.address.hex())['radio'] == 0xb0b2
    # A full queue in the device: the packet is refused, the message is offered again later.
    alice_unit.refuse = True
    alice.queue(bob.address.hex(), dict(kind='text', text='четыре'))
    bench.run(4)
    alice_unit.refuse = False
    bench.run(240, lambda: history(alice, bob)[-1] == ('четыре', 'recipient_stored'))


def test_mailbox_first_radio_only_for_what_waits_too_long(bench):
    alice, alice_unit, bob, bob_unit = pair(bench)
    bench.parties['alice'][1].server_ok = lambda: True
    ident = alice.queue(bob.address.hex(), dict(kind='text', text='обычное'))
    bench.run(30)
    assert alice_unit.sent == []                        # The mailbox works: nothing is put on the air.
    token = alice.begin_attempt(ident)
    alice.blob(ident, token)
    alice.finish_attempt(ident, token, relayed=True)    # It reached the node, and nobody confirmed it.
    bench.run(500)
    assert alice_unit.sent == []
    bench.run(200, lambda: history(alice, bob) == [('обычное', 'recipient_stored')] and acquainted(alice, bob))
    # On the air: the message, and one small frame that says what voice this application plays.
    assert history(bob, alice) == [('обычное', 'received')] and len(alice_unit.sent) == 2


def test_handshake_keepalive_restart_and_bluetooth(bench):
    alice, radio, unit = bench.party('alice', 0xa11ce, stream=False)
    assert unit.config_requests == 1 and not radio.status()['ready']
    unit.to_app = []                                    # The answer is lost: asked again ten seconds later.
    bench.run(9)
    assert unit.config_requests == 1
    bench.run(3)
    assert unit.config_requests == 2 and radio.status()['ready'] and radio.status()['node'] == 0xa11ce
    bench.run(700)
    assert unit.heartbeats == 2
    unit.to_app.append(_uint(8, 1))                     # The device restarted.
    bench.run(2)
    assert unit.config_requests == 3 and radio.status()['ready']
    radio.receive(b'\xff\xff\xff')                       # Damage is ignored.
    radio.stop()
    assert not radio.status()['ready']
    written = []
    client = meshtastic.Client(written.append, stream=True)
    client.start()
    assert written == [b'\xc3' * 32, meshtastic.frame(golden('want_config'))]
    with pytest.raises(ValueError):
        client.send(b'frame')
    assert client.feed(meshtastic.frame(golden('complete'))) == []     # Not without the device's own number.
    events = client.feed(b''.join(meshtastic.frame(golden(name)) for name in ('my_info', 'node_info', 'lora', 'complete')))
    assert events == [('ready',)] and (client.node, client.name, client.lora['hop_limit']) == (0xdeadbeef, 'Дача', 4)
    assert client.transmits() and client.room()
    ident = client.send(b'frame', 0xa1b2c3d4, want_ack=True)
    assert not client.room() and 0 < ident < 1 << 32
    sent = _message(_message(meshtastic.Deframer().feed(written[-1])[0], {1: ('packet', 2)})['packet'],
                    {2: ('to', 5), 6: ('id', 5), 9: ('hop_limit', 0), 10: ('want_ack', 0)})
    assert sent == dict(to=0xa1b2c3d4, id=ident, hop_limit=4, want_ack=1)
    status = _bytes(11, _uint(2, 1) + _uint(3, 16) + _uint(4, ident))
    assert client.feed(meshtastic.frame(status)) == [('queue', ident, 0, 1)] and not client.room()
    assert client.feed(meshtastic.frame(golden('routing_ack'))) == [('report', 7, 0xa1b2c3d4, 0)]
    assert client.feed(meshtastic.frame(golden('routing_nak'))) == [('report', 7, 0xdeadbeef, 5)]
    assert client.feed(meshtastic.frame(golden('packet')))[0][0] == 'packet'
