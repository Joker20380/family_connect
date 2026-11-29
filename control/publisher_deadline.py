"""Absolute budgets for the Linux publisher/application observation path only."""
from contextlib import contextmanager
import signal
import time

OBSERVATION_SECONDS = 45
SAMPLE_MAX_AGE = 15
IO_SECONDS = 10
APPLICATION_SECONDS = 55
SSH_SECONDS = 60


def remaining(deadline, limit, reason='PUBLISHER_CYCLE_IO_DEADLINE'):
    available = deadline - time.monotonic()
    if available <= 0:
        raise ValueError(reason)
    return min(limit, available)


@contextmanager
def bounded(deadline, reason, limit=None):
    started = time.monotonic()
    seconds = remaining(deadline, limit if limit is not None else float('inf'), reason)
    previous = signal.getsignal(signal.SIGALRM)
    timer = signal.getitimer(signal.ITIMER_REAL)
    changed = not timer[0] or seconds < timer[0]
    def expired(*arguments):
        raise ValueError(reason)
    if changed:
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
        remaining(deadline, 1, reason)
        if limit is not None and time.monotonic() - started >= limit:
            raise ValueError(reason)
    finally:
        if changed:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
            if timer[0]:
                signal.setitimer(signal.ITIMER_REAL, max(.000001, timer[0] - (time.monotonic() - started)), timer[1])
