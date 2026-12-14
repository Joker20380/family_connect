import json
import os
import socket
import subprocess
import time

import pytest

from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_validator as validator
from test_owner_week_issuance_launch import composition
from test_owner_week_issuance_publication import monitor_boundaries


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NATIVE_EFFECT_FORBIDDEN')
    for name in ('run', 'Popen'):
        monkeypatch.setattr(subprocess, name, forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)


def ready(tmp_path, monkeypatch):
    monitor_boundaries(tmp_path, monkeypatch)
    identity = dict(pid=495, starttime='2672', boot=execution.boot())
    execution.sandbox.save(tmp_path / 'issuance-observation.ack.json',
        dict(route=dict(identity=dict(identity, pid=494)), monitor=dict(identity=identity)))
    def vanished(pid):
        if pid == 494:
            return identity['starttime']
        raise FileNotFoundError('/proc/495/stat')
    monkeypatch.setattr(execution.sandbox, 'process_start', vanished)
    monkeypatch.setattr(execution, 'journal_records', lambda: {})
    monkeypatch.setattr(execution, 'diagnostic_snapshot', execution.unit_snapshot)


@pytest.mark.parametrize('present', [False, True])
def test_exited_monitor_still_refuses_status_and_activation(tmp_path, monkeypatch, present):
    ready(tmp_path, monkeypatch)
    if present:
        execution.sandbox.save(tmp_path / 'issuance-monitor.result.json', dict(status='UNKNOWN'))
    for action in ('issuance-status', 'issuance-activate', 'issuance-observe-stop'):
        with pytest.raises(ValueError, match='ISSUANCE_OBSERVER_(LOST|EARLY_EXIT)'):
            execution.guest_action(action, dict(consumer='renewal'))
    assert not (tmp_path / 'issuance-activate-renewal.intent.json').exists()


@pytest.mark.parametrize('size', [0, 100, 200000, 250000])
def test_export_distinguishes_absent_small_and_large_receipt(tmp_path, monkeypatch, size):
    ready(tmp_path, monkeypatch)
    receipt = tmp_path / 'issuance-monitor.result.json'
    if size:
        receipt.write_text(json.dumps(dict(status='UNKNOWN', padding='x' * size)))
    result = execution.guest_action('issuance-evidence', {})
    manifest = result['file_manifest'][receipt.name]
    assert result['observation_diagnostics']['outcome'] == 'UNKNOWN'
    assert result['observation_diagnostics']['snapshot']['units']
    if not size:
        assert manifest['state'] == 'ABSENT_ON_DISK'
    else:
        raw = receipt.read_bytes()
        assert manifest['bytes'] == len(raw)
        assert manifest['sha256'] == execution.issuance.core.digest(raw)
        assert manifest['state'] == ('OMITTED_FROM_EXPORT' if size >= 200000 else 'PRESENT')
        assert (receipt.name in result['files']) == (size < 200000)


def test_primary_survives_fallible_final_publication(tmp_path, monkeypatch):
    monitor_boundaries(tmp_path, monkeypatch)
    original = execution.sandbox.save
    def save(filename, value, *args, **kwargs):
        if filename.name == 'issuance-monitor.result.json':
            primary = json.loads((tmp_path / 'issuance-monitor.failure.json').read_text())
            assert primary['reason'] == 'PROCESS_EVENT_OVERFLOW'
            assert primary['process_journal_events'] == 4096
            raise OSError('private finalization detail')
        return original(filename, value, *args, **kwargs)
    monkeypatch.setattr(execution.sandbox, 'save', save)
    def sample():
        return dict(schema='process-batch-v2', observations=[],
            events=[dict(kind='UNRESOLVED_READ') for index in range(4097)])
    monkeypatch.setattr(execution, 'process_sample', sample)
    with pytest.raises(ValueError, match='PROCESS_EVENT_OVERFLOW'):
        execution.monitor('preview-sandbox-test')
    final = json.loads((tmp_path / 'issuance-monitor.finalization-failure.json').read_text())
    assert final['primary_failure']['reason'] == 'PROCESS_EVENT_OVERFLOW'
    assert final['errors'][-1]['error_type'] == 'OSError'
    assert 'private finalization detail' not in json.dumps(final)
    assert final['status'] == 'UNKNOWN' and final['replay'] == 'FORBIDDEN'


@pytest.mark.parametrize('stage', ['close', 'pack'])
def test_primary_persisted_before_lifecycle_finalization(tmp_path, monkeypatch, stage):
    monitor_boundaries(tmp_path, monkeypatch)
    def sample():
        raise ValueError('CONTROLLED_PRIMARY:private detail')
    def failed(*args):
        primary = json.loads((tmp_path / 'issuance-monitor.failure.json').read_text())
        assert primary['reason'] == 'CONTROLLED_PRIMARY'
        raise OSError('private finalization detail')
    monkeypatch.setattr(execution, 'process_sample', sample)
    if stage == 'close':
        monkeypatch.setattr(execution.lifecycle_source.Collector, 'close', failed)
    else:
        monkeypatch.setattr(execution.lifecycle_source, 'pack', failed)
    with pytest.raises(ValueError, match='CONTROLLED_PRIMARY'):
        execution.monitor('preview-sandbox-test')
    result = json.loads((tmp_path / 'issuance-monitor.result.json').read_text())
    assert result['primary_failure']['reason'] == 'CONTROLLED_PRIMARY'
    assert result['finalization_errors'][0]['error_type'] == 'OSError'
    assert result['status'] == 'UNKNOWN' and result['process_journal']['complete'] is False


