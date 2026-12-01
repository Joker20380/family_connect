import errno
import json
from pathlib import Path
import subprocess
import sys

import pytest

from control import application_boot as application
from control import docker_boot, docker_cold
from test_docker_boot import blueprint, SECOND


@pytest.fixture
def configured(blueprint, tmp_path, monkeypatch):
    monkeypatch.setattr(application, 'boot', lambda: SECOND)
    operation = docker_boot.prepare(blueprint)
    driver = tmp_path / 'driver'
    driver.write_text('pinned')
    data = tmp_path / 'business'
    data.mkdir()
    manifest = tmp_path / 'application.json'
    manifest.write_text(json.dumps(dict(schema=1, runtime=str(blueprint),
        sources={sys.executable: docker_cold.digest(sys.executable), str(driver): docker_cold.digest(driver)},
        driver=[sys.executable, str(driver)], timeouts={phase: 1 for phase in application.PHASES},
        persistent=[dict(source=str(data), identity=[data.stat().st_dev, data.stat().st_ino], disposition='business')])))
    return blueprint, manifest, operation


def executor(states, effects, *, interruption=None):
    def call(arguments, seconds):
        action, phase = arguments[-3:-1]
        if action == 'apply':
            effects.append(phase)
            states[phase] = dict(phase=phase, boot=SECOND, capture_lease=None,
                                whole_application_accepted=True, collector_cycles=True)
            if phase == interruption:
                raise TimeoutError('accepted effect, lost response')
        return states.get(phase)
    return call


@pytest.mark.parametrize('boundary', application.PHASES)
def test_new_controller_reads_accepted_effect_no_replay_or_inherited_lease(configured, boundary):
    root, manifest, operation = configured
    states, effects = {}, []
    with pytest.raises(TimeoutError):
        application.run(root, manifest, call=executor(states, effects, interruption=boundary))
    error = (operation / ('application-' + boundary + '-error.json')).read_bytes()
    result = application.run(root, manifest, call=executor(states, effects))
    assert effects == list(application.PHASES)
    assert result['capture_lease'] is None and result['boot'] == SECOND
    assert (operation / ('application-' + boundary + '-error.json')).read_bytes() == error
    assert application.run(root, manifest, call=executor(states, effects)) == result
    assert effects == list(application.PHASES)


def test_missing_effect_after_loss_is_terminal_not_replayed(configured):
    root, manifest, operation = configured
    states, effects = {}, []
    with pytest.raises(TimeoutError):
        application.run(root, manifest, call=executor(states, effects, interruption='postgres'))
    del states['postgres']
    with pytest.raises(ValueError, match='COLD_EFFECT_OUTCOME_UNKNOWN'):
        application.run(root, manifest, call=executor(states, effects))
    original = (operation / 'failed.json').read_bytes()
    with pytest.raises(ValueError, match='COLD_EFFECT_OUTCOME_UNKNOWN'):
        application.run(root, manifest, call=executor(states, effects))
    assert (operation / 'failed.json').read_bytes() == original
    assert effects == ['images', 'postgres']


def test_incomplete_application_never_publishes_normal_acceptance(configured):
    root, manifest, operation = configured
    states, effects = {}, []
    delegate = executor(states, effects)
    def incomplete(arguments, seconds):
        result = delegate(arguments, seconds)
        if result and result['phase'] == 'normal':
            result['collector_cycles'] = False
        return result
    with pytest.raises(ValueError, match='APPLICATION_NORMAL_INCOMPLETE'):
        application.run(root, manifest, call=incomplete)
    assert not (operation / 'application-complete.json').exists()


def test_replaced_business_path_refuses_before_any_callback(configured):
    root, manifest, operation = configured
    values = json.loads(manifest.read_bytes())
    data = Path(values['persistent'][0]['source'])
    data.rename(data.with_name('retained'))
    data.mkdir()
    with pytest.raises(ValueError, match='APPLICATION_PERSISTENT_REPLACED'):
        application.run(root, manifest, call=lambda *args: pytest.fail('must not launch'))


def assert_child_terminated(child):
    try:
        status = child.joinpath('stat').read_text()
    except (FileNotFoundError, ProcessLookupError):
        return
    assert status.rsplit(') ', 1)[1].split()[0] == 'Z'


