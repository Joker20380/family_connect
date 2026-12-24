"""Meshtastic for the core: the client API of a device, over a serial port, TCP or Bluetooth.

A Meshtastic device talks to its owner's application in protobuf messages:
``ToRadio`` towards the device and ``FromRadio`` back. This module speaks the
part of that API which carrying chat frames needs, with no dependency: the
handshake, sending a data packet to a node or to everyone, received packets,
the device's transmit queue, delivery reports of the mesh, and keeping the
connection alive.

Nothing here opens a port or starts a thread. The application owns the
transport and passes bytes both ways:

* a serial port or a TCP socket is a stream: ``Client(write, stream=True)``,
  every chunk read goes to ``feed``; frames carry the four-byte header
  ``0x94 0xC3 length``;
* Bluetooth LE moves whole protobufs: ``Client(write, stream=False)``, every
  non-empty value read from the FromRadio characteristic goes to ``receive``,
  and ``write`` gets exactly one ToRadio protobuf a call.

Field numbers are those of the official ``meshtastic/mesh.proto`` and
``config.proto``; the tests compare this codec with bytes produced by the
official Python package.
"""
import math
import os
import struct
import time

START1, START2 = 0x94, 0xc3
MAX_PROTOBUF = 512
BROADCAST = 0xffffffff
TEXT_MESSAGE_APP, ROUTING_APP, PRIVATE_APP = 1, 5, 256
DATA_PAYLOAD_LEN = 233
# A configuration request with this id is answered without the list of mesh nodes,
# which this client does not need; a device that does not know it sends everything.
CONFIG_ONLY = 69420
HEARTBEAT = 300
# Routing errors that say "not now" rather than "not this way".
DUTY_CYCLE_LIMIT, RATE_LIMIT_EXCEEDED = 9, 38

BLE_SERVICE = '6ba1b218-15a8-461f-9fa8-5dcae273eafd'
BLE_TORADIO = 'f75c76d2-129e-4dad-a1dd-7866124401e7'
BLE_FROMRADIO = '2c55e69e-4993-11ed-b878-0242ac120002'
BLE_FROMNUM = 'ed9da18c-a800-4f66-a670-aa7547e34453'

# Modem presets: (bandwidth kHz, spreading factor, coding rate 4/x). A preset
# that is not listed is timed like LONG_FAST, the default of every device.
PRESETS = {0: (250, 11, 5), 1: (125, 12, 8), 2: (62.5, 12, 8), 3: (250, 10, 5), 4: (250, 9, 5), 5: (250, 8, 5),
           6: (250, 7, 5), 7: (125, 11, 8), 8: (500, 7, 5)}
_BANDWIDTHS = {31: 31.25, 62: 62.5, 200: 203.125, 400: 406.25, 800: 812.5, 1600: 1625.0}


# Protobuf, as much as these messages use ---------------------------------------

def _varint(value):
    output = bytearray()
    while True:
        output.append(value & 0x7f | (0x80 if value > 0x7f else 0))
        value >>= 7
        if not value:
            return bytes(output)


def _uint(number, value):
    return _varint(number << 3) + _varint(value)


def _fixed32(number, value):
    return _varint(number << 3 | 5) + value.to_bytes(4, 'little')


def _bytes(number, value):
    return _varint(number << 3 | 2) + _varint(len(value)) + value


def _read_varint(data, offset):
    value = shift = 0
    while True:
        if offset >= len(data) or shift > 63:
            raise ValueError('Invalid protobuf')
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7f) << shift
        if not byte & 0x80:
            return value & 0xffffffffffffffff, offset
        shift += 7


def _fields(data):
    """(field number, wire type, value) for every field of one message; ValueError when it is cut short."""
    offset, size = 0, len(data)
    while offset < size:
        key, offset = _read_varint(data, offset)
        number, wire = key >> 3, key & 7
        if wire == 0:
            value, offset = _read_varint(data, offset)
        elif wire == 2:
            length, offset = _read_varint(data, offset)
            value, offset = data[offset:offset + length], offset + length
            if len(value) != length:
                raise ValueError('Invalid protobuf')
        elif wire in (1, 5):
            length = 8 if wire == 1 else 4
            value, offset = int.from_bytes(data[offset:offset + length], 'little'), offset + length
            if offset > size:
                raise ValueError('Invalid protobuf')
        else:
            raise ValueError('Invalid protobuf')
        yield number, wire, value


