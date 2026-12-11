import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
OPERATION = 'scheduled-1797000219-8ac82a6f40affa7f'
SECRET = 'private-token /private/key SELECT secret FROM users'


@pytest.fixture
def cycle(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'deploy/friends/restricted/maintenance'))
    runtime = importlib.import_module('runtime_controller')
    specification = importlib.util.spec_from_file_location('diagnostic_runner',
        os.environ.get('FC_TEST_COORDINATOR_RUNNER', ROOT / 'deploy/friends/mesh-successor/runner.py'))
    runner = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(runner)
    settings = dict(schema=1, node_config='unused', coordinator_state=str(tmp_path),
                    nl_source_sha256='a' * 64, ssh={}, approved_leaf_crl_schedule=True)
    monkeypatch.setattr(runner.target, 'read', lambda path: json.dumps(
        settings if path.name == 'coordinator.json' else {}).encode())
    monkeypatch.setattr(runtime, 'read_private', lambda path: runtime.canonical(settings))
    monkeypatch.setattr(runtime, 'construct', lambda path: (SimpleNamespace(
        role='RU', gateway_ids=None, validator=None), 'a' * 64))
    monkeypatch.setattr(runtime, 'SshNode', lambda *args, **kwargs: SimpleNamespace())
    def initialize(self, root, nodes, validator):
        self.root, self.nodes = root, nodes
    monkeypatch.setattr(runtime.ProductionController, '__init__', initialize)
    monkeypatch.setattr(runtime.ProductionController, 'run', lambda self, *args, **kwargs: dict(result='NOOP'))
    monkeypatch.setattr(runner, 'cycle_deadline', lambda *args: SimpleNamespace(remaining=lambda: 600))
    monkeypatch.setattr(runtime.resource, 'setrlimit', lambda *args: None)
    monkeypatch.setattr(sys, 'argv', sys.argv[:])
    monkeypatch.setattr(runtime, 'LocalNode', runtime.LocalNode)
    previous_umask = os.umask(0o077)
    yield SimpleNamespace(runner=runner, runtime=runtime, root=tmp_path, settings=settings,
        call=lambda: runner.coordinate_cycle(dict(root=str(tmp_path)), dict(effect_id='b' * 64), OPERATION))
    os.umask(previous_umask)


def test_real_runtime_systemexit_retains_first_cause(cycle, monkeypatch, capsys):
    def fail(path):
        raise cycle.runtime.Rejected('SOURCE_IDENTITY_MISMATCH')
    monkeypatch.setattr(cycle.runtime, 'construct', fail)
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    assert caught.value.code == 1
    assert caught.value.__suppress_context__ is True
    assert isinstance(caught.value.__context__, cycle.runtime.Rejected)
    captured = capsys.readouterr()
    event = json.loads(captured.err)
    assert event['reason'] == 'SOURCE_IDENTITY_MISMATCH'
    assert event['exception_type'] == 'Rejected'
    assert event['stage'] == 'construct'
    assert event['operation_id'] == OPERATION
    assert captured.out == ''


@pytest.mark.parametrize('kind', [ValueError, RuntimeError, PermissionError])
def test_private_exception_text_is_never_emitted(cycle, monkeypatch, capsys, kind):
    attempts = []
    def fail(path):
        attempts.append('construct')
        raise kind(SECRET)
    monkeypatch.setattr(cycle.runtime, 'construct', fail)
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    event = json.loads(capsys.readouterr().err)
    assert caught.value.code == 1 and attempts == ['construct']
    assert event['reason'] == 'UNKNOWN' and event['exception_type'] == kind.__name__
    assert SECRET not in json.dumps(event)


@pytest.mark.parametrize('code', [1, 75, 42, 0, None, SECRET])
def test_same_systemexit_object_and_codes(cycle, monkeypatch, capsys, code):
    original = SystemExit(code)
    def fail(path):
        raise original
    monkeypatch.setattr(cycle.runtime, 'construct', fail)
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    assert caught.value is original
    captured = capsys.readouterr()
    assert SECRET not in captured.err
    if code in (0, None):
        assert captured.err == ''
    else:
        assert json.loads(captured.err)['exit_code'] == (code if type(code) is int else 'UNKNOWN')


