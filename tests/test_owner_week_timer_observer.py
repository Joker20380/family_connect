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
