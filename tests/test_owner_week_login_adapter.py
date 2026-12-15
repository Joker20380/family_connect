import json
import copy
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


@pytest.mark.parametrize('changed', ['config', 'ports', 'root', 'expiry', 'source'])
def test_render_cache_is_only_for_exact_immutable_inputs(rendered, changed):
    _, original, plan = rendered
    source = (Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py').read_bytes()
    before = login.render_bound.cache_info()
    assert login.render(source, plan, '2' * 64) == original
    assert login.render_bound.cache_info().hits == before.hits + 1
    changed_plan = copy.deepcopy(plan)
    config = '2' * 64
    if changed == 'config': config = '3' * 64
    elif changed == 'ports': changed_plan['r1']['ports']['nl1'] += 1
    elif changed == 'root': changed_plan['local']['root'] += '-other'
    elif changed == 'expiry': changed_plan['expires_at'] += 1
    else: source += b'\n'
    if changed in ('expiry', 'source'):
        with pytest.raises(core.Rejected, match='LOGIN_EXACT_WEEK|ACCEPTED_LOGIN_SOURCE'):
            login.render(source, changed_plan, config)
    else:
        assert login.render(source, changed_plan, config) != original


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


@pytest.fixture
def catalog(rendered, tmp_path, monkeypatch):
    namespace, raw, plan = rendered
    package = Path(plan['local']['root']) / 'owner-package'
    package.mkdir(parents=True, mode=0o700)
    root = tmp_path / 'installation' / plan['operation']
    root.parent.mkdir(mode=0o700)
    units = tmp_path / 'user-units'
    units.mkdir(mode=0o700)
    (units / 'default.target.wants').mkdir(mode=0o700)
    source = Path(namespace['__file__'])
    source.write_bytes(raw)
    source.chmod(0o400)
    namespace['locations'] = lambda: (root, units)
    namespace['r2_linger'] = lambda: 'no'
    owner = dict(LoadState='loaded', ActiveState='active', SubState='running', MainPID='123',
                 InvocationID='a' * 32, ExecStart='source-bound-owner')
    launcher = dict(LoadState='not-found', ActiveState='inactive', SubState='dead', MainPID='0')
    namespace['state'] = lambda unit: dict(owner if unit == namespace['OWNER_UNIT'] else launcher)
    def forbidden(*args, **kwargs):
        pytest.fail('NATIVE_EFFECT_IN_OFFLINE_CATALOG_TEST')
    monkeypatch.setattr(subprocess, 'run', forbidden)
    return namespace, raw, plan, root, units, owner, launcher


def populate_catalog(catalog):
    namespace, raw, plan, root, units, owner, launcher = catalog
    namespace['r2_catalog_prestate']()
    root.mkdir(mode=0o700)
    paths = namespace['r2_paths']()
    settings = core.canonical(dict(schema=1, uid=os.geteuid(), operation=plan['operation'],
                                   expiry=plan['expires_at'], agent_hint='/offline/not-an-agent'))
    files = dict(script=raw, settings=settings, intent=core.canonical(dict(operation=plan['operation'])),
                 receipt=core.canonical(dict(operation=plan['operation'])))
    files['unit'] = namespace['render_unit'](paths['script'], paths['settings'], core.digest(raw), core.digest(settings))
    for name, value in files.items():
        paths[name].write_bytes(value)
        paths[name].chmod(0o400 if name in ('script', 'settings') else 0o600)
    paths['enablement'].symlink_to(paths['unit'])
    launcher.update(LoadState='loaded', ActiveState='active', SubState='exited',
                    FragmentPath=str(paths['unit']), UnitFileState='enabled', InvocationID='b' * 32)
    return namespace['r2_catalog_finish']()


def test_catalog_records_exact_prestate_files_enablement_and_preserved_parents(catalog):
    namespace, raw, plan, root, units, owner, launcher = catalog
    record = populate_catalog(catalog)
    assert set(record['resources']) == {'root', 'script', 'settings', 'intent', 'receipt', 'unit', 'enablement'}
    before = json.loads(namespace['r2_catalog_intent_path']().read_bytes())
    assert not any(value['present'] for value in before['resources'].values())
    assert before['launcher']['LoadState'] == 'not-found'
    assert record['owner'] == owner and record['linger'] == 'no'
    result = namespace['r2_catalog_status']({})
    assert result['cleanup_authorized'] is False and result['restore_authorized'] is False
    assert result['runtime_resources'] == {}
    assert result['resource_catalog_binding']['sha256'] == contract_digest(record)


def contract_digest(value):
    return core.digest(core.canonical(value))


@pytest.mark.parametrize('kind', ['root', 'unit', 'enablement', 'launcher', 'parent-symlink'])
def test_preexisting_login_resources_are_never_adopted_or_overwritten(catalog, kind, tmp_path):
    namespace, raw, plan, root, units, owner, launcher = catalog
    paths = namespace['r2_paths']()
    if kind == 'root': root.mkdir(mode=0o700)
    elif kind == 'unit':
        paths['unit'].write_bytes(b'foreign')
        paths['unit'].chmod(0o600)
    elif kind == 'enablement': paths['enablement'].symlink_to(tmp_path / 'foreign')
    elif kind == 'launcher': launcher.update(LoadState='loaded', ActiveState='failed')
    elif kind == 'parent-symlink':
        (units / 'default.target.wants').rmdir()
        (units / 'default.target.wants').symlink_to(tmp_path)
    with pytest.raises(RuntimeError, match='LOGIN_'):
        namespace['r2_catalog_prestate']()
    assert not namespace['r2_catalog_intent_path']().exists()


@pytest.mark.parametrize('kind', ['file', 'mode', 'symlink', 'extra', 'linger', 'orphan', 'unfinished', 'foreign-runtime'])
def test_changed_or_unknown_login_catalog_never_authorizes_cleanup(catalog, kind, tmp_path):
    namespace, raw, plan, root, units, owner, launcher = catalog
    populate_catalog(catalog)
    paths = namespace['r2_paths']()
    if kind == 'file':
        paths['settings'].chmod(0o600)
        paths['settings'].write_bytes(b'changed')
        paths['settings'].chmod(0o400)
    elif kind == 'mode': paths['script'].chmod(0o600)
    elif kind == 'symlink':
        paths['enablement'].unlink()
        paths['enablement'].symlink_to(tmp_path / 'foreign')
    elif kind == 'extra': (root / 'foreign').write_bytes(b'foreign')
    elif kind == 'linger': namespace['r2_linger'] = lambda: 'yes'
    else:
        value = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], config_sha256='2' * 64,
                     expires_at=plan['forward_expires_at'])
        name = 'launch-' + 'c' * 32
        if kind == 'foreign-runtime': value['operation'] = 'foreign'
        if kind != 'orphan':
            path = root / (name + '.json'); path.write_bytes(core.canonical(value)); path.chmod(0o600)
        if kind != 'unfinished':
            path = root / (name + '-result.json'); path.write_bytes(core.canonical(value)); path.chmod(0o600)
    with pytest.raises((RuntimeError, ValueError)):
        namespace['r2_catalog_status']({})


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
