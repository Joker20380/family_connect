import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest

from scripts import owner_week_login_adapter as login
from scripts import owner_week_successor as core


@pytest.fixture
def rendered(tmp_path):
    source = Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py'
    if not source.exists():
        pytest.skip('Pinned accepted login source required')
    root = tmp_path / 'generation'
    plan = dict(operation='recovery-20261214-170000-01234567', created_at=100, expires_at=604900,
        forward_expires_at=604899, local=dict(root=str(root)), _sha256='1' * 64,
        paths=dict(owner_unit='fc-mesh-owner-recovery-20261214-170000-01234567.service'),
        r1=dict(ports=dict(nl1=53212, nl2=53196)))
    raw = login.render(source.read_bytes(), plan, '2' * 64)
    namespace = dict(__name__='_rendered_login_test', __file__=str(tmp_path / 'installer.py'))
    exec(compile(raw, '<bound-accepted-login>', 'exec'), namespace)
    return namespace, raw, plan


def test_real_installer_commands_are_bound_to_plan_without_installing(rendered):
    namespace, raw, plan = rendered
    assert b'recovery-20261207-' not in raw
    assert b'[53212, 53196]' in raw
    command = namespace['command']('/run/user/1000/existing-agent')
    assert '--unit=' + plan['paths']['owner_unit'] in command
    assert str(Path(plan['local']['root']) / 'owner-package/owner.json') in command
    assert command[-1] == '2' * 64
    assert namespace['EXPIRY'] == plan['expires_at']
    assert 'r1_prior_launches(directory)' in raw.decode()


def test_real_process_lifetime_readback_and_unfinished_intent_no_replay(rendered, tmp_path):
    namespace, _, plan = rendered
    argv = [sys.executable, '-c', 'import time; time.sleep(30)',
        str(Path(plan['local']['root']) / 'owner-package/continuity_transport.py'),
        str(Path(plan['local']['root']) / 'owner-package/owner.json'), '2' * 64]
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        state = dict(LoadState='loaded', ActiveState='active', SubState='running', MainPID=str(process.pid),
                     InvocationID='a' * 32, ExecStart=shlex.join(argv))
        namespace['state'] = lambda unit: dict(state)
        observation = namespace['r1_owner_process']()
        assert observation['pid'] == process.pid and observation['plan_sha256'] == plan['_sha256']
        intent = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], config_sha256='2' * 64,
                      expires_at=plan['forward_expires_at'], invocation='a' * 32)
        path = tmp_path / ('launch-' + 'a' * 32 + '.json')
        path.write_bytes(core.canonical(intent)); path.chmod(0o600)
        with pytest.raises(RuntimeError, match='LOGIN_UNFINISHED_INTENT_NO_REPLAY'):
            namespace['r1_prior_launches'](tmp_path)
        terminal = path.with_name(path.stem + '-result.json')
        terminal.write_bytes(core.canonical(dict(intent, returncode=0, process=observation)))
        terminal.chmod(0o600)
        with pytest.raises(RuntimeError, match='LOGIN_PREVIOUS_PROCESS_ALIVE'):
            namespace['r1_prior_launches'](tmp_path)
    finally:
        process.terminate()
        process.wait(timeout=5)
    namespace['r1_prior_launches'](tmp_path)
    value = json.loads(terminal.read_bytes())
    value['returncode'] = True
    terminal.write_bytes(core.canonical(value))
    with pytest.raises(RuntimeError, match='LOGIN_UNKNOWN_NO_REPLAY'):
        namespace['r1_prior_launches'](tmp_path)


def test_loaded_failed_owner_is_preserved_without_start(rendered, tmp_path, monkeypatch):
    namespace, _, _ = rendered
    namespace['state'] = lambda unit: dict(LoadState='loaded', ActiveState='failed', MainPID='0')
    namespace['emit'] = lambda *args, **kwargs: None
    def forbidden(*args, **kwargs):
        pytest.fail('NATIVE_EFFECT')
    monkeypatch.setattr(subprocess, 'run', forbidden)
    assert namespace['login_run']({}, tmp_path) == 0
    assert not list(tmp_path.glob('launch-*'))


@pytest.mark.parametrize('change', ['operation', 'plan', 'expiry', 'invocation', 'unknown', 'orphan'])
def test_foreign_partial_or_unknown_login_receipts_cannot_enable_replay(rendered, tmp_path, change):
    namespace, _, plan = rendered
    intent = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], config_sha256='2' * 64,
                  expires_at=plan['forward_expires_at'], invocation='a' * 32)
    terminal = dict(intent, returncode=0, process=dict(intent, pid=os.getpid(), starttime='1',
                                                     boot_id='previous-boot'))
    if change == 'operation':
        terminal['operation'] = 'foreign'
    elif change == 'plan':
        terminal['plan_sha256'] = '3' * 64
    elif change == 'expiry':
        terminal['expires_at'] += 1
    elif change == 'invocation':
        terminal['invocation'] = 'b' * 32
    elif change == 'unknown':
        terminal['returncode'] = None
    name = 'launch-' + 'a' * 32
    if change != 'orphan':
        (tmp_path / (name + '.json')).write_bytes(core.canonical(intent))
        (tmp_path / (name + '.json')).chmod(0o600)
    (tmp_path / (name + '-result.json')).write_bytes(core.canonical(terminal))
    (tmp_path / (name + '-result.json')).chmod(0o600)
    with pytest.raises(RuntimeError):
        namespace['r1_prior_launches'](tmp_path)
