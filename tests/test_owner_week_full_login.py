import base64
import inspect
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import time
from dataclasses import asdict
from types import SimpleNamespace

import pytest

from scripts import owner_week_full_login as full
from scripts import owner_week_full_login_protocol as protocol
from scripts import owner_week_production_backend as backend
from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_runtime as runtime
from test_owner_week_login_contract import captured, arguments
from test_owner_week_full_timer_binding import full_disposable_executor
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


@pytest.mark.parametrize('fault', [None, 'kind', 'worker', 'lost', 'errors', 'closed', 'exit', 'publication'])
def test_full_close_requires_worker_descriptors_and_successful_process_exit(tmp_path, monkeypatch, fault):
    context = SimpleNamespace(directory=tmp_path, unit='fixture.service')
    descriptor = dict(closed=[10, 11], lost_or_reused=[], errors=[],
        foreign_descriptors_closed=False, loss_observed=False)
    cleanup = dict(worker_stopped=True, descriptor=descriptor)
    body = dict(kind='CLOSED', cleanup=cleanup)
    if fault == 'kind':
        body['kind'] = 'READY'
    if fault == 'worker':
        cleanup['worker_stopped'] = False
    if fault == 'lost':
        descriptor['loss_observed'] = True
    if fault == 'errors':
        descriptor['errors'] = ['close failed']
    if fault == 'closed':
        descriptor['closed'] = [10]
    monkeypatch.setattr(full, 'FullContext', lambda executor: context)
    monkeypatch.setattr(full, 'request', lambda context, action: dict(body=body))
    monkeypatch.setattr(full.primitives.preflight, 'unit_state', lambda unit: dict(SubState='exited'))
    commands = []
    def run(argv, **kwargs):
        commands.append(argv)
        return SimpleNamespace(stdout=('ExecMainStatus='+('1' if fault == 'exit' else '0')+
            '\nResult=success\nMainPID=0\nExecMainCode=1\n').encode())
    monkeypatch.setattr(full.subprocess, 'run', run)
    if fault == 'publication':
        def refuse(*args):
            raise OSError('cleanup publication failed')
        monkeypatch.setattr(full.protocol.lifetime, 'write_new', refuse)
    if fault:
        with pytest.raises((full.core.Rejected, OSError), match='CLEANUP_UNKNOWN|EXIT_UNKNOWN|publication failed'):
            full.close(object())
        assert not any('stop' in command for command in commands)
    else:
        assert full.close(object()) == dict(cleanup_confirmed=True, os_exit=0)
        assert json.loads((tmp_path/'closed-confirmed.json').read_text())['reply']['body'] == body
        assert commands[-1] == ['systemctl', '--user', 'stop', context.unit]


def test_full_reconstruction_restores_catalog_clock_not_lifetime(full_disposable_executor, monkeypatch):
    executor = full_disposable_executor
    native = executor.native
    clock = dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), started_monotonic_ns=time.monotonic_ns())
    collector = dict(local_clock=clock, scope='SOURCE_RECONSTRUCTION_FIXTURE_NOT_ADMISSION')
    executor.inventory = dict(collector=collector)
    executor.admission = full.contract.FrozenDocument.freeze(dict(admitted_at=int(time.time()), expires_at=int(time.time())+120))
    native.live_inventory = full.primitives.preflight.LiveInventory(collector,
        full.contract.SOURCE_HASHES['owner_week_preflight.py'], clock['started_monotonic_ns'], full.primitives.preflight._LIVE_COLLECTION_TOKEN)
    executor.root.mkdir(mode=0o700)
    request = full.approval.DisposableApprovalRequest(executor.root/'unsigned.json', executor.root/'no-signature',
        dict(path=str(executor.root/'missing.pub')), executor.candidate, executor.previous,
        {stage: [asdict(command) for command in commands] for stage, commands in native.commands(executor.candidate).items()},
        native.scoped['sources'], '1'*64, full.contract.FrozenDocument.freeze(dict(scope=full.approval.DISPOSABLE_SCOPE)), executor.root)
    executor.authorization = native.authorization = request
    monkeypatch.setattr(full.contract, 'validate_admission', lambda *args: None)
    monkeypatch.setattr(full.contract, 'validate_final_inventory', lambda *args: None)
    executor.reserve(int(time.time()))
    restored = backend.StageExecutor.from_native_context(executor.root, executor.candidate.value['operation'])
    assert restored.native_context() == executor.native_context()
    assert restored.native.commands(executor.candidate) == native.commands(executor.candidate)
    assert restored.native.prepare_login_launcher.__func__ is full.prepare
    assert restored.native.read_login_observation.__func__ is full.read_observation
    assert restored.native.live_inventory._started_monotonic_ns == clock['started_monotonic_ns']
    assert restored.native._full_login_pending == {} and not hasattr(restored.native, '_full_login_install_ack')
    with pytest.raises((IndexError, KeyError, full.core.Rejected, FileNotFoundError)):
        restored.native.read_login_observation()
    assert not (restored.root/'full-login-v4').exists()
    monkeypatch.setattr(full.primitives.preflight.time, 'monotonic_ns', lambda: clock['started_monotonic_ns']+121_000_000_000)
    with pytest.raises(full.core.Rejected, match='LIVE_SWITCH_COLLECTION_EXPIRED'):
        restored.native.live_inventory.switch_admission(restored.candidate, restored.previous, restored.native.scoped_composition()['plan'])