def _message(data, layout):
    """The named fields of ``layout`` (number -> (name, wire type)); the last value of a repeated field wins."""
    result = {}
    for number, wire, value in _fields(data):
        known = layout.get(number)
        if known is not None and known[1] == wire:
            result[known[0]] = value
    return result


def _signed(value):
    value &= 0xffffffff
    return value - (1 << 32) if value & 0x80000000 else value


_PACKET = {1: ('sender', 5), 2: ('to', 5), 3: ('channel', 0), 4: ('decoded', 2), 5: ('encrypted', 2), 6: ('id', 5),
           8: ('snr', 5), 9: ('hop_limit', 0), 10: ('want_ack', 0), 12: ('rssi', 0), 14: ('via_mqtt', 0),
           15: ('hop_start', 0)}
_DATA = {1: ('port', 0), 2: ('payload', 2), 6: ('request_id', 5)}
_LORA = {1: ('use_preset', 0), 2: ('preset', 0), 3: ('bandwidth', 0), 4: ('spread_factor', 0), 5: ('coding_rate', 0),
         7: ('region', 0), 8: ('hop_limit', 0), 9: ('tx_enabled', 0)}


def frame(protobuf):
    """One protobuf with the stream header."""
    if not 0 < len(protobuf) <= MAX_PROTOBUF:
        raise ValueError('Invalid Meshtastic packet size')
    return bytes((START1, START2, len(protobuf) >> 8, len(protobuf) & 0xff)) + protobuf


class Deframer:
    """Finds protobufs in a byte stream; anything else (the device's text log) is skipped."""

    def __init__(self):
        self._buffer = bytearray()

    def feed(self, data):
        buffer = self._buffer
        buffer += data
        result = []
        while True:
            start = buffer.find(START1)
            if start < 0:
                buffer.clear()
                break
            del buffer[:start]
            if len(buffer) < 4:
                break
            length = buffer[2] << 8 | buffer[3]
            if buffer[1] != START2 or length > MAX_PROTOBUF:
                del buffer[:1]      # Not a header: look for the next start byte.
                continue
            if len(buffer) < 4 + length:
                break
            if length:
                result.append(bytes(buffer[4:4 + length]))
            del buffer[:4 + length]
        return result


def to_radio_packet(ident, payload, node=BROADCAST, *, want_ack=False, channel=0, hop_limit=0, port=PRIVATE_APP):
    """``ToRadio`` that asks the device to send ``payload`` to a node, or to everyone on the channel."""
    if type(payload) is not bytes or not 0 < len(payload) <= DATA_PAYLOAD_LEN:
        raise ValueError('Invalid Meshtastic payload')
    data = _uint(1, port) + _bytes(2, payload)
    packet = (_fixed32(2, node) + (_uint(3, channel) if channel else b'') + _bytes(4, data) + _fixed32(6, ident)
              + (_uint(9, hop_limit) if hop_limit else b'') + (_uint(10, 1) if want_ack else b''))
    return _bytes(1, packet)


def to_radio_want_config(ident):
    return _uint(3, ident)


def to_radio_heartbeat():
    return _bytes(7, b'')


def to_radio_disconnect():
    return _uint(4, 1)


