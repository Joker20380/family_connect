"""Offline collector continuity; no claim of complete kernel exec history."""

import copy
import json
import os
import queue
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

import pytest

from scripts import owner_week_process_evidence as evidence
from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_validator as validator
from scripts import owner_week_issuance_acceptance as acceptance
from test_owner_week_issuance_launch import composition
from test_owner_week_issuance_publication import monitor_boundaries


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    original = subprocess.Popen
    def forbidden(*args, **kwargs):
        raise AssertionError('EXTERNAL_EFFECT_FORBIDDEN')
    def local_only(command, *args, **kwargs):
        assert Path(command[2]) == Path(__file__).parent / 'fixtures/local_short_exec.py'
        assert kwargs['executable'] == sys.executable
        return original(command, *args, **kwargs)
    monkeypatch.setattr(subprocess, 'Popen', local_only)
    monkeypatch.setattr(subprocess, 'run', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)


def journal(report):
    events = []
    evidence.retain_batch({}, events, dict(schema='process-batch-v2', observations=report['runtime_processes'], events=[]))
    report['process_journal'].update(events=events, sha256=evidence.digest(events))
    return events


@pytest.mark.parametrize('defect', ['missing', 'duplicate', 'digest', 'sequence-bool', 'foreign-before',
    'foreign-after', 'foreign-boot', 'foreign-pid', 'time', 'divergent', 'unknown', 'overflow', 'incomplete'])
def test_transition_tampering_refused(monkeypatch, defect):
    report = composition(monkeypatch)
    parent, child = report['runtime_processes']
    report['runtime_processes'].insert(1, dict(child, argv=parent['argv'], fork_no_exec=True,
        observation_start_ns=9200000000, observed_monotonic_ns=9200001000))
    events = journal(report)
    assert validator.validate_substantive(report)
    if defect == 'missing': events.clear()
    elif defect == 'duplicate': events.append(copy.deepcopy(events[0]))
    elif defect == 'digest': report['process_journal']['sha256'] = 'f' * 64
    elif defect == 'sequence-bool': events[0]['sequence'] = True
    elif defect == 'foreign-before': events[0]['before_sha256'] = 'f' * 64
    elif defect == 'foreign-after': events[0]['after_sha256'] = 'f' * 64
    elif defect == 'foreign-boot': events[0]['boot_id'] = 'foreign'
    elif defect == 'foreign-pid': events[0]['pid'] = 999
    elif defect == 'time': events[0]['observed_monotonic_ns'] += 1
    elif defect == 'divergent': report['process_journal'] = {}
    elif defect in ('unknown', 'overflow'): events[0]['kind'] = defect.upper()
    elif defect == 'incomplete': report['process_journal']['complete'] = False
    if defect not in ('digest', 'divergent'):
        report['process_journal']['sha256'] = evidence.digest(events)
    with pytest.raises((ValueError, KeyError)):
        validator.validate_substantive(report)
    assert acceptance.classify(1, report, report['cleanup'])['transaction_observation'] == 'COMMITTED'


@pytest.mark.parametrize('defect', ['missing', 'lost-reference', 'duplicate-reference', 'wrong-identity',
    'not-exited', 'bool-exited', 'early-release', 'wrong-boot', 'wrong-operation', 'journal', 'writer', 'timer'])
def test_reference_lifetime_final_gate(monkeypatch, defect):
    report = composition(monkeypatch)
    final = report['reference_release']
    if defect == 'missing': del report['reference_release']
    elif defect == 'lost-reference': final['held']['referenced'].pop()
    elif defect == 'duplicate-reference': final['release']['released'].append(execution.UNITS[0])
    elif defect == 'wrong-identity': final['release']['identity'] = dict(pid=77)
    elif defect == 'not-exited': final['release']['exited'] = False
    elif defect == 'bool-exited': final['release']['exited'] = 1
    elif defect == 'early-release': final['before_monotonic_ns'] = 1
    elif defect == 'wrong-boot': final['boot_id'] = 'foreign'
    elif defect == 'wrong-operation': final['operation'] = 'foreign'
    elif defect == 'journal': final['journal_sha256'] = 'f' * 64
    elif defect == 'writer': final['states']['units'][execution.RENEWAL]['MainPID'] = '77'
    elif defect == 'timer': final['states']['units'][execution.UNITS[0]]['ActiveState'] = 'active'
    with pytest.raises((ValueError, KeyError)):
        validator.validate_physical(report)


