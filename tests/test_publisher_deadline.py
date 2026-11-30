from datetime import datetime, timezone
import ast
import importlib
import json
from pathlib import Path
import signal
import threading
import time
from types import SimpleNamespace

import pytest

from control import publisher_cycle as cycle
from control import publisher_deadline as deadline_module
from control.publisher_deadline import APPLICATION_SECONDS, SSH_SECONDS, bounded, remaining


@pytest.fixture
def clock(monkeypatch):
    class Clock:
        now = 0.
        origin = 1900000000

        def advance(self, seconds):
            self.now += seconds

        def value(self, timestamp, pending=None):
            return dict(marker=dict(value=timestamp, mtime_ns=1, inode=1) if timestamp is not None else None,
                        pending=pending, pid=1, start_ticks=2, namespace=3, mount_id=4)

    current = Clock()
    current.api = SimpleNamespace(monotonic=lambda: current.now,
                                  time=lambda: current.origin + current.now, sleep=current.advance)
    monkeypatch.setattr(cycle, 'time', current.api)
    monkeypatch.setattr(deadline_module, 'time', current.api)
    return current


def test_virtual_clock_does_not_patch_unrelated_thread(clock):
    clock.now = 55
    completed = threading.Event()
    def unrelated():
        time.sleep(.01)
        completed.set()
    worker = threading.Thread(target=unrelated)
    worker.start()
    try:
        assert completed.wait(2)
    finally:
        worker.join(2)
    assert not worker.is_alive() and clock.now == 55


def reader(tmp_path, clock, **kwargs):
    binding = dict(binding='synthetic', operation='synthetic', boot='synthetic', runtime='synthetic')
    row = dict(Id='c' * 64, RestartCount=0, State=dict(
        StartedAt=datetime.fromtimestamp(clock.origin-120, timezone.utc).isoformat()))
    return cycle.CycleReader(None, binding, tmp_path, **kwargs), row


def receipt(tmp_path):
    path, = tmp_path.glob('publisher-cycle-*.json')
    return json.loads(path.read_bytes())


