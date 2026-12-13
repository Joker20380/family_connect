import multiprocessing
import os

import pytest

from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_service_sandbox as sandbox


def fields(action='acquire', operation=None):
    return dict(operation=operation or 'scheduled-1797160000-' + '2' * 16, action=action, role='NL1',
        request_sha256='a' * 64, sandbox_operation='preview-sandbox-' + '1' * 16,
        generation='new', connection='127.0.0.1 3333 127.0.0.1 22')


def contender(directory, request, entered, release, output, pause):
    original = sandbox.save
    def save(path, record, *arguments, **keywords):
        if pause and str(path).endswith('.intent.json'):
            entered.set()
            assert release.wait(5)
        return original(path, record, *arguments, **keywords)
    sandbox.save = save
    try:
        token = issuance.DispatchJournal(directory).intent(**request)
        output.put(('accepted', token))
    except Exception as error:
        output.put(('refused', str(error)))


@pytest.mark.parametrize('action,new_operation', [('acquire', False), ('quiesce', False), ('acquire', True)])
def test_independent_descriptors_serialize_pending_scan_and_durable_intent(tmp_path, action, new_operation):
    context = multiprocessing.get_context('fork')
    entered, release, output = context.Event(), context.Event(), context.Queue()
    first = context.Process(target=contender, args=(tmp_path, fields(), entered, release, output, True))
    second_fields = fields(action, 'scheduled-1797160001-' + '3' * 16 if new_operation else None)
    second = context.Process(target=contender, args=(tmp_path, second_fields, entered, release, output, False))
    first.start()
    try:
        assert entered.wait(5)
        second.start()
        second.join(.3)
        release.set()
        first.join(5)
        second.join(5)
        assert first.exitcode == second.exitcode == 0
        results = [output.get(timeout=2), output.get(timeout=2)]
        assert sorted(entry[0] for entry in results) == ['accepted', 'refused']
        assert len(list(tmp_path.glob('*.intent.json'))) == 1
    finally:
        release.set()
        for process in (first, second):
            if process.pid is not None:
                if process.is_alive():
                    process.terminate()
                process.join(5)


def write_then_exit(directory):
    issuance.DispatchJournal(directory).intent(**fields())
    os._exit(0)


@pytest.mark.parametrize('ack', [None, 'UNKNOWN', 'PASS'])
def test_process_exit_lost_ack_and_confirmed_ack_continuation(tmp_path, ack):
    context = multiprocessing.get_context('fork')
    process = context.Process(target=write_then_exit, args=(tmp_path,))
    process.start()
    process.join(5)
    assert process.exitcode == 0
    journal = issuance.DispatchJournal(tmp_path)
    token = next(tmp_path.glob('*.intent.json')).name.removesuffix('.intent.json')
    if ack:
        journal.acknowledge(token, response_sha256='b' * 64, returncode=0 if ack == 'PASS' else 2, outcome=ack)
    if ack == 'PASS':
        journal.intent(**fields('quiesce'))
    else:
        with pytest.raises(Exception, match='ISSUANCE_UNRESOLVED_INTENT'):
            journal.intent(**fields('quiesce'))
    with pytest.raises(Exception, match='ISSUANCE_UNKNOWN_NO_REPLAY'):
        journal.intent(**fields())


def hold_after_intent(directory, entered):
    import time
    original = sandbox.save
    def save(path, record, *arguments, **keywords):
        original(path, record, *arguments, **keywords)
        entered.set()
        time.sleep(20)
    sandbox.save = save
    issuance.DispatchJournal(directory).intent(**fields())


def test_sigkill_releases_flock_but_does_not_erase_unknown_intent(tmp_path):
    context = multiprocessing.get_context('fork')
    entered = context.Event()
    process = context.Process(target=hold_after_intent, args=(tmp_path, entered))
    process.start()
    try:
        assert entered.wait(5)
        process.kill()
        process.join(5)
        assert process.exitcode == -9
        with pytest.raises(Exception, match='ISSUANCE_UNRESOLVED_INTENT'):
            issuance.DispatchJournal(tmp_path).intent(**fields('quiesce'))
    finally:
        if process.is_alive():
            process.kill()
        process.join(5)


def test_failure_after_durable_intent_keeps_unknown(tmp_path, monkeypatch):
    original = sandbox.save
    def failed(path, record, *arguments, **keywords):
        original(path, record, *arguments, **keywords)
        raise OSError('injected-after-durable-intent')
    monkeypatch.setattr(sandbox, 'save', failed)
    with pytest.raises(OSError):
        issuance.DispatchJournal(tmp_path).intent(**fields())
    monkeypatch.setattr(sandbox, 'save', original)
    with pytest.raises(Exception, match='ISSUANCE_UNRESOLVED_INTENT'):
        issuance.DispatchJournal(tmp_path).intent(**fields('quiesce'))
