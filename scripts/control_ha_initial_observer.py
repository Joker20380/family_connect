"""Explicit deadline-bound exclusive observation; mutation serialization stays fail-fast."""
from contextlib import contextmanager, ExitStack
import fcntl
import errno
import math
import os
from pathlib import Path
import re
import time
import uuid

from control.publisher_deadline import bounded, remaining
from scripts.control_ha_initial import private, require, save
from scripts.control_ha_initial_admission import admitted


class ProjectionObservation:
    def __init__(self, deadline):
        require(type(deadline) in (float, int) and math.isfinite(deadline), 'INITIAL_OBSERVER_DEADLINE')
        self.deadline = deadline
        self.events = []
        self.event_count = 0
        self.states = []

    def state(self, value):
        self.states.append(dict(value, monotonic=time.monotonic(), deadline=self.deadline,
                                remaining_seconds=max(0, self.deadline-time.monotonic())))
        self.states[:] = self.states[-16:]

    def remaining(self):
        return remaining(self.deadline, 1, 'INITIAL_OBSERVER_LOCK_DEADLINE')

    @contextmanager
    def locked(self, directory, stage):
        require(re.fullmatch(r'[a-z.-]{1,80}', stage), 'INITIAL_OBSERVER_STAGE')
        event = dict(stage=stage, started_monotonic=time.monotonic(), deadline=self.deadline,
                     remaining_seconds=max(0, self.deadline-time.monotonic()), contention=False,
                     lock_identity=None, holder=None, result='PENDING')
        self.events.append(event)
        self.event_count += 1
        self.events[:] = self.events[-16:]
        descriptor = None
        try:
            event['admission'] = {}
            with bounded(self.deadline, 'INITIAL_OBSERVER_LOCK_DEADLINE'), ExitStack() as stack:
                directory = private(directory, directory=True)
                path = private(directory/'controller.lock')
                parents = {parent: (parent.stat().st_dev, parent.stat().st_ino)
                           for parent in (directory, *directory.parents)}
                descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                info = os.fstat(descriptor)
                identity = (info.st_dev, info.st_ino)
                event['lock_identity'] = list(identity)

                def unchanged():
                    private(directory, directory=True)
                    current = private(path).stat()
                    require((current.st_dev, current.st_ino) == identity and
                            all((parent.stat().st_dev, parent.stat().st_ino) == pin
                                for parent, pin in parents.items()), 'INITIAL_OBSERVER_LOCK_CHANGED')

                def close_source():
                    nonlocal descriptor
                    os.close(descriptor)
                    descriptor = None

                stack.enter_context(admitted(directory, self.deadline, event['admission']))
                stack.callback(close_source)
                while True:
                    self.remaining()
                    unchanged()
                    try:
                        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError as error:
                        if error.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
                            raise
                        event['contention'] = True
                        time.sleep(min(.02, self.remaining()))
                    else:
                        break
                unchanged()
                self.remaining()
                event['acquired_monotonic'] = time.monotonic()
                yield
                unchanged()
                self.remaining()
                event['result'] = 'OBSERVED'
        except BaseException as error:
            event['result'] = str(error) if isinstance(error, ValueError) and re.fullmatch(
                r'[A-Z][A-Z0-9_]{1,120}', str(error)) else type(error).__name__
            raise
        finally:
            if descriptor is not None:
                os.close(descriptor)
            event['ended_monotonic'] = time.monotonic()
            event['elapsed_seconds'] = event['ended_monotonic']-event['started_monotonic']

    def persist(self, operation):
        save(Path(operation)/('projection-observer-'+uuid.uuid4().hex+'.json'),
             dict(schema='fc-projection-observer-v1', observer_pid=os.getpid(),
                  deadline=self.deadline, events=self.events, event_count=self.event_count, states=self.states))
