"""The Meshtastic device of one Linux account: a serial port or a network address, kept connected.

The second core speaks the device's protocol and decides what goes on the air
(``messenger.v2.radio``), and it opens nothing. This module owns the connection:
it opens the port or the address that the person chose, carries bytes both
ways, gives the core its tick once a second, and connects again when the device
was unplugged or stopped answering.

Nothing here needs more rights than the user has. A serial port is opened as
that user, so on most systems the user has to be in the group that owns the
port (``dialout``); the status names that group when the port refuses.
"""
import errno
import fcntl
import os
from pathlib import Path
import re
import select
import socket
import stat
import termios
import threading
import time

from messenger.v2.errors import LocalError

# The account's record of the person's choice, in the encrypted store.
SETTING = 'desktop-radio-v1'
# Where a Meshtastic device listens on a network.
TCP_PORT = 4403
# Seconds for a network device to accept the connection, and for any device to take what is written to it.
CONNECT_WAIT = 5
WRITE_WAIT = 3

_PATH = re.compile(r'/dev/[A-Za-z0-9._:+/-]{1,200}')
# A name or an IPv4 address; an IPv6 address, with the interface when it is a link-local one.
_HOST = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?|[0-9A-Fa-f:.]{2,45}(?:%[A-Za-z0-9._-]{1,15})?')
_PORT = re.compile(r'tty(?:ACM|USB)[0-9]{1,3}')
_NAME = re.compile(r'[A-Za-z0-9._:+-]{1,200}')
_GROUP = re.compile(r'[A-Za-z0-9._-]{1,32}')
# USB makers, as the official client sorts them. A board of the first two is very likely a
# Meshtastic device; the others make debug probes and analysers, which are never a radio.
LIKELY = frozenset((0x239a, 0x303a))
NEVER = frozenset((0x1366, 0x0483, 0x1915, 0x0925, 0x04b4))
MAX_PORTS = 16


def checked(device):
    """The person's choice in its one stored form: None, a serial port or a network address."""
    if device is None:
        return None
    if type(device) is not dict:
        raise LocalError('invalid_input')
    channel = device.get('channel', 0)
    # A device has eight channels; the first is the one that every device of a mesh shares.
    if type(channel) is not int or not 0 <= channel <= 7:
        raise LocalError('invalid_input')
    kind = device.get('kind')
    if kind == 'serial' and set(device) <= {'kind', 'path', 'channel'}:
        path = device.get('path')
        if type(path) is str and _PATH.fullmatch(path) and not {'', '.', '..'} & set(path.split('/')[1:]):
            return dict(kind='serial', path=path, channel=channel)
    elif kind == 'tcp' and set(device) <= {'kind', 'host', 'port', 'channel'}:
        host, port = device.get('host'), device.get('port', TCP_PORT)
        if type(host) is str and _HOST.fullmatch(host) and type(port) is int and 1 <= port <= 65535:
            return dict(kind='tcp', host=host, port=port, channel=channel)
    raise LocalError('invalid_input')


# Finding a device ----------------------------------------------------------------

def _usb(node):
    """(maker's USB id, what the device calls itself) for a serial port, as the system tells it."""
    try:
        place = os.path.realpath(node / 'device')
    except OSError:
        return None, ''
    # The port hangs one or two levels below the USB device that carries it.
    for _ in range(3):
        try:
            with open(os.path.join(place, 'idVendor'), 'rb') as source:
                vendor = int(source.read(16).strip(), 16)
        except (OSError, ValueError):
            place = os.path.dirname(place)
            continue
        try:
            with open(os.path.join(place, 'product'), 'rb') as source:
                text = source.read(256).decode('utf-8', 'replace')
        except OSError:
            text = ''
        # The text comes from the device: only what can be printed, and not much of it.
        return vendor, ''.join(char for char in text if char.isprintable()).strip()[:60]
    return None, ''


