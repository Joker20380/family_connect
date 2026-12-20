import json
import socket
import subprocess
import threading
from types import SimpleNamespace

import pytest

from scripts import owner_week_full_login as full
from scripts import owner_week_login_sandbox as login
from scripts import owner_week_operator_approval as approval
from scripts import owner_week_production_backend as backend


def test_real_ipc_rejects_controller_command_before_sending_request(tmp_path):
    context = SimpleNamespace(directory=tmp_path, plan=dict(local=dict(root='/source-fixture/native-plan')),
        current=lambda: None, remaining=lambda role: 5)
    ready = threading.Event()
    received = []
    def server():
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(full.address(context))
            listener.listen(1)
            ready.set()
            channel, unused = listener.accept()
            with channel:
                received.append(channel.recv(1024))
    worker = threading.Thread(target=server)
    worker.start()
    assert ready.wait(2)
    try:
        with pytest.raises(full.core.Rejected, match='FULL_LOGIN_CONTROLLER_COMMAND_CHANGED'):
            full.exchange(context, 'ready')
    finally:
        worker.join(timeout=3)
    assert not worker.is_alive() and received == [b'']


@pytest.mark.parametrize('environment', [None, '/foreign-agent'])
def test_controller_requires_exact_plan_agent_before_custody(environment, monkeypatch):
    if environment is None:
        monkeypatch.delenv('SSH_AUTH_SOCK', raising=False)
    else:
        monkeypatch.setenv('SSH_AUTH_SOCK', environment)
    with pytest.raises(full.core.Rejected, match='FULL_LOGIN_AGENT_ENVIRONMENT_CHANGED'):
        full.controller_environment(dict(local=dict(agent_socket=login.AGENT)))


@pytest.mark.parametrize('kind', ['missing', 'file', 'foreign', 'symlink'])
def test_actual_socket_metadata_cannot_supply_wrong_custody(tmp_path, monkeypatch, kind):
    target = tmp_path/'agent'
    channel = socket.socket(socket.AF_UNIX)
    if kind == 'file':
        target.write_text('not a socket')
    elif kind != 'missing':
        channel.bind(str(tmp_path/'actual'))
        if kind == 'symlink':
            target.symlink_to(tmp_path/'actual')
        else:
            target = tmp_path/'actual'
    monkeypatch.setattr(login, 'AGENT', str(target))
    monkeypatch.setenv('SSH_AUTH_SOCK', str(target))
    monkeypatch.setattr(full.os, 'geteuid', lambda: 993)
    try:
        with pytest.raises((full.core.Rejected, FileNotFoundError)):
            full.controller_environment(dict(local=dict(agent_socket=str(target))))
    finally:
        channel.close()


@pytest.mark.parametrize('changed', ['context', 'argv', 'child_argv', 'environment'])
def test_controller_rejects_changed_bound_launch_before_authorization(tmp_path, monkeypatch, changed):
    context = object.__new__(full.FullContext)
    context.directory = tmp_path
    context.current = lambda: None
    context.collect_ns = 100
    context.binding = dict(scope='SOURCE_NOT_ADMISSION')
    context.plan = dict(operation='source-scope', _sha256='a'*64, paths=dict(owner_unit='source.service'),
        forward_expires_at=200, local=dict(root='/source/native-plan', agent_socket='/source/agent'))
    environment = dict(agent_socket='/source/agent', inode=1, device=2, uid=993)
    context.executor = SimpleNamespace(candidate=full.contract.FrozenDocument.freeze(dict(generation=dict(owner={}))),
        authorize=lambda: pytest.fail('must refuse before authorization'))
    monkeypatch.setattr(full.component, 'prerequisites', lambda plan: None)
    monkeypatch.setattr(full, 'controller_environment', lambda plan: environment)
    launch = dict(context=context.binding, environment=environment,
        argv=full.controller_argv(context.plan), child_argv=full.controller_child_argv(context.plan))
    launch[changed] = dict(changed=True) if changed in ('context', 'environment') else ['changed']
    full.protocol.lifetime.write_new(tmp_path/'controller-launch.intent.json', launch)
    binding = dict(operation='source-scope', plan_sha256='a'*64, config_sha256=full.contract.sha({}),
        target='source.service', expires_at=200)
    with pytest.raises(full.core.Rejected, match='FULL_LOGIN_LAUNCH_BINDING_CHANGED'):
        context.controller_scope(binding, 100)


def test_missing_readback_does_not_call_live_verifier_or_create_evidence():
    dispatch = object.__new__(backend.DurableDispatch)
    dispatch.acceptance = object.__new__(full.FullLoginAcceptance)
    assert dispatch.evaluate(0, {}, None, 100) == dict(outcome='UNKNOWN', facts=None, reason='COMMAND_READBACK_MISSING')
    assert dispatch.evaluate(0, {}, None, 100, historical=True)['outcome'] == 'UNKNOWN'