def test_real_runtime_exit75(cycle, monkeypatch, capsys):
    monkeypatch.setattr(cycle.runtime.ProductionController, 'run',
        lambda *args, **kwargs: dict(result='OFFLINE_AUTHORITY_RENEWAL_REQUIRED'))
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    event = json.loads(capsys.readouterr().err)
    assert caught.value.code == 75
    assert event['reason'] == 'OFFLINE_AUTHORITY_RENEWAL_REQUIRED'
    assert event['stage'] == 'UNKNOWN'


@pytest.mark.parametrize('raw', ['', '{broken', 'x' * 9000, 'x' * (3 * 1024 * 1024),
                                  '{"cause":"PRIVATE_TOKEN","result":"FAIL_CLOSED"}'])
def test_untrusted_or_unbounded_output(cycle, monkeypatch, capsys, raw):
    canonical = cycle.runtime.canonical
    monkeypatch.setattr(cycle.runtime, 'canonical', lambda value:
        raw.encode() if 'result' in value else canonical(value))
    def fail(path):
        raise ValueError(SECRET)
    monkeypatch.setattr(cycle.runtime, 'construct', fail)
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    captured = capsys.readouterr()
    event = json.loads(captured.err)
    assert caught.value.code == 1 and event['reason'] == 'UNKNOWN'
    assert len(captured.err) < 1024 and captured.out == ''
    assert SECRET not in captured.err and 'PRIVATE_TOKEN' not in captured.err


def test_stderr_failure_preserves_exit(cycle, monkeypatch):
    class BrokenStderr:
        def write(self, text):
            raise OSError(SECRET)
    monkeypatch.setattr(sys, 'stderr', BrokenStderr())
    def fail(path):
        raise ValueError(SECRET)
    monkeypatch.setattr(cycle.runtime, 'construct', fail)
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    assert caught.value.code == 1


@pytest.mark.parametrize(('method', 'stage'), [('read', 'read'), ('decision', 'decision'),
    ('check_admission', 'admission-validation'), ('save', 'transaction-save'),
    ('__init__', 'controller-initialization')])
def test_controller_stages(cycle, monkeypatch, capsys, method, stage):
    def fail(*args, **kwargs):
        raise cycle.runtime.Rejected('STALE_OPERATION')
    monkeypatch.setattr(cycle.runtime.ProductionController, method, fail)
    if method != '__init__':
        monkeypatch.setattr(cycle.runtime.ProductionController, 'run',
            lambda self, *args, **kwargs: getattr(self, method)())
    with pytest.raises(SystemExit):
        cycle.call()
    assert json.loads(capsys.readouterr().err)['stage'] == stage


def test_repeated_read_not_previous_success(cycle, monkeypatch, capsys):
    calls = []
    def read(self, *args):
        calls.append('read')
        if len(calls) == 2:
            raise ValueError(SECRET)
    def run(self, *args, **kwargs):
        self.read()
        self.read()
    monkeypatch.setattr(cycle.runtime.ProductionController, 'read', read)
    monkeypatch.setattr(cycle.runtime.ProductionController, 'run', run)
    with pytest.raises(SystemExit):
        cycle.call()
    assert calls == ['read', 'read']
    assert json.loads(capsys.readouterr().err)['stage'] == 'repeated-read'


@pytest.mark.parametrize('stage', ['signer-connect', 'signer-send', 'signer-receive', 'signer-rejection'])
def test_signer_failure_stage_and_action(cycle, monkeypatch, capsys, stage):
    calls = []
    def point(name, value=None):
        calls.append(name)
        if stage == name:
            raise ConnectionRefusedError(SECRET)
        return value
    class Socket:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def settimeout(self, value): pass
        def connect(self, value): point('signer-connect')
    monkeypatch.setattr(cycle.runner.socket, 'socket', lambda *args: Socket())
    monkeypatch.setattr(cycle.runner, 'send', lambda *args: point('signer-send'))
    monkeypatch.setattr(cycle.runner, 'receive', lambda *args: point('signer-receive', dict(ok=False)))
    monkeypatch.setattr(cycle.runtime.ProductionController, 'run',
        lambda self, operation, **kwargs: self.nodes['RU'].call('public-authority', operation))
    with pytest.raises(SystemExit):
        cycle.call()
    event = json.loads(capsys.readouterr().err)
    assert event['stage'] == stage and event['role'] == 'RU'
    assert event['action'] == 'public-authority'
    assert calls.count('signer-connect') == 1
    if stage == 'signer-rejection':
        assert event['reason'] == 'TARGET_SIGNER_RESULT_UNKNOWN'