def test_callback_diagnostic_preserves_code_not_private_stderr():
    arguments = [sys.executable, '-c', 'import sys;sys.stderr.write("password=private-value\\nPUBLISHER_CYCLE_PERMISSION\\n");sys.exit(7)']
    with pytest.raises(ValueError, match='APPLICATION_CALLBACK_EXIT_7') as raised:
        application.invoke(arguments, 2)
    assert raised.value.diagnostic['exit_status'] == 7
    assert raised.value.diagnostic['stderr'] == 'PUBLISHER_CYCLE_PERMISSION'
    assert 'private-value' not in json.dumps(raised.value.diagnostic)


def test_initial_child_reason_protocol_does_not_infer_traceback_causality():
    program = ('from control.application_diagnostics import emit;import sys;'
               'sys.stderr.write("private=synthetic-secret INITIAL_OTHER_CONTEXT\\n");'
               'emit(ValueError("INITIAL_PROJECTION_UNWITNESSED_CHANGE"));sys.exit(9)')
    with pytest.raises(ValueError,match='APPLICATION_CALLBACK_EXIT_9') as raised:
        application.invoke([sys.executable,'-c',program],3)
    result = raised.value.diagnostic
    assert result['exit_status'] == 9 and result['stderr_bytes'] > 0
    assert result['child_reason']['reason'] == 'INITIAL_PROJECTION_UNWITNESSED_CHANGE'
    assert 'INITIAL_OTHER_CONTEXT' in result['categories']
    assert 'synthetic-secret' not in json.dumps(result)


@pytest.mark.parametrize('kind',['unknown','malformed','oversized','duplicate'])
def test_untrusted_diagnostic_never_becomes_a_primary_reason(kind):
    from control.application_diagnostics import PREFIX
    line = PREFIX+json.dumps(dict(schema=1,error_type='ValueError',reason='INITIAL_EXACT'))+'\n'
    raw = {'unknown':line.replace('INITIAL_EXACT','private-secret'),
           'malformed':PREFIX+'{"private":"secret"}\n',
           'oversized':line+'secret'*22000,'duplicate':line+line}[kind]
    program = 'import sys;sys.stderr.write('+repr(raw)+');sys.exit(5)'
    if kind == 'oversized':
        program = 'import sys;sys.stderr.write('+repr(line)+'+"secret"*22000);sys.exit(5)'
    with pytest.raises(ValueError,match='APPLICATION_CALLBACK_EXIT_5') as raised:
        application.invoke([sys.executable,'-c',program],3)
    assert 'child_reason' not in raised.value.diagnostic
    assert 'secret' not in json.dumps(raised.value.diagnostic)


def test_real_child_initial_failure_keeps_support_apply_bindings(configured):
    root,manifest,operation = configured
    states,effects = {},[]
    normal = executor(states,effects)
    def call(arguments,seconds):
        if arguments[-3:-1] == ['apply','support']:
            return application.invoke([sys.executable,'-c',
                'from control.application_diagnostics import emit;emit(ValueError("INITIAL_EXACT"));raise SystemExit(4)'],2)
        return normal(arguments,seconds)
    with pytest.raises(ValueError,match='APPLICATION_CALLBACK_EXIT_4'):
        application.run(root,manifest,call=call)
    value = json.loads(next(operation.glob('callback-diagnostic-*.json')).read_bytes())
    assert (value['operation'],value['phase'],value['action']) == (operation.name,'support','apply')
    assert value['sources'] == json.loads(manifest.read_bytes())['sources']
    assert value['child_reason']['reason'] == 'INITIAL_EXACT'


def test_callback_cleanup_does_not_replace_timeout(monkeypatch):
    initial = subprocess.TimeoutExpired(['synthetic'], 1, stderr=b'PUBLISHER_CYCLE_FORMAT')
    class Process:
        pid = 123
        returncode = None
        calls = 0
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def communicate(self, timeout):
            self.calls += 1
            if self.calls == 1:
                raise initial
            raise OSError('synthetic cleanup failure')
    monkeypatch.setattr(application.subprocess, 'Popen', lambda *args, **kwargs: Process())
    monkeypatch.setattr(application.os, 'killpg', lambda *args: None)
    with pytest.raises(subprocess.TimeoutExpired) as raised:
        application.invoke(['synthetic'], 1)
    assert raised.value is initial
    assert initial.diagnostic['cleanup_errors'] == ['OSError']
    assert initial.diagnostic['stderr'] == 'PUBLISHER_CYCLE_FORMAT'


