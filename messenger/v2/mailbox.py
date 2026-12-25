"""The mailbox carrier of the v2 core: one authenticated link to the node, kept between exchanges.

The first core opened a socket, asked for a path, built a link and identified
itself for every exchange, and then closed it all. Here that happens once: the
link stays, a message leaves in one round trip, and a node with format 2 says
over the open link that mail arrived, so nothing is polled.

The node protocol is the one the first core speaks: an authenticated request to
store one ciphertext, and the mailbox request. Format 2 of the mailbox request
(see ``messenger/relay.py``) is tried first. A node that answers it with the
access error and then serves the first format is a format 1 node for an hour.

A message is deleted from the node only after the store committed it. A message
that this device cannot accept stays on the node and is stepped over, so it
neither blocks newer mail nor is downloaded again and again.
"""
from dataclasses import dataclass
import socket
import ssl
import threading
import time

import RNS

from . import lform, model

PUT_PATH = '/family_connect/chat/v1/put'
GET_PATH = '/get'
NO_ACCESS = 0xf1
FORMAT, WATCH, HINT = 2, 1, b'\x01'
MAX_BLOB = model.MAX_PACKED + 256
MAX_RESPONSE = 200000
ROUTE_FAILURES = frozenset(('unavailable', 'link_failed', 'timeout', 'request_failed'))


class MailboxError(Exception):
    """Stable codes, the same as the first core's."""


@dataclass(frozen=True)
class ExchangeResult:
    stored: int
    duplicates: int
    rejected: int
    relayed: int
    outbox_pending: int
    more_incoming: bool
    throttled: bool
    watching: bool
    route: object

    @property
    def more(self):
        return self.outbox_pending > 0 or self.more_incoming

    @property
    def progress(self):
        return self.stored + self.duplicates + self.relayed > 0


