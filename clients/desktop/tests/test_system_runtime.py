import fcntl
import importlib.util
import json
import os
from pathlib import Path
import sys

import pytest

import backend

LINUX = Path(__file__).resolve().parents[2] / 'linux'
sys.path.insert(0, str(LINUX))
import system_runtime


@pytest.mark.parametrize('changes', [dict(action='down'), dict(action='serve'), dict(ident='1000'),
    dict(ident='family-connect-mesh@1000.service'), dict(data='endpoint'), dict(uid=1000), dict(kind='chat-direct')])
def test_chat_setup_cannot_expand_privilege(changes):
    request = dict(kind='chat', action='up', ident='fcchat0', data=None)
    request.update(changes)
    with pytest.raises(ValueError):
        backend._session_request(request)


def test_chat_setup_uses_only_existing_authorization_owner(monkeypatch):
    assert backend._session_request(dict(kind='chat', action='up', ident='fcchat0', data=None)) == (
        [backend._SESSION_HELPERS['mesh'], 'chat-up', 'fcchat0'], None)
    monkeypatch.setattr(backend, 'system_component_status', lambda: 'RUNTIME_CONTRACT_MISMATCH')
    monkeypatch.setattr(backend, 'authorization_operation', lambda: pytest.fail('No prompt for incompatible host'))
    with pytest.raises(backend.BackendError, match='RUNTIME_CONTRACT_MISMATCH'):
        backend.prepare_chat_services()


