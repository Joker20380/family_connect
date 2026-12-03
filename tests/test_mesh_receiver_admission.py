import json
import os
import subprocess
from pathlib import Path

import pytest

from control.capture_gate import GateError, initialize
from control import capture_receiver as receiver
from test_capture_receivers import digest, environment, invocation, launcher, write_binding
from test_capture_gate import gate, line, pending


def policy_file(tmp_path, gate):
    path = tmp_path / 'generation.json'
    path.write_text(json.dumps(dict(schema=1, generation='old-owner', capture_gate=str(gate.directory))))
    path.chmod(0o600)
    return path


def command(launcher, binding, policy):
    return [*invocation(launcher, binding), '--admission-policy', str(policy),
            '--admission-policy-sha256', digest(policy.read_bytes())]


def close(gate, policy, operation='relocate-one'):
    return receiver.close_admission(gate, policy, digest(policy.read_bytes()), operation, 'a' * 64)


def test_closed_before_native_stdin_or_marker_and_replacement_process(launcher, gate, tmp_path):
    binding = write_binding(tmp_path, gate, 'print("LOADED", flush=True)\ninput()')
    policy = policy_file(tmp_path, gate)
    result = close(gate, policy)
    assert result['activation_permitted'] is False
    assert result['legacy_workloads'] == result['descendants'] == 'NOT_ATTESTED'
    before = (gate.directory / 'receiver-closed.json').read_bytes()
    for attempt in range(2):
        reply = subprocess.run(command(launcher, binding, policy), input=b'late input',
                               env=environment(), capture_output=True, timeout=5)
        assert reply.returncode == 75 and reply.stdout == b'' and reply.stderr == b'CAPTURE_BUSY\n'
        assert not pending(gate)
    assert close(gate, policy)['result'] == 'ADMISSION_CLOSED'
    assert (gate.directory / 'receiver-closed.json').read_bytes() == before
    with pytest.raises(ValueError):
        close(gate, policy, 'different-operation')


def test_admitted_native_is_not_cancelled_or_misreported_as_retired(launcher, gate, tmp_path):
    effect = tmp_path / 'effect'
    binding = write_binding(tmp_path, gate,
        f'from pathlib import Path\nprint("WAITING", flush=True)\ninput()\nPath({str(effect)!r}).write_text("late")')
    policy = policy_file(tmp_path, gate)
    process = subprocess.Popen(command(launcher, binding, policy), env=environment(),
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert line(process).strip() == 'WAITING'
        assert len(pending(gate)) == 1
        assert close(gate, policy)['legacy_workloads'] == 'NOT_ATTESTED'
        assert not effect.exists() and process.poll() is None
        with pytest.raises(GateError, match='DRAIN_TIMEOUT'):
            with gate.drain(.1):
                pytest.fail('active receiver drained')
        process.communicate('finish\n', timeout=5)
        assert process.returncode == 0 and effect.read_text() == 'late'
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=5)


def test_unknown_history_stays_strictly_undrainable(launcher, gate, tmp_path):
    binding = write_binding(tmp_path, gate, 'raise SystemExit(1)')
    policy = policy_file(tmp_path, gate)
    reply = subprocess.run(command(launcher, binding, policy), env=environment(), capture_output=True, timeout=5)
    assert reply.returncode == 1
    history = pending(gate)
    assert len(history) == 1
    close(gate, policy)
    assert pending(gate) == history
    with pytest.raises(GateError, match='UNSETTLED_OPERATION'):
        with gate.drain(.1):
            pytest.fail('UNKNOWN settled by admission closure')


@pytest.mark.parametrize('bad', ['symlink', 'truncated', 'different-gate', 'changed-policy'])
def test_admission_fail_closed(launcher, gate, tmp_path, bad):
    binding = write_binding(tmp_path, gate, 'print("UNSAFE")')
    policy = policy_file(tmp_path, gate)
    arguments = command(launcher, binding, policy)
    if bad == 'symlink':
        (gate.directory / 'receiver-closed.json').symlink_to(tmp_path / 'absent')
    elif bad == 'truncated':
        (gate.directory / 'receiver-closed.json').touch(mode=0o600)
    elif bad == 'different-gate':
        other = initialize(tmp_path / 'other')
        policy.write_text(json.dumps(dict(schema=1, generation='old-owner', capture_gate=str(other.directory))))
        arguments = command(launcher, binding, policy)
    else:
        policy.write_text('{}')
    result = subprocess.run(arguments, env=environment(), capture_output=True, timeout=5)
    assert result.returncode in (1, 75) and not result.stdout and not pending(gate)


def test_packaged_close_command_does_not_run_receiver(launcher, gate, tmp_path):
    binding = write_binding(tmp_path, gate, 'raise RuntimeError("never executed")')
    policy = policy_file(tmp_path, gate)
    reply = subprocess.run([*command(launcher, binding, policy), '--close-operation', 'move-one',
                            '--manifest-sha256', 'f' * 64], env=environment(), capture_output=True, timeout=5)
    assert reply.returncode == 0, reply.stderr
    assert json.loads(reply.stdout)['result'] == 'ADMISSION_CLOSED' and not pending(gate)


@pytest.mark.parametrize('child_exit', [0, 1])
def test_detached_native_descendant_retains_admission_until_exit(launcher, gate, tmp_path, child_exit):
    effect = tmp_path / 'descendant-effect'
    child = (f'from pathlib import Path\nprint("DESCENDANT", flush=True)\ninput()\n'
             f'Path({str(effect)!r}).write_text("finished")\nraise SystemExit({child_exit})')
    binding = write_binding(tmp_path, gate,
        f'import subprocess,sys\nsubprocess.Popen([sys.executable,"-c",{child!r}],start_new_session=True)')
    policy = policy_file(tmp_path, gate)
    process = subprocess.Popen(command(launcher, binding, policy), env=environment(), stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert line(process).strip() == 'DESCENDANT'
        close(gate, policy)
        with pytest.raises(GateError, match='DRAIN_TIMEOUT'):
            with gate.drain(.1):
                pytest.fail('native exit admitted capture before descendant')
        assert process.poll() is None and not effect.exists()
        process.communicate('finish\n', timeout=5)
        assert effect.read_text() == 'finished'
        assert process.returncode == child_exit
        assert len(pending(gate)) == child_exit
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=5)


def test_subreaper_does_not_take_over_unrelated_existing_child():
    import sys
    process = subprocess.Popen([sys.executable, '-c', 'input()'], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        with pytest.raises(ValueError, match='CAPTURE_BINDING_REFUSED'):
            with receiver.descendant_wait():
                pytest.fail('unrelated process ownership accepted')
        assert process.poll() is None
        process.communicate(b'finish\n', timeout=5)
        assert process.returncode == 0
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=5)
