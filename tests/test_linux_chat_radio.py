"""The connection to a Meshtastic device on Linux, against a simulated device at the far end of a
pseudo-terminal (what a USB cable looks like to an application) and of a TCP connection."""
import errno
import grp
import os
import select
import socket
import termios
import threading
import time

import pytest

from messenger.v2 import meshtastic
from messenger.v2.errors import LocalError
from messenger.v2.meshtastic import _bytes, _fields, _uint
from provisioning import chat_radio
from provisioning.chat_radio import Network, RadioLink, Refused, Serial, checked, ports


def wait(condition, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(.01)
    return bool(condition())


class Unit:
    """A device, as far as its client API shows it."""

    def __init__(self, node=0x0a11ce, name='Узел', answers=True):
        self.node, self.name, self.answers = node, name, answers
        self.deframer = meshtastic.Deframer()
        self.received = b''
        self.requests = self.disconnects = self.heartbeats = 0
        self.packets = []

    def take(self, data):
        """Bytes from the application; returns what the device says back."""
        self.received += data
        answer = b''
        for protobuf in self.deframer.feed(data):
            for number, wire, value in _fields(protobuf):
                if number == 3:
                    self.requests += 1
                    if self.answers:
                        for item in (_bytes(3, _uint(1, self.node)),
                                     _bytes(4, _uint(1, self.node) + _bytes(2, _bytes(2, self.name.encode()))),
                                     _bytes(5, _bytes(6, _uint(1, 1) + _uint(2, 6) + _uint(7, 3) + _uint(8, 3) + _uint(9, 1))),
                                     _uint(7, value)):
                            answer += meshtastic.frame(item)
                elif number == 4:
                    self.disconnects += 1
                elif number == 7:
                    self.heartbeats += 1
                elif number == 1:
                    self.packets.append(value)
        return answer


class Cable:
    """A pseudo-terminal with a device on its far end. ``pull`` is the cable leaving the computer."""

    def __init__(self, unit):
        self.unit = unit
        self.master, self.slave = os.openpty()
        self.path = os.ttyname(self.slave)
        self.stopped = False
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while not self.stopped:
            try:
                if not select.select([self.master], [], [], .05)[0]:
                    continue
                answer = self.unit.take(os.read(self.master, 4096))
                if answer:
                    os.write(self.master, answer)
            except (OSError, ValueError):
                return

    def say(self, data):
        os.write(self.master, data)

    def pull(self):
        self.stopped = True
        self.thread.join(2)
        for descriptor in (self.master, self.slave):
            try:
                os.close(descriptor)
            except OSError:
                pass


class Station:
    """A device that listens on the network, as one with Wi-Fi or Ethernet does."""

    def __init__(self, unit):
        self.unit = unit
        self.listener = socket.socket()
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(('127.0.0.1', 0))
        self.listener.listen(4)
        self.port = self.listener.getsockname()[1]
        self.links = []
        self.stopped = False
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        self.listener.settimeout(.05)
        while not self.stopped:
            try:
                link, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            link.settimeout(None)
            self.links.append(link)
            threading.Thread(target=self.serve, args=(link,), daemon=True).start()

    def serve(self, link):
        try:
            while True:
                data = link.recv(4096)
                if not data:
                    return
                answer = self.unit.take(data)
                if answer:
                    link.sendall(answer)
        except OSError:
            pass

    def drop(self):
        """The device loses power: every connection ends."""
        links, self.links = self.links, []
        for link in links:
            try:
                link.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            link.close()

    def close(self):
        self.stopped = True
        self.thread.join(2)
        self.listener.close()
        self.drop()


class Account:
    """What the link asks of an open account, with the Meshtastic client and nothing else of the core."""

    def __init__(self):
        self.client = None
        self.channel = None
        self.attached = self.detached = self.ticks = 0
        self.closed = False
        self.fail_feed = False

    def attach_radio(self, write, *, stream, channel):
        if self.closed:
            raise LocalError('closed')
        assert self.client is None and stream is True
        self.attached += 1
        self.channel = channel
        self.client = meshtastic.Client(write, stream=True)
        self.client.start()

    def _client(self):
        if self.closed:
            raise LocalError('closed')
        if self.client is None:
            raise LocalError('radio_unavailable')
        return self.client

    def radio_feed(self, data):
        assert type(data) is bytes
        client = self._client()
        if self.fail_feed:
            self.fail_feed = False
            raise ValueError('A frame that the core cannot take')
        client.feed(data)

    def radio_tick(self):
        self._client().tick()
        self.ticks += 1

    def radio_status(self):
        client = self.client
        if client is None:
            return dict(attached=False)
        return dict(attached=True, ready=client.ready, node=client.node, name=client.name,
                    transmits=client.transmits(), queued=0, frames=12, paused=0, heard=None)

    def detach_radio(self):
        client, self.client = self.client, None
        if client is not None:
            self.detached += 1
            client.close()


@pytest.fixture
def bench():
    made = []

    class Bench:
        def cable(self, unit=None):
            made.append(Cable(unit or Unit()))
            return made[-1]

        def station(self, unit=None):
            made.append(Station(unit or Unit()))
            return made[-1]

        def link(self, account=None, **options):
            options.setdefault('retry', (.05,))
            options.setdefault('tick', .05)
            made.append(RadioLink(account or Account(), **options))
            return made[-1]

    yield Bench()
    for item in reversed(made):
        (item.pull if isinstance(item, Cable) else item.close)()


def serial(cable, channel=0):
    return dict(kind='serial', path=cable.path, channel=channel)


def network(station, channel=0):
    return dict(kind='tcp', host='127.0.0.1', port=station.port, channel=channel)


# The person's choice ---------------------------------------------------------------

def test_a_choice_is_stored_in_one_form_and_everything_else_is_refused():
    assert checked(None) is None
    assert checked(dict(kind='serial', path='/dev/ttyACM0')) == dict(kind='serial', path='/dev/ttyACM0', channel=0)
    assert checked(dict(kind='serial', path='/dev/serial/by-id/usb-RAK_4631-if00', channel=7))['channel'] == 7
    assert checked(dict(kind='tcp', host='192.168.1.20')) == dict(kind='tcp', host='192.168.1.20', port=4403, channel=0)
    assert checked(dict(kind='tcp', host='meshtastic.local', port=14403))['port'] == 14403
    assert checked(dict(kind='tcp', host='fe80::1%wlan0'))['host'] == 'fe80::1%wlan0'
    for refused in ([], 'serial', dict(kind='usb'), dict(kind='serial'), dict(kind='serial', path='ttyACM0'),
                    dict(kind='serial', path='/etc/passwd'), dict(kind='serial', path='/dev/../etc/passwd'),
                    dict(kind='serial', path='/dev//ttyACM0'), dict(kind='serial', path='/dev/ttyACM0/'),
                    dict(kind='serial', path='/dev/tty ACM0'), dict(kind='serial', path='/dev/' + 'a' * 201),
                    dict(kind='serial', path='/dev/ttyACM0', host='x'), dict(kind='serial', path='/dev/ttyACM0', channel=8),
                    dict(kind='serial', path='/dev/ttyACM0', channel=True), dict(kind='serial', path=b'/dev/ttyACM0'),
                    dict(kind='tcp'), dict(kind='tcp', host=''), dict(kind='tcp', host='a b'), dict(kind='tcp', host='-a'),
                    dict(kind='tcp', host='a/b'), dict(kind='tcp', host='x', port=0), dict(kind='tcp', host='x', port=65536),
                    dict(kind='tcp', host='x', port='4403'), dict(kind='tcp', host='x', port=True),
                    dict(kind='tcp', host='x', path='/dev/ttyACM0'), dict(kind='tcp', host='x' * 254)):
        with pytest.raises(LocalError, match='invalid_input'):
            checked(refused)


def usb(root, port, vendor, product, parent='1-1'):
    """A serial port as the system describes one that hangs on a USB device."""
    device = root / 'sys/devices/usb1' / parent
    interface = device / (parent + ':1.0')
    place = interface if port.startswith('ttyACM') else interface / port
    place.mkdir(parents=True)
    (device / 'idVendor').write_text(vendor + '\n')
    (device / 'product').write_text(product + '\n')
    node = root / 'sys/class/tty' / port
    node.mkdir(parents=True)
    (node / 'device').symlink_to(place)
    (root / 'dev').mkdir(exist_ok=True)
    (root / 'dev' / port).write_text('')


def test_serial_ports_that_may_be_a_radio_are_listed_with_what_the_device_calls_itself(tmp_path):
    assert ports(tmp_path) == []
    usb(tmp_path, 'ttyUSB0', '10c4', 'CP2102 USB to UART Bridge Controller', '1-1')
    usb(tmp_path, 'ttyACM0', '1366', 'J-Link', '1-2')                      # A debug probe is never a radio.
    usb(tmp_path, 'ttyACM1', '239a', 'RAK4631\x1b[31m' + 'x' * 100, '1-3')
    (tmp_path / 'dev/ttyS0').write_text('')                                 # Not a USB port: not offered.
    (tmp_path / 'dev/ttyACM9').write_text('')                               # A port that the system says nothing about.
    stable = tmp_path / 'dev/serial/by-id'
    stable.mkdir(parents=True)
    (stable / 'usb-RAKwireless_RAK4631_E5A1-if00').symlink_to('../../ttyACM1')
    (stable / 'usb-elsewhere').symlink_to('/etc/passwd')
    (stable / 'usb bad name').symlink_to('../../ttyUSB0')
    found = ports(tmp_path)
    assert [item['port'] for item in found] == ['ttyACM1', 'ttyACM9', 'ttyUSB0']        # The likeliest maker first.
    assert found[0]['path'] == str(stable / 'usb-RAKwireless_RAK4631_E5A1-if00')
    assert found[0]['name'].startswith('RAK4631[31m') and len(found[0]['name']) == 60 and '\x1b' not in found[0]['name']
    assert found[1] == dict(path=str(tmp_path / 'dev/ttyACM9'), port='ttyACM9', name='')
    assert found[2] == dict(path=str(tmp_path / 'dev/ttyUSB0'), port='ttyUSB0', name='CP2102 USB to UART Bridge Controller')
    for number in range(20, 60):
        (tmp_path / 'dev' / ('ttyUSB%d' % number)).write_text('')
    assert len(ports(tmp_path)) == chat_radio.MAX_PORTS


# Connections -------------------------------------------------------------------------

def test_a_serial_port_is_opened_raw_at_the_devices_speed_and_carries_every_byte(bench):
    cable = bench.cable()
    port = Serial(cable.path)
    try:
        state = termios.tcgetattr(cable.slave)
        assert state[0] == 0 and state[1] == 0 and state[3] == 0
        assert state[2] & termios.CSIZE == termios.CS8 and state[2] & termios.CLOCAL and state[2] & termios.CREAD
        # A board that restarts when the control lines drop is not restarted by every connection.
        assert not state[2] & (termios.HUPCL | termios.PARENB | termios.CSTOPB | termios.CRTSCTS)
        assert state[4] == state[5] == termios.B115200
        assert port.read() is None
        every = bytes(range(256)) * 2
        cable.unit.take = lambda data: None     # The far end only listens here.
        cable.say(every)
        got = b''
        while len(got) < len(every) and select.select([port.fileno()], [], [], 2)[0]:
            got += port.read()
        assert got == every
        received = []
        cable.unit.take = lambda data: received.append(data)
        port.write(every, time.monotonic() + 2)
        assert wait(lambda: b''.join(received) == every)
        # One program at a time.
        with pytest.raises(Refused) as second:
            Serial(cable.path)
        assert second.value.code == 'busy'
    finally:
        port.close()
    Serial(cable.path).close()


def test_a_port_that_is_absent_is_no_serial_port_or_refuses_the_user_says_so(bench, tmp_path, monkeypatch):
    for path in ('/dev/fc-test-no-such-port', '/dev/null', str(tmp_path)):
        with pytest.raises(Refused) as failure:
            Serial(path)
        assert failure.value.code == 'missing'
    (tmp_path / 'file').write_text('')
    with pytest.raises(Refused) as failure:
        Serial(str(tmp_path / 'file'))
    assert failure.value.code == 'missing'
    cable = bench.cable()
    opened = os.open

    def refuse(path, *arguments, **options):
        if path == cable.path:
            raise PermissionError(errno.EACCES, 'Permission denied')
        return opened(path, *arguments, **options)
    monkeypatch.setattr(chat_radio.os, 'open', refuse)
    with pytest.raises(Refused) as failure:
        Serial(cable.path)
    # The screen names the group that the user has to join.
    assert failure.value.code == 'denied' and failure.value.group == grp.getgrgid(os.stat(cable.path).st_gid).gr_name


def test_a_device_that_was_unplugged_or_takes_nothing_ends_the_connection(bench):
    cable = bench.cable()
    cable.unit.take = lambda data: None
    port = Serial(cable.path)
    try:
        cable.stopped = True        # The device stops reading: what is written stays in the cable.
        cable.thread.join(2)
        started = time.monotonic()
        with pytest.raises(OSError):
            port.write(bytes(1 << 20), time.monotonic() + .2)
        assert time.monotonic() - started < 2
        cable.pull()
        assert select.select([port.fileno()], [], [], 2)[0]
        with pytest.raises(OSError):
            port.read()
    finally:
        port.close()


def test_a_device_on_the_network_is_reached_read_written_and_noticed_when_it_goes(bench):
    station = bench.station()
    link = Network('127.0.0.1', station.port)
    try:
        assert link.read() is None
        link.write(meshtastic.frame(meshtastic.to_radio_want_config(7)), time.monotonic() + 2)
        answer = b''
        while len(meshtastic.Deframer().feed(answer)) < 4 and select.select([link.fileno()], [], [], 2)[0]:
            answer += link.read()
        assert [item[0] for protobuf in meshtastic.Deframer().feed(answer) for item in meshtastic.from_radio(protobuf)] \
            == ['my_info', 'node', 'lora', 'config_complete']
        station.drop()
        assert select.select([link.fileno()], [], [], 2)[0]
        with pytest.raises(OSError):
            link.read()
    finally:
        link.close()
    station.close()
    for host, port in (('127.0.0.1', station.port), ('a' * 64 + '.invalid', 4403)):
        with pytest.raises(Refused) as failure:
            Network(host, port)
        assert failure.value.code == 'unreachable'


# The link ------------------------------------------------------------------------------

def test_no_device_costs_nothing_and_a_chosen_one_is_connected_and_described(bench):
    account = Account()
    link = bench.link(account)
    assert link.state() == 'off' and link._thread is None
    link.configure(None)
    assert link._thread is None and account.attached == 0
    assert link.status() == dict(device=None, state='off', group=None, node=None, name=None, transmits=None, heard=None)
    cable = bench.cable(Unit(node=0x0b0b, name='Дача'))
    link.configure(serial(cable, channel=2))
    assert wait(lambda: link.state() == 'ready')
    assert account.channel == 2
    # The device was woken and asked for its configuration, as its own applications do.
    assert cable.unit.received.startswith(bytes([meshtastic.START2]) * 32) and cable.unit.requests == 1
    assert link.status() == dict(device=serial(cable, channel=2), state='ready', group=None, node=0x0b0b, name='Дача',
                                 transmits=True, heard=None)
    assert wait(lambda: account.ticks >= 3)         # The core gets its tick while the device is silent.
    link.configure(None)
    assert wait(lambda: link._thread is None and account.client is None)
    assert link.state() == 'off' and cable.unit.disconnects == 1 and account.detached == 1


def test_what_a_device_calls_itself_is_shown_as_plain_short_text(bench):
    cable = bench.cable(Unit(name='Дача\x1b[31m\n' + 'я' * 80))
    link = bench.link()
    link.configure(serial(cable))
    assert wait(lambda: link.state() == 'ready')
    assert link.status()['name'] == 'Дача[31m' + 'я' * 32


def test_a_device_that_is_unplugged_is_connected_again_when_it_is_back(bench):
    account = Account()
    cables = [bench.cable()]
    link = bench.link(account, opener=lambda device: Serial(cables[-1].path))
    link.configure(dict(kind='serial', path='/dev/ttyACM0', channel=0))
    assert wait(lambda: link.state() == 'ready')
    cables[0].pull()
    assert wait(lambda: link.state() == 'missing')
    assert account.client is None and account.detached == 1
    cables.append(bench.cable(Unit(name='Снова')))
    assert wait(lambda: link.state() == 'ready')
    assert link.status()['name'] == 'Снова' and account.attached >= 2


def test_a_network_device_that_lost_power_is_reached_again(bench):
    account = Account()
    station = bench.station()
    link = bench.link(account)
    link.configure(network(station))
    assert wait(lambda: link.state() == 'ready')
    station.drop()
    assert wait(lambda: station.unit.requests >= 2 and link.state() == 'ready')
    station.close()
    assert wait(lambda: link.state() == 'unreachable')
    assert account.client is None


def test_a_port_where_nothing_answers_as_meshtastic_is_given_back(bench):
    account = Account()
    cable = bench.cable(Unit(answers=False))
    link = bench.link(account, handshake=.2, retry=(30,))
    link.configure(serial(cable))
    assert wait(lambda: link.state() == 'silent')
    assert link.status()['state'] == 'silent' and account.client is None
    Serial(cable.path).close()          # Another program may use the port while this one waits.
    requests = cable.unit.requests
    assert requests >= 1
    time.sleep(.3)
    assert cable.unit.requests == requests          # And nothing more is written to it until the next attempt.
    cable.unit.answers = True
    link.configure(serial(cable))                   # The same choice again: try now.
    assert wait(lambda: link.state() == 'ready')


def test_a_device_that_restarts_is_asked_again_and_one_that_hung_is_opened_again(bench):
    account = Account()
    cable = bench.cable()
    opened = []

    def opener(device):
        opened.append(Serial(device['path']))
        return opened[-1]
    link = bench.link(account, opener=opener, handshake=.3)
    link.configure(serial(cable))
    assert wait(lambda: link.state() == 'ready')
    cable.say(meshtastic.frame(_uint(8, 1)))        # The device says that it has restarted.
    assert wait(lambda: cable.unit.requests == 2 and link.state() == 'ready')
    assert len(opened) == 1 and account.attached == 1
    cable.unit.answers = False                      # It restarts once more and hangs.
    cable.say(meshtastic.frame(_uint(8, 1)))
    assert wait(lambda: link.state() == 'connecting')
    assert wait(lambda: len(opened) >= 2)           # The port is opened again, which is what resets such a board.
    assert wait(lambda: link.state() == 'silent')
    cable.unit.answers = True
    assert wait(lambda: link.state() == 'ready')


def test_why_a_device_cannot_be_opened_reaches_the_screen(bench):
    reasons = [Refused('denied', 'dialout'), Refused('busy'), Refused('missing'), RuntimeError('anything else')]
    link = bench.link(opener=lambda device: (_ for _ in ()).throw(reasons[0]), retry=(.02,))
    link.configure(dict(kind='serial', path='/dev/ttyACM0', channel=0))
    assert wait(lambda: link.status()['state'] == 'denied' and link.status()['group'] == 'dialout')
    for state in ('busy', 'missing', 'missing'):
        reasons.pop(0)
        assert wait(lambda: link.state() == state and link.status()['group'] is None)


def test_the_pauses_grow_for_one_device_and_start_again_for_another(bench):
    tried = []

    def opener(device):
        tried.append(device['path'])
        raise Refused('missing')
    link = bench.link(opener=opener, retry=(.02, 30))
    first, second = (dict(kind='serial', path='/dev/ttyACM%d' % number, channel=0) for number in (0, 1))
    link.configure(first)
    assert wait(lambda: len(tried) == 2)            # At once, after the short pause, and then the long one.
    time.sleep(.2)
    assert len(tried) == 2
    link.configure(first)                           # The person chooses the same device again: it is tried now.
    assert wait(lambda: len(tried) == 3)
    time.sleep(.2)
    assert len(tried) == 3
    link.configure(second)                          # Another device starts with the short pause.
    assert wait(lambda: tried[3:] == [second['path']] * 2)
    time.sleep(.2)
    assert len(tried) == 5


def test_another_choice_replaces_the_connection_and_closing_ends_it(bench):
    account = Account()
    first, second = bench.cable(), bench.station(Unit(node=0x5ec, name='Второй'))
    link = bench.link(account)
    link.configure(serial(first))
    assert wait(lambda: link.state() == 'ready')
    link.configure(network(second, channel=1))
    assert wait(lambda: link.status()['node'] == 0x5ec)
    assert first.unit.disconnects == 1 and account.channel == 1 and account.attached == 2
    Serial(first.path).close()                      # The first port is free again.
    thread = link._thread
    link.close()
    assert not thread.is_alive() and account.client is None and wait(lambda: second.unit.disconnects == 1)
    link.configure(serial(first))                   # Nothing starts after closing.
    assert link._thread is None and account.attached == 2


def test_an_account_that_is_closing_ends_the_link_without_a_retry(bench):
    account = Account()
    cable = bench.cable()
    link = bench.link(account)
    link.configure(serial(cable))
    assert wait(lambda: link.state() == 'ready')
    account.closed = True
    assert wait(lambda: link._thread is None)
    assert link.state() == 'off'
    requests = cable.unit.requests
    time.sleep(.2)
    assert cable.unit.requests == requests


def test_a_failed_write_or_a_frame_that_the_core_refuses_costs_one_connection_not_the_link(bench):
    account = Account()
    cable = bench.cable()
    opened = []

    class Flaky(Serial):
        def write(self, data, deadline):
            if len(opened) == 1 and account.client is not None and account.client.ready:
                raise OSError(errno.EIO, 'The device took nothing')
            super().write(data, deadline)

    def opener(device):
        opened.append(Flaky(device['path']))
        return opened[-1]
    link = bench.link(account, opener=opener)
    link.configure(serial(cable))
    assert wait(lambda: link.state() == 'ready')
    account.client.send(b'frame')                   # The core hands a frame over and the port fails.
    assert wait(lambda: len(opened) == 2 and link.state() == 'ready')
    assert cable.unit.packets == []
    account.fail_feed = True
    cable.say(meshtastic.frame(_uint(7, 1)))
    assert wait(lambda: len(opened) == 3 and link.state() == 'ready')
    account.client.send(b'frame')
    assert wait(lambda: len(cable.unit.packets) == 1)