def test_root_setup_derives_uid_and_never_calls_vpn(monkeypatch):
    import pwd
    spec = importlib.util.spec_from_file_location('chat_setup_test', LINUX / 'mesh-helper.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    monkeypatch.setattr(sys, 'argv', ['helper', 'chat-up', 'fcchat0'])
    monkeypatch.setattr(os, 'geteuid', lambda: 0)
    monkeypatch.setenv('PKEXEC_UID', '1234')
    monkeypatch.setattr(pwd, 'getpwuid', lambda uid: uid == 1234 or pytest.fail('Wrong UID'))
    monkeypatch.setattr(backend, 'system_component_status', lambda: 'READY')
    commands = []
    monkeypatch.setattr(helper, 'command', lambda *args: commands.append(args))
    helper.main()
    assert commands == [('systemctl', 'start', 'family-connect-chat-direct@1234.service'),
                        ('systemctl', 'start', 'family-connect-chat-mesh@1234.service')]


def test_runtime_paths_exclude_checkout_pythonpath_and_sites(tmp_path, monkeypatch):
    system_runtime.sysconfig.get_path('stdlib')
    (tmp_path / 'python-runtime.json').write_text(json.dumps(dict(python=list(sys.version_info[:2]))))
    monkeypatch.setattr(sys, 'path', ['checkout', 'user-site', 'dev-venv'])
    monkeypatch.setenv('PYTHONPATH', '/unsafe')
    system_runtime.configure(tmp_path)
    assert sys.path[:2] == [str(tmp_path), str(tmp_path / 'vendor')]
    assert not {'checkout', 'user-site', 'dev-venv', '/unsafe'} & set(sys.path)


@pytest.mark.skipif(os.geteuid() != 0, reason='Real root-owned flock, isolated test runner only')
def test_shared_start_gate_cannot_enter_install_transaction(tmp_path, monkeypatch):
    path = tmp_path / 'install.lock'
    monkeypatch.setattr(system_runtime, 'LOCK', str(path))
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            system_runtime.shared_gate()
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        service = system_runtime.shared_gate()
        try:
            with pytest.raises(BlockingIOError):
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(service)
    finally:
        os.close(descriptor)


def test_idle_window_does_not_hash_the_runtime_again(monkeypatch, tmp_path):
    for name in ('installed.json', 'capabilities.json'):
        (tmp_path / name).write_text('{}')
    asked, answer, clock = [], ['READY'], [1000.0]
    monkeypatch.setattr(backend, 'MESH_ROOT', tmp_path)
    monkeypatch.setattr(backend, '_component_seen', None)
    monkeypatch.setattr(backend.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(backend, 'system_component_status', lambda: asked.append(1) or answer[0])
    assert all(backend.mesh_component_available() for _ in range(5)) and len(asked) == 1
    # The answer does not live for ever.
    clock[0] += 601
    answer[0] = 'INSTALLED_FILE_HASH_MISMATCH'
    assert not backend.mesh_component_available() and len(asked) == 2
    # An installation replaces the inventory, and the window sees it at once.
    answer[0] = 'READY'
    fresh = tmp_path / 'fresh'
    fresh.write_text('{"schema":2}')
    fresh.replace(tmp_path / 'installed.json')
    assert backend.mesh_component_available() and len(asked) == 3
    # Without a system part nothing is kept.
    (tmp_path / 'installed.json').unlink()
    answer[0] = 'RUNTIME_INCOMPLETE'
    assert not backend.mesh_component_available() and not backend.mesh_component_available() and len(asked) == 5


def test_connection_checks_the_runtime_in_full_despite_the_kept_answer(monkeypatch, tmp_path):
    for name in ('installed.json', 'capabilities.json'):
        (tmp_path / name).write_text('{}')
    answer = ['READY']
    monkeypatch.setattr(backend, 'MESH_ROOT', tmp_path)
    monkeypatch.setattr(backend, '_component_seen', None)
    monkeypatch.setattr(backend, 'CANDIDATE_GUARD', lambda _: 'READY')
    monkeypatch.setattr(backend, 'system_component_status', lambda: answer[0])
    assert backend.mesh_component_available()
    answer[0] = 'INSTALLED_FILE_HASH_MISMATCH'
    with pytest.raises(backend.BackendError, match='INSTALLED_FILE_HASH_MISMATCH'):
        backend._AuthorizationSession().call('awg', 'up', 'fcawg00000000', None)


def test_one_operation_checks_the_runtime_once_and_again_after_a_replacement(monkeypatch, tmp_path):
    for name in ('installed.json', 'capabilities.json'):
        (tmp_path / name).write_text('{}')
    asked, answer = [], ['READY']
    monkeypatch.setattr(backend, 'MESH_ROOT', tmp_path)
    monkeypatch.setattr(backend, 'CANDIDATE_GUARD', lambda _: 'READY')
    monkeypatch.setattr(backend, 'system_component_status', lambda: asked.append(1) or answer[0])
    session = backend._AuthorizationSession()
    session.failed = True       # Stops behind the check, before any prompt.
    for action, ident, data in (('import', None, '[Interface]'), ('up', 'fcawg00000000', None), ('up', 'fcawg00000000', None)):
        with pytest.raises(backend.AuthorizationError):
            session.call('awg', action, ident, data)
    assert len(asked) == 1
    fresh = tmp_path / 'fresh'
    fresh.write_text('{"schema":2}')
    fresh.replace(tmp_path / 'installed.json')
    answer[0] = 'BUILD_ID_MISMATCH'
    for _ in range(2):
        with pytest.raises(backend.BackendError, match='BUILD_ID_MISMATCH'):
            session.call('awg', 'up', 'fcawg00000000', None)
    assert len(asked) == 3
    # The next operation of the user begins with a check of its own.
    with pytest.raises(backend.BackendError, match='BUILD_ID_MISMATCH'):
        backend._AuthorizationSession().call('awg', 'up', 'fcawg00000000', None)
    assert len(asked) == 4


def test_network_manager_is_asked_once_for_all_profiles(monkeypatch):
    calls = []
    monkeypatch.setattr(backend, 'run', lambda *args, **_: calls.append(args) or 'b\n')
    driver = backend.Linux()
    monkeypatch.setattr(driver, '_awg_records', lambda: {})
    assert driver.active_among(['a', 'b', 'c']) == ['b'] and len(calls) == 1
    # Nothing is remembered for the next question.
    assert driver.active('b') and not driver.active('a') and len(calls) == 3
    assert driver.active_among(['b']) == ['b'] and len(calls) == 4