def test_batch_preserves_before_after_and_fatal(monkeypatch):
    report = composition(monkeypatch)
    parent, child = report['runtime_processes']
    def reader(directory, allowed, boot_id, **kwargs):
        if directory.name == '102':
            kwargs['on_state'](dict(pid=102, fork_no_exec=True))
            raise ValueError('PROCESS_UNSTABLE_SNAPSHOT')
        if directory.name == '103':
            raise OSError('injected I/O failure')
        return parent if directory.name == '100' else child
    monkeypatch.setattr(evidence, 'read_process', reader)
    batch = evidence.sample(map(Path, ['100', '102', '101', '103']), [], 'boot')
    assert batch['observations'] == [parent, child] and len(batch['events']) == 2 and batch['fatal'] is True
    assert batch['events'][-1]['reason'] == 'OSError'


def test_pre_post_pre_not_lost_by_deduplication(monkeypatch):
    report = composition(monkeypatch)
    parent, child = report['runtime_processes']
    before = dict(child, argv=parent['argv'], fork_no_exec=True,
        observation_start_ns=9200000000, observed_monotonic_ns=9200001000)
    again = dict(before, observation_start_ns=9500000000, observed_monotonic_ns=9500001000)
    rows, events = {}, []
    evidence.retain_batch(rows, events, dict(schema='process-batch-v2', observations=[parent, before, child, again], events=[]))
    assert len(rows) == 4 and len(events) == 2
    report['runtime_processes'][:] = list(rows.values())
    report['process_journal'].update(events=events, sha256=evidence.digest(events))
    with pytest.raises(ValueError, match='LIFECYCLE_PROC_EXEC_CONTRADICTION'):
        validator.validate_substantive(report)


def test_fatal_scan_preserves_completed_rows(monkeypatch):
    row = composition(monkeypatch)['runtime_processes'][0]
    monkeypatch.setattr(evidence, 'read_process', lambda *args, **kwargs: row)
    def directories():
        yield Path('100')
        raise OSError('private pathname must not be persisted')
    batch = evidence.sample(directories(), [], 'boot')
    assert batch['observations'] == [row] and batch['fatal'] is True
    assert batch['events'][0]['reason'] == 'OSError'
    assert 'private pathname' not in json.dumps(batch)


def test_exit_before_first_identity_is_not_silently_skipped(monkeypatch):
    def vanished(*args, **kwargs): raise ProcessLookupError('already gone')
    monkeypatch.setattr(evidence, 'read_process', vanished)
    batch = evidence.sample([Path('123')], [], 'boot')
    assert batch['observations'] == [] and len(batch['events']) == 1
    assert batch['events'][0]['kind'] == 'DISCOVERY_GAP' and batch['events'][0]['outcome'] == 'UNKNOWN'


def test_event_overflow_never_completes(monkeypatch):
    events = []
    for index in range(4096):
        evidence.append_event(events, dict(kind='UNRESOLVED_READ', index=index))
    with pytest.raises(ValueError, match='PROCESS_EVENT_OVERFLOW'):
        evidence.append_event(events, dict(kind='UNRESOLVED_READ'))
    assert len(events) == 4096


@pytest.mark.parametrize('fatal', [False, True])
def test_monitor_keeps_rows_and_transaction(tmp_path, monkeypatch, fatal):
    monitor_boundaries(tmp_path, monkeypatch)
    report = composition(monkeypatch)
    parent, child = report['runtime_processes']
    (tmp_path / 'coordinator').mkdir()
    execution.sandbox.save(tmp_path / 'coordinator/transaction.json',
        dict(operation_id='scheduled-offline', state='COMMITTED', commit_decided=True))
    count = 0
    def sample():
        nonlocal count
        count += 1
        if count == 2:
            time.sleep(.13)
            ready = json.loads((tmp_path / 'issuance-monitor.ready.json').read_text())
            execution.sandbox.save(tmp_path / 'issuance-monitor.stop.json', ready['identity'])
        return dict(schema='process-batch-v2', observations=[parent, child], fatal=fatal,
            events=[dict(kind='UNRESOLVED_READ', outcome='UNKNOWN')] if count == 1 else [])
    monkeypatch.setattr(execution, 'process_sample', sample)
    if fatal:
        with pytest.raises(ValueError): execution.monitor('preview-sandbox-test')
    else:
        execution.monitor('preview-sandbox-test')
    result = json.loads((tmp_path / 'issuance-monitor.result.json').read_text())
    assert result['runtime_processes'] == [parent, child] and len(result['process_journal']['events']) == 1
    if not fatal:
        assert result['transactions'][-1]['state'] == 'COMMITTED' and result['sample_count'] > 1
        assert result['status'] == 'PASS'
    else:
        assert result['status'] == 'UNKNOWN' and result['process_journal']['complete'] is False


