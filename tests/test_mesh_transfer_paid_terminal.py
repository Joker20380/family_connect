import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


specification = importlib.util.spec_from_file_location(
    'paid_terminal_fixture', Path(__file__).parent / 'fixtures/mesh_transfer_paid_terminal.py')
terminal = importlib.util.module_from_spec(specification)
specification.loader.exec_module(terminal)


def evidence():
    process = dict(pid=20, ppid=1, start='100', boot='b' * 32, executable='/python',
        uid=['0'] * 4, gid=['0'] * 4, cgroup='0::/system.slice/' + terminal.UNIT,
        argv_sha256=hashlib.sha256(b'/python\0archive\0').hexdigest())
    state = dict(unit=dict(InvocationID='new', MainPID='20'), outcome=dict(ExecMainPID='20'),
                 group=dict(processes=[process]))
    intent = dict(started_at=1, before=dict(unit=dict(InvocationID='', ExecStart=['/python', ['/python', 'archive']])))
    unknown = dict(result='UNKNOWN', error='AssertionError:PAID_SOURCE_CYCLE_NOT_SUCCESSFUL',
                   observed_at=6, observations=[dict(observed_at=3, state=state)])
    records = []
    for index, identifier in enumerate((terminal.START, None, terminal.DEACTIVATED, terminal.FINISHED)):
        record = dict(__CURSOR=str(index), __MONOTONIC_TIMESTAMP=str(index + 1),
            __REALTIME_TIMESTAMP=str((index + 2) * 1000000), _BOOT_ID='b' * 32,
            _UID='0', _GID='0')
        if identifier:
            record.update(MESSAGE_ID=identifier, UNIT=terminal.UNIT, INVOCATION_ID='new',
                          _PID='1', _EXE='/systemd', _TRANSPORT='journal', _SYSTEMD_UNIT='init.scope')
        else:
            record.update(_PID='20', _EXE='/python', _SYSTEMD_UNIT=terminal.UNIT,
                _SYSTEMD_INVOCATION_ID='new', _TRANSPORT='stdout', MESSAGE=json.dumps(terminal.EXPECTED))
        records.append(record)
    records[0].update(JOB_ID='9', JOB_TYPE='start')
    records[-1].update(JOB_ID='9', JOB_TYPE='start', JOB_RESULT='done')
    return intent, unknown, records


def verify(records, live):
    return terminal.verify_journal(records, live, 1, 6, 'b' * 32, '/systemd')


def test_terminal_verifies_retained_live_identity_without_rewriting_unknown():
    intent, unknown, records = evidence()
    original = copy.deepcopy(unknown)
    live = terminal.live_identity(intent, unknown)
    result = verify(records, live)
    assert result['invocation'] == 'new' and result['acknowledgements'] == terminal.EXPECTED
    assert unknown == original and unknown['result'] == 'UNKNOWN'


@pytest.mark.parametrize('index,field,value', [
    (0, '_PID', '20'), (2, '_EXE', '/fake'), (3, 'JOB_RESULT', 'failed'),
    (3, 'JOB_ID', 'other'), (3, 'INVOCATION_ID', 'other'), (1, '_PID', '21'),
    (1, '_EXE', '/wrong'), (1, '_BOOT_ID', 'c' * 32), (1, '_SYSTEMD_UNIT', 'other'),
    (1, 'MESSAGE', '{"gateway-ru":"applied"}'), (1, '_SYSTEMD_INVOCATION_ID', 'other'),
    (2, '__MONOTONIC_TIMESTAMP', '1'), (0, '__REALTIME_TIMESTAMP', '0'),
    (3, '__REALTIME_TIMESTAMP', '7000000'), (3, '__CURSOR', '0'),
])
def test_terminal_rejects_changed_journal_identity_order_and_outcome(index, field, value):
    intent, unknown, records = evidence()
    records[index][field] = value
    with pytest.raises(ValueError):
        verify(records, terminal.live_identity(intent, unknown))


@pytest.mark.parametrize('mode', ['missing-live', 'different-invocation', 'pid-reuse', 'argv', 'foreign-refusal'])
def test_terminal_never_reconstructs_missing_process_evidence(mode):
    intent, unknown, _ = evidence()
    if mode == 'missing-live':
        unknown['observations'] = []
    elif mode == 'foreign-refusal':
        unknown['error'] = 'another failure'
    elif mode == 'argv':
        unknown['observations'][0]['state']['group']['processes'][0]['argv_sha256'] = 'bad'
    else:
        other = copy.deepcopy(unknown['observations'][0])
        if mode == 'different-invocation':
            other['state']['unit']['InvocationID'] = 'other'
        else:
            other['state']['group']['processes'][0]['start'] = '101'
        unknown['observations'].append(other)
    with pytest.raises(ValueError):
        terminal.live_identity(intent, unknown)


def test_terminal_refuses_extra_or_truncated_sequence():
    intent, unknown, records = evidence()
    live = terminal.live_identity(intent, unknown)
    for changed in (records[:-1], records + [records[0]]):
        with pytest.raises(ValueError, match='COMPLETE_FOUR_RECORD'):
            verify(changed, live)


@pytest.mark.parametrize('expires_during_read', [False, True])
def test_observer_source_read_checks_same_budget_before_return(expires_during_read):
    expired = False
    reads = []

    def read(source):
        nonlocal expired
        reads.append(source)
        expired = expires_during_read
        return b'unchanged observer source'

    def remaining():
        if expired:
            raise TimeoutError('original deadline')

    stage = SimpleNamespace(http=SimpleNamespace(read=read,
        digest=lambda raw: hashlib.sha256(raw).hexdigest()))
    budget = SimpleNamespace(remaining=remaining)
    if expires_during_read:
        with pytest.raises(TimeoutError, match='original deadline'):
            terminal.observer_read(stage, budget)
    else:
        assert terminal.observer_read(stage, budget)['sha256'] == hashlib.sha256(
            b'unchanged observer source').hexdigest()
    assert reads == [str(Path(terminal.__file__).resolve())]
