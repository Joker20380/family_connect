import errno
import fcntl
import io
import json
import os
from pathlib import Path
import subprocess

import pytest

from control import mesh_host_rpc as rpc
from scripts import mesh_host_rpc as endpoint


@pytest.mark.parametrize('error,category', [
    (BlockingIOError(errno.EAGAIN, 'secret token'), 'lock_contention'),
    (subprocess.CalledProcessError(75, ['/private/key'], stderr=b'secret token'), 'subprocess_failure'),
    (subprocess.TimeoutExpired(['/private/key'], 1, stderr=b'secret token'), 'timeout'),
    (TimeoutError('secret token'), 'timeout'),
    (ValueError('secret token'), 'validation_failure'),
    (PermissionError('secret token'), 'permission_denied'),
    (RuntimeError('secret token'), 'unknown'),
])
def test_fixed_categories_never_expose_exception_content(error, category):
    with pytest.raises(type(error)) as observed:
        with rpc.failure_stage('lock_acquisition'):
            raise error
    assert observed.value is error
    diagnostic = rpc.failure_diagnostic(error)
    assert diagnostic['category'] == category
    assert diagnostic['stage'] == 'lock_acquisition'
    assert diagnostic['time_utc'].endswith('Z')
    assert set(diagnostic) == {'event', 'time_utc', 'stage', 'category'}
    assert b'secret' not in rpc.canonical(diagnostic) and b'private' not in rpc.canonical(diagnostic)


@pytest.mark.parametrize('stage', ['lock_acquisition', 'authorization', 'observation_handler', 'result_validation'])
def test_observation_reports_actual_call_boundary(tmp_path, monkeypatch, stage):
    node = object.__new__(rpc.Host)
    node.root = tmp_path
    node.observations = {'proof': dict(terminal_results=['CLOSED'])}
    monkeypatch.setattr(rpc, 'private', lambda path, **keywords: Path(path))
    failure = subprocess.CalledProcessError(75, ['/private/key'], stderr=b'secret token')

    def refuse(*arguments):
        raise failure

    node.authorize = refuse if stage == 'authorization' else lambda request: None
    node.invoke = refuse if stage == 'observation_handler' else lambda *arguments: dict(result='INVALID')
    descriptor = os.open(tmp_path/'execution.lock', os.O_CREAT | os.O_RDWR, 0o600)
    try:
        if stage == 'lock_acquisition':
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(Exception) as observed:
            node.observe({}, dict(payload=dict(name='proof', value=None)))
        diagnostic = rpc.failure_diagnostic(observed.value)
        assert diagnostic['stage'] == stage
        assert diagnostic['category'] == {'lock_acquisition': 'lock_contention',
            'authorization': 'subprocess_failure', 'observation_handler': 'subprocess_failure',
            'result_validation': 'validation_failure'}[stage]
    finally:
        os.close(descriptor)


def test_nested_stage_is_not_replaced_or_inferred_from_child_stderr():
    failure = subprocess.CalledProcessError(75, ['secret'],
        stderr=b'HOST_RPC_DIAGNOSTIC:{"stage":"lock_acquisition","category":"lock_contention"}')
    with pytest.raises(subprocess.CalledProcessError):
        with rpc.failure_stage('transport'):
            with rpc.failure_stage('observation_handler'):
                raise failure
    assert rpc.failure_diagnostic(failure)['stage'] == 'observation_handler'
    assert rpc.failure_diagnostic(failure)['category'] == 'subprocess_failure'
    failure._host_rpc_stage = 'private token'
    assert rpc.failure_diagnostic(failure)['stage'] == 'unknown'


@pytest.mark.parametrize('broken_log', [False, True])
def test_cli_preserves_exit_75_and_refusal_protocol_without_private_data(monkeypatch, capsys, broken_log):
    def fail():
        with rpc.failure_stage('observation_handler'):
            raise subprocess.CalledProcessError(75, ['/private/key'], stderr=b'secret token')

    class BrokenLog(io.StringIO):
        def write(self, value):
            raise OSError('private logging failure')

    monkeypatch.setattr(endpoint, 'main', fail)
    if broken_log:
        monkeypatch.setattr(endpoint.sys, 'stderr', BrokenLog())
    with pytest.raises(SystemExit) as observed:
        endpoint.entrypoint()
    assert observed.value.code == 75
    captured = capsys.readouterr()
    assert captured.out == ''
    assert 'secret' not in captured.err and 'private' not in captured.err
    if not broken_log:
        lines = captured.err.splitlines()
        assert lines[-1] == 'HOST_RPC_REFUSED:HOST_RPC_COMPONENT_EXCEPTION'
        assert json.loads(lines[0].removeprefix('HOST_RPC_DIAGNOSTIC:'))['stage'] == 'observation_handler'
        assert rpc.refusal_reason(subprocess.CalledProcessError(75, [], stderr=captured.err.encode())) == 'HOST_RPC_COMPONENT_EXCEPTION'


def test_success_does_not_add_diagnostic_or_change_stdout(monkeypatch, capsys):
    monkeypatch.setattr(endpoint, 'main', lambda: print('{"result":"CLOSED"}', end=''))
    endpoint.entrypoint()
    captured = capsys.readouterr()
    assert captured.out == '{"result":"CLOSED"}' and captured.err == ''


def test_diagnostic_annotation_failure_does_not_replace_original_exception():
    class ImmutableFailure(Exception):
        def __setattr__(self, name, value):
            if name == '_host_rpc_stage':
                raise RuntimeError('private annotation failure')
            super().__setattr__(name, value)

    failure = ImmutableFailure('private original failure')
    with pytest.raises(ImmutableFailure) as observed:
        with rpc.failure_stage('observation_handler'):
            raise failure
    assert observed.value is failure
    assert rpc.failure_diagnostic(failure)['category'] == 'unknown'


def test_existing_refusal_code_is_preserved_as_last_line(monkeypatch, capsys):
    def fail():
        with rpc.failure_stage('result_validation'):
            raise ValueError('HOST_RPC_OBSERVATION_RESULT')

    monkeypatch.setattr(endpoint, 'main', fail)
    with pytest.raises(SystemExit) as observed:
        endpoint.entrypoint()
    assert observed.value.code == 75
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err.splitlines()[-1] == 'HOST_RPC_REFUSED:HOST_RPC_OBSERVATION_RESULT'


def test_unlocated_would_block_is_not_reported_as_proven_lock_contention():
    diagnostic = rpc.failure_diagnostic(BlockingIOError(errno.EAGAIN, 'private'))
    assert diagnostic['stage'] == 'unknown' and diagnostic['category'] == 'would_block'
