"""Read only the fixed cycle marker in the pinned publisher's live tmpfs."""
from contextlib import ExitStack
from datetime import datetime
import errno
import json
import os
from pathlib import Path
import re
import select
import stat
import time
import uuid

from control.capture_native import require
from control.docker_cold import publish
from control.publisher_lifecycle import digest, immutable
from control.publisher_deadline import IO_SECONDS, OBSERVATION_SECONDS, SAMPLE_MAX_AGE, bounded


def bounded_read(directory, name, limit):
    descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        value = os.read(descriptor, limit + 1)
        require(len(value) <= limit, 'PUBLISHER_CYCLE_PROC_SIZE')
        return value
    finally:
        os.close(descriptor)


def identity(info):
    return info.st_dev, info.st_ino


def process_identity(directory):
    fields = bounded_read(directory, 'stat', 4096).rsplit(b') ', 1)[1].split()
    require(fields[0] not in (b'Z', b'X'), 'PUBLISHER_CYCLE_PROCESS_EXITED')
    return int(fields[19])


def validate(row, binding, initial):
    require(binding['binding'] == digest({key: value for key, value in binding.items() if key != 'binding'}),
            'PUBLISHER_CYCLE_BINDING_DIGEST')
    require(Path('/proc/sys/kernel/random/boot_id').read_text().strip() == binding['boot'], 'PUBLISHER_CYCLE_BOOT')
    require(re.fullmatch('[a-f0-9]{64}', row['Id']) and immutable(row) == immutable(initial),
            'PUBLISHER_CYCLE_CONTAINER_CHANGED')
    require(row['Image'] == binding['spec']['Image'] and row['Name'] == '/' + binding['name'] and
            all(row['Config']['Labels'].get('fc.publisher.' + key) == binding[key]
                for key in ('operation', 'boot', 'runtime', 'role')), 'PUBLISHER_CYCLE_BINDING')
    require(binding['role'] == 'publisher' and binding['spec']['HostConfig']['Tmpfs'] == {'/tmp': ''} and
            row['HostConfig']['Tmpfs'] == {'/tmp': ''} and row['HostConfig']['ReadonlyRootfs'] is True,
            'PUBLISHER_CYCLE_TMPFS_SPEC')
    require(row['State']['Running'] and not row['State'].get('Paused') and not row['State'].get('Restarting') and
            row['State']['Pid'] > 0 and row['RestartCount'] == 0, 'PUBLISHER_CYCLE_PROCESS_STATE')
    require(row['State']['StartedAt'] == initial['State']['StartedAt'] and
            row['State']['Pid'] == initial['State']['Pid'] and
            row['NetworkSettings']['Networks'] == initial['NetworkSettings']['Networks'],
            'PUBLISHER_CYCLE_RUN_CHANGED')


def marker(directory):
    try:
        descriptor = os.open('publisher-cycle', os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
    except FileNotFoundError:
        return None, 'MISSING'
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'PUBLISHER_CYCLE_FILE_TYPE')
        require(before.st_size <= 32, 'PUBLISHER_CYCLE_FILE_SIZE')
        raw = os.read(descriptor, 33)
        after = os.fstat(descriptor)
        linked = os.stat('publisher-cycle', dir_fd=directory, follow_symlinks=False)
        require(identity(linked) == identity(before), 'PUBLISHER_CYCLE_FILE_REPLACED')
        require(len(raw) <= 32, 'PUBLISHER_CYCLE_FILE_SIZE')
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns) or not raw:
            return None, 'WRITE_WINDOW'
        require(re.fullmatch(rb'[0-9]{1,12}\n', raw) is not None, 'PUBLISHER_CYCLE_FORMAT')
        return dict(value=int(raw), mtime_ns=after.st_mtime_ns, inode=after.st_ino), None
    finally:
        os.close(descriptor)


def sample(engine, binding, initial, *, deadline=None):
    deadline = min(deadline if deadline is not None else float('inf'), time.monotonic() + IO_SECONDS)
    with bounded(deadline, 'PUBLISHER_CYCLE_IO_DEADLINE'):
        return process_sample(engine, binding, initial, deadline)