@pytest.mark.parametrize('period', [16, 19])
@pytest.mark.parametrize('phase', ['after', 'middle', 'before'])
@pytest.mark.parametrize('window', [15, 45])
def test_full_cycle_phase(tmp_path, monkeypatch, clock, period, phase, window):
    clock.now = {'after': .001, 'middle': period / 2, 'before': period-.01}[phase]
    started = clock.now
    monkeypatch.setattr(cycle, 'sample', lambda *args, **kwargs:
        clock.value(clock.origin + int(clock.now // period)*period))
    observe, row = reader(tmp_path, clock, seconds=window)
    if period-started >= window:
        with pytest.raises(ValueError, match='NOT_ADVANCING_DEADLINE'):
            observe(row)
        assert not receipt(tmp_path)['accepted']
    else:
        assert observe(row)
        result = receipt(tmp_path)
        assert result['accepted'] and len(result['samples']) == 2
        assert result['samples'][1]['marker']['value'] > result['samples'][0]['marker']['value']
        assert result['contract']['sample_max_age_seconds'] == 15
    assert clock.now-started <= window


@pytest.mark.parametrize('update', [None, 56])
def test_stalled_or_after_application_deadline(tmp_path, monkeypatch, clock, update):
    clock.now = 20
    observe, row = reader(tmp_path, clock, deadline=APPLICATION_SECONDS)
    monkeypatch.setattr(cycle, 'sample', lambda *args, **kwargs:
        clock.value(clock.origin + (int(clock.now) if update is not None and clock.now >= update else 0)))
    with pytest.raises(ValueError, match='NOT_ADVANCING_DEADLINE'):
        observe(row)
    result = receipt(tmp_path)
    assert clock.now == 55 and result['elapsed'] == 35 and not result['accepted']
    assert result['contract']['absolute_deadline'] == 55
    assert APPLICATION_SECONDS < SSH_SECONDS == 60


def test_freshness_not_expanded_with_window(tmp_path, monkeypatch, clock):
    values = iter([clock.value(clock.origin), clock.value(clock.origin+1)])
    def sample(*args, **kwargs):
        current = next(values, clock.value(clock.origin+1))
        if clock.now < 20:
            clock.advance(20)
        return current
    observe, row = reader(tmp_path, clock)
    monkeypatch.setattr(cycle, 'sample', sample)
    with pytest.raises(ValueError, match='NOT_ADVANCING_DEADLINE'):
        observe(row)
    result = receipt(tmp_path)
    assert not result['accepted'] and result['samples'][1]['marker']['value'] > result['samples'][0]['marker']['value']
    assert result['elapsed'] == 45 and result['contract']['sample_max_age_seconds'] == 15


@pytest.mark.parametrize('advances', [False, True])
def test_truncate_does_not_reset_window(tmp_path, monkeypatch, clock, advances):
    def sample(*args, **kwargs):
        if 18 <= clock.now < 19:
            return clock.value(None, 'WRITE_WINDOW')
        return clock.value(clock.origin + (19 if advances and clock.now >= 19 else 0))
    observe, row = reader(tmp_path, clock)
    monkeypatch.setattr(cycle, 'sample', sample)
    if advances:
        assert observe(row) and 19 <= receipt(tmp_path)['elapsed'] < 20
    else:
        with pytest.raises(ValueError, match='NOT_ADVANCING_DEADLINE'):
            observe(row)
        assert receipt(tmp_path)['elapsed'] == 45


@pytest.mark.parametrize('kind,reason', [('regressed', 'REGRESSED'), ('future', 'TIMESTAMP'), ('before-start', 'TIMESTAMP')])
def test_invalid_timestamp_refuses(tmp_path, monkeypatch, clock, kind, reason):
    values = iter([clock.origin, {'regressed': clock.origin-1, 'future': clock.origin+100, 'before-start': clock.origin-200}[kind]])
    monkeypatch.setattr(cycle, 'sample', lambda *args, **kwargs: clock.value(next(values)))
    observe, row = reader(tmp_path, clock)
    with pytest.raises(ValueError, match=reason):
        observe(row)
    assert receipt(tmp_path)['reason'] == 'PUBLISHER_CYCLE_' + reason


def test_identity_checks_consume_same_window(tmp_path, monkeypatch, clock):
    observe, row = reader(tmp_path, clock, deadline=55)
    def prepare():
        clock.advance(40)
        return row
    monkeypatch.setattr(cycle, 'sample', lambda *args, **kwargs: clock.value(clock.origin+40))
    with pytest.raises(ValueError, match='NOT_ADVANCING_DEADLINE'):
        observe(row, prepare=prepare)
    assert receipt(tmp_path)['elapsed'] == 45


def test_late_io_cannot_publish_pass(tmp_path, monkeypatch, clock):
    observe, row = reader(tmp_path, clock, deadline=21)
    def sample(*args, deadline):
        assert deadline == 21
        current = clock.value(clock.origin + int(clock.now))
        clock.advance(11)
        return current
    monkeypatch.setattr(cycle, 'sample', sample)
    with pytest.raises(ValueError, match='CYCLE_DEADLINE'):
        observe(row)
    assert not receipt(tmp_path)['accepted']


def test_api_remaining_budget_includes_both_inspects(monkeypatch, clock):
    monkeypatch.syspath_prepend(str(Path(__file__).parent / 'fixtures'))
    module = importlib.import_module('docker_authz_checks')
    timeouts = []
    class Channel:
        def settimeout(self, seconds):
            timeouts.append(seconds)
        def connect(self, path):
            clock.advance(1)
    class Connection:
        def __init__(self, *args, **kwargs):
            pass
        def request(self, *args):
            clock.advance(1)
        def getresponse(self):
            return self
        status = 200
        def read(self, size):
            clock.advance(1)
            return b'{}'
        def close(self):
            pass
    monkeypatch.setattr(module.socket, 'socket', lambda *args: Channel())
    monkeypatch.setattr(module.http.client, 'HTTPConnection', Connection)
    api = module.API('synthetic', deadline=5)
    assert api.call('GET', '/first')[0] == 200
    with pytest.raises(ValueError, match='IO_DEADLINE'):
        api.call('GET', '/second')
    assert timeouts == [5, 2]


def test_real_io_alarm_preserves_outer_deadline():
    started = time.monotonic()
    with pytest.raises(ValueError, match='OUTER_DEADLINE'):
        with bounded(started+.04, 'OUTER_DEADLINE'):
            with bounded(started+5, 'INNER_DEADLINE'):
                time.sleep(.3)
    assert time.monotonic()-started < 2
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0


def test_diagnostic_failure_keeps_primary(tmp_path, monkeypatch, clock):
    observe, row = reader(tmp_path, clock)
    original = ValueError('PUBLISHER_CYCLE_TIMESTAMP')
    def failed_sample(*args, **kwargs):
        raise original
    def failed_receipt(*args):
        raise PermissionError('synthetic')
    monkeypatch.setattr(cycle, 'sample', failed_sample)
    monkeypatch.setattr(cycle, 'publish', failed_receipt)
    with pytest.raises(ValueError) as caught:
        observe(row)
    assert caught.value is original
    assert caught.value.__notes__ == ['PUBLISHER_CYCLE_DIAGNOSTIC_WRITE_FAILED']


def test_expired_budget_never_renews(clock):
    clock.now = 55
    with pytest.raises(ValueError, match='READER_APPLICATION_DEADLINE'):
        remaining(55, 20, 'READER_APPLICATION_DEADLINE')


def test_committed_ssh_envelope_stays_sixty_seconds():
    source = Path(__file__).parent / 'fixtures/application_vm_qualification.py'
    calls = [node for node in ast.walk(ast.parse(source.read_text())) if isinstance(node, ast.Call)
             and node.args and isinstance(node.args[0], ast.Constant)
             and node.args[0].value == 'python3 /opt/application_readback.py']
    assert len(calls) == 1
    assert next(keyword.value.value for keyword in calls[0].keywords if keyword.arg == 'seconds') == SSH_SECONDS == 60


@pytest.mark.parametrize('duration', [54, 56])
def test_whole_application_boundary(tmp_path, monkeypatch, clock, capsys, duration):
    monkeypatch.syspath_prepend(str(Path(__file__).parent / 'fixtures'))
    module = importlib.import_module('application_readback')
    monkeypatch.setattr(module, 'time', clock.api)
    def read_application(deadline):
        assert deadline == 55
        clock.advance(duration)
        return dict(synthetic=True)
    monkeypatch.setattr(module, 'read_application', read_application)
    if duration > 55:
        with pytest.raises(ValueError, match='READER_APPLICATION_DEADLINE'):
            module.main()
        output = capsys.readouterr()
        assert output.out == ''
        assert json.loads(output.err)['application_observation']['accepted'] is False
    else:
        module.main()
        result = json.loads(capsys.readouterr().out)
        assert result['application_observation']['accepted'] and result['application_observation']['elapsed'] == 54
