"""FIFO admission for automatic collection and bounded projection observations only."""
from contextlib import contextmanager
from contextvars import ContextVar
import errno
import fcntl
import json
import math
import os
from pathlib import Path
import re
import stat
import time
import uuid

from control.publisher_deadline import bounded, remaining
from scripts.control_ha_initial import private, require

DEADLINE = 'INITIAL_AUTOMATIC_ADMISSION_DEADLINE'
collection_deadline = ContextVar('automatic_collection_deadline', default=None)
collection_event = ContextVar('automatic_collection_event', default=None)


@contextmanager
def collection_budget(deadline, event):
    token = collection_deadline.set(deadline)
    recorded = collection_event.set(event)
    try:
        yield
    finally:
        collection_event.reset(recorded)
        collection_deadline.reset(token)


def process_deadline(*, seconds=25):
    require(type(seconds) is int and 0 < seconds <= 25, 'INITIAL_AUTOMATIC_PROCESS_BUDGET')
    fields = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    observed = time.monotonic()
    age = time.clock_gettime(time.CLOCK_BOOTTIME)-int(fields[19])/os.sysconf('SC_CLK_TCK')
    require(age >= 0, 'INITIAL_AUTOMATIC_PROCESS_TIME')
    return observed + seconds - age


class Queue:
    def __init__(self, directory, deadline):
        require(type(deadline) in (float, int) and math.isfinite(deadline), 'INITIAL_ADMISSION_DEADLINE')
        self.deadline = deadline
        parent = private(directory, directory=True)
        self.root = parent/'automatic-admission'
        try:
            self.root.mkdir(mode=0o700)
        except FileExistsError:
            pass
        private(self.root, directory=True)
        require(stat.S_IMODE(self.root.stat().st_mode) == 0o700, 'INITIAL_ADMISSION_MODE')
        self.parents = {path: (path.stat().st_dev, path.stat().st_ino)
                        for path in (self.root, *self.root.parents)}

    def check(self):
        remaining(self.deadline, 1, DEADLINE)
        private(self.root, directory=True)
        require(all((path.stat().st_dev, path.stat().st_ino) == identity
                    for path, identity in self.parents.items()), 'INITIAL_ADMISSION_PATH_CHANGED')

    def identity(self, path, descriptor):
        self.check()
        current = private(path).stat()
        opened = os.fstat(descriptor)
        require((current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino),
                'INITIAL_ADMISSION_LOCK_CHANGED')
        require(stat.S_IMODE(current.st_mode) == 0o600, 'INITIAL_ADMISSION_MODE')
        return [opened.st_dev, opened.st_ino]

    def pause(self):
        time.sleep(remaining(self.deadline, .02, DEADLINE))

    @contextmanager
    def mutex(self, *, blocking=True):
        self.check()
        path = self.root/'queue.lock'
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            while True:
                self.identity(path, descriptor)
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError as error:
                    if error.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
                        raise
                    if not blocking:
                        raise
                    self.pause()
            self.identity(path, descriptor)
            yield
            self.identity(path, descriptor)
        finally:
            os.close(descriptor)

    def live(self, own=None):
        paths = sorted(self.root.glob('ticket-*'))
        require(len(paths) <= 64, 'INITIAL_ADMISSION_QUEUE_LIMIT')
        result = []
        for path in paths:
            require(re.fullmatch(r'ticket-[0-9]{20}-[0-9a-f]{32}', path.name), 'INITIAL_ADMISSION_TICKET')
            if path == own:
                result.append(path)
                continue
            descriptor = None
            try:
                descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                self.identity(path, descriptor)
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    if error.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
                        raise
                    result.append(path)
                else:
                    self.identity(path, descriptor)
                    path.unlink()
            except FileNotFoundError:
                self.check()
            finally:
                if descriptor is not None:
                    os.close(descriptor)
        return result


@contextmanager
def admitted(directory, deadline, event):
    event.update(started_monotonic=time.monotonic(), deadline=deadline, result='PENDING', contention=False)
    queue = None
    ticket = None
    descriptor = None
    failure = None
    try:
        with bounded(deadline, DEADLINE):
            queue = Queue(directory, deadline)
            with queue.mutex():
                live = queue.live()
                require(len(live) < 64, 'INITIAL_ADMISSION_QUEUE_LIMIT')
                ticket = queue.root/f'ticket-{time.monotonic_ns():020d}-{uuid.uuid4().hex}'
                descriptor = os.open(ticket, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                raw = json.dumps(dict(pid=os.getpid(),deadline=deadline)).encode()
                require(os.write(descriptor,raw) == len(raw), 'INITIAL_ADMISSION_TICKET_WRITE')
                event.update(ticket=ticket.name, lock_identity=queue.identity(ticket, descriptor),
                             joined_monotonic=time.monotonic())
            while True:
                queue.identity(ticket, descriptor)
                with queue.mutex():
                    live = queue.live(ticket)
                    require(ticket in live, 'INITIAL_ADMISSION_TICKET_LOST')
                    ahead = live.index(ticket)
                if ahead == 0:
                    break
                event['contention'] = True
                queue.pause()
            queue.identity(ticket, descriptor)
            event['acquired_monotonic'] = time.monotonic()
            yield
            queue.identity(ticket, descriptor)
            event['result'] = 'COMPLETED'
    except BaseException as error:
        failure = error
        event['result'] = str(error) if isinstance(error, ValueError) and re.fullmatch(
            r'[A-Z][A-Z0-9_]{1,120}', str(error)) else type(error).__name__
        raise
    finally:
        if descriptor is not None:
            try:
                with queue.mutex(blocking=False):
                    current = ticket.lstat()
                    opened = os.fstat(descriptor)
                    if (current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino):
                        ticket.unlink()
            except OSError:
                event['cleanup'] = 'STALE_TICKET_REAPED_BY_NEXT_PARTICIPANT'
            except ValueError as error:
                if str(error) == DEADLINE:
                    event['cleanup'] = 'STALE_TICKET_REAPED_BY_NEXT_PARTICIPANT'
                elif failure is not None:
                    failure.add_note('INITIAL_ADMISSION_CLEANUP_'+str(error))
                else:
                    event['result'] = str(error)
                    raise
            finally:
                os.close(descriptor)
        event['ended_monotonic'] = time.monotonic()