def test_finish_holds_references_until_explicit_release(tmp_path, monkeypatch):
    identity = dict(pid=987654, starttime='1', boot='boot')
    held = dict(status='PASS', identity=identity, referenced=list(execution.UNITS))
    ready = dict(references=held, route=dict(identity=identity), monitor=dict(identity=identity))
    monkeypatch.setattr(execution, 'TEST', tmp_path)
    monkeypatch.setattr(execution, 'observation_health', lambda: ready)
    monkeypatch.setattr(execution, 'wait_file', lambda *args, **kwargs: dict(status='PASS', identity=identity))
    monkeypatch.setattr(execution.os, 'waitpid', lambda *args: (987654, 0))
    monkeypatch.setattr(execution.references, 'request', lambda: held)
    def forbidden(): raise AssertionError('EARLY_UNREF')
    monkeypatch.setattr(execution.references, 'release', forbidden)
    result = execution.finish_observation()
    assert result['timer']['held'] == held and result['timer']['monitors_exited'] is True
    assert 'release' not in result['timer']


@pytest.mark.parametrize('active', [False, True])
def test_guest_final_readback_precedes_unref(tmp_path, monkeypatch, active):
    report = composition(monkeypatch)
    monkeypatch.setattr(execution, 'TEST', tmp_path)
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(execution, 'marker', lambda: dict(operation=report['sandbox_operation']))
    execution.sandbox.save(tmp_path / 'issuance-cleanup-stop.intent.json', dict(outcome='UNKNOWN'))
    calls = []
    def held():
        calls.append('held')
        return report['timer_observation']['held']
    def snapshot():
        calls.append('four-unit-readback')
        value = copy.deepcopy(report['reference_release']['states'])
        if active: value['units'][execution.RENEWAL]['MainPID'] = '77'
        return value
    def release():
        calls.append('unref-exit')
        return report['reference_release']['release']
    monkeypatch.setattr(execution.references, 'request', held)
    monkeypatch.setattr(execution.references, 'release', release)
    monkeypatch.setattr(execution, 'unit_snapshot', snapshot)
    request = dict(journal_sha256='a' * 64)
    if active:
        with pytest.raises(ValueError, match='ISSUANCE_RELEASE_WITH_ACTIVE_UNITS'):
            execution.guest_action('issuance-references-release', request)
        assert calls == ['held', 'four-unit-readback']
    else:
        execution.guest_action('issuance-references-release', request)
        assert calls == ['held', 'four-unit-readback', 'unref-exit']
    with pytest.raises(FileExistsError):
        execution.guest_action('issuance-references-release', request)


