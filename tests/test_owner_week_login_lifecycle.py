import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time

import pytest

from scripts import owner_week_login_contract as contract
from scripts.owner_week_login_lifecycle import OwnedPidfd, ChildExchange, OUTPUT_LIMIT


@pytest.fixture
def controller(tmp_path):
    value = contract.LifetimeController.__new__(contract.LifetimeController)
    value.directory, value.binding = tmp_path, {'operation': 'offline-lifecycle-no-authority'}
    value.failure, value.consumed, value.sequence = None, False, []
    value.failure_lock = threading.Lock()
    value.collector = {}
    value.collect_ns = time.monotonic_ns()
    value.address = 'unused-offline-lifecycle-socket'
    value.read = lambda: None
    value.check = lambda unused: None
    value.finalization_errors = []
    value.last_child_result = None
    value.cleanup_result = None
    value.channel_lock = threading.Lock()
    value.channel, value.server, value.peer = None, None, None
    value.closed = False
    value.owned_pidfd = OwnedPidfd(os.getpid())
    value.descriptor = value.owned_pidfd.descriptor
    yield value
    value.close()


@pytest.mark.parametrize('death', ['exit', 'signal', 'missing-exe'])
def test_early_child_registration_is_reconciled(controller, monkeypatch, death):
    children = []
    actual_popen, actual_start = subprocess.Popen, contract.process_start
    def spawn(*args, **kwargs):
        child = actual_popen(*args, **kwargs)
        children.append(child)
        return child
    def ordered_start(pid):
        start = actual_start(pid)
        children[-1].wait(timeout=5)
        if death == 'missing-exe':
            raise PermissionError('deterministic identity read refused')
        return start
    monkeypatch.setattr(subprocess, 'Popen', spawn)
    monkeypatch.setattr(contract, 'process_start', ordered_start)
    code = 'import os,sys,signal;print("child-error",file=sys.stderr,flush=True);'
    code += 'os.kill(os.getpid(),signal.SIGTERM)' if death == 'signal' else 'sys.exit(23)'
    with pytest.raises((FileNotFoundError, PermissionError)):
        controller.run_child('installer', [sys.executable, '-c', code])
    record = json.loads((controller.directory/'installer.result.json').read_text())
    assert record['returncode'] == (-signal.SIGTERM if death == 'signal' else 23)
    assert record['reaped'] and record['stderr'] == 'child-error\n'
    assert controller.failure is not None and not controller.registered.is_set()
    with pytest.raises(ChildProcessError): os.waitpid(children[0].pid, os.WNOHANG)
    with pytest.raises(RuntimeError, match='UNKNOWN_OR_CONSUMED_NO_REPLAY'):
        controller.run_child('installer', [sys.executable, '-c', 'raise AssertionError()'])
    assert len(children) == 1


def test_popen_failure_has_durable_unknown(controller, monkeypatch):
    def fail(*args, **kwargs): raise OSError('spawn refused')
    monkeypatch.setattr(subprocess, 'Popen', fail)
    with pytest.raises(OSError, match='spawn refused'):
        controller.run_child('installer', ['/missing-executable'])
    record = json.loads((controller.directory/'installer.result.json').read_text())
    assert record['spawn_returned'] is False and record['returncode'] is None and record['reaped'] is None
    assert (controller.directory/'login-contract.unknown.json').exists()


@pytest.mark.parametrize('publication', ['result', 'all-diagnostics'])
def test_publication_failure_preserves_first_reason(controller, monkeypatch, publication):
    actual = contract.write_new
    def write(path, value):
        if str(path).endswith('.result.json') or (publication == 'all-diagnostics' and not str(path).endswith('.intent.json')):
            raise OSError('diagnostics refused')
        return actual(path, value)
    def fail(*args, **kwargs): raise OSError('primary spawn failure')
    monkeypatch.setattr(contract, 'write_new', write)
    monkeypatch.setattr(subprocess, 'Popen', fail)
    with pytest.raises(OSError, match='primary spawn failure'):
        controller.run_child('installer', ['/missing'])
    assert 'primary spawn failure' in controller.failure
    assert controller.last_child_result['primary_reason'] == controller.failure
    assert any('diagnostics refused' in value['error'] for value in controller.finalization_errors)
    if publication == 'result':
        record = json.loads((controller.directory/'installer.finalization.json').read_text())
        assert 'primary spawn failure' in record['primary_reason'] and record['finalization_errors']