def from_radio(raw):
    """What one ``FromRadio`` protobuf says, as a list of events (see ``Client.receive``)."""
    events = []
    for number, wire, value in _fields(raw):
        if number == 2 and wire == 2:
            packet = _message(value, _PACKET)
            decoded = packet.pop('decoded', None)
            if decoded is None:
                continue        # Still encrypted: for a channel that this device has no key of.
            data = _message(decoded, _DATA)
            packet.pop('encrypted', None)
            packet.update(port=data.get('port', 0), payload=data.get('payload', b''),
                          request_id=data.get('request_id', 0))
            for name in ('sender', 'to', 'channel', 'id', 'hop_limit', 'hop_start'):
                packet.setdefault(name, 0)
            packet['snr'] = struct.unpack('<f', packet['snr'].to_bytes(4, 'little'))[0] if 'snr' in packet else None
            packet['rssi'] = _signed(packet['rssi']) if 'rssi' in packet else None
            packet['want_ack'], packet['via_mqtt'] = bool(packet.get('want_ack')), bool(packet.get('via_mqtt'))
            events.append(('packet', packet))
        elif number == 3 and wire == 2:
            events.append(('my_info', _message(value, {1: ('node', 0)}).get('node', 0)))
        elif number == 4 and wire == 2:
            info = _message(value, {1: ('node', 0), 2: ('user', 2)})
            user = _message(info.get('user', b''), {1: ('id', 2), 2: ('long_name', 2), 3: ('short_name', 2)})
            events.append(('node', info.get('node', 0), {name: text.decode('utf-8', 'replace')
                                                          for name, text in user.items()}))
        elif number == 5 and wire == 2:
            lora = _message(value, {6: ('lora', 2)}).get('lora')
            if lora is not None:
                events.append(('lora', _message(lora, _LORA)))
        elif number == 7 and wire == 0:
            events.append(('config_complete', value))
        elif number == 8 and wire == 0 and value:
            events.append(('rebooted',))
        elif number == 11 and wire == 2:
            status = _message(value, {1: ('res', 0), 2: ('free', 0), 3: ('maxlen', 0), 4: ('id', 0)})
            events.append(('queue', status.get('id', 0), _signed(status.get('res', 0)), status.get('free', 0),
                           status.get('maxlen', 0)))
    return events


def airtime(size, lora=None):
    """Seconds on the air for one packet with ``size`` bytes of chat frame, by the device's LoRa settings."""
    lora = lora or {}
    bandwidth, spreading, coding = PRESETS[0]
    if not lora or lora.get('use_preset'):
        bandwidth, spreading, coding = PRESETS.get(lora.get('preset', 0), PRESETS[0])
    elif lora.get('bandwidth') and 7 <= lora.get('spread_factor', 0) <= 12 and 5 <= lora.get('coding_rate', 0) <= 8:
        bandwidth = _BANDWIDTHS.get(lora['bandwidth'], float(lora['bandwidth']))
        spreading, coding = lora['spread_factor'], lora['coding_rate']
    symbol = 2 ** spreading / (bandwidth * 1000)
    low_rate = 1 if symbol > .016 else 0
    # 16 bytes of mesh header, then the Data protobuf around the frame, and room for what the firmware adds.
    length = 16 + size + 8
    symbols = 8 + max(math.ceil((8 * length - 4 * spreading + 28 + 16) / (4 * (spreading - 2 * low_rate))) * coding, 0)
    return (16 + 4.25 + symbols) * symbol