def test_real_dispatch_missing_readback_keeps_primary_and_blocks_next_effect(tmp_path):
    root = tmp_path/'ledger'
    root.mkdir(mode=0o700)
    candidate = full.contract.FrozenDocument.freeze(dict(operation='source-refused-controller'))
    admission = full.contract.FrozenDocument.freeze(dict(scope='SOURCE_NOT_ADMISSION'))
    commands = [full.primitives.Command(full.STAGE, str(index), 'OWNER', 'SOURCE_FAILURE_ONLY', (), (), True,
        '1'*64) for index in range(2)]
    verifier = object.__new__(full.FullLoginAcceptance)
    verifier.source_sha256 = '2'*64
    stage_intent = dict(operation=candidate.value['operation'], plan_sha256=candidate.sha256,
        admission_sha256=admission.sha256, stage=full.STAGE, recorded_at=99)
    dispatch = backend.DurableDispatch(root, candidate, admission, commands,
        acceptance=verifier, stage_intent=stage_intent)
    calls = []
    def effect():
        calls.append('effect')
        (tmp_path/'own-effect').write_bytes(b'one invocation')
        raise full.core.Rejected('FULL_LOGIN_CONTROLLER_START_UNKNOWN')
    def readback(index):
        calls.append('readback')
        raise FileNotFoundError('NO_INSTALL_ACK')
    result = dispatch.continue_commands([effect, effect], readback, lambda *args: None, clock=lambda: 100)
    assert result['substantive_acceptance'] is False
    state = dispatch.inspect()
    assert state['results'][0]['failure']['primary']['reason'] == 'FULL_LOGIN_CONTROLLER_START_UNKNOWN'
    assert state['resolutions'][0]['evaluation']['reason'] == 'COMMAND_READBACK_MISSING'
    assert state['effective'] == ['UNKNOWN'] and len(state['intents']) == 1
    for unused in range(3):
        assert dispatch.inspect() == state
    with pytest.raises(full.core.Rejected, match='PRIOR_EFFECT_NOT_INDEPENDENTLY_ACCEPTED'):
        dispatch.invoke(1, effect, lambda: readback(1), 101)
    assert calls == ['effect', 'readback']


@pytest.mark.parametrize('publication_failure', [False, True])
def test_authorization_failure_diagnostics_preserve_primary_and_join(tmp_path, publication_failure):
    completed = set()
    def remote(plan, role, source, parameters, *, timeout, evidence_dir):
        assert source == approval.DISPOSABLE_READBACK and parameters == {} and timeout == 15
        (evidence_dir/'ssh.stderr').write_bytes(b'Permission denied (publickey).\n'+b'x'*5000)
        completed.add(role)
        raise full.core.Rejected('REMOTE_REFUSED:'+role+':exit=255')
    def write(path, raw):
        if publication_failure:
            raise OSError('DIAGNOSTIC_WRITE_FAILED')
        path.write_bytes(raw)
    route = SimpleNamespace(remote_json=remote, write_new=write, _ssh_argv=lambda plan, role: ['ssh', role])
    with pytest.raises(full.core.Rejected, match='REMOTE_REFUSED:RU:exit=255') as raised:
        approval.read_disposable_targets(route, dict(_sha256='a'*64),
            dict(targets={role: dict(role=role) for role in ('RU', 'NL1', 'NL2')}), evidence_dir=tmp_path)
    assert completed == {'RU', 'NL1', 'NL2'}
    if publication_failure:
        assert raised.value.__notes__ == ['AUTHORIZATION_DIAGNOSTIC_UNKNOWN:OSError']
    else:
        diagnostic = json.loads((tmp_path/'RU/failure.json').read_text())
        assert diagnostic['reason'] == 'REMOTE_REFUSED:RU:exit=255'
        assert diagnostic['returncode'] == 255 and diagnostic['signal'] is None
        assert len(diagnostic['stderr'][0]['prefix']) == 4096
        assert diagnostic['scope'] == 'DIAGNOSTIC_NOT_AUTHORITY'


@pytest.mark.parametrize('state', ['running', 'exited-no-group-proof', 'exited'])
def test_startup_cleanup_requires_independent_process_group_exit(tmp_path, monkeypatch, state):
    context = SimpleNamespace(directory=tmp_path, unit='own.service', binding=dict(operation='source-fixture'),
        plan=dict(local=dict(root='/source-fixture/native-plan')))
    (tmp_path/'failure.json').write_text(json.dumps(dict(reason='REMOTE_REFUSED:RU:exit=255')))
    (tmp_path/'failure.json').chmod(0o600)
    full.protocol.lifetime.write_new(tmp_path/'server-start.intent.json', dict(context=context.binding,
        pid=1000000000, invocation_id='a'*32, argv_sha256=full.contract.sha(full.controller_child_argv(context.plan))))
    group = '/fc-nonexistent-source-fixture' if state != 'exited-no-group-proof' else ''
    values = dict(MainPID='1234' if state == 'running' else '0', ControlPID='0', ExecMainCode='1',
        ExecMainStatus='1', Result='exit-code', InvocationID='a'*32, ControlGroup=group)
    def run(argv, **kwargs):
        assert argv[0] in ('systemctl', 'journalctl')
        assert 'stop' not in argv and 'restart' not in argv
        output = '\n'.join(key+'='+value for key,value in values.items()) if argv[0] == 'systemctl' else 'bounded journal'
        return subprocess.CompletedProcess(argv, 0, stdout=output.encode(), stderr=b'')
    monkeypatch.setattr(full.subprocess, 'run', run)
    result = full.startup_readback(context)
    assert result['outcome'] == 'UNKNOWN_NO_REPLAY'
    assert result['failure']['reason'] == 'REMOTE_REFUSED:RU:exit=255'
    assert result['cleanup'] == ('OS_PROCESS_GROUP_EXIT_CONFIRMED' if state == 'exited' else 'UNKNOWN')