def ports(root='/'):
    """Serial ports that may be a Meshtastic device, the likeliest first: ``[dict(path, port, name)]``.

    ``path`` is what to open: the name that the system keeps for this device whichever port it
    lands on, when there is one. ``port`` and ``name`` are for showing.
    """
    devices, system = Path(root, 'dev'), Path(root, 'sys/class/tty')
    found = {}
    try:
        names = sorted(os.listdir(devices))
    except OSError:
        names = []
    for name in names:
        if not _PORT.fullmatch(name):
            continue
        vendor, text = _usb(system / name)
        if vendor in NEVER:
            continue
        found[name] = dict(path=str(devices / name), port=name, name=text, likely=vendor in LIKELY)
    stable = devices / 'serial/by-id'
    try:
        links = sorted(os.listdir(stable))
    except OSError:
        links = []
    for link in links:
        if _NAME.fullmatch(link):
            try:
                target = Path(os.path.realpath(stable / link))
            except OSError:
                continue
            if target.parent == devices and target.name in found:
                found[target.name]['path'] = str(stable / link)
    ordered = sorted(found.values(), key=lambda item: (not item['likely'], item['port']))
    return [dict(path=item['path'], port=item['port'], name=item['name']) for item in ordered[:MAX_PORTS]]


# Connections -----------------------------------------------------------------------

class Refused(Exception):
    """The device cannot be used now. ``code`` is one word for the screen; ``group`` owns a port that refused."""

    def __init__(self, code, group=None):
        super().__init__(code)
        self.code, self.group = code, group


def _group(path):
    try:
        import grp
        name = grp.getgrgid(os.stat(path).st_gid).gr_name
    except (ImportError, KeyError, OSError):
        return None
    return name if _GROUP.fullmatch(name) else None


def _wait_writable(descriptor, deadline):
    if not select.select([], [descriptor], [], max(0, deadline - time.monotonic()))[1]:
        raise OSError(errno.ETIMEDOUT, 'Device does not take data')


