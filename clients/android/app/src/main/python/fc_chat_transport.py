"""The mailbox of the Android application on the second messenger core.

It shares the RNS runtime and the one-session rule of the control channel
(``fc_rns_transport``). The link to the node stays open between exchanges and
is given up the moment the control channel asks for the session. Every socket
to the node binds to the underlying network before it connects. The native
owner supplies an authenticated bootstrap, never arbitrary UI JSON.
"""
import ipaddress
import socket
import threading
import time

from messenger.v2.mailbox import Mailbox, MailboxError, SessionLock
import fc_rns_transport as transport

# The native carrier lets a channel live for the time it was asked with, thirty seconds at most.
CHANNEL = 30
MARGIN = 3
_replacing = threading.Lock()


def _shared():
    """The lock of the control channel, as one that an idle mailbox gives up. None while a session holds the plain one.

    ``fc_rns_transport`` is the accepted control channel and stays as it is. It reads its lock by
    name for every session, so the lock is replaced there once, while nobody holds it. The plain
    lock stays taken for good: a session that had just read it is refused once instead of running
    beside the mailbox.
    """
    with _replacing:
        current = transport._session_lock
        if isinstance(current, SessionLock):
            return current
        if not current.acquire(blocking=False):
            return None
        transport._session_lock = replacement = SessionLock()
        return replacement


class _Session:
    """What the mailbox takes for a link: the one session of the runtime, found at the moment of use."""

    @staticmethod
    def acquire(blocking=False, timeout=-1):
        lock = _shared()
        return lock is not None and lock.acquire(blocking, timeout)

    @staticmethod
    def release():
        transport._session_lock.release()

    @staticmethod
    def idle(give_way):
        transport._session_lock.idle(give_way)

    @staticmethod
    def locked():
        return transport._session_lock.locked()


class CarrierMailbox(Mailbox):
    """The node over the underlying network."""
    CONNECT = 5

    def __init__(self, core, host, port, node_public, callbacks, *, expires=None):
        self.host = ipaddress.ip_address(host)      # An address, never a name: no DNS through an accidental VPN resolver.
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('Invalid mailbox port')
        self.port, self.callbacks = port, callbacks
        self.closed = False
        super().__init__(core, node_public, runtime=transport._runtime, routes=self._routes(),
                         session_lock=_Session, expires=expires)

    def _routes(self):
        return [('DIRECT', self._direct)]

    def _order(self):
        # The underlying network goes first, as the owner decided. A route that failed is tried last for a minute.
        now = time.monotonic()
        recent = {name for name, at in self._failed.items() if now - at < 60}
        return sorted(self.routes, key=lambda route: route[0] in recent)

    def _direct(self, deadline, cancel):
        self._wait(lambda: True, deadline, cancel)
        sock = socket.socket(socket.AF_INET6 if self.host.version == 6 else socket.AF_INET, socket.SOCK_STREAM)
        try:
            if not self.callbacks.bindSocket(sock.fileno()):
                raise OSError('underlay_unavailable')
            sock.settimeout(min(self.CONNECT, max(.001, deadline - time.monotonic())))
            sock.connect((str(self.host), self.port))
            return sock
        except BaseException:
            sock.close()
            raise

    def exchange(self, **options):
        if self.closed:
            raise MailboxError('access_denied')
        return super().exchange(**options)

    def close(self):
        # The session stops its delivery worker before this call.
        self.closed = True
        return self.release()


class ServiceMailbox(CarrierMailbox):
    """The same node, through the native carrier as well: where the underlying network does not reach it."""
    CONNECT = 2

    def __init__(self, core, host, port, node_public, callbacks, expires):
        super().__init__(core, host, port, node_public, callbacks, expires=expires)

    def _routes(self):
        return [('DIRECT', self._direct), ('SERVICE_ONLY', self._service)]

    def _connect(self, name, connect, deadline, cancel):
        if name == 'SERVICE_ONLY':
            # A link over the carrier ends with its channel. It is told when, so that the end is no fault.
            self.lifetimes[name] = max(1, min(CHANNEL, deadline - time.monotonic()) - MARGIN)
        return super()._connect(name, connect, deadline, cancel)

    def _service(self, deadline, cancel):
        self._wait(lambda: True, deadline, cancel)
        # The carrier counts the life of a channel from this call, the opening included.
        descriptor = self.callbacks.openMailbox(max(1, int(min(CHANNEL, deadline - time.monotonic()) * 1000)))
        if descriptor < 0:
            raise OSError('carrier_unavailable')
        sock = socket.socket(fileno=descriptor)
        if cancel.is_set():
            sock.close()
            raise MailboxError('cancelled')
        return sock