def test_worker_failure_is_primary_not_monitor_wrapper(tmp_path, monkeypatch):
    monitor_boundaries(tmp_path, monkeypatch)
    def failed():
        raise ValueError('CONTROLLED_WORKER:private detail')
    def sample():
        time.sleep(.15)
        return dict(schema='process-batch-v2', observations=[], events=[])
    monkeypatch.setattr(execution.references, 'request', failed)
    monkeypatch.setattr(execution, 'process_sample', sample)
    with pytest.raises(ValueError, match='ISSUANCE_MONITOR_GAP_OR_TIMEOUT'):
        execution.monitor('preview-sandbox-test')
    result = json.loads((tmp_path / 'issuance-monitor.result.json').read_text())
    assert result['primary_failure']['stage'] == 'timer_worker'
    assert result['primary_failure']['reason'] == result['failure'] == 'CONTROLLED_WORKER'
    assert result['status'] == 'UNKNOWN'


def test_saved_primary_available_despite_missing_process(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    execution.sandbox.save(tmp_path / 'issuance-monitor.failure.json', dict(reason='CONTROLLED_PRIMARY'))
    with pytest.raises(ValueError, match='ISSUANCE_OBSERVER_LOST:monitor:primary=CONTROLLED_PRIMARY'):
        execution.observation_health()


def test_diagnostic_snapshot_has_only_one_bounded_read(monkeypatch):
    calls = []
    def read(command, **kwargs):
        calls.append(command)
        assert command == ['systemctl', 'show', *execution.UNITS, '--no-pager', '-p', ','.join(execution.FIELDS)]
        assert kwargs == dict(timeout=3)
        return subprocess.CompletedProcess(command, 0,
            ('Id=' + execution.RENEWAL + '\nMainPID=321\n').encode(), b'')
    monkeypatch.setattr(execution.sandbox, 'run', read)
    result = execution.diagnostic_snapshot()
    assert len(calls) == 1 and result['scope'] == 'UNCONFIRMED_DIAGNOSTIC_ONLY'
    assert result['units'][execution.RENEWAL]['MainPID'] == '321'


def test_unavailable_snapshot_does_not_hide_primary_or_manifest(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    execution.sandbox.save(tmp_path / 'issuance-monitor.failure.json', dict(reason='CONTROLLED_PRIMARY'))
    def failed():
        raise subprocess.TimeoutExpired(['private'], 3)
    monkeypatch.setattr(execution, 'diagnostic_snapshot', failed)
    result = execution.guest_action('issuance-evidence', {})
    assert result['files']['issuance-monitor.failure.json']['reason'] == 'CONTROLLED_PRIMARY'
    assert result['observation_diagnostics']['snapshot_error']['error_type'] == 'TimeoutExpired'
    assert 'private' not in json.dumps(result)


def test_aggregate_export_bound_is_explicit(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    for index in range(4):
        execution.sandbox.save(tmp_path / ('issuance-large-' + str(index) + '.json'), dict(padding='x' * 180000))
    result = execution.guest_action('issuance-evidence', {})
    entries = [item for name, item in result['file_manifest'].items() if name.startswith('issuance-large-')]
    assert sum(item['state'] == 'PRESENT' for item in entries) == 2
    assert sum(item.get('reason') == 'EXPORT_TOTAL_LIMIT' for item in entries) == 2
    assert len(execution.issuance.core.canonical(result)) < 512000


@pytest.mark.parametrize('defect', ['unknown', 'absent'])
def test_independent_reader_does_not_accept_missing_monitor(monkeypatch, defect):
    report = composition(monkeypatch)
    if defect == 'unknown':
        report['timer_observation']['status'] = 'UNKNOWN'
    else:
        del report['timer_observation']
    with pytest.raises((ValueError, KeyError)):
        validator.validate_substantive(report)


@pytest.mark.parametrize('wait_status', [256, 9])
def test_finish_does_not_accept_published_pass_after_failed_exit(tmp_path, monkeypatch, wait_status):
    identity = dict(pid=495, starttime='2672', boot='boot')
    ready_value = dict(route=dict(identity=identity), monitor=dict(identity=identity), references={})
    monkeypatch.setattr(execution, 'TEST', tmp_path)
    monkeypatch.setattr(execution, 'observation_health', lambda: ready_value)
    monkeypatch.setattr(execution, 'wait_file', lambda *args, **kwargs: dict(status='PASS', identity=identity))
    monkeypatch.setattr(execution.os, 'waitpid', lambda *args: (495, wait_status))
    monkeypatch.setattr(execution.references, 'request', lambda: {})
    with pytest.raises(ValueError, match='ISSUANCE_OBSERVER_EXIT_STATUS'):
        execution.finish_observation()
