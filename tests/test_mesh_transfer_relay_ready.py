import importlib.util
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location('mesh_transfer_relay_ready_under_test',
    Path(__file__).parent / 'fixtures/mesh_transfer_relay_ready.py')
ready = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ready)


@pytest.mark.parametrize('seconds', [0, -1, 11, float('inf'), float('nan'), True])
def test_readiness_budget_is_finite_and_bounded(seconds):
    with pytest.raises(ValueError, match='RELAY_READINESS_BUDGET'):
        ready.wait_for_relay(seconds)


def test_connection_readiness_waits_without_sending_business_bytes(monkeypatch):
    clock = [0.0]
    calls = []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *arguments):
            calls.append('closed')

    def connect(address, timeout):
        calls.append((address, timeout))
        if len(calls) == 1:
            raise ConnectionRefusedError()
        return Connection()

    monkeypatch.setattr(ready.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(ready.time, 'sleep', lambda seconds: clock.__setitem__(0, clock[0]+seconds))
    monkeypatch.setattr(ready.socket, 'create_connection', connect)
    ready.wait_for_relay()
    assert calls == [(('127.0.0.1', 19090), .2), (('127.0.0.1', 19090), .2), 'closed']
    assert clock[0] == .05


def test_failed_readiness_does_not_extend_deadline(monkeypatch):
    clock = [0.0]
    calls = []

    def connect(address, timeout):
        calls.append(address)
        raise ConnectionRefusedError()

    monkeypatch.setattr(ready.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(ready.time, 'sleep', lambda seconds: clock.__setitem__(0, clock[0]+seconds))
    monkeypatch.setattr(ready.socket, 'create_connection', connect)
    with pytest.raises(TimeoutError, match='RELAY_NOT_LISTENING_BEFORE_GATEWAY'):
        ready.wait_for_relay(.1)
    assert clock[0] == .1 and len(calls) == 2


def test_unexpected_socket_failure_is_not_retried(monkeypatch):
    def connect(*arguments, **keywords):
        raise PermissionError('denied')

    monkeypatch.setattr(ready.socket, 'create_connection', connect)
    with pytest.raises(PermissionError, match='denied'):
        ready.wait_for_relay()