class SessionLock:
    """The one-session rule of a shared RNS runtime, with a holder that gives way.

    A drop-in for the plain lock that a control channel and the mailbox share.
    The mailbox keeps its link open between exchanges; while it is idle it
    leaves a callback here, and whoever else asks for the lock gets it once
    that callback closed the link. A mailbox in the middle of an exchange does
    not give way, exactly as before.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._state = threading.Lock()
        self._give_way = None

    def acquire(self, blocking=False, timeout=-1):
        if self._lock.acquire(blocking=False):
            return True
        with self._state:
            give_way = self._give_way
        if give_way is not None:
            give_way()
            if self._lock.acquire(blocking=False):
                return True
        return self._lock.acquire(True, timeout) if blocking else False

    def release(self):
        with self._state:
            self._give_way = None
        self._lock.release()

    def idle(self, give_way):
        """The holder does not use the session now; ``give_way()`` closes it and releases this lock."""
        with self._state:
            self._give_way = give_way

    def locked(self):
        return self._lock.locked()


class _Session:
    def __init__(self, route):
        self.route = route
        self.link = self.interface = self.reader = self.sock = None
        self.locked = False
        self.dead = threading.Event()
        self.ends = None        # Monotonic end of life of this session, None without a limit.
        self.probe = False      # The next request of one packet tells whether a kept link still works.
        self.watching = False


class Mailbox:
    BUDGET = 192        # Kilobytes of mail in one answer, the node's maximum.
    ROUNDS = 8          # Mailbox requests in one exchange.
    PUBLISH = 8         # Messages relayed in one exchange.
    SMALL = 384         # A ciphertext up to this size travels in one packet.
    SIGN = 3.0          # Seconds in which a request of one packet shows the first sign of an answer.
    SPARE = 2.0         # A further route is started only while this much of the exchange is left.
    ASK = 1.5           # Seconds after which the way to the node is asked for once more.
    ANSWER = .5         # It is asked for again only while this much is left for the answer.

    def __init__(self, core, node_public, *, runtime=None, routes=None, session_lock=None, lifetimes=None,
                 expires=None):
        """``routes`` is an ordered list of ``(name, connect)``; ``connect(deadline, cancel)`` returns a
        connected socket to the node. Without routes the node is reached over the interfaces that the
        RNS runtime already has. ``lifetimes`` maps a route name to the seconds its socket may live,
        counted from the call of ``connect``: a route that hands out channels for a fixed time starts
        its clock there. ``expires`` is the wall-clock end of the node lease and may be moved by the
        owner at any time. ``on_drop(planned)`` is told whether a kept link ended because its time
        was up or by itself.
        """
        self.core = core
        self.node = lform.identity(node_public)
        self.routes = tuple(routes or ())
        if self.routes and (runtime is None or any(not callable(connect) for _, connect in self.routes)
                            or len({name for name, _ in self.routes}) != len(self.routes)):
            raise ValueError('Invalid chat routes')
        self.runtime, self.session_lock = runtime, session_lock
        self.lifetimes = dict(lifetimes or {})
        self.expires = expires
        self.on_hint = self.on_drop = None
        self.route = None
        self.attempted = []
        self._busy = threading.Lock()
        self._session = None
        self._running = None            # The session of the exchange in progress: it is connected too.
        self._destination = None
        self._format = None             # None: not known yet; 1 or 2 once the node answered.
        self._format_at = 0
        self._haves = []                # Stored here, not yet deleted there.
        self._left = []                 # Format 2: ids examined and left on the node, newest last.
        self._rejected = {}             # The same for a node of the first format.
        self._left_at = time.monotonic()
        self._preferred = None
        self._failed = {}
        self._receive_wanted = True
        self._hinted_only = False

    # Small helpers -----------------------------------------------------------

    @staticmethod
    def _wait(predicate, deadline, cancel, event=None):
        while True:
            if cancel.is_set():
                raise MailboxError('cancelled')
            remaining = deadline - time.monotonic()
            if predicate():
                return
            if remaining <= 0:
                raise MailboxError('timeout')
            (event or cancel).wait(min(.05, remaining))

    @staticmethod
    def _proceed(deadline, cancel):
        """Between two steps: an exchange that was cancelled or has used up its time goes no further.

        Without a deadline only a cancellation stops the step.
        """
        if cancel.is_set():
            raise MailboxError('cancelled')
        if deadline is not None and time.monotonic() >= deadline:
            raise MailboxError('timeout')

    def _alive(self, session, margin=0):
        return (session.link is not None and session.link.status == RNS.Link.ACTIVE and not session.dead.is_set()
                and (session.ends is None or time.monotonic() + margin < session.ends)
                and (self.expires is None or time.time() + margin < self.expires))

    @property
    def connected(self):
        session = self._session or self._running
        return session is not None and self._alive(session)

    @property
    def watching(self):
        session = self._session or self._running
        return session is not None and session.watching and self._alive(session)

    def reset(self):
        """Look again at mail that was left on the node, and at routes that failed.

        Call it after a contact was added, history was freed or the network changed.
        """
        self._left = []
        self._rejected = {}
        self._left_at = time.monotonic()
        self._failed = {}
        self._preferred = None

    # Session -----------------------------------------------------------------

    def _order(self):
        """The route that worked last goes first; one that failed in the last minute goes last."""
        now = time.monotonic()
        recent = {name for name, at in self._failed.items() if now - at < 60}
        routes = list(self.routes) or [(None, None)]
        return sorted(routes, key=lambda route: (route[0] in recent, route[0] != self._preferred))

    def _connect(self, name, connect, deadline, cancel):
        session = _Session(name)
        try:
            self._proceed(deadline, cancel)
            if self._destination is None:
                self._destination = RNS.Destination(self.node, RNS.Destination.OUT, RNS.Destination.SINGLE,
                                                    'lxmf', 'propagation')
            destination = self._destination
            if connect is not None:
                # The lock first: while another session owns the runtime, nothing is sent at all.
                if self.session_lock is not None:
                    if not self.session_lock.acquire(blocking=False):
                        raise MailboxError('busy')
                    session.locked = True
                lifetime = self.lifetimes.get(name)
                session.ends = None if lifetime is None else time.monotonic() + lifetime
                try:
                    session.sock = connect(deadline, cancel)
                except ssl.SSLError:
                    raise MailboxError('access_denied') from None
                except OSError:
                    raise MailboxError('unavailable') from None
                self._proceed(deadline, cancel)
                sock = session.sock
                try:
                    sock.settimeout(None)
                    if sock.family == socket.AF_UNIX:
                        from RNS.Interfaces.LocalInterface import LocalClientInterface
                        interface = LocalClientInterface(RNS.Transport, 'fc-chat-service', connected_socket=sock)
                        interface.epoll_backend = False
                        interface.pause_on_client_sleep = False
                    else:
                        from RNS.Interfaces.TCPInterface import TCPClientInterface
                        # A connected socket is not an initiator: RNS never reconnects it by itself.
                        interface = TCPClientInterface(RNS.Transport, {'name': 'fc-chat-route'}, connected_socket=sock)
                        interface.target_ip, interface.target_port = sock.getpeername()[:2]
                except OSError:
                    # The endpoint took the connection and dropped it at once, as a node does that is going away:
                    # the socket is no longer connected when it is asked about. The route failed, nothing more.
                    raise MailboxError('unavailable') from None
                interface.OUT = interface.online = True
                self.runtime._add_interface(interface)
                session.interface = interface
                session.reader = threading.Thread(target=self._read, args=(session,), name='chat-route', daemon=True)
                session.reader.start()
                # A path learned over an earlier socket points at an interface that is gone.
                with RNS.Transport.path_table_lock:
                    RNS.Transport.path_table.pop(destination.hash, None)
            asked = None
            while not RNS.Transport.has_path(destination.hash):
                if session.dead.is_set():
                    raise MailboxError('link_failed')
                # An endpoint that takes the connection and then says nothing costs this route's share, no more.
                self._proceed(deadline, cancel)
                now = time.monotonic()
                if asked is None or (now - asked >= self.ASK
                                     and (deadline is None or deadline - now >= self.ANSWER)):
                    # Asked again now and then: the first request may leave before the interface is up. Not at the
                    # end of the time: nobody could use the answer, and a node that gets to a request when its
                    # sender has hung up leaves it unanswered, which RNS 1.5.1 holds against every client for 45 s.
                    RNS.Transport.request_path(destination.hash)
                    asked = now
                cancel.wait(.02)
            ready = threading.Event()
            session.link = link = RNS.Link(destination, established_callback=lambda _: ready.set(),
                                           closed_callback=lambda _: self._dropped(session))
            self._wait(lambda: ready.is_set() or link.status == RNS.Link.CLOSED or session.dead.is_set(),
                       deadline, cancel, ready)
            if not ready.is_set() or link.status != RNS.Link.ACTIVE:
                raise MailboxError('link_failed')
            link.set_packet_callback(lambda data, packet: self._packet(session, data))
            link.identify(self.core.identity)
            return session
        except BaseException:
            self._close(session)
            raise

    def _read(self, session):
        try:
            session.interface.read_loop()
        except Exception:
            pass
        finally:
            session.dead.set()
            self._dropped(session)

    def _packet(self, session, data):
        if data == HINT and session.link is not None:
            callback = self.on_hint
            if callback is not None:
                callback()

    def _dropped(self, session):
        """The link or its socket ended by itself. An exchange in progress notices on its own."""
        session.dead.set()
        if not self._busy.acquire(blocking=False):
            return
        try:
            kept = self._session is session
            if kept:
                self._session = None
                self._close(session)
        finally:
            self._busy.release()
        if kept:
            callback = self.on_drop
            if callback is not None:
                # A route with a fixed channel time ends every link like this: expected, not a fault.
                callback(session.ends is not None and time.monotonic() >= session.ends - 3)

    def _close(self, session):
        link, interface, sock, reader = session.link, session.interface, session.sock, session.reader
        session.link = session.interface = session.sock = session.reader = None
        session.dead.set()
        try:
            if link is not None and link.status != RNS.Link.CLOSED:
                link.teardown()
        except Exception:
            pass
        finally:
            try:
                if interface is not None:
                    interface.detach()
                    RNS.Transport.remove_interface(interface)
                elif sock is not None:
                    sock.close()
                if reader is not None and reader is not threading.current_thread():
                    reader.join(1)
            except Exception:
                pass
            finally:
                if session.locked:
                    session.locked = False
                    self.session_lock.release()

    def _give_way(self):
        if not self._busy.acquire(blocking=False):
            return
        try:
            session, self._session = self._session, None
            if session is not None:
                self._close(session)
        finally:
            self._busy.release()
        callback = self.on_drop
        if session is not None and callback is not None:
            callback(False)     # The owner connects again once the other session is over.

    def release(self, timeout=5):
        """Closes the kept link. False when an exchange is still running after ``timeout`` seconds."""
        if not self._busy.acquire(timeout=timeout):
            return False
        try:
            session, self._session = self._session, None
            if session is not None:
                self._close(session)
            return True
        finally:
            self._busy.release()

    close = release

    # Requests ----------------------------------------------------------------

    def _request(self, session, data, deadline, cancel, *, path=GET_PATH, small=True):
        """One request and its answer. ``small`` says that the request fits one packet on any link.

        A request that left in one packet has a short time for the first sign of an answer. Half
        of that time in, it is asked once more: RNS drops an answer that arrives before the request
        is registered, an answer of one packet is not sent twice, and every request of the mailbox
        may be repeated. An answer that has begun may take what is left of the exchange, however
        large it is. Without any sign, a kept link is taken for dead, so that a link that went
        silent does not cost the whole exchange; a link that was just made waits on, as the node
        may be slow.
        """
        self._proceed(deadline, cancel)
        link = session.link
        if link is None or link.status != RNS.Link.ACTIVE:
            raise MailboxError('link_failed')
        done, begun = threading.Event(), threading.Event()
        response = []
        asked = []

        def received(receipt):
            response.append(receipt.response)
            done.set()

        def failed(receipt):
            if asked and receipt is asked[-1]:      # The end of an earlier asking is not the end of a later one.
                done.set()

        def ask():
            receipt = link.request(path, data=data, response_callback=received, failed_callback=failed,
                                   progress_callback=lambda _: begun.set(),
                                   timeout=max(.001, deadline - time.monotonic()), max_response_size=MAX_RESPONSE)
            if receipt is None or receipt is False:
                raise MailboxError('request_failed')
            asked.append(receipt)

        def ended():
            return done.is_set() or link.status == RNS.Link.CLOSED or session.dead.is_set()

        def sign(limit):
            """True once an answer shows itself or the request ended, False when ``limit`` came first."""
            try:
                self._wait(lambda: begun.is_set() or ended(), min(limit, deadline), cancel, done)
                return True
            except MailboxError as error:
                if str(error) != 'timeout' or limit >= deadline:
                    raise
                return False

        ask()
        # RNS knows whether the request left in one packet: on a link with a large MTU far more fits than
        # the caller counts on. Where RNS does not say, the caller's estimate stands.
        if small or getattr(asked[0], 'packet_receipt', None) is not None:
            started = time.monotonic()
            window = max(self.SIGN, 12 * (link.rtt or .25))
            if not sign(started + window / 2):
                ask()
                if not sign(started + window) and session.probe:
                    raise MailboxError('request_failed')
        self._wait(ended, deadline, cancel, done)
        if not response:
            raise MailboxError('request_failed')
        session.probe = False
        return response[0]

    def exchange(self, *, timeout=12, cancel=None, keep=False, receive=True, hinted_only=False):
        """Relays what is pending and takes what is waiting. ``keep`` leaves the link open afterwards.

        ``hinted_only`` narrows ``keep`` to a link over which the node hints at new mail: a link
        without hints would only wait for the next check of the mailbox.
        ``receive=False`` is for an exchange that only has something to send: the
        mailbox is then not asked, provided that the node hints on this link.
        Partial progress is committed to the store even if a later step fails.
        """
        if (type(timeout) not in (int, float) or not 0 < timeout <= 30 or type(keep) is not bool
                or type(hinted_only) is not bool):
            raise ValueError('Mailbox timeout must be within (0,30] seconds')
        self._receive_wanted = bool(receive)
        self._hinted_only = hinted_only
        cancel = cancel if cancel is not None else threading.Event()
        if not self._busy.acquire(blocking=False):
            raise MailboxError('busy')
        try:
            session = self._running = self._session     # Never out of sight of ``connected``.
            self._session = None
            if self.expires is not None and time.time() >= self.expires:
                if session is not None:
                    self._close(session)
                raise MailboxError('access_denied')
            if self.expires is not None:
                timeout = min(timeout, self.expires - time.time())
            deadline = time.monotonic() + timeout
            failure = None
            self.attempted = []
            if session is not None:
                if self._alive(session, margin=2):
                    session.probe = True
                    try:
                        return self._run(session, deadline, cancel, keep)
                    except MailboxError as error:
                        if str(error) not in ROUTE_FAILURES:
                            raise
                        failure = error
                else:
                    self._close(session)
            routes = self._order()
            for index, (name, connect) in enumerate(routes):
                self._proceed(None, cancel)
                left = deadline - time.monotonic()
                if left <= (self.SPARE if failure is not None else 0):
                    # No time for one more route: it is neither tried nor counted as failed.
                    raise failure if failure is not None else MailboxError('timeout')
                self.attempted.append(name)
                share = left / (len(routes) - index)
                try:
                    session = self._running = self._connect(name, connect, time.monotonic() + share, cancel)
                    return self._run(session, deadline, cancel, keep)
                except MailboxError as error:
                    if str(error) not in ROUTE_FAILURES:
                        raise
                    self._failed[name] = time.monotonic()
                    failure = error
            raise failure if len(routes) == 1 and failure is not None else MailboxError('unavailable')
        finally:
            self._running = None
            self._busy.release()

    def _run(self, session, deadline, cancel, keep):
        try:
            result = self._transfer(session, deadline, cancel, keep)
        except BaseException:
            self._close(session)
            raise
        self.route = self._preferred = session.route
        self._failed.pop(session.route, None)
        if keep and self._alive(session) and (session.watching or not self._hinted_only):
            self._session = session
            if session.locked and hasattr(self.session_lock, 'idle'):
                self.session_lock.idle(self._give_way)
        else:
            self._close(session)
            result = ExchangeResult(**{**result.__dict__, 'watching': False})
        return result

    def _transfer(self, session, deadline, cancel, keep):
        counts = dict(stored=0, duplicates=0, rejected=0)
        relayed = 0
        throttled = False
        pending = self.core.server_pending()
        # What the user just sent goes first when it fits one packet; a large upload waits for the mail check.
        if pending and self.core.store.outbox_entry(pending[0])['weight'] <= self.SMALL - 160:
            relayed, throttled = self._publish_pending(session, deadline, cancel)
        more = False
        if self._receive_wanted or not relayed or not session.watching or self._haves:
            more = self._receive(session, deadline, cancel, keep, counts)
        if not throttled:
            again, throttled = self._publish_pending(session, deadline, cancel)
            relayed += again
        return ExchangeResult(counts['stored'], counts['duplicates'], counts['rejected'], relayed,
                              len(self.core.server_pending()), more, throttled, session.watching, session.route)

    # Sending -----------------------------------------------------------------

    def _publish_pending(self, session, deadline, cancel):
        relayed = 0
        for ident in self.core.server_pending()[:self.PUBLISH]:
            self._proceed(deadline, cancel)
            if self.core.store.outbox_entry(ident) is None:
                continue        # It rode along with an acknowledgement that just left.
            outcome = self._publish(session, ident, deadline, cancel)
            if outcome == 'rate_limited':
                return relayed, True
            relayed += outcome == 'stored'
        return relayed, False

    def _publish(self, session, ident, deadline, cancel):
        """'stored', 'rate_limited', 'rejected' for a message that the node refuses for this recipient,
        or 'gone' for one that cannot be sent now, such as one that the user deleted a moment ago."""
        entry = self.core.store.outbox_entry(ident)
        try:
            token = self.core.begin_attempt(ident)
        except ValueError:
            return 'gone'
        relayed = defer = False
        try:
            response = None
            saved = entry['transient'] if entry is not None else None
            if saved and entry['relay_attempts'] and entry['weight'] > self.SMALL and self._format == 2:
                # A repeat of something large: ask first whether the node still holds it.
                held = bytes.fromhex(saved)
                if self._request(session, held, deadline, cancel, path=PUT_PATH) == ['held', held]:
                    relayed = True
                    return 'stored'
            try:
                blob = self.core.blob(ident, token, short=self._format == 2)
            except ValueError:
                defer = True        # Deleted a moment ago, or unreadable: it does not hold up the others.
                return 'gone'
            transient = RNS.Identity.full_hash(blob)
            response = self._request(session, blob, deadline, cancel, path=PUT_PATH, small=len(blob) <= self.SMALL)
            if response == ['stored', transient]:
                relayed = True
                return 'stored'
            if response == NO_ACCESS:
                raise MailboxError('access_denied')
            code = response[0] if type(response) is list and response and response[0] in (
                'full', 'rate_limited', 'rejected', 'unavailable') else 'invalid_response'
            if code == 'rejected':
                # Not a member of this node now, perhaps later: this message waits, the others go on.
                defer = True
                return 'rejected'
            if code == 'rate_limited':
                return 'rate_limited'
            raise MailboxError(code)
        finally:
            self.core.finish_attempt(ident, token, relayed=relayed, defer=defer)

    # Receiving ---------------------------------------------------------------

    def _take(self, blob, counts):
        """Stores one ciphertext from the node. Returns its node id when it may be deleted there."""
        if type(blob) is not bytes or not 16 < len(blob) <= MAX_BLOB:
            raise MailboxError('invalid_ciphertext')
        transient = RNS.Identity.full_hash(blob)
        try:
            added = self.core.receive(blob)
        except ValueError:
            # Not for this device, unknown contact, bad signature, unsupported content or
            # full history: it stays on the node.
            counts['rejected'] += 1
            return transient, False
        # Any other storage error propagates before anything is deleted on the node.
        counts['stored' if added else 'duplicates'] += 1
        return transient, True

    def _receive(self, session, deadline, cancel, keep, counts):
        now = time.monotonic()
        if self._format == 1 and now - self._format_at > 3600:
            self._format = None
        if now - self._left_at > 900:
            self._left, self._rejected, self._left_at = [], {}, now     # Perhaps it can be accepted by now.
        if self._format == 1:
            return self._receive_first(session, deadline, cancel, counts, None)
        flags = WATCH if keep else 0
        fruitless = 0
        for _ in range(self.ROUNDS):
            confirmed = self._haves[:64]
            response = self._request(session, [self._left or None, confirmed or None, self.BUDGET, flags],
                                     deadline, cancel, small=len(self._left) + len(confirmed) <= 8)
            if response == NO_ACCESS and self._format is None:
                # A node without format 2, or no access at all: the first format tells which.
                available = self._request(session, [None, None], deadline, cancel)
                if type(available) is not list:
                    raise MailboxError('access_denied' if available == NO_ACCESS else 'invalid_response')
                self._format, self._format_at = 1, time.monotonic()
                return self._receive_first(session, deadline, cancel, counts, available)
            if response == NO_ACCESS:
                raise MailboxError('access_denied')
            if (type(response) is not list or len(response) != 4 or response[0] != FORMAT
                    or type(response[1]) is not list or len(response[1]) > 64
                    or type(response[2]) is not int or response[2] < 0 or type(response[3]) is not bool):
                raise MailboxError('invalid_response')
            self._format = 2
            _, messages, remaining, session.watching = response
            del self._haves[:len(confirmed)]      # The node deleted what this request confirmed.
            seen = set(self._left)
            stored = 0
            for blob in messages:
                self._proceed(None, cancel)         # What has arrived is stored, even past the deadline.
                transient, accepted = self._take(blob, counts)
                if transient in seen:
                    raise MailboxError('unexpected_message')
                seen.add(transient)
                if accepted:
                    self._haves.append(transient)
                    stored += 1
                else:
                    self._left = (self._left + [transient])[-64:]
            fruitless = 0 if stored else fruitless + 1
            if not self._haves and (not remaining or not messages or fruitless >= 2):
                return bool(remaining) and fruitless < 2
        return True

    def _receive_first(self, session, deadline, cancel, counts, available):
        """The mailbox request of the first core: list, fetch at most ten, delete what was stored."""
        session.watching = False
        if available is None:
            available = self._request(session, [None, None], deadline, cancel)
        if available == NO_ACCESS:
            raise MailboxError('access_denied')
        if (type(available) is not list or len(available) > 1000
                or any(type(item) is not bytes or len(item) != 32 for item in available)):
            raise MailboxError('invalid_list')
        listed = set(available)
        self._rejected = {ident: at for ident, at in self._rejected.items() if ident in listed}
        fresh = [ident for ident in dict.fromkeys(available) if ident not in self._rejected]
        wanted = fresh[:10]
        if not wanted:
            return False
        messages = self._request(session, [wanted, [], self.BUDGET], deadline, cancel, small=False)
        if messages == NO_ACCESS:
            raise MailboxError('access_denied')
        if type(messages) is not list or len(messages) > len(wanted):
            raise MailboxError('invalid_batch')
        haves = []
        for blob in messages:
            self._proceed(None, cancel)             # What has arrived is stored, even past the deadline.
            transient, stored = self._take(blob, counts)
            if transient not in wanted or transient in haves or transient in self._rejected:
                raise MailboxError('unexpected_message')
            if stored:
                haves.append(transient)
            elif len(self._rejected) < 1000:
                self._rejected[transient] = time.monotonic()
        if haves and self._request(session, [None, haves], deadline, cancel):
            raise MailboxError('invalid_purge_response')
        # Only progress justifies another fetch at once.
        return bool(haves) and len(fresh) > len(messages)
