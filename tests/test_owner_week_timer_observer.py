import json
import os
from pathlib import Path
import time

import pytest

from scripts import owner_week_timer_observer as observer


@pytest.mark.parametrize('lost_unref', [False, True])
def test_persistent_observer_references_survive_requests_then_release(tmp_path, monkeypatch, lost_unref):
    monkeypatch.setattr(observer, 'TEST', tmp_path)
    monkeypatch.setattr(observer, 'SOCKET', tmp_path / 'observer.sock')
    monkeypatch.setattr(observer.sandbox, 'guest_boundary', lambda: 'RU')
    log = tmp_path / 'calls.jsonl'
    class FakeBus:
        unique = ':1.23'
        def call(self, member, unit):
            with log.open('a') as output:
                output.write(json.dumps([member, unit]) + '\n')
            if lost_unref and member == 'UnrefUnit':
                raise ValueError('TIMER_DBUS_UnrefUnit:org.freedesktop.DBus.Error.NoReply')
        def close(self):
            pass
    monkeypatch.setattr(observer, 'Bus', FakeBus)
    pid = os.fork()
    if not pid:
        try:
            observer.serve('preview-sandbox-test')
            os._exit(0)
        except Exception:
            os._exit(1)
    try:
        deadline = time.monotonic() + 3
        while not (tmp_path / 'timer-observer.ready.json').exists() and time.monotonic() < deadline:
            time.sleep(.025)
        first = observer.request()
        assert first == observer.request()
        assert first['identity']['pid'] == pid
        assert first['referenced'] == list(observer.UNITS)
        if lost_unref:
            with pytest.raises(json.JSONDecodeError):
                observer.release()
            assert os.waitpid(pid, 0)[1] != 0
            assert (tmp_path / 'timer-observer-release.intent.json').exists()
            assert not (tmp_path / 'timer-observer-release.ack.json').exists()
        else:
            receipt = observer.release()
            assert receipt['exited'] and receipt['referenced'] == []
            assert receipt['released'] == list(observer.UNITS)
            with pytest.raises(ChildProcessError):
                os.waitpid(pid, 0)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        assert [unit for member, unit in calls if member == 'RefUnit'] == list(observer.UNITS)
        assert [unit for member, unit in calls if member == 'UnrefUnit'] == list(observer.UNITS[:1] if lost_unref else observer.UNITS)
        assert set(member for member, unit in calls) == {'RefUnit', 'UnrefUnit', 'GetUnit'}
    finally:
        try:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
        except (ProcessLookupError, ChildProcessError):
            pass


def test_dead_observer_cannot_be_replaced_by_stale_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(observer, 'TEST', tmp_path)
    (tmp_path / 'timer-observer.ready.json').write_text(json.dumps(dict(pid=99999999, starttime='1',
        boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip())))
    with pytest.raises(FileNotFoundError):
        observer.request()


def test_native_observer_keeps_each_operation_in_its_bound_directory(tmp_path, monkeypatch):
    from scripts import owner_week_issuance_execution as execution
    monkeypatch.setattr(execution, 'TEST', tmp_path)
    calls = []
    monkeypatch.setattr(execution, 'native_observation_binding', lambda value: calls.append(value))
    for operation in ('recovery-20261214-120000-01234567', 'recovery-20261214-130000-89abcdef'):
        root = execution.native_observation_root(operation)
        root.mkdir(parents=True)
        (root / 'configuration.json').write_text(json.dumps(dict(operation=operation)))
        assert observer.observation_paths(root) == (root, root / 'timer-observer.sock')
    assert [value['operation'] for value in calls] == [path.name for path in sorted((tmp_path / 'native-issuance').iterdir())]
    with pytest.raises(ValueError, match='NATIVE_ROOT'):
        observer.observation_paths(tmp_path / 'recovery-20261214-120000-01234567')


@pytest.mark.parametrize('operation', ['../recovery-20261214-120000-01234567', 'preview-sandbox-test', '', 'recovery-20261214-120000-0123456g'])
def test_native_observer_does_not_accept_an_arbitrary_operation_path(operation):
    from scripts import owner_week_issuance_execution as execution
    with pytest.raises(ValueError, match='ISSUANCE_NATIVE_OPERATION'):
        execution.native_observation_root(operation)