def process_sample(engine, binding, initial, deadline):
    route = '/containers/' + initial['Id'] + '/json'
    def inspect():
        status, raw = engine.call('GET', route, deadline=deadline)
        require(status == 200, 'PUBLISHER_CYCLE_INSPECT_FAILED')
        row = json.loads(raw)
        validate(row, binding, initial)
        return row
    try:
        row = inspect()
        with ExitStack() as stack:
            def opened(name, flags, directory=None):
                descriptor = os.open(name, flags, dir_fd=directory)
                stack.callback(os.close, descriptor)
                return descriptor
            pidfd = os.pidfd_open(row['State']['Pid'])
            stack.callback(os.close, pidfd)
            require(not select.select([pidfd], [], [], 0)[0], 'PUBLISHER_CYCLE_PROCESS_EXITED')
            proc = opened('/proc/' + str(row['State']['Pid']), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            started = process_identity(proc)
            namespace = opened('ns/mnt', os.O_RDONLY, proc)
            root = opened('root', os.O_PATH | os.O_DIRECTORY, proc)
            temporary = opened('tmp', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, root)
            cgroup = ('0::/' + binding['spec']['HostConfig']['CgroupParent'] + '/docker-' + row['Id'] + '.scope').encode()
            require(bounded_read(proc, 'cgroup', 4096).strip() == cgroup, 'PUBLISHER_CYCLE_CGROUP')
            mounts = bounded_read(proc, 'mountinfo', 131072)
            entries = [line.split() for line in mounts.splitlines() if line.split()[4] == b'/tmp']
            require(len(entries) == 1, 'PUBLISHER_CYCLE_TMP_MOUNT')
            entry = entries[0]
            separator = entry.index(b'-')
            require(entry[separator + 1] == b'tmpfs' and entry[3] == b'/' and
                    {b'rw', b'nosuid', b'nodev', b'noexec'} <= set(entry[5].split(b',')), 'PUBLISHER_CYCLE_TMPFS')
            fdinfo = Path('/proc/self/fdinfo/' + str(temporary)).read_text()
            require('mnt_id:\t' + entry[0].decode() + '\n' in fdinfo and
                    entry[2].decode() == str(os.major(os.fstat(temporary).st_dev)) + ':' + str(os.minor(os.fstat(temporary).st_dev)),
                    'PUBLISHER_CYCLE_MOUNT_ID')
            value, pending = marker(temporary)
            require(process_identity(proc) == started and not select.select([pidfd], [], [], 0)[0],
                    'PUBLISHER_CYCLE_PROCESS_CHANGED')
            require(identity(os.stat('ns/mnt', dir_fd=proc)) == identity(os.fstat(namespace)) and
                    identity(os.stat('root', dir_fd=proc)) == identity(os.fstat(root)) and
                    identity(os.stat('tmp', dir_fd=root, follow_symlinks=False)) == identity(os.fstat(temporary)) and
                    bounded_read(proc, 'mountinfo', 131072) == mounts and
                    bounded_read(proc, 'cgroup', 4096).strip() == cgroup, 'PUBLISHER_CYCLE_NAMESPACE_CHANGED')
            inspect()
            return dict(marker=value, pending=pending, pid=row['State']['Pid'], start_ticks=started,
                        namespace=os.fstat(namespace).st_ino, mount_id=int(entry[0]))
    except OSError as error:
        reason = {errno.EACCES: 'PERMISSION', errno.EPERM: 'PERMISSION', errno.ENOENT: 'PROCESS_OR_MOUNT_GONE',
                  errno.ESRCH: 'PROCESS_EXITED', errno.ELOOP: 'SYMLINK'}.get(error.errno, 'OS_ERROR_' + str(error.errno))
        raise ValueError('PUBLISHER_CYCLE_' + reason) from error


class CycleReader:
    def __init__(self, engine, binding, evidence, *, seconds=OBSERVATION_SECONDS, deadline=None):
        require(0 < seconds <= OBSERVATION_SECONDS, 'PUBLISHER_CYCLE_WINDOW')
        self.engine, self.binding, self.evidence = engine, binding, evidence
        self.started = time.monotonic()
        self.observed_at = time.time()
        self.deadline = min(self.started + seconds, deadline if deadline is not None else float('inf'))
        self.contract = dict(observation_window_seconds=seconds, sample_max_age_seconds=SAMPLE_MAX_AGE,
                             io_limit_seconds=IO_SECONDS, absolute_deadline=self.deadline,
                             application_deadline=deadline)

    def __call__(self, row, *, prepare=None):
        samples = []
        error = None
        try:
            if prepare is not None:
                with bounded(self.deadline, 'READER_PUBLISHER_DEADLINE'):
                    row = prepare()
            self.observe(row, samples)
            return True
        except BaseException as caught:
            error = caught
            raise
        finally:
            reason = str(error) if isinstance(error, (ValueError, AssertionError)) and re.fullmatch(
                r'(PUBLISHER|READER)_[A-Z0-9_]+', str(error)) else type(error).__name__ if error else None
            try:
                publish(self.evidence / ('publisher-cycle-' + uuid.uuid4().hex + '.json'), dict(
                    binding=self.binding['binding'], operation=self.binding['operation'], boot=self.binding['boot'],
                    runtime=self.binding['runtime'], container=row['Id'], started_at=row['State']['StartedAt'],
                    restart_count=row['RestartCount'], samples=samples, contract=self.contract,
                    observer_pid=os.getpid(),
                    started_monotonic=self.started, ended_monotonic=time.monotonic(),
                    elapsed=time.monotonic()-self.started, started_unix=self.observed_at, ended_unix=time.time(),
                    accepted=error is None, reason=reason))
            except BaseException:
                if error is None:
                    raise
                error.add_note('PUBLISHER_CYCLE_DIAGNOSTIC_WRITE_FAILED')

    def observe(self, row, samples):
        first = None
        previous = None
        reason = 'MISSING'
        started_at = datetime.fromisoformat(row['State']['StartedAt'].replace('Z', '+00:00')).timestamp()
        while time.monotonic() < self.deadline:
            current = sample(self.engine, self.binding, row, deadline=self.deadline)
            require(time.monotonic() < self.deadline, 'PUBLISHER_CYCLE_DEADLINE')
            current['observed_monotonic'] = time.monotonic()
            current['observed_unix'] = time.time()
            if current['marker'] is not None:
                value = current['marker']['value']
                require(value <= time.time() + 1 and value >= started_at - 1, 'PUBLISHER_CYCLE_TIMESTAMP')
                if first is None:
                    first = current
                    samples.append(first)
                else:
                    samples[1:] = [current]
                    require(all(first[key] == current[key] for key in ('pid', 'start_ticks', 'namespace', 'mount_id')),
                            'PUBLISHER_CYCLE_PROCESS_CHANGED')
                    require(value >= previous, 'PUBLISHER_CYCLE_REGRESSED')
                    if value > first['marker']['value'] and value >= self.observed_at - 1 and time.time() - value <= SAMPLE_MAX_AGE:
                        require(time.monotonic() < self.deadline, 'PUBLISHER_CYCLE_DEADLINE')
                        return True
                previous = value
                reason = 'NOT_ADVANCING'
            else:
                reason = current['pending']
            time.sleep(min(.05, max(0, self.deadline - time.monotonic())))
        raise ValueError('PUBLISHER_CYCLE_' + reason + '_DEADLINE')
