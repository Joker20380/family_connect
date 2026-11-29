import copy
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import time

import pytest

from control import publisher_cycle as cycle
from control.publisher_lifecycle import contract
from control.publisher_resume import Publisher


@pytest.fixture
def binding(tmp_path):
    return contract(dict(name='publisher', networks=['private', 'front'], spec=dict(
        Image='sha256:' + 'a' * 64, Cmd=['sh', '-ec', 'date +%s > /tmp/publisher-cycle'],
        HostConfig=dict(NetworkMode='private', RestartPolicy=dict(Name='no'), Tmpfs={'/tmp': ''},
                        ReadonlyRootfs=True, CgroupParent='fccold.slice'))), 'b' * 32,
        Path('/proc/sys/kernel/random/boot_id').read_text().strip(), str(tmp_path / 'runtime'))


@pytest.fixture
def row(binding):
    return dict(Id='c' * 64, Name='/publisher', Created='created', Image=binding['spec']['Image'],
        Config={key: value for key, value in binding['spec'].items() if key != 'HostConfig'},
        HostConfig=binding['spec']['HostConfig'], Mounts=[], RestartCount=0,
        State=dict(Pid=os.getpid(), Running=True, StartedAt=datetime.fromtimestamp(time.time() - 5, timezone.utc).isoformat()),
        NetworkSettings=dict(Networks={}))


def test_marker_real_files(tmp_path):
    descriptor = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        assert cycle.marker(descriptor) == (None, 'MISSING')
        target = tmp_path / 'publisher-cycle'
        target.write_bytes(b'')
        assert cycle.marker(descriptor) == (None, 'WRITE_WINDOW')
        target.write_bytes(b'1234567890\n')
        assert cycle.marker(descriptor)[0]['value'] == 1234567890
        for raw, reason in ((b'abc\n', 'FORMAT'), (b'1' * 33, 'FILE_SIZE')):
            target.write_bytes(raw)
            with pytest.raises(ValueError, match='PUBLISHER_CYCLE_' + reason):
                cycle.marker(descriptor)
        target.unlink()
        os.mkfifo(target)
        with pytest.raises(ValueError, match='FILE_TYPE'):
            cycle.marker(descriptor)
        target.unlink()
        target.symlink_to('/etc/passwd')
        with pytest.raises(OSError) as raised:
            cycle.marker(descriptor)
        assert raised.value.errno == errno.ELOOP
    finally:
        os.close(descriptor)


def test_truncate_write_interval_retries(tmp_path, monkeypatch):
    target = tmp_path / 'publisher-cycle'
    target.write_bytes(b'1234567890\n')
    descriptor = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    read = os.read
    def racing_read(opened, count):
        raw = read(opened, count)
        target.write_bytes(b'1234567891\n')
        return raw
    monkeypatch.setattr(os, 'read', racing_read)
    try:
        assert cycle.marker(descriptor) == (None, 'WRITE_WINDOW')
    finally:
        os.close(descriptor)


@pytest.mark.parametrize('field,value,reason', [
    ('Id', 'd' * 64, 'CONTAINER_CHANGED'), ('RestartCount', 1, 'PROCESS_STATE'),
    ('Image', 'sha256:' + 'e' * 64, 'CONTAINER_CHANGED')])
def test_container_drift(row, binding, field, value, reason):
    changed = copy.deepcopy(row)
    changed[field] = value
    with pytest.raises(ValueError, match=reason):
        cycle.validate(changed, binding, row)


@pytest.mark.parametrize('field', ['operation', 'runtime', 'boot'])
def test_wrong_binding(row, binding, field):
    changed = copy.deepcopy(binding)
    changed[field] = 'wrong'
    with pytest.raises(ValueError, match='BINDING_DIGEST'):
        cycle.validate(row, changed, row)


def observed(value, pending=None, pid=1):
    return dict(marker=dict(value=value, mtime_ns=value, inode=2) if value is not None else None,
                pending=pending, pid=pid, start_ticks=3, namespace=4, mount_id=5)


def test_progress_and_complete_result_stability(tmp_path, binding, row, monkeypatch):
    now = int(time.time())
    samples = iter([observed(None, 'WRITE_WINDOW'), observed(now - 1), observed(now),
                    observed(now - 1), observed(now)])
    monkeypatch.setattr(cycle, 'sample', lambda *args, **kwargs: next(samples))
    monkeypatch.setattr(cycle.time, 'sleep', lambda seconds: None)
    adapter = Publisher(None, None, binding, None)
    original = adapter.result(row)
    assert cycle.CycleReader(None, binding, tmp_path)(row)
    assert cycle.CycleReader(None, binding, tmp_path)(row)
    assert adapter.result(row) == original
    receipts = [json.loads(path.read_bytes()) for path in tmp_path.glob('publisher-cycle-*.json')]
    assert len(receipts) == 2 and all(receipt['samples'][1]['marker']['value'] > receipt['samples'][0]['marker']['value'] for receipt in receipts)
    assert 'samples' not in original and 'mtime_ns' not in original


@pytest.mark.parametrize('reason', ['MISSING', 'WRITE_WINDOW', 'NOT_ADVANCING'])
def test_pending_is_bounded_not_pass(tmp_path, binding, row, monkeypatch, reason):
    current = observed(int(time.time())) if reason == 'NOT_ADVANCING' else observed(None, reason)
    monkeypatch.setattr(cycle, 'sample', lambda *args, **kwargs: current)
    with pytest.raises(ValueError, match=reason + '_DEADLINE'):
        cycle.CycleReader(None, binding, tmp_path, seconds=.02)(row)
    receipt, = [json.loads(path.read_bytes()) for path in tmp_path.glob('publisher-cycle-*.json')]
    assert not receipt['accepted'] and receipt['reason'].endswith(reason + '_DEADLINE')


def test_process_replaced_between_samples(tmp_path, binding, row, monkeypatch):
    now = int(time.time())
    samples = iter([observed(now - 1), observed(now, pid=2)])
    monkeypatch.setattr(cycle, 'sample', lambda *args, **kwargs: next(samples))
    with pytest.raises(ValueError, match='PROCESS_CHANGED'):
        cycle.CycleReader(None, binding, tmp_path)(row)


@pytest.mark.parametrize('status,reason', [(404, 'INSPECT_FAILED'), (500, 'INSPECT_FAILED')])
def test_inspect_failure_not_missing_marker(row, binding, status, reason):
    class Engine:
        def call(self, *args, **kwargs):
            return status, b'{}'
    with pytest.raises(ValueError, match=reason):
        cycle.sample(Engine(), binding, row)


def test_permission_is_not_retry(row, binding, monkeypatch):
    class Engine:
        def call(self, *args, **kwargs):
            return 200, json.dumps(row).encode()
    def refused(*args):
        raise PermissionError(errno.EACCES, 'private text not copied')
    monkeypatch.setattr(os, 'pidfd_open', refused)
    with pytest.raises(ValueError, match='PUBLISHER_CYCLE_PERMISSION') as raised:
        cycle.sample(Engine(), binding, row)
    assert 'private' not in str(raised.value)


def test_dead_process_never_reads_root(row, binding, monkeypatch):
    class Engine:
        def call(self, *args, **kwargs):
            return 200, json.dumps(row).encode()
    monkeypatch.setattr(cycle.select, 'select', lambda *args: ([1], [], []))
    with pytest.raises(ValueError, match='PROCESS_EXITED'):
        cycle.sample(Engine(), binding, row)
