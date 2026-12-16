"""Finite login child and pidfd ownership, not admission or process recovery."""

import os
import selectors
import subprocess
import threading
import time


OUTPUT_LIMIT = 4 * 1024 * 1024


def descriptor_identity(descriptor):
    metadata = os.fstat(descriptor)
    return metadata.st_dev, metadata.st_ino, metadata.st_mode, os.readlink('/proc/self/fd/' + str(descriptor))


class OwnedPidfd:
    """Private duplicate pins the kernel object; all owned close operations share a lock.

    This detects accidental loss/reuse, not hostile concurrent same-process close/dup2.
    The private duplicate is never substituted for a lost observation descriptor.
    """

    def __init__(self, pid):
        self.lock = threading.RLock()
        self.descriptor = os.pidfd_open(pid)
        try:
            self.identity = descriptor_identity(self.descriptor)
            self.anchor = os.dup(self.descriptor)
        except BaseException:
            os.close(self.descriptor)
            raise
        self.finished = False
        self.loss_observed = False
        self.result = None

    def matches(self, descriptor):
        try:
            return descriptor_identity(descriptor) == self.identity
        except OSError:
            return False

    def verify(self):
        with self.lock:
            if self.finished or self.loss_observed or not all(self.matches(descriptor) for descriptor in (self.descriptor, self.anchor)):
                self.loss_observed = True
                raise RuntimeError('PIDFD_OWNERSHIP_LOST')

    def close(self):
        with self.lock:
            if self.finished:
                return self.result
            lost, closed, errors = [], [], []
            for descriptor in (self.descriptor, self.anchor):
                if not self.matches(descriptor):
                    lost.append(descriptor)
                    continue
                try:
                    os.close(descriptor)
                    closed.append(descriptor)
                except OSError as error:
                    errors.append(dict(descriptor=descriptor, error=str(error)))
            self.finished = True
            self.result = dict(closed=closed, lost_or_reused=lost, errors=errors,
                               foreign_descriptors_closed=False, loss_observed=self.loss_observed or bool(lost))
            return self.result


class ChildExchange:
    """Drain pipes without unbounded retained output; keep partial diagnostics on errors."""

    def __init__(self, child):
        self.child = child
        self.output = {'stdout': bytearray(), 'stderr': bytearray()}
        self.lengths = {'stdout': 0, 'stderr': 0}

    def communicate(self, payload, timeout):
        deadline = time.monotonic() + timeout
        pending = memoryview(payload or b'')
        with selectors.DefaultSelector() as selector:
            for name in ('stdout', 'stderr'):
                stream = getattr(self.child, name)
                if not stream.closed:
                    os.set_blocking(stream.fileno(), False)
                    selector.register(stream, selectors.EVENT_READ, name)
            if not self.child.stdin.closed:
                if pending:
                    os.set_blocking(self.child.stdin.fileno(), False)
                    selector.register(self.child.stdin, selectors.EVENT_WRITE, 'stdin')
                else:
                    self.child.stdin.close()
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(self.child.args, timeout)
                for key, unused in selector.select(remaining):
                    stream, name = key.fileobj, key.data
                    if name == 'stdin':
                        try:
                            pending = pending[os.write(stream.fileno(), pending[:65536]):]
                        except BrokenPipeError:
                            pending = memoryview(b'')
                        if not pending:
                            selector.unregister(stream)
                            stream.close()
                    else:
                        block = os.read(stream.fileno(), 65536)
                        if block:
                            self.lengths[name] += len(block)
                            self.output[name].extend(block[:max(0, OUTPUT_LIMIT-len(self.output[name]))])
                        else:
                            selector.unregister(stream)
                            stream.close()
            self.child.wait(timeout=max(0, deadline-time.monotonic()))
        return bytes(self.output['stdout']), bytes(self.output['stderr'])

    def record(self):
        return dict(returncode=self.child.returncode, pid=self.child.pid,
            signal=-self.child.returncode if self.child.returncode is not None and self.child.returncode < 0 else None,
            reaped=self.child.returncode is not None,
            **{name:bytes(value).decode(errors='replace') for name, value in self.output.items()},
            output_bytes=self.lengths, output_truncated=any(size > OUTPUT_LIMIT for size in self.lengths.values()))

    def close_pipes(self):
        for stream in (self.child.stdin, self.child.stdout, self.child.stderr):
            if not stream.closed:
                stream.close()