class Client:
    """The application's side of one connected device.

    ``receive`` and ``feed`` return events for the owner:

    ``('ready',)``: the handshake is over and packets may be sent;
    ``('packet', {...})``: a packet from the mesh with ``sender``, ``to``, ``port``, ``payload``, ``id``,
    ``channel``, ``snr``, ``rssi``, ``hop_limit``, ``hop_start``, ``request_id``, ``via_mqtt``;
    ``('report', packet id, node, error)``: the mesh's word on a packet of ours, error 0 for delivered;
    from the device's own node it only means that some node repeated it;
    ``('queue', packet id, result, free)``: the device took (result 0) or refused a packet;
    ``('rebooted',)``: the device restarted and the handshake runs again.
    """

    def __init__(self, write, *, stream=True, clock=time.monotonic, nodes=False):
        self.write, self.stream, self.clock = write, stream, clock
        self._deframer = Deframer()
        self._config = None if nodes else CONFIG_ONLY
        self.ready = False
        self.node = None            # This device's node number.
        self.name = None            # Its owner name, for the application to show.
        self.lora = {}
        self.free = None            # Free places in the device's transmit queue, as last reported.
        self._free_at = 0
        self._asked = self._written = None
        self._waiting = {}          # Packet id -> when it was written, until the device answers.
        self._counter = int.from_bytes(os.urandom(2), 'big') & 0x3ff

    # Towards the device ------------------------------------------------------

    def _send(self, protobuf):
        self._written = self.clock()
        self.write(frame(protobuf) if self.stream else protobuf)

    def start(self):
        """Begins (or repeats) the handshake."""
        self.ready = False
        self.free = None
        self._waiting.clear()
        if self.stream:
            # Wakes a sleeping device and makes its reader look for a header again.
            self.write(bytes([START2]) * 32)
        if self._config != CONFIG_ONLY:
            self._config = int.from_bytes(os.urandom(4), 'big') or 1
            if self._config == CONFIG_ONLY:
                self._config += 1
        self._asked = self.clock()
        self._send(to_radio_want_config(self._config))

    def tick(self):
        """Call about once a second: repeats a handshake that got no answer and keeps the connection alive."""
        now = self.clock()
        if not self.ready:
            if self._asked is None or now - self._asked >= 10:
                self.start()
        elif now - self._written >= HEARTBEAT:
            self._send(to_radio_heartbeat())
        for ident in [ident for ident, at in self._waiting.items() if now - at > 5]:
            del self._waiting[ident]    # The device did not say; do not wait for it for ever.
        if self.free is not None and now - self._free_at > 10:
            self.free = None            # Old news: the queue has moved on since.

    def room(self):
        """True when the device can take one more packet now."""
        return self.ready and not self._waiting and (self.free is None or self.free >= 2)

    def send(self, payload, node=None, *, want_ack=False, channel=0, port=PRIVATE_APP):
        """Hands one packet to the device and returns its packet id. ``node=None`` sends to everyone."""
        if not self.ready:
            raise ValueError('Meshtastic device is not ready')
        # As the official clients number packets: a counter below, random bits above.
        self._counter = (self._counter + 1) & 0x3ff
        ident = (self._counter | int.from_bytes(os.urandom(3), 'big') >> 2 << 10) or 1
        self._waiting[ident] = self.clock()
        self._send(to_radio_packet(ident, payload, BROADCAST if node is None else node, want_ack=want_ack,
                                   channel=channel, hop_limit=self.lora.get('hop_limit') or 3, port=port))
        return ident

    def close(self):
        """Tells the device that this application is leaving."""
        self.ready = False
        try:
            self._send(to_radio_disconnect())
        except Exception:
            pass

    # From the device ---------------------------------------------------------

    def feed(self, data):
        """Bytes read from a serial port or socket."""
        events = []
        for protobuf in self._deframer.feed(data):
            events += self.receive(protobuf)
        return events

    def receive(self, protobuf):
        """One ``FromRadio`` protobuf. A damaged one is ignored."""
        try:
            parsed = from_radio(bytes(protobuf))
        except ValueError:
            return []
        events = []
        for event in parsed:
            kind = event[0]
            if kind == 'my_info':
                self.node = event[1]
            elif kind == 'node':
                if event[1] == self.node:
                    self.name = event[2].get('long_name') or event[2].get('short_name')
            elif kind == 'lora':
                self.lora = event[1]
            elif kind == 'config_complete':
                if event[1] == self._config and self.node and not self.ready:
                    self.ready = True
                    events.append(('ready',))
            elif kind == 'rebooted':
                events.append(event)
                self.start()
            elif kind == 'queue':
                _, ident, result, free, _ = event
                self._waiting.pop(ident, None)
                self.free, self._free_at = free, self.clock()
                events.append(('queue', ident, result, free))
            elif kind == 'packet':
                packet = event[1]
                if packet['port'] == ROUTING_APP and packet['request_id']:
                    error = 0
                    try:
                        error = _message(packet['payload'], {3: ('error', 0)}).get('error', 0)
                    except ValueError:
                        pass
                    events.append(('report', packet['request_id'], packet['sender'], error))
                elif packet['sender'] != self.node:
                    events.append(event)
        return events

    def transmits(self):
        """False when the device said that it has no region or that its transmitter is off."""
        return not self.lora or (bool(self.lora.get('region')) and bool(self.lora.get('tx_enabled')))