@pytest.mark.parametrize('action', ['public-gateway', 'inspect', 'acquire'])
def test_gateway_failure_no_repeated_effect(cycle, monkeypatch, capsys, action):
    calls = []
    def call(*args):
        calls.append(args[0])
        raise ValueError(SECRET)
    monkeypatch.setattr(cycle.runtime, 'SshNode', lambda *args, **kwargs: SimpleNamespace(call=call))
    monkeypatch.setattr(cycle.runtime.ProductionController, 'run',
        lambda self, operation, **kwargs: self.nodes['NL'].call(action, operation))
    with pytest.raises(SystemExit):
        cycle.call()
    event = json.loads(capsys.readouterr().err)
    assert calls == [action] and event['role'] == 'NL' and event['action'] == action
    assert event['stage'] == ('subsequent-mutations' if action == 'acquire' else action)
    assert list(cycle.root.iterdir()) == []


def test_successful_noop_has_no_diagnostics(cycle, capsys):
    value = cycle.call()
    assert value['result'] == 'NOOP'
    assert value['history_settlement']['rpc_files'] == {}
    assert capsys.readouterr() == ('', '')


def test_real_runtime_config_failure(cycle, monkeypatch, capsys):
    monkeypatch.setattr(cycle.runtime, 'read_private', lambda path: b'{')
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    event = json.loads(capsys.readouterr().err)
    assert caught.value.code == 1 and event['stage'] == 'config'


def test_config_schema_failure(cycle, capsys):
    cycle.settings['schema'] = 99
    with pytest.raises(SystemExit):
        cycle.call()
    event = json.loads(capsys.readouterr().err)
    assert event['stage'] == 'config' and event['reason'] == 'CONTROLLER_CONFIG'


def test_restores_runtime_instrumentation(cycle):
    names = ('construct', 'ProductionController', 'parse', 'read_private', 'require')
    before = {name: getattr(cycle.runtime, name) for name in names}
    cycle.call()
    assert {name: getattr(cycle.runtime, name) for name in names} == before


def test_success_does_not_label_later_unknown_failure(cycle, monkeypatch, capsys):
    monkeypatch.setattr(cycle.runtime.ProductionController, 'decision', lambda *args: None)
    def run(self, *args, **kwargs):
        self.decision()
        raise ValueError(SECRET)
    monkeypatch.setattr(cycle.runtime.ProductionController, 'run', run)
    with pytest.raises(SystemExit):
        cycle.call()
    assert json.loads(capsys.readouterr().err)['stage'] == 'UNKNOWN'


def test_successful_committed_keeps_settlement_and_single_dispatch(cycle, monkeypatch, capsys):
    cycle.settings.update(schema=2, secondary=dict(source_sha256='a' * 64, ssh=dict(target='secondary')))
    monkeypatch.setattr(cycle.runtime, 'construct', lambda path: (SimpleNamespace(
        role='RU', gateway_ids={'NL': 'a' * 64, 'NL2': 'b' * 64}, validator=None), 'a' * 64))
    calls = []
    terminal = dict(operation_id=OPERATION, result='CLEANED')
    def gateway(*args, **kwargs):
        role = 'NL' if kwargs['forced'] == {} else 'NL2'
        def call(action, operation, payload):
            calls.append((role, action))
            return terminal
        return SimpleNamespace(call=call)
    monkeypatch.setattr(cycle.runtime, 'SshNode', gateway)
    class Socket:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def settimeout(self, value): pass
        def connect(self, value): pass
    monkeypatch.setattr(cycle.runner.socket, 'socket', lambda *args: Socket())
    monkeypatch.setattr(cycle.runner, 'send', lambda connection, request: calls.append(('RU', request['action'])))
    monkeypatch.setattr(cycle.runner, 'receive', lambda *args: dict(ok=True, value=terminal))
    read = cycle.runner.target.read
    monkeypatch.setattr(cycle.runner.target, 'read', lambda path: cycle.runtime.canonical(dict(
        operation_id=OPERATION, state='COMMITTED', commit_decided=True)) if path.name == 'transaction.json' else read(path))
    def run(self, operation, **kwargs):
        for node in self.nodes.values():
            node.call('cleanup', operation)
        return dict(result='COMMITTED', operation_id=operation)
    monkeypatch.setattr(cycle.runtime.ProductionController, 'run', run)
    value = cycle.call()
    assert value['result'] == 'COMMITTED'
    assert set(value['history_settlement']['cleaned']) == {'RU', 'NL', 'NL2'}
    assert calls == [('RU', 'cleanup'), ('NL', 'cleanup'), ('NL2', 'cleanup')]
    assert capsys.readouterr() == ('', '')
    assert list(cycle.root.iterdir()) == []