def test_full_protocol_keeps_component_preimage_and_separate_mode():
    original = inspect.getsource(protocol.lifetime.LifetimeController)
    derived = protocol.controller_source()
    assert 'FULL_DISPOSABLE_V4' not in original
    assert 'FULL_LOGIN_CONTEXT_REQUIRED' in derived
    assert 'self.consumed = True' in original and 'self.consumed = True' not in derived
    assert 'self.consumed = False' in derived
    assert derived.count('self.consumed = False') == 1
    assert 'FULL_LOGIN_INSTALL_NO_REPLAY' in derived
    assert "str(len(self.sequence))" in derived
    for mode in ('SOURCE_OFFLINE', 'DISPOSABLE_COMPONENT', 'production', 'FULL_DISPOSABLE_V4'):
        with pytest.raises(RuntimeError, match='FULL_LOGIN_CONTEXT_REQUIRED'):
            protocol.FullLifetimeController('unused', {}, 'unused', 'unused', collect_ns=1,
                mode=mode, execution_context={'full_r2_admission': True})


def test_post_switch_read_validator_does_not_refresh_collection(captured):
    values = arguments(captured)
    values['expected']['schema'] = protocol.SCHEMA
    original_collect = values['collect_ns']
    protocol.pre_switch_validate(**values)
    values['now_ns'] += protocol.lifetime.DEADLINE_NS
    values['current']['started_monotonic_ns'] += protocol.lifetime.DEADLINE_NS
    values['current']['finished_monotonic_ns'] += protocol.lifetime.DEADLINE_NS
    with pytest.raises(RuntimeError, match='ORIGINAL_120S_DEADLINE'):
        protocol.pre_switch_validate(**values)
    protocol.post_switch_validate(**values)
    assert values['collect_ns'] == original_collect
    values['current']['files']['unit']['sha256'] = '0'*64
    with pytest.raises(RuntimeError, match='FILES_CHANGED'):
        protocol.post_switch_validate(**values)


