import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import threading
from types import SimpleNamespace

import pytest

from scripts import owner_week_login_sandbox as login
from scripts import owner_week_service_sandbox as sandbox


@pytest.fixture
def prepared(tmp_path):
    tmp_path.chmod(0o700)
    settings = dict(operation='preview-sandbox-login-new', owner_unit='fc-owner.service',
        launcher_unit='fc-mesh-owner-login-preview-sandbox-login-new.service',
        issued_at=100, expires_at=604900, forward_expires_at=604899, config_sha256='a' * 64,
        plan_sha256='b' * 64, ports=[52212, 52196])
    accepted = SimpleNamespace(absent=lambda state: state['LoadState'] == 'not-found',
        running=lambda state: state['ActiveState'] == 'active',
        accepted_inputs=lambda: (dict(operation=settings['operation']), dict(expires_at=settings['forward_expires_at'])),
        usable_agent=lambda *args: True, no_orphan=lambda: None, command=lambda agent: ['systemd-run', '--user', agent])
    state = dict(LoadState='not-found', ActiveState='inactive')
    calls = []
    def execute(argv, **kwargs):
        calls.append(argv)
        assert list(tmp_path.glob('*.intent.json')) and list(tmp_path.glob('*.dispatch.json'))
        return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')
    options = dict(directory=tmp_path, state_reader=lambda unit: state, now=200, invocation='a' * 32,
                   observe=lambda settings: dict(pid=42, starttime='99', boot_id='boot'), execute=execute)
    return settings, accepted, options, calls, state


def test_positive_durable_intent_and_no_replay(prepared):
    settings, accepted, options, calls, state = prepared
    result = login.launch_once(settings, accepted, **options)
    assert result['status'] == 'PASS' and result['acknowledged'] is True
    assert len(calls) == 1
    assert settings['forward_expires_at'] == 604899


@pytest.mark.parametrize('state_name', ['active', 'loaded', 'inactive', 'stopped', 'failed'])
def test_existing_owner_never_restarted(prepared, state_name):
    settings, accepted, options, calls, state = prepared
    state.update(LoadState='loaded', ActiveState=state_name)
    assert login.launch_once(settings, accepted, **options)['status'] == 'PRESERVED'
    assert calls == []


@pytest.mark.parametrize('kind', ['missing', 'wrong_key', 'no_signature', 'swapped_socket', 'foreign_owner'])
def test_agent_refusal_before_intent(prepared, kind):
    settings, accepted, options, calls, state = prepared
    accepted.usable_agent = lambda *args: False
    with pytest.raises(login.core.Rejected, match='LOGIN_AGENT_PROOF'):
        login.launch_once(settings, accepted, **options)
    assert not calls and not list(options['directory'].glob('*.intent.json'))


@pytest.mark.parametrize('kind', ['expired', 'near_expiry', 'future', 'window', 'binding', 'runtime'])
def test_expiry_and_binding_refusals(prepared, kind):
    settings, accepted, options, calls, state = prepared
    if kind == 'expired':
        options['now'] = settings['forward_expires_at']
    elif kind == 'near_expiry':
        options['now'] = settings['forward_expires_at'] - 299
    elif kind == 'future':
        options['now'] = 99
    elif kind == 'window':
        settings['expires_at'] += 1
    else:
        accepted.accepted_inputs = lambda: (_ for _ in ()).throw(login.core.Rejected('PACKAGE_CHANGED'))
    with pytest.raises(login.core.Rejected):
        login.launch_once(settings, accepted, **options)
    assert calls == []


@pytest.mark.parametrize('failure', ['timeout', 'readback', 'refused'])
def test_unknown_or_refusal_blocks_new_session_attempt(prepared, failure):
    settings, accepted, options, calls, state = prepared
    def execute(argv, **kwargs):
        calls.append(argv)
        if failure == 'timeout':
            raise subprocess.TimeoutExpired(argv, 15)
        return SimpleNamespace(returncode=1 if failure == 'refused' else 0, stdout=b'', stderr=b'')
    options['execute'] = execute
    if failure == 'readback':
        options['observe'] = lambda settings: (_ for _ in ()).throw(ProcessLookupError())
    result = login.launch_once(settings, accepted, **options)
    assert result['status'] == ('REFUSED' if failure == 'refused' else 'UNKNOWN')
    assert result['acknowledged'] is (failure != 'timeout')
    options['invocation'] = 'b' * 32
    with pytest.raises(login.core.Rejected, match='LOGIN_UNKNOWN_NO_REPLAY'):
        login.launch_once(settings, accepted, **options)
    assert len(calls) == 1


def test_unfinished_intent_and_foreign_generation(prepared):
    settings, accepted, options, calls, state = prepared
    path = options['directory'] / 'launch-previous.intent.json'
    sandbox.save(path, dict(operation=settings['operation']))
    with pytest.raises(login.core.Rejected, match='UNFINISHED'):
        login.launch_once(settings, accepted, **options)
    settings['operation'] = 'preview-sandbox-other-new'
    with pytest.raises(login.core.Rejected, match='FOREIGN'):
        login.launch_once(settings, accepted, **options)
    assert calls == []


def test_concurrent_launch_only_one_dispatch(prepared):
    settings, accepted, options, calls, state = prepared
    entered, release = threading.Event(), threading.Event()
    def execute(argv, **kwargs):
        calls.append(argv)
        entered.set()
        assert release.wait(5)
        return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')
    options['execute'] = execute
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(login.launch_once, settings, accepted, **options)
        assert entered.wait(5)
        try:
            refused = login.launch_once(settings, accepted, **dict(options, invocation='b' * 32))
            assert refused['reason'] == 'LOGIN_CONCURRENT_PRESERVED' and refused['dispatched'] is False
        finally:
            release.set()
        assert future.result()['status'] == 'PASS'
    assert len(calls) == 1


