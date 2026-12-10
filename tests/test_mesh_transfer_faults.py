import importlib.util
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location('mesh_transfer_faults_under_test',
    Path(__file__).parent / 'fixtures/mesh_transfer_faults.py')
faults = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(faults)


@pytest.fixture
def observer(monkeypatch):
    clock = [100.0]
    saved = []
    calls = []
    responses = []

    def run(path, pin, action):
        calls.append((path, pin, action))
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(faults.time, 'time', lambda: clock[0])
    monkeypatch.setattr(faults.time, 'sleep', lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    monkeypatch.setattr(faults.admission, 'run', run)
    monkeypatch.setattr(faults, 'save', lambda path, value: saved.append((path, value)))
    return clock, saved, calls, responses


@pytest.mark.parametrize('fault', ['first-read', 'first-response'])
def test_busy_native_readback_waits_without_business_replay(observer, fault):
    clock, saved, calls, responses = observer
    responses.extend([ValueError('FIRST_EFFECT_NATIVE_OPERATION_BUSY'), {'result': 'NOT_YET_OBSERVED'},
                      {'result': 'FIRST_AUTHORITATIVE_WRITE', 'operation': 'already-accepted'}])
    result = faults.observe_first_effect({'path': '/plan.json', 'sha256': 'a' * 64}, {'expires_at': 200}, fault)
    assert result == {'result': 'FIRST_AUTHORITATIVE_WRITE', 'operation': 'already-accepted'}
    assert calls == [(Path('/plan.json'), 'a' * 64, 'first-effect')] * 3
    assert clock[0] == 101.0
    assert saved[0][0].name == fault + '-observations.json'
    assert len(saved[0][1]) == 3
    assert saved[0][1][0]['refused'] == 'FIRST_EFFECT_NATIVE_OPERATION_BUSY'
    assert all(record['action'] == 'READ_ONLY' for record in saved[0][1])


@pytest.mark.parametrize('reason', ['FIRST_EFFECT_NATIVE_OWNER_CHANGED', 'OPERATION_BUSY', 'UNKNOWN'])
def test_unrelated_refusal_is_not_retried(observer, reason):
    clock, saved, calls, responses = observer
    responses.append(ValueError(reason))
    with pytest.raises(ValueError, match=reason):
        faults.observe_first_effect({'path': '/plan.json', 'sha256': 'a' * 64}, {'expires_at': 200}, 'first-read')
    assert len(calls) == 1 and clock[0] == 100
    assert saved[0][1] == []


def test_busy_observer_never_extends_original_deadline(observer):
    clock, saved, calls, responses = observer
    responses.extend([ValueError('FIRST_EFFECT_NATIVE_OPERATION_BUSY')] * 2)
    with pytest.raises(ValueError, match='NATIVE_FIRST_WRITE_OBSERVATION_TIMEOUT'):
        faults.observe_first_effect({'path': '/plan.json', 'sha256': 'a' * 64}, {'expires_at': 100.75}, 'first-response')
    assert len(calls) == 2 and clock[0] == 100.75
    assert len(saved[0][1]) == 2


def test_late_success_does_not_pass_original_window(observer, monkeypatch):
    clock, saved, calls, responses = observer

    def late(path, pin, action):
        calls.append(action)
        clock[0] = 201
        return {'result': 'FIRST_AUTHORITATIVE_WRITE'}

    monkeypatch.setattr(faults.admission, 'run', late)
    with pytest.raises(ValueError, match='NATIVE_FIRST_WRITE_OBSERVATION_TIMEOUT'):
        faults.observe_first_effect({'path': '/plan.json', 'sha256': 'a' * 64}, {'expires_at': 200}, 'first-read')
    assert calls == ['first-effect']
    assert saved[0][1][0]['result']['result'] == 'FIRST_AUTHORITATIVE_WRITE'