def test_callback_deadline_kills_process_group_and_keeps_first_timeout(tmp_path):
    child_pid = tmp_path / 'child-pid'
    program = ('import subprocess,sys,time;from pathlib import Path;'
               'child=subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"]);'
               'Path(sys.argv[1]).write_text(str(child.pid));time.sleep(60)')
    arguments = [sys.executable, '-c', program, str(child_pid)]
    with pytest.raises(subprocess.TimeoutExpired) as raised:
        application.invoke(arguments, 1)
    assert 0 < raised.value.timeout <= 1 and raised.value.cmd == arguments
    child = Path('/proc') / child_pid.read_text()
    assert_child_terminated(child)


def test_child_disappearing_during_stat_read_is_terminated(tmp_path, monkeypatch):
    child = tmp_path / 'child'
    child.mkdir()
    status = child / 'stat'
    status.write_text('123 (synthetic) Z 1')
    read_text = Path.read_text
    def disappearing(path, *args, **kwargs):
        assert path == status
        status.unlink()
        child.rmdir()
        return read_text(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'read_text', disappearing)
    assert_child_terminated(child)
    assert not child.exists()


def test_child_exiting_after_proc_stat_open_is_terminated(monkeypatch):
    child = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(30)'])
    directory = Path('/proc') / str(child.pid)
    status = directory / 'stat'
    observed_errors = []
    original_read = Path.read_text

    def exiting(path, *args, **kwargs):
        if path != status:
            return original_read(path, *args, **kwargs)
        with path.open() as stream:
            child.kill()
            child.wait(timeout=3)
            try:
                return stream.read()
            except OSError as error:
                observed_errors.append(error.errno)
                raise

    monkeypatch.setattr(Path, 'read_text', exiting)
    try:
        assert_child_terminated(directory)
        assert observed_errors == [errno.ESRCH]
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=3)


@pytest.mark.parametrize('state', ['R', 'S', 'D', 'T'])
def test_surviving_child_is_not_accepted(tmp_path, state):
    (tmp_path / 'stat').write_text('123 (synthetic) ' + state + ' 1')
    with pytest.raises(AssertionError):
        assert_child_terminated(tmp_path)


def test_zombie_child_is_not_executing(tmp_path):
    (tmp_path / 'stat').write_text('123 (synthetic ) name) Z 1')
    assert_child_terminated(tmp_path)


@pytest.mark.parametrize('error', [PermissionError(13, 'denied'), OSError(5, 'I/O failure')])
def test_other_child_observation_errors_are_preserved(tmp_path, monkeypatch, error):
    def failed(*args, **kwargs):
        raise error
    monkeypatch.setattr(Path, 'read_text', failed)
    with pytest.raises(type(error)) as raised:
        assert_child_terminated(tmp_path)
    assert raised.value is error


def test_malformed_child_stat_is_not_accepted(tmp_path):
    (tmp_path / 'stat').write_text('invalid')
    with pytest.raises(IndexError):
        assert_child_terminated(tmp_path)


def test_callback_preserves_original_timeout_instance(monkeypatch):
    initial = subprocess.TimeoutExpired(['synthetic'], 1)
    deadlines, kills = [], []
    class Process:
        pid = 123
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def communicate(self, timeout):
            deadlines.append(timeout)
            if len(deadlines) == 1:
                raise initial
            return b'', b''
    monkeypatch.setattr(application.subprocess, 'Popen', lambda *args, **kwargs: Process())
    monkeypatch.setattr(application.os, 'killpg', lambda *args: kills.append(args))
    with pytest.raises(subprocess.TimeoutExpired) as raised:
        application.invoke(['synthetic'], 1)
    assert raised.value is initial
    assert len(deadlines) == 2 and 0 < deadlines[0] <= 1 and deadlines[1] == 5
    assert kills == [(123, application.signal.SIGKILL)]


def test_callback_failure_never_exposes_stderr_or_payload():
    with pytest.raises(ValueError, match='^APPLICATION_CALLBACK_EXIT_7$'):
        application.invoke([sys.executable, '-c', 'import sys;print("private",file=sys.stderr);sys.exit(7)'], 5)