def test_existing_previous_process_prevents_recovery(prepared, monkeypatch):
    settings, accepted, options, calls, state = prepared
    login.launch_once(settings, accepted, **options)
    monkeypatch.setattr(login, 'previous_process_gone', lambda value: False)
    with pytest.raises(login.core.Rejected, match='PREVIOUS_PROCESS_ALIVE'):
        login.launch_once(settings, accepted, **dict(options, invocation='b' * 32))
    assert len(calls) == 1


def test_new_session_not_new_authority(prepared, monkeypatch):
    settings, accepted, options, calls, state = prepared
    login.launch_once(settings, accepted, **options)
    monkeypatch.setattr(login, 'previous_process_gone', lambda value: True)
    result = login.launch_once(settings, accepted, **dict(options, invocation='b' * 32))
    assert result['status'] == 'PASS' and len(calls) == 2
    assert len(list(options['directory'].glob('*.intent.json'))) == 2


def test_units_are_persistent_user_autostart_not_owner_restart(prepared):
    settings = prepared[0]
    units = login.render_units(settings, 'c' * 64)
    launcher = units[settings['launcher_unit']]
    assert 'WantedBy=default.target' in launcher and 'Requires=fc-login-agent.service' in launcher
    assert 'Restart=no' in launcher and 'systemctl start' not in launcher
    assert 'SSH_AUTH_SOCK=/run/user/993/' in units['fc-login-agent.service']


def test_real_pinned_source_adaptation(prepared):
    trust_path = os.environ.get('FC_WEEK_SUCCESSOR_TRUST')
    assert trust_path, 'Pinned inputs required for this qualification'
    trust = json.loads(Path(trust_path).read_bytes())
    raw = login.core.read_bound(trust['login_source']['path'], trust['login_source']['binding'])
    source = login.adapt_accepted_source(raw, prepared[0])
    namespace = dict(__name__='_pinned_test')
    exec(compile(source, '<pinned-test>', 'exec'), namespace)
    assert namespace['PLAN_DIR'] == login.PACKAGE and namespace['OPERATION'] == prepared[0]['operation']
    assert namespace['command'](login.AGENT)[0:2] == ['systemd-run', '--user']
    assert namespace['absent'](dict(LoadState='not-found', ActiveState='inactive', SubState='dead', MainPID='0'))
    assert not namespace['absent'](dict(LoadState='loaded', ActiveState='failed', SubState='failed', MainPID='0'))
    with pytest.raises(login.core.Rejected, match='ACCEPTED_LOGIN_SOURCE'):
        login.adapt_accepted_source(raw + b'\n', prepared[0])


def test_original_launcher_cross_invocation_unknown_reproduction(prepared, monkeypatch):
    settings, accepted, options, calls, state = prepared
    trust = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_TRUST']).read_bytes())
    source = login.adapt_accepted_source(Path(trust['login_source']['path']).read_bytes(), settings)
    namespace = dict(__name__='_pinned_baseline')
    exec(compile(source, '<pinned-baseline>', 'exec'), namespace)
    namespace.update(state=lambda unit: dict(LoadState='not-found', ActiveState='inactive', SubState='dead', MainPID='0'),
        accepted_inputs=accepted.accepted_inputs, pick_agent=lambda *args: '/sandbox/test.sock', no_orphan=lambda: None)
    monkeypatch.setattr(login.time, 'time', lambda: 200)
    def timeout(argv, **kwargs):
        calls.append(argv)
        raise subprocess.TimeoutExpired(argv, 15)
    monkeypatch.setattr(subprocess, 'run', timeout)
    for invocation in ('a' * 32, 'b' * 32):
        monkeypatch.setenv('INVOCATION_ID', invocation)
        with pytest.raises(RuntimeError, match='UNKNOWN_NO_RETRY'):
            namespace['login_run']({}, options['directory'])
    assert len(calls) == 2
    assert len(list(options['directory'].glob('launch-*.json'))) == 2


def test_login_failure_preserves_authority_and_nonzero_exit():
    outcome = dict(selected_native_consumer='login-recovery', native_consumers={'login-recovery': 'UNKNOWN'},
                   status='TRANSPORT_QUALIFIED_LOGIN_RECOVERY_PASS', potential_guest_effects=True)
    assert sandbox.preserve_unknown_images(outcome)
    assert sandbox.host_exit_code(0, outcome, dict(container_absent=True, sockets_removed=True, authority_removed=True)) == 1


def test_no_host_install_or_session_entry():
    with pytest.raises((FileNotFoundError, login.core.Rejected)):
        login.guest_scope()


@pytest.mark.parametrize('report', [None, {}, {'status': 'PASS'}, {'status': 'UNKNOWN', 'attempts': []}])
def test_partial_or_malformed_never_functional_pass(report):
    assert login.functional_acceptance(dict(login=report)) == 'NOT_ACCEPTED'


@pytest.mark.parametrize('attempt', [True, 0, -1, 3, '1'])
def test_session_attempts_closed_before_dispatch(monkeypatch, attempt):
    monkeypatch.setattr(login, 'guest_scope', lambda: None)
    with pytest.raises(login.core.Rejected, match='LOGIN_SESSION_ATTEMPT'):
        login.session_open(attempt)