@pytest.mark.parametrize('kind', ['pipe', 'socket'])
def test_reused_descriptor_is_never_closed(controller, kind):
    descriptor = controller.descriptor
    os.close(descriptor)
    resources = os.pipe() if kind == 'pipe' else socket.socketpair()
    foreign = resources[0] if kind == 'pipe' else resources[0].fileno()
    assert foreign == descriptor
    try:
        with pytest.raises(RuntimeError, match='PIDFD_OWNERSHIP_LOST'): controller.owned_pidfd.verify()
        first = controller.close()
        assert first['worker_stopped'] and first['descriptor']['lost_or_reused'] == [descriptor]
        assert controller.close() == first
        os.fstat(foreign)
        assert controller.failure is not None
    finally:
        for resource in resources:
            os.close(resource) if kind == 'pipe' else resource.close()


def test_normal_close_is_idempotent_and_does_not_leak(controller):
    numbers = (controller.descriptor, controller.owned_pidfd.anchor)
    controller.consumed = True
    first = controller.close()
    assert first['descriptor']['closed'] == list(numbers) and not first['descriptor']['lost_or_reused']
    assert controller.close() == first and controller.failure is None
    for descriptor in numbers:
        with pytest.raises(OSError): os.fstat(descriptor)


def test_descriptor_loss_cannot_be_repaired_for_acceptance(controller):
    descriptor = controller.descriptor
    os.close(descriptor)
    with pytest.raises(RuntimeError, match='PIDFD_OWNERSHIP_LOST'):
        controller.owned_pidfd.verify()
    os.dup2(controller.owned_pidfd.anchor, descriptor)
    with pytest.raises(RuntimeError, match='PIDFD_OWNERSHIP_LOST'):
        controller.owned_pidfd.verify()
    assert controller.close()['descriptor']['loss_observed']


def test_failed_pre_dispatch_observation_latches_unknown(controller):
    controller.read = lambda: (_ for _ in ()).throw(RuntimeError('observation lost'))
    with pytest.raises(RuntimeError, match='observation lost'):
        controller.run_child('installer', [sys.executable, '-c', 'pass'])
    assert controller.failure and not (controller.directory/'installer.intent.json').exists()


def test_cleanup_stops_request_blocked_in_recv(controller):
    controller.address = '\0fc-login-lifecycle-' + str(os.getpid())
    controller.server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    controller.server.bind(controller.address)
    controller.server.listen(1)
    controller.server.settimeout(.1)
    controller.registered = threading.Event()
    controller.registered.set()
    controller.peer = (os.getpid(), os.geteuid(), contract.process_start(os.getpid()), 'nonce',
        Path('/proc/self/cmdline').read_bytes().decode().rstrip('\0').split('\0'),
        contract.hashlib.sha256(Path('/proc/self/exe').read_bytes()).hexdigest())
    controller.thread = threading.Thread(target=controller.serve)
    controller.thread.start()
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.connect(controller.address)
        deadline = time.monotonic()+3
        while controller.channel is None:
            assert time.monotonic() < deadline
            time.sleep(.001)
        result = controller.close()
    assert result['worker_stopped'] and not controller.thread.is_alive()


def test_join_timeout_is_not_worker_completion(controller, monkeypatch):
    stop = threading.Event()
    controller.server = socket.socket()
    controller.thread = threading.Thread(target=stop.wait)
    controller.thread.start()
    original_join = controller.thread.join
    monkeypatch.setattr(controller.thread, 'join', lambda timeout: original_join(timeout=.01))
    first = controller.close()
    assert first['worker_stopped'] is False and first['descriptor'] is None
    controller.owned_pidfd.verify()
    stop.set()
    original_join(timeout=2)
    second = controller.close()
    assert second['worker_stopped'] and second['descriptor']['closed']


def test_bounded_output_and_actual_reap():
    child = subprocess.Popen([sys.executable, '-c', 'import sys;sys.stdout.buffer.write(b"x"*'+str(OUTPUT_LIMIT+123)+')'],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    exchange = ChildExchange(child)
    exchange.communicate(None, 5)
    assert len(exchange.output['stdout']) == OUTPUT_LIMIT
    assert exchange.record()['output_truncated'] and exchange.record()['reaped']
    exchange.close_pipes()


def test_timeout_and_lost_ack_block_replay(controller, monkeypatch):
    original = ChildExchange.communicate
    calls = []
    def bounded(self, payload, timeout):
        calls.append(timeout)
        return original(self, payload, .03 if len(calls) == 1 else timeout)
    monkeypatch.setattr(ChildExchange, 'communicate', bounded)
    with pytest.raises(subprocess.TimeoutExpired):
        controller.run_child('installer', [sys.executable, '-c', 'import time;print("started",flush=True);time.sleep(30)'])
    assert controller.last_child_result['signal'] == signal.SIGKILL and controller.last_child_result['reaped']
    with pytest.raises(RuntimeError, match='UNKNOWN_OR_CONSUMED_NO_REPLAY'):
        controller.run_child('reader', [sys.executable, '-c', 'pass'])