class Serial:
    """A serial port as a Meshtastic device expects it: 115200, eight bits, no flow control."""

    def __init__(self, path):
        try:
            self.descriptor = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError as failure:
            if failure.errno in (errno.EACCES, errno.EPERM):
                raise Refused('denied', _group(path)) from None
            raise Refused('busy' if failure.errno == errno.EBUSY else 'missing') from None
        try:
            if not stat.S_ISCHR(os.fstat(self.descriptor).st_mode):
                raise Refused('missing')
            try:
                # One program at a time: the official client takes the same lock.
                fcntl.flock(self.descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise Refused('busy') from None
            try:
                state = termios.tcgetattr(self.descriptor)
                state[0] = state[1] = state[3] = 0
                # Without HUPCL the control lines stay as they are when the port closes, so a board that
                # restarts on their change does not restart every time the application connects.
                state[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
                state[4] = state[5] = termios.B115200
                state[6][termios.VMIN], state[6][termios.VTIME] = 1, 0
                termios.tcsetattr(self.descriptor, termios.TCSANOW, state)
                termios.tcflush(self.descriptor, termios.TCIOFLUSH)
            except (termios.error, OSError):
                raise Refused('missing') from None      # Not a serial port, or it left meanwhile.
        except BaseException:
            os.close(self.descriptor)
            raise

    def fileno(self):
        return self.descriptor

    def read(self):
        """Bytes that arrived, None when there are none now. The end of the connection raises OSError."""
        try:
            data = os.read(self.descriptor, 4096)
        except BlockingIOError:
            return None
        if not data:
            raise OSError(errno.EIO, 'Device is gone')
        return data

    def write(self, data, deadline):
        view = memoryview(data)
        while view:
            try:
                view = view[os.write(self.descriptor, view):]
            except BlockingIOError:
                _wait_writable(self.descriptor, deadline)

    def close(self):
        try:
            os.close(self.descriptor)
        except OSError:
            pass


class Network:
    """A device on the network. Its client API there is neither encrypted nor asks who connects;
    what this application sends through it is sealed for the contact before it gets here."""

    def __init__(self, host, port):
        try:
            self.link = socket.create_connection((host, port), timeout=CONNECT_WAIT)
        except (OSError, UnicodeError):
            raise Refused('unreachable') from None
        try:
            self.link.setblocking(False)
            self.link.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.link.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            # A device that lost power says nothing: notice it within a minute, not within a quarter of an hour.
            for option, value in (('TCP_KEEPIDLE', 30), ('TCP_KEEPINTVL', 10), ('TCP_KEEPCNT', 3),
                                  ('TCP_USER_TIMEOUT', 30000)):
                if hasattr(socket, option):
                    self.link.setsockopt(socket.IPPROTO_TCP, getattr(socket, option), value)
        except OSError:
            self.link.close()
            raise Refused('unreachable') from None

    def fileno(self):
        return self.link.fileno()

    def read(self):
        try:
            data = self.link.recv(4096)
        except BlockingIOError:
            return None
        if not data:
            raise OSError(errno.ECONNRESET, 'Device closed the connection')
        return data

    def write(self, data, deadline):
        view = memoryview(data)
        while view:
            try:
                view = view[self.link.send(view):]
            except BlockingIOError:
                _wait_writable(self.link.fileno(), deadline)

    def close(self):
        try:
            self.link.close()
        except OSError:
            pass


def connect(device):
    return Serial(device['path']) if device['kind'] == 'serial' else Network(device['host'], device['port'])


# The link ----------------------------------------------------------------------------

class RadioLink:
    """Keeps the device that the person chose connected to one open account.

    There is one thread, started with the first device and ended by ``close`` or by the choice of
    no device. It opens the device, attaches it to the core, and from then on reads it and gives
    the core its tick. When the connection ends it detaches the device and tries again, after a
    pause that grows to a minute.

    ``state()`` is one word: ``off``; ``connecting``; ``ready``; ``denied`` (the user may not open
    the port), ``busy`` (another program holds it), ``missing`` (no such port now), ``unreachable``
    (the address does not answer), ``silent`` (something is there and does not answer as Meshtastic).
    """
    RETRY = (2, 5, 15, 30, 60)      # Seconds before the next attempt; the last one from then on.
    HANDSHAKE = 45                  # Seconds for a device to answer as Meshtastic before the port is given back.
    CLOSE_WAIT = 3                  # Seconds for the thread to leave; one that is still connecting finds the account closed.

    def __init__(self, local, *, opener=connect, retry=RETRY, handshake=HANDSHAKE, tick=1):
        """``local`` is the open account (``messenger.v2.local.LocalChat``); ``opener(device)`` returns the
        connection. ``tick`` is the core's second, shorter only where a test has no time to wait."""
        self.local, self.opener, self.retry, self.handshake, self.tick = local, opener, tuple(retry), handshake, tick
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._device = None
        self._choice = 0            # Counts the choices, so that the thread notices a new one.
        self._state, self._group = 'off', None
        self._thread = None
        self._closed = False

    def configure(self, device):
        """The person's choice as ``checked`` returns it. A connection to another device is replaced;
        the same choice again makes a waiting link try now."""
        with self._lock:
            if self._closed:
                return
            if device != self._device:
                self._device = device
                self._choice += 1
                self._state, self._group = ('off' if device is None else 'connecting'), None
            if device is not None and self._thread is None:
                self._thread = threading.Thread(target=self._run, name='fc-chat-radio', daemon=True)
                self._thread.start()
        self._wake.set()

    def close(self):
        with self._lock:
            self._closed = True
            thread = self._thread
        self._wake.set()
        if thread is not None and thread is not threading.current_thread():
            thread.join(self.CLOSE_WAIT)

    def state(self):
        with self._lock:
            state = self._state
        if state == 'ready' and not self._radio().get('ready'):
            return 'connecting'     # The device restarted and is being asked again.
        return state

    def status(self):
        """For the screen: the choice, the state, and what the device said of itself."""
        with self._lock:
            result = dict(device=self._device, state=self._state, group=self._group,
                          node=None, name=None, transmits=None, heard=None)
        if result['state'] == 'ready':
            radio = self._radio()
            if radio.get('ready'):
                result.update({name: radio[name] for name in ('node', 'name', 'transmits', 'heard')})
                if type(result['name']) is str:
                    # The device names itself: only what can be printed, and no more than a name takes.
                    result['name'] = ''.join(char for char in result['name'] if char.isprintable()).strip()[:40]
            else:
                result['state'] = 'connecting'
        return result

    def _radio(self):
        try:
            return self.local.radio_status()
        except LocalError:
            return {}

    def _set(self, choice, state, group=None):
        with self._lock:
            if choice == self._choice and not self._closed:
                self._state, self._group = state, group

    def _run(self):
        failures, tried = 0, None
        while True:
            with self._lock:
                if self._closed or self._device is None:
                    self._thread = None
                    return
                device, choice = self._device, self._choice
                self._wake.clear()
            if choice != tried:
                failures, tried = 0, choice     # Another device starts with the short pauses.
            outcome = None
            try:
                transport = self.opener(device)
            except Refused as failure:
                self._set(choice, failure.code, failure.group)
            except Exception:
                self._set(choice, 'missing')
            else:
                self._set(choice, 'connecting')
                try:
                    outcome = self._serve(transport, device, choice)
                except LocalError:
                    # The account is closing: there is nothing to attach a device to.
                    with self._lock:
                        self._thread = None
                        self._state = 'off'
                    return
                except Exception:
                    outcome = 'dropped'     # Whatever went wrong with this connection, the next one starts clean.
                finally:
                    transport.close()
                if outcome == 'changed':
                    continue
                if outcome == 'lost':
                    self._set(choice, 'connecting')
                elif outcome == 'dropped':
                    self._set(choice, 'missing' if device['kind'] == 'serial' else 'unreachable')
                else:
                    self._set(choice, 'silent')
            if outcome == 'lost':
                failures = 0                    # It worked until now: it is tried again soon.
            pause = self.retry[min(failures, len(self.retry) - 1)]
            failures += 1
            self._wake.wait(pause)

    def _serve(self, transport, device, choice):
        """Carries the bytes until the connection ends. Returns how it ended: ``changed`` (another
        choice, or closing), ``lost`` (after the device had answered), ``dropped`` (before it did)
        or ``silent`` (it never answered as Meshtastic)."""
        broken = threading.Event()
        gate = threading.Lock()

        def write(data):
            # The core calls this from any of its threads and expects no exception. A device that
            # does not take the bytes is noticed here; the thread of this link then connects again.
            with gate:
                if not broken.is_set():
                    try:
                        transport.write(data, time.monotonic() + WRITE_WAIT)
                    except Exception:
                        broken.set()

        self.local.attach_radio(write, stream=True, channel=device['channel'])
        try:
            silent = time.monotonic()       # Since when the device has not answered; None while it does.
            tick, ready = silent + self.tick, False
            while True:
                with self._lock:
                    if self._closed or self._choice != choice:
                        return 'changed'
                if broken.is_set():
                    return 'lost' if ready else 'dropped'
                now = time.monotonic()
                if now >= tick:
                    tick = now + self.tick
                    self.local.radio_tick()
                try:
                    readable = select.select([transport.fileno()], [], [], max(0, min(self.tick, tick - now)))[0]
                    data = transport.read() if readable else None
                except (OSError, ValueError):
                    return 'lost' if ready else 'dropped'
                if data:
                    self.local.radio_feed(data)
                if self.local.radio_status().get('ready'):
                    silent = None
                    if not ready:
                        ready = True
                        self._set(choice, 'ready')
                elif silent is None:
                    silent = now            # The device restarted: the core asks it again.
                elif now - silent >= self.handshake:
                    # Nothing here answers as Meshtastic, or the device hung: the port is given back, and
                    # opening it again is what brings a hung board round.
                    return 'lost' if ready else 'silent'
        finally:
            try:
                self.local.detach_radio()       # Tells the device that the application leaves.
            except Exception:
                pass
            with gate:
                broken.set()    # Whoever still holds this writer writes nothing once the connection is closed.