def test_diagnostic_first_failure_and_identifiers_are_bounded(cycle, capsys):
    diagnostic = cycle.runner.CoordinatorDiagnostic()
    for reason in ('STALE_OPERATION', 'SOURCE_IDENTITY_MISMATCH'):
        with pytest.raises(ValueError):
            with diagnostic.step('decision'):
                raise ValueError(reason)
    output = io.StringIO('{"result":"FAIL_CLOSED","cause":"SOURCE_IDENTITY_MISMATCH"}')
    diagnostic.emit(SystemExit(1), output, SECRET, dict(effect_id=SECRET), cycle.runtime.Rejected)
    event = json.loads(capsys.readouterr().err)
    assert event['reason'] == 'STALE_OPERATION'
    assert event['operation_id'] == event['effect_id'] == 'UNKNOWN'
    assert set(event) == {'event', 'utc', 'operation_id', 'effect_id', 'stage', 'role', 'action',
                          'reason', 'exception_type', 'exit_code', 'elapsed_ms'}


def test_buffer_is_bounded_and_success_output_is_unchanged(cycle):
    output = cycle.runner.CoordinatorOutput()
    output.write('x' * (cycle.runner.MAX_RPC * 2))
    assert len(output.getvalue()) == cycle.runner.MAX_RPC + 1
    output = cycle.runner.CoordinatorOutput()
    assert output.write('{"result":"NOOP"}\n') == 18
    assert output.getvalue() == '{"result":"NOOP"}\n'


def test_known_traceback_function_without_raw_trace(cycle, capsys):
    diagnostic = cycle.runner.CoordinatorDiagnostic()
    def known():
        raise ValueError(SECRET)
    diagnostic.codes[known.__code__] = 'construct'
    try:
        known()
    except ValueError:
        try:
            raise SystemExit(1) from None
        except SystemExit as error:
            diagnostic.emit(error, io.StringIO(''), OPERATION, dict(effect_id='b' * 64), cycle.runtime.Rejected)
    event = json.loads(capsys.readouterr().err)
    assert event['stage'] == 'construct' and event['exception_type'] == 'ValueError'
    assert SECRET not in json.dumps(event)


def test_gateway_subprocess_output_is_not_diagnostic(cycle, monkeypatch, capsys):
    calls = []
    def call(*args):
        calls.append(args[0])
        raise cycle.runner.subprocess.CalledProcessError(75, [SECRET], output=SECRET, stderr=SECRET)
    monkeypatch.setattr(cycle.runtime, 'SshNode', lambda *args, **kwargs: SimpleNamespace(call=call))
    monkeypatch.setattr(cycle.runtime.ProductionController, 'run',
        lambda self, operation, **kwargs: self.nodes['NL'].call('public-gateway', operation))
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    captured = capsys.readouterr()
    event = json.loads(captured.err)
    assert caught.value.code == 1 and calls == ['public-gateway']
    assert event['exception_type'] == 'CalledProcessError' and event['reason'] == 'UNKNOWN'
    assert SECRET not in captured.err


def test_stderr_flush_failure_preserves_exit(cycle, monkeypatch):
    class BrokenFlush(io.StringIO):
        def flush(self):
            raise OSError(SECRET)
    output = BrokenFlush()
    monkeypatch.setattr(sys, 'stderr', output)
    def fail(path):
        raise ValueError(SECRET)
    monkeypatch.setattr(cycle.runtime, 'construct', fail)
    with pytest.raises(SystemExit) as caught:
        cycle.call()
    assert caught.value.code == 1
    assert json.loads(output.getvalue())['reason'] == 'UNKNOWN'
