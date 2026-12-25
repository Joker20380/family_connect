"""The application's mailbox on the second messenger core, over the routes of this computer.

``chat_transport`` beside it is the same for the first core and stays for the support worker of
the server. ``initialize`` is the same code in both: one process loads only one of the two.
"""
import importlib
import ipaddress
import os
from pathlib import Path
import signal
import socket
import stat
import threading
import time

import RNS

from messenger.v2.mailbox import Mailbox, MailboxError, SessionLock

_runtime_lock = threading.Lock()
_session_lock = SessionLock()
_runtime = None
# The system component keeps one channel for thirty seconds at most. A link over it lives a little
# less; while the messenger is on screen the delivery worker makes the next one by itself.
CHANNEL = 30
LINK = 27


class _ApplicationSignals:
    SIGINT = signal.SIGINT
    SIGTERM = signal.SIGTERM

    @staticmethod
    def signal(*args):
        return None


def initialize(directory):
    global _runtime
    with _runtime_lock:
        if _runtime is not None:
            return _runtime
        if RNS.Reticulum.get_instance() is not None:
            raise ValueError('runtime_already_owned')
        root = Path(directory)
        root.mkdir(mode=0o700, exist_ok=True)
        info = root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError('unsafe_runtime')
        descriptor = os.open(root / 'config', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(descriptor, 'w') as target:
            info = os.fstat(target.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
                raise ValueError('unsafe_runtime')
            target.truncate(0)
            target.write('[reticulum]\nshare_instance = No\nenable_transport = No\n'
                         '[logging]\nloglevel = -1\n[interfaces]\n')
        module = importlib.import_module('RNS.Reticulum')
        original = module.signal
        try:
            module.signal = _ApplicationSignals
            _runtime = RNS.Reticulum(configdir=str(root), loglevel=-1)
        finally:
            module.signal = original
        return _runtime


class SystemMailbox(Mailbox):
    ROUTES = ('SYSTEM',)

    def __init__(self, core, node, runtime, *, _routes=None, _lifetimes=None):
        self.host = str(ipaddress.IPv4Address(node['host']))
        self.port, expires = node['port'], node['expires_at']
        if (type(self.port) is not int or not 1 <= self.port <= 65535 or
                type(expires) is not int or not time.time() < expires <= time.time() + 120):
            raise ValueError('invalid_node')
        self.closed = False
        super().__init__(core, bytes.fromhex(node['public_key']), runtime=runtime,
                         routes=_routes or [('SYSTEM', self._system)], session_lock=_session_lock,
                         lifetimes=_lifetimes, expires=expires)

    def _order(self):
        # The order of the routes is a decision of the owner, not of what happened to work last.
        return list(self.routes)

    def _system(self, deadline, cancel):
        self._wait(lambda: True, deadline, cancel)
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            connection.settimeout(min(2, max(.001, deadline - time.monotonic())))
            connection.connect((self.host, self.port))
            self._wait(lambda: True, deadline, cancel)
            return connection
        except BaseException:
            connection.close()
            raise

    def exchange(self, **options):
        if self.closed:
            raise MailboxError('access_denied')
        return super().exchange(**options)

    def close(self):
        self.closed = True
        return self.release()


class _DirectDeadline(Exception):
    pass


class _Opening:
    """The cancellation that the system component watches while it opens a channel.

    It reads as set once the caller cancels or the time allowed for opening is over.
    """

    def __init__(self, cancel, deadline):
        self.cancel, self.deadline = cancel, deadline

    def late(self):
        return time.monotonic() >= self.deadline

    def is_set(self):
        return self.cancel.is_set() or self.late()


def _channel(opener, deadline, cancel, *, deadline_ends_exchange):
    """One channel from the system component, with its refusals as the codes of the mailbox.

    The component lets a channel live for the time that is left until the deadline it was asked
    with. So it is asked with the time a channel may live, and the time to open one is kept here.
    """
    from .chat_bridge_protocol import BridgeError
    opening = _Opening(cancel, deadline)
    try:
        return opener(time.monotonic() + CHANNEL, opening)
    except BridgeError as error:
        code = error.code
        if code == 'CANCELLED' and not cancel.is_set() and opening.late():
            code = 'DEADLINE'
        if code in ('DENIED', 'CONFLICT', 'INVALID_RESPONSE'):
            raise MailboxError('access_denied') from None
        if code == 'CANCELLED':
            raise MailboxError('cancelled') from None
        if code == 'DEADLINE' and deadline_ends_exchange:
            raise _DirectDeadline() from None
        raise MailboxError('unavailable') from None


class ExistingExitMailbox(SystemMailbox):
    ROUTES = ('SYSTEM', 'EXISTING_EXIT')

    def __init__(self, core, node, runtime, bridge):
        self.bridge = bridge
        super().__init__(core, node, runtime,
                         _routes=[('SYSTEM', self._system), ('EXISTING_EXIT', self._existing)],
                         _lifetimes={'EXISTING_EXIT': LINK})

    def _existing(self, deadline, cancel):
        return _channel(self.bridge.open_mailbox, deadline, cancel, deadline_ends_exchange=False)


class ProtectedMailbox(ExistingExitMailbox):
    ROUTES = ('DIRECT', 'EXISTING_EXIT', 'SERVICE_ONLY')

    def __init__(self, core, node, runtime, direct, bridge, *, registration_route='DIRECT'):
        if registration_route not in self.ROUTES:
            raise ValueError('invalid_registration_route')
        self.direct, self.bridge = direct, bridge
        routes = (('EXISTING_EXIT', self._existing),)
        if hasattr(bridge, 'open_service_mailbox'):
            routes = (*routes, ('SERVICE_ONLY', self._service))
        if registration_route == 'DIRECT':
            routes = (('DIRECT', self._direct), *routes)
        SystemMailbox.__init__(self, core, node, runtime, _routes=routes,
                               _lifetimes={name: LINK for name in self.ROUTES})

    def _existing(self, deadline, cancel):
        return _channel(self.bridge.open_mailbox, deadline, cancel, deadline_ends_exchange=True)

    def _service(self, deadline, cancel):
        return _channel(self.bridge.open_service_mailbox, deadline, cancel, deadline_ends_exchange=True)

    def _direct(self, deadline, cancel):
        return _channel(self.direct.open_mailbox, deadline, cancel, deadline_ends_exchange=True)

    def exchange(self, **options):
        try:
            return super().exchange(**options)
        except _DirectDeadline:
            raise MailboxError('timeout') from None