def test_real_bounded_short_exec_stress(tmp_path, monkeypatch):
    fixture = str(Path(__file__).parent / 'fixtures/local_short_exec.py')
    original = evidence.executable
    monitor_boundaries(tmp_path, monkeypatch)
    monkeypatch.setattr(evidence, 'executable', original)
    batches = queue.Queue(maxsize=16)
    failures = []
    delivered = []
    def queued_sample():
        try:
            batch = batches.get(timeout=.01)
        except queue.Empty:
            return dict(schema='process-batch-v2', observations=[], events=[])
        delivered.append(batch)
        return batch
    monkeypatch.setattr(execution, 'process_sample', queued_sample)
    def image(path):
        if str(path) == '/opt/apps/family_connect/friends-access/venv/bin/python':
            return original(sys.executable)
        return original(path)
    monkeypatch.setattr(evidence, 'executable', image)
    def monitor():
        try: execution.monitor('preview-sandbox-test')
        except Exception as error: failures.append(str(error))
    worker = threading.Thread(target=monitor)
    worker.start()
    ready_deadline = time.monotonic() + 3
    while not (tmp_path / 'issuance-monitor.ready.json').exists():
        assert worker.is_alive() and time.monotonic() < ready_deadline
        time.sleep(.002)
    (tmp_path / 'coordinator').mkdir()
    execution.sandbox.save(tmp_path / 'coordinator/transaction.json',
        dict(operation_id='scheduled-offline', state='COMMITTED', commit_decided=True))
    own = Path('/proc') / str(os.getpid())
    own_argv = [part.decode() for part in (own / 'cmdline').read_bytes().split(b'\0') if part]
    before_fds = len(list(Path('/proc/self/fd').iterdir()))
    totals = dict(real_processes=0, ambiguous_transitions=0, confirmed_helper_exec=0, retained_rows=0,
                  lost_rows=0, false_pass=0, premature_monitor_exits=0)
    for iteration in range(12):
        root = tmp_path / str(iteration)
        root.mkdir()
        command = [sys.executable, '-I', fixture, '--config', str(root / 'controller-fleet.json')]
        process = subprocess.Popen(command, executable=sys.executable, env={'PATH': '/usr/bin:/bin'})
        totals['real_processes'] += 2
        try:
            deadline = time.monotonic() + 4
            while not (root / 'child').exists():
                assert time.monotonic() < deadline
                time.sleep(.002)
            child = int((root / 'child').read_text())
            directory = Path('/proc') / str(child)
            before = evidence.read_process(directory, [command], 'local')
            assert before['fork_no_exec'] is True
            def transition(path):
                if Path(path).parent == directory and not (root / 'go').exists():
                    (root / 'go').touch()
                    if iteration % 2:
                        process.wait(timeout=4)
                    else:
                        while (directory / 'cmdline').read_bytes().split(b'\0')[0] != b'/bin/sleep':
                            assert time.monotonic() < deadline
                            time.sleep(.001)
                return original(path)
            monkeypatch.setattr(evidence, 'executable', transition)
            batch = evidence.sample([own, directory, own], [command, own_argv], 'local')
            assert len(batch['observations']) == 2 and len(batch['events']) == 1
            assert batch['events'][0]['outcome'] == 'UNKNOWN' and not batch['fatal']
            batches.put_nowait(batch)
            assert worker.is_alive()
            totals['retained_rows'] += len(batch['observations'])
            totals['ambiguous_transitions'] += 1
            if not iteration % 2:
                after = evidence.read_process(directory, [['/bin/sleep', '0.2']], 'local')
                assert after['fork_no_exec'] is False and after['starttime'] == before['starttime']
                totals['confirmed_helper_exec'] += 1
        finally:
            (root / 'go').touch()
            process.wait(timeout=4)
            monkeypatch.setattr(evidence, 'executable', original)
    while len(delivered) < 12 and worker.is_alive() and time.monotonic() < ready_deadline + 12:
        time.sleep(.005)
    identity = json.loads((tmp_path / 'issuance-monitor.ready.json').read_text())['identity']
    execution.sandbox.save(tmp_path / 'issuance-monitor.stop.json', identity)
    worker.join(3)
    assert not worker.is_alive() and not failures and len(delivered) == 12
    result = json.loads((tmp_path / 'issuance-monitor.result.json').read_text())
    assert result['status'] == 'PASS' and result['transactions'][-1]['state'] == 'COMMITTED'
    assert len(result['process_journal']['events']) == 12 and result['runtime_processes']
    report = composition(monkeypatch)
    report['process_journal'] = report['timer_observation']['process_journal'] = result['process_journal']
    with pytest.raises(ValueError, match='PROCESS_TRANSITION_UNRESOLVED'):
        validator.validate_substantive(report)
    assert acceptance.classify(1, report, report['cleanup'])['transaction_observation'] == 'COMMITTED'
    assert len(list(Path('/proc/self/fd').iterdir())) == before_fds
    totals.update(fd_delta=0, child_leaks=0)
    print('R2_STRESS ' + json.dumps(totals, sort_keys=True))