def test_signatures_are_not_hash_or_boolean_authority(tmp_path):
    key = tmp_path/'test-key'
    subprocess.run(['ssh-keygen', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True)
    public = key.with_suffix('.pub').read_bytes()
    body = dict(schema=protocol.SCHEMA, nonce='a'*64, observation_sha256='1'*64)
    signature = base64.b64decode(protocol.sign(key, body))
    before = sorted(path.name for path in tmp_path.iterdir())
    for unused in range(3):
        protocol.signature_verify(public, signature, body)
    assert sorted(path.name for path in tmp_path.iterdir()) == before
    for changed in (dict(body, observation_sha256='2'*64), dict(body, nonce='b'*64), dict(body, applied=True)):
        with pytest.raises(full.core.Rejected, match='FULL_LOGIN_SIGNATURE_NOT_VERIFIED'):
            protocol.signature_verify(public, signature, changed)
    with pytest.raises(full.core.Rejected, match='FULL_LOGIN_SIGNATURE_NOT_VERIFIED'):
        protocol.signature_verify(public, signature, body, namespace='component')


def test_stream_protocol_handles_large_readback_and_lost_ack():
    first, second = socket.socketpair()
    payload = dict(observation='x'*300000)
    worker = threading.Thread(target=lambda: (full.send(first, payload), first.close()))
    worker.start()
    try:
        assert full.receive(second) == payload
        with pytest.raises(full.core.Rejected, match='FULL_LOGIN_LOST_ACK'):
            full.receive(second)
    finally:
        second.close()
        worker.join(timeout=3)
    assert not worker.is_alive()


def test_actual_full_entrypoints_catalog_reconstruction_and_cleanup_are_wired():
    source = inspect.getsource(execution.native_executor_request)
    assert source.index('backend.full_login.bind(pinned)') < source.index('pinned.commands(candidate)')
    source = inspect.getsource(backend.StageExecutor.from_native_context)
    assert source.index('full_login.bind(native)') < source.index('native.commands(candidate)')
    assert 'historical=True' in inspect.getsource(backend.DurableDispatch.inspect_locked)
    assert 'verify_live' in inspect.getsource(backend.DurableDispatch.evaluate)
    source = inspect.getsource(backend.StageExecutor.accept_command_stage)
    assert 'type(dispatch.acceptance) is command_acceptance.NativeCommandAcceptance' in source
    assert 'full_login.verifier_allowed' in source and 'full_login.terminal_gate(self)' in source
    assert 'full_login.close(self)' in inspect.getsource(backend.StageExecutor.continue_native_execution)
    for module in (full, protocol):
        name = 'scripts/'+Path(module.__file__).name
        assert name in runtime.SOURCE_FILES
        assert backend.source_manifest()[Path(module.__file__).name] == full.core.digest(Path(module.__file__).read_bytes())


def test_full_context_does_not_accept_component_or_json():
    for value in (True, {}, SimpleNamespace(native=object()), {'full_r2_admission': True}):
        with pytest.raises(full.core.Rejected, match='FULL_LOGIN_EXECUTOR_REQUIRED'):
            full.FullContext(value)
    executor = object.__new__(backend.StageExecutor)
    executor.native = object.__new__(full.primitives.PinnedPrimitives)
    executor.root = Path('/unused')
    executor.authorization = {'namespace': 'component'}
    executor.previous = SimpleNamespace(origin='DISPOSABLE_BASELINE')
    with pytest.raises(full.core.Rejected, match='FULL_LOGIN_DISPOSABLE_AUTHORIZATION_REQUIRED'):
        full.FullContext(executor)


def test_forged_verifier_is_not_an_allowed_exact_type():
    assert full.verifier_allowed(None, SimpleNamespace(source_sha256='1'*64)) is False
    class Other(full.FullLoginAcceptance):
        pass
    assert full.verifier_allowed(None, object.__new__(Other)) is False


def test_controller_argv_is_stable_and_bound_to_operation():
    plan = dict(operation='operation', local=dict(root='/home/fc-login/native/operation/native-plan',
        agent_socket='/run/user/993/fc-login-agent.sock'))
    argv = full.controller_argv(plan)
    assert full.controller_child_argv(plan) == ['/usr/bin/python3', '-I', '/opt/fc-source/scripts/owner_week_issuance_execution.py',
        '--full-login-controller', '/home/fc-login/native/operation/full-login-v4/request.json']
    assert '--unit=fc-full-login-operation.service' in argv
    assert argv[-5:] == full.controller_child_argv(plan)
    assert '--setenv=SSH_AUTH_SOCK=/run/user/993/fc-login-agent.sock' in argv


def test_lost_controller_ack_blocks_current_context_not_history(tmp_path, monkeypatch):
    context = object.__new__(full.FullContext)
    context.directory = tmp_path
    context.binding = dict(schema=protocol.SCHEMA, operation='source-fixture')
    def lost(*arguments):
        raise ConnectionResetError('LOST_CONTROLLER_ACK')
    monkeypatch.setattr(full, 'exchange', lost)
    with pytest.raises(ConnectionResetError, match='LOST_CONTROLLER_ACK'):
        full.request(context, 'ready')
    record = (tmp_path/'client-failure.json').read_bytes()
    assert json.loads(record)['outcome'] == 'UNKNOWN_NO_REPLAY'
    reconstructed = object.__new__(full.FullContext)
    reconstructed.directory = tmp_path
    with pytest.raises(full.core.Rejected, match='FULL_LOGIN_CURRENT_LIFETIME_UNKNOWN'):
        reconstructed.current()
    assert (tmp_path/'client-failure.json').read_bytes() == record
    assert '.current(' not in inspect.getsource(full.FullLoginAcceptance.verify)


def test_failure_publication_error_preserves_first_cause(tmp_path, monkeypatch):
    context = SimpleNamespace(directory=tmp_path, binding={})
    def lost(*arguments):
        raise ConnectionResetError('FIRST_ACK_LOSS')
    def late(*arguments):
        raise OSError('LATE_FS_ERROR')
    monkeypatch.setattr(full, 'exchange', lost)
    monkeypatch.setattr(protocol.lifetime, 'write_new', late)
    with pytest.raises(ConnectionResetError, match='FIRST_ACK_LOSS') as failure:
        full.request(context, 'ready')
    assert failure.value.__notes__ == ['FULL_LOGIN_FAILURE_PUBLICATION_UNKNOWN:OSError']


def test_actual_full_preparer_rejects_expired_historical_rendering_parent():
    parent = dict(operation='preview-render-only-counterexample', created_at=1797064374,
        expires_at=1797669174, forward_expires_at=1797669173)
    with pytest.raises(full.core.Rejected, match='^PREDECESSOR_EXPIRED_OR_FUTURE$'):
        full.core.prepare_generation(parent, 1797745536, 'preview-isolated-old', dict(nl1=31212, nl2=31196))
