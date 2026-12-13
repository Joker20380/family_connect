"""Bounded guest-only tracefs collection with passive executable-file notifications."""

import ctypes
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import threading
import time


EVENTS = ('sched_process_fork', 'sched_process_exec', 'sched_process_exit')
FAN_OPEN_EXEC = 0x1000
FAN_Q_OVERFLOW = 0x4000
MAX_BYTES = 12 * 1024 * 1024
_IMAGE_DIGESTS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def file_identity(descriptor):
    before = os.fstat(descriptor)
    fields = ('st_dev', 'st_ino', 'st_size', 'st_ctime_ns', 'st_mtime_ns')
    identity = tuple(getattr(before, field) for field in fields)
    digest = _IMAGE_DIGESTS.get(identity)
    if digest is None:
        hashed = hashlib.sha256()
        offset = 0
        while raw := os.pread(descriptor, 1024 * 1024, offset):
            hashed.update(raw)
            offset += len(raw)
            if offset > 64 * 1024 * 1024:
                raise ValueError('LIFECYCLE_EXECUTABLE_TOO_LARGE')
        digest = hashed.hexdigest()
    after = os.fstat(descriptor)
    if any(getattr(before, field) != getattr(after, field) for field in fields):
        raise ValueError('LIFECYCLE_EXECUTABLE_CHANGED')
    if len(_IMAGE_DIGESTS) >= 64 and identity not in _IMAGE_DIGESTS:
        raise ValueError('LIFECYCLE_EXECUTABLE_CACHE_BOUND')
    _IMAGE_DIGESTS[identity] = digest
    return dict(device=before.st_dev, inode=before.st_ino, size=before.st_size, sha256=digest)


def pack(value):
    raw = canonical(value)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError('LIFECYCLE_RECEIPT_BOUND')
    compressed = gzip.compress(raw, mtime=0)
    if len(compressed) > 1024 * 1024:
        raise ValueError('LIFECYCLE_TRANSPORT_BOUND')
    return dict(schema='guest-lifecycle-envelope-v1', bytes=len(raw), sha256=sha(raw),
                gzip_base64=base64.b64encode(compressed).decode())


def executable_catalog(paths):
    result = []
    for path in paths:
        descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
        try:
            header = os.pread(descriptor, 64, 0)
            if header[:6] != b'\x7fELF\x02\x01':
                raise ValueError('LIFECYCLE_EXECUTABLE_NOT_ELF64')
            offset = struct.unpack_from('<Q', header, 32)[0]
            size, count = struct.unpack_from('<HH', header, 54)
            if size != 56 or count > 128:
                raise ValueError('LIFECYCLE_ELF_HEADERS')
            interpreter = None
            for index in range(count):
                entry = struct.unpack('<IIQQQQQQ', os.pread(descriptor, 56, offset + index * size))
                if entry[0] != 3:
                    continue
                if interpreter is not None or not 1 < entry[5] < 4096:
                    raise ValueError('LIFECYCLE_ELF_INTERPRETER')
                name = os.pread(descriptor, entry[5], entry[2])
                if not name.endswith(b'\0') or not name.startswith(b'/') or b'\0' in name[:-1]:
                    raise ValueError('LIFECYCLE_ELF_INTERPRETER_PATH')
                loader = os.open(os.fsdecode(name[:-1]), os.O_RDONLY | os.O_CLOEXEC)
                try:
                    interpreter = file_identity(loader)
                finally:
                    os.close(loader)
            result.append(dict(path=path, executable=file_identity(descriptor), interpreter=interpreter))
        finally:
            os.close(descriptor)
    return result


def tasks():
    result = []
    for directory in Path('/proc').glob('[0-9]*/task/[0-9]*'):
        try:
            first = (directory / 'stat').read_text().rsplit(')', 1)[1].split()
            group = (directory / 'cgroup').read_text().strip()
            second = (directory / 'stat').read_text().rsplit(')', 1)[1].split()
            if first[19] != second[19]:
                raise ValueError('LIFECYCLE_SEED_PID_REUSE')
            result.append(dict(tid=int(directory.name), tgid=int(directory.parent.parent.name),
                               ppid=int(first[1]), starttime=first[19], cgroup=group))
        except FileNotFoundError:
            raise ValueError('LIFECYCLE_SEED_GAP') from None
    return result


