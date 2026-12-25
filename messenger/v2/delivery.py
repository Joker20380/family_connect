"""The worker that owns the mailbox: sends at once, listens over the kept link, polls only when it must.

The first core waited four seconds between any two exchanges and looked into the
mailbox when its owner's timer said so. Here an exchange starts the moment
something was queued or the node hinted at new mail. Without hints (a node of
the first format, or a link that cannot stay) the mailbox is asked every two
seconds right after activity and less and less often when nothing happens.

One owner forwards connectivity and lifecycle. A successful ``close`` must
precede closing the store.
"""
import math
import threading
import time

from .mailbox import ExchangeResult, MailboxError


class Delivery:
    TRANSIENT = frozenset(('timeout', 'request_failed', 'link_failed', 'full', 'unavailable', 'busy'))
    ERRORS = TRANSIENT | frozenset(('cancelled', 'access_denied', 'rejected', 'invalid_response', 'invalid_list',
                                    'invalid_batch', 'invalid_ciphertext', 'unexpected_message',
                                    'invalid_purge_response'))
    # Seconds between mailbox checks after the last activity, when the node cannot hint.
    POLL = (2, 2, 2, 2, 2, 5, 5, 5, 5, 10, 10, 15)

    def __init__(self, core, mailbox, *, timeout=12, retry=2, max_backoff=300, max_retries=3, keep=True,
                 hinted_only=False, idle_poll=30, watch_poll=120, relink=1):
        """``relink`` is the pause before a new link replaces one whose route gave it a fixed time.

        ``hinted_only`` keeps the link only where the node hints over it; see ``Mailbox.exchange``.
        """
        for value in (timeout, retry, max_backoff, idle_poll, watch_poll, relink):
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError('Positive finite delivery limits required')
        if max_backoff < retry or timeout > 30 or type(max_retries) is not int or not 0 <= max_retries <= 5:
            raise ValueError('Invalid delivery limits')
        self.core, self.mailbox = core, mailbox
        self.timeout, self.retry, self.max_backoff, self.max_retries = timeout, retry, max_backoff, max_retries
        self.idle_poll, self.watch_poll, self.relink = idle_poll, watch_poll, relink
        self._watched = False       # The last exchange left a link on which the node hints.
        self._condition = threading.Condition()
        self._online = self._foreground = self._pending = self._closed = False
        self._check = True          # The pending exchange has to ask the mailbox, not only send.
        self._keep, self._hinted_only = bool(keep), bool(hinted_only)
        self._generation = self._attempts = self._failures = self._quiet = self._drops = 0
        self._next = 0              # No exchange before this moment (pacing and backoff).
        self._poll_at = math.inf    # The next unprompted mailbox check.
        self._cancel = self._result = self._error = None
        self._success_at = None
        mailbox.on_hint = self.request_sync
        mailbox.on_drop = self._dropped
        core.subscribe(self._event)
        self._worker = threading.Thread(target=self._run, name='chat-delivery', daemon=True)
        self._worker.start()

    # Inputs ------------------------------------------------------------------

    def update(self, *, online=None, foreground=None, keep=None, hinted_only=None):
        """Connectivity and lifecycle. A change starts an exchange at once and forgets earlier failures."""
        if any(value is not None and type(value) is not bool for value in (online, foreground, keep, hinted_only)):
            raise ValueError('Explicit lifecycle booleans required')
        with self._condition:
            if self._closed:
                return False
            changed = False
            for name, value in (('_online', online), ('_foreground', foreground), ('_keep', keep),
                                ('_hinted_only', hinted_only)):
                if value is not None and value != getattr(self, name):
                    setattr(self, name, value)
                    changed = True
            if changed:
                self._generation += 1
                self._pending = self._check = True
                self._result = self._error = None
                self._failures = self._quiet = self._drops = 0
                self._next = 0
                if self._cancel is not None:
                    self._cancel.set()
                self._condition.notify_all()
        if changed and online is not None:
            self.mailbox.reset()    # Another network: routes and leftovers are looked at afresh.
        return changed

    def request_sync(self, now=False, check=True):
        """Something was queued, the node hinted, or the user asked. Coalesced.

        ``now`` is for what the user did: it shortens a backoff to the retry pause, never to nothing.
        ``check=False`` says that there is only something to send.
        """
        with self._condition:
            if self._closed:
                return False
            self._pending = True
            self._check = self._check or check
            if now:
                self._next = min(self._next, time.monotonic() + self.retry)
            self._condition.notify_all()
            return True

    def _event(self, event):
        if event['event'] == 'queued':
            self.request_sync(now=True, check=False)
        elif event['event'] == 'contact':
            self.mailbox.reset()
            self.request_sync()

    def _dropped(self, planned=False):
        """The kept link ended by itself: look again soon, later if it keeps happening.

        A link whose time was up is no fault. Where the node hinted over it, the next link is made
        at once, so that hints keep coming; otherwise the mailbox checks go on as scheduled.
        """
        with self._condition:
            if planned:
                if self._watched and self._keep:
                    self._poll_at = min(self._poll_at, time.monotonic() + self.relink)
            else:
                self._drops = min(self._drops + 1, 6)
                self._poll_at = min(self._poll_at, time.monotonic() + min(60, self.retry * 2 ** (self._drops - 1)))
            self._condition.notify_all()

    # State -------------------------------------------------------------------

    def snapshot(self):
        with self._condition:
            result = self._result
            return dict(online=self._online, foreground=self._foreground, pending=self._pending,
                        running=self._cancel is not None, closed=self._closed, attempts=self._attempts,
                        failures=self._failures, error=self._error,
                        result=None if result is None else dict(result.__dict__),
                        connected=self.mailbox.connected, watching=self.mailbox.watching, route=self.mailbox.route)

    def healthy(self):
        """True while the mailbox path works: the radio then carries only what was asked of it."""
        with self._condition:
            return (self._online and not self._failures and self._success_at is not None
                    and time.monotonic() - self._success_at < 900)

    def close(self, *, timeout=31):
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 <= timeout <= 31:
            raise ValueError('Close timeout must be within [0,31] seconds')
        with self._condition:
            self._closed = True
            self._pending = False
            self._generation += 1
            self._result = self._error = None
            if self._cancel is not None:
                self._cancel.set()
            self._condition.notify_all()
        self._worker.join(timeout)
        return not self._worker.is_alive() and self.mailbox.release(timeout=1)

    # Worker ------------------------------------------------------------------

    def _run(self):
        while True:
            with self._condition:
                while True:
                    if self._closed:
                        return
                    now = time.monotonic()
                    if self._online and self._foreground:
                        if self._pending or now >= self._poll_at:
                            if now >= self._next:
                                break
                            self._condition.wait(self._next - now)
                        else:
                            self._condition.wait(None if self._poll_at == math.inf else self._poll_at - now)
                    elif self.mailbox.connected:
                        break       # Not allowed to talk any more: let go of the link.
                    else:
                        self._condition.wait()
                if not (self._online and self._foreground):
                    release = True
                else:
                    release = False
                    check = self._check or not self._pending
                    self._pending = self._check = False
                    cancel = self._cancel = threading.Event()
                    generation = self._generation
                    keep, hinted_only = self._keep, self._hinted_only
                    self._attempts += 1
            if release:
                self.mailbox.release()
                continue
            result = error = None
            try:
                waiting = self.core.server_pending()[:8]
                if not check and not waiting and self.mailbox.watching:
                    # The exchange that just ended already sent what this event announced.
                    with self._condition:
                        self._cancel = None
                        self._attempts -= 1
                    continue
                weight = sum((self.core.store.outbox_entry(ident) or {}).get('weight', 0) for ident in waiting)
                result = self.mailbox.exchange(timeout=min(30, self.timeout + weight / 16000), cancel=cancel, keep=keep,
                                               receive=check, hinted_only=hinted_only)
                if not isinstance(result, ExchangeResult):
                    raise ValueError('Invalid exchange result')
            except MailboxError as failure:
                error = str(failure) if str(failure) in self.ERRORS else 'exchange_failed'
            except Exception:
                error = 'exchange_failed'  # No storage path, plaintext or traceback in what the UI sees.
            with self._condition:
                self._cancel = None
                now = time.monotonic()
                if self._generation != generation or cancel.is_set():
                    self._next = now + .05
                    self._check = True
                elif error is None:
                    self._result, self._error = result, None
                    self._failures = 0
                    self._success_at = now
                    self._watched = result.watching
                    if result.progress:
                        self._quiet = self._drops = 0
                    else:
                        self._quiet += 1
                    if result.more and (result.progress or result.throttled):
                        self._pending = True
                    # The node admits one stored message a second after a burst of four.
                    self._next = now + (1.1 if result.throttled else .05)
                    if result.watching:
                        self._poll_at = now + self.watch_poll
                    else:
                        self._poll_at = now + (self.POLL[self._quiet] if self._quiet < len(self.POLL) else self.idle_poll)
                elif error == 'busy':
                    # Another session owns the runtime for a moment. Not a failure of the path:
                    # asking again costs nothing on the network.
                    self._check = self._pending = True
                    self._next = now + self.retry
                else:
                    self._result, self._error = None, error
                    self._check = True
                    self._failures = min(self._failures + 1, 16)
                    delay = min(self.max_backoff, self.retry * 2 ** (self._failures - 1))
                    self._next = now + delay
                    if error in self.TRANSIENT:
                        if self._failures <= self.max_retries:
                            self._pending = True
                        # Later it keeps looking by itself, slowly, so that it recovers without being told.
                        self._poll_at = now + max(delay, self.idle_poll)
                    elif error == 'exchange_failed':
                        # An error that nobody foresaw, so nobody knows that it lasts: no quick retries, and the
                        # same slow look by itself. Without it one such error ended delivery until the owner asked.
                        self._poll_at = now + max(delay, self.idle_poll)
                    else:
                        self._poll_at = math.inf    # Access or protocol trouble: the owner has to act.
                self._condition.notify_all()