class Collector:
    def __init__(self, operation, *, buffer_kb=1024, fanotify=True, consume=True):
        if not (Path('/etc/fc-owner-kvm-test').exists() or
                Path('/opt/lifecycle-qualification/scope').exists()):
            raise ValueError('LIFECYCLE_GUEST_SCOPE')
        if os.uname().release != '6.1.0-53-amd64' or Path('/proc/1/comm').read_text().strip() != 'systemd':
            raise ValueError('LIFECYCLE_GUEST_KERNEL')
        if not operation.replace('-', '').isalnum() or len(operation) > 96:
            raise ValueError('LIFECYCLE_OPERATION')
        self.operation = operation
        self.consume = consume
        self.raw = bytearray()
        self.files = []
        self.errors = []
        self.checks = []
        self.finished = threading.Event()
        self.started = threading.Event()
        self.active = threading.Event()
        self.pipe = None
        self.fan = None
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.libc.fanotify_init.argtypes = [ctypes.c_uint, ctypes.c_uint]
        self.libc.fanotify_mark.argtypes = [ctypes.c_int, ctypes.c_uint, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_char_p]
        trace = Path('/sys/kernel/tracing')
        if not (trace / 'trace').exists():
            subprocess.run(['mount', '-t', 'tracefs', 'tracefs', str(trace)], check=True, timeout=5)
        self.instance = trace / 'instances' / operation
        self.instance.mkdir()
        self.write('tracing_on', '0')
        self.write('trace_clock', 'mono')
        self.write('buffer_size_kb', str(buffer_kb))
        for event in EVENTS:
            self.write('events/sched/' + event + '/enable', '1')
        self.pipe = os.open(self.instance / 'trace_pipe', os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        if fanotify:
            self.fan = self.libc.fanotify_init(0x103, os.O_RDONLY | os.O_CLOEXEC | os.O_LARGEFILE)
            if self.fan < 0:
                raise OSError(ctypes.get_errno(), 'LIFECYCLE_FANOTIFY_INIT')
            if self.libc.fanotify_mark(self.fan, 0x11, FAN_OPEN_EXEC, -100, b'/') < 0:
                raise OSError(ctypes.get_errno(), 'LIFECYCLE_FANOTIFY_MARK')
        self.before = self.stats()
        self.config = self.configuration()
        self.worker = threading.Thread(target=self.read, name='fc-lifecycle', daemon=True)
        self.worker.start()
        if not self.started.wait(2):
            raise ValueError('LIFECYCLE_READER_NOT_READY')
        self.seeds = tasks()
        self.boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.start_before = time.monotonic_ns()
        self.write('tracing_on', '1')
        self.active.set()
        self.marker('BEGIN')
        deadline = time.monotonic() + 2
        while consume and ('FC_' + operation + '_BEGIN').encode() not in self.raw:
            if self.errors or time.monotonic() > deadline:
                raise ValueError('LIFECYCLE_READINESS_MARKER')
            time.sleep(.005)
        self.ready = time.monotonic_ns()

    def write(self, name, value):
        (self.instance / name).write_text(value)

    def marker(self, label):
        self.write('trace_marker', 'FC_' + self.operation + '_' + label)

    def configuration(self):
        return dict(clock=(self.instance / 'trace_clock').read_text().strip(),
            cpu_mask=(self.instance / 'tracing_cpumask').read_text().strip(),
            online=Path('/sys/devices/system/cpu/online').read_text().strip(),
            buffer_kb=(self.instance / 'buffer_size_kb').read_text().strip(),
            formats={event: (self.instance / 'events/sched' / event / 'format').read_text() for event in EVENTS},
            filters={event: (self.instance / 'events/sched' / event / 'filter').read_text().strip() for event in EVENTS},
            enabled={event: (self.instance / 'events/sched' / event / 'enable').read_text().strip() for event in EVENTS})

    def stats(self):
        return {path.parent.name: {line.split(':', 1)[0].strip(): line.split(':', 1)[1].strip()
                for line in path.read_text().splitlines()} for path in (self.instance / 'per_cpu').glob('cpu*/stats')}

    def read_trace(self):
        while True:
            try:
                raw = os.read(self.pipe, 65536)
            except BlockingIOError:
                return
            if not raw:
                return
            self.raw.extend(raw)
            if len(self.raw) > MAX_BYTES:
                raise ValueError('LIFECYCLE_BYTE_BOUND')

    def read_files(self):
        if self.fan is None:
            return
        while True:
            try:
                raw = os.read(self.fan, 65536)
            except BlockingIOError:
                return
            if not raw:
                raise ValueError('LIFECYCLE_FANOTIFY_EOF')
            offset = 0
            while offset < len(raw):
                length, version, reserved, metadata_length, mask, descriptor, tid = struct.unpack_from('=IBBHQii', raw, offset)
                if length != 24 or metadata_length != 24 or version != 3 or reserved != 0:
                    raise ValueError('LIFECYCLE_FANOTIFY_FORMAT')
                offset += length
                if descriptor < 0 or mask & FAN_Q_OVERFLOW:
                    raise ValueError('LIFECYCLE_FANOTIFY_LOSS')
                try:
                    if mask != FAN_OPEN_EXEC:
                        raise ValueError('LIFECYCLE_FANOTIFY_MASK')
                    entry = dict(tid=tid, executable=file_identity(descriptor),
                                 observed_ns=time.monotonic_ns(), source='FAN_OPEN_EXEC_FD')
                    self.files.append(entry)
                    if len(self.files) > 65536:
                        raise ValueError('LIFECYCLE_FILE_BOUND')
                finally:
                    os.close(descriptor)

    def read(self):
        self.started.set()
        try:
            while not self.finished.wait(.01):
                if not self.active.is_set():
                    continue
                if self.consume:
                    self.read_trace()
                    self.read_files()
                now = time.monotonic_ns()
                if not self.checks or now - self.checks[-1]['at_ns'] >= 100000000:
                    check = dict(at_ns=now, tracing_on=(self.instance / 'tracing_on').read_text().strip(),
                                 configuration_sha256=sha(canonical(self.configuration())))
                    self.checks.append(check)
                    if check['tracing_on'] != '1' or check['configuration_sha256'] != sha(canonical(self.config)):
                        raise ValueError('LIFECYCLE_CONFIGURATION_GAP')
            self.read_trace()
            self.read_files()
        except BaseException as error:
            self.errors.append(dict(type=type(error).__name__, reason=str(error)))

    def close(self):
        close_before = time.monotonic_ns()
        active_before_close = (self.instance / 'tracing_on').read_text().strip()
        config_after = self.configuration()
        self.marker('END')
        self.active.clear()
        self.write('tracing_on', '0')
        if self.fan is not None:
            if self.libc.fanotify_mark(self.fan, 0x12, FAN_OPEN_EXEC, -100, b'/') != 0:
                self.errors.append(dict(reason='LIFECYCLE_FANOTIFY_UNMARK'))
        self.finished.set()
        self.worker.join(timeout=5)
        after = self.stats()
        boot_after = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        result = dict(schema='guest-lifecycle-v1', operation=self.operation, boot=self.boot,
            clock_ticks_per_second=os.sysconf('SC_CLK_TCK'),
            boot_after=boot_after, kernel=os.uname().release, config=self.config, config_after=config_after,
            seed_tasks=self.seeds, start_before_ns=self.start_before, ready_ns=self.ready,
            close_before_ns=close_before, closed_ns=time.monotonic_ns(), checks=self.checks,
            trace=self.raw.decode(), trace_sha256=sha(self.raw), files=self.files,
            files_sha256=sha(canonical(self.files)), before=self.before, after=after,
            errors=self.errors, reader_exited=not self.worker.is_alive(), active_before_close=active_before_close,
            final_drain=not self.worker.is_alive() and not self.errors and
                all(int(stats['entries']) == 0 for stats in after.values()))
        os.close(self.pipe)
        if self.fan is not None:
            os.close(self.fan)
        self.instance.rmdir()
        return result
