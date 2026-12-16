import base64
import json
import os
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_login_adapter as login
from scripts import owner_week_successor as core
from scripts import owner_week_tail_component as tail
from owner_week_login_child_fixture import LoginChildOS


@pytest.fixture
def child_setup(tmp_path, monkeypatch):
    source = Path.home()/'.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py'
    if not source.is_file() or os.geteuid() == 0:
        pytest.skip('Pinned accepted source and unprivileged user required')
    root = tmp_path/'native'
    root.mkdir(mode=0o700)
    for name in ('owner-package', 'journal', 'evidence'):
        (root/name).mkdir(mode=0o700)
    created = int(time.time())
    config = dict(role='owner', issued_at=created, expires_at=created+core.WEEK-1, ports=[53212, 53196])
    for name, raw in dict(ssh=b'offline-executable-binding', key=b'ssh-ed25519 AAAATEST offline\n',
                          pins=b'offline-known-hosts').items():
        path = tmp_path/name
        path.write_bytes(raw)
        path.chmod(0o400)
        config[name] = dict(path=str(path), **core.binding(path))
    owner_source = b'offline-owner-fixture-never-executed\n'
    package = root/'owner-package'
    (package/'owner.json').write_bytes(core.canonical(config))
    (package/'continuity_transport.py').write_bytes(owner_source)
    for path in package.iterdir():
        path.chmod(0o400)
    operation = 'recovery-20261216-160000-01234567'
    plan = dict(operation=operation, created_at=created, expires_at=created+core.WEEK,
        forward_expires_at=created+core.WEEK-1, local=dict(root=str(root), agent_socket='/offline/nonexistent-agent'),
        paths=dict(owner_unit='fc-mesh-owner-'+operation+'.service'), r1=dict(ports=dict(nl1=53212, nl2=53196)),
        runtime=dict(sha256=core.digest(owner_source), source_b64=base64.b64encode(owner_source).decode()))
    raw_plan = core.canonical(plan)
    (root/'plan.json').write_bytes(raw_plan)
    (root/'plan.sha256').write_text(core.digest(raw_plan)+'\n')
    plan['_sha256'] = core.digest(raw_plan)
    rendered = login.render(source.read_bytes(), plan, core.digest(core.canonical(config)))
    namespace = dict(__name__='_offline_login_fixture', __file__=str(package/'scoped-login.py'))
    exec(compile(rendered, '<actual-login-fixture>', 'exec'), namespace)
    namespace['write_new'](root/'journal/owner-launch-command.json', core.canonical(dict(operation=operation,
        expires_at=plan['forward_expires_at'], command=namespace['command'](plan['local']['agent_socket']))))
    children = LoginChildOS(tmp_path/'home', monkeypatch)
    monkeypatch.setattr(primitives, 'subprocess', SimpleNamespace(run=children.run, DEVNULL=subprocess.DEVNULL,
        TimeoutExpired=subprocess.TimeoutExpired, CompletedProcess=subprocess.CompletedProcess))
    arguments = (plan, core.digest(core.canonical(config)), source, root)
    try:
        yield SimpleNamespace(root=root, plan=plan, children=children, namespace=namespace, arguments=arguments,
            native=SimpleNamespace(write_new=namespace['write_new']))
    finally:
        children.close()


def install(fixture):
    return primitives.install_bound_login(*fixture.arguments, fixture.native,
        lambda: primitives.read_bound_login(*fixture.arguments))


def test_real_rendered_install_run_and_independent_reader(child_setup):
    fixture = child_setup
    result = install(fixture)
    observed = result['readback']
    assert observed['status']['result'] == 'OWNER_LOGIN_AUTOSTART_INSTALLED'
    assert observed['process']['pid'] == fixture.children.process.pid
    assert observed['status']['resource_catalog']['owner']['MainPID'] == str(fixture.children.process.pid)
    assert any(value.get('result') == 'EXISTING_OWNER_PRESERVED' for value in fixture.children.children)
    assert all(value['present'] for value in observed['actual_resources'].values())
    diagnostic = json.loads((fixture.root/'evidence/login-install.result.json').read_bytes())
    assert diagnostic['returncode'] == 0 and diagnostic['elapsed_ns'] > 0 and not diagnostic['acceptance']
    calls = len(fixture.children.calls)
    with pytest.raises(FileExistsError):
        install(fixture)
    assert len(fixture.children.calls) == calls


def test_private_durable_intent_precedes_child_and_binds_exact_bytes(child_setup, monkeypatch):
    fixture = child_setup
    original = fixture.children.run

    def checked(argv, **options):
        kind = 'install' if argv[-1] == '--install' else 'readback'
        evidence = fixture.root/'evidence'
        intents = list(evidence.glob('login-'+kind+'*.intent.json'))
        assert len(intents) == 1 and intents[0].stat().st_mode & 0o777 == 0o600
        intent = json.loads(intents[0].read_bytes())
        assert intent['argv'] == argv and intent['operation'] == fixture.plan['operation']
        assert intent['plan_sha256'] == fixture.plan['_sha256'] and intent['acceptance'] is False
        assert intent['source_binding']['sha256'] == core.digest((fixture.root/'owner-package/scoped-login.py').read_bytes())
        assert options['timeout'] == (90 if kind == 'install' else 45)
        assert intent['input_sha256'] == (None if kind == 'install' else core.digest(options['input']))
        assert not list(evidence.glob('login-'+kind+'*.result.json'))
        return original(argv, **options)

    monkeypatch.setattr(primitives.subprocess, 'run', checked)
    install(fixture)
    for path in (fixture.root/'evidence').iterdir():
        assert path.stat().st_mode & 0o777 == 0o600
        if path.name.endswith('.result.json'):
            record = json.loads(path.read_bytes())
            prefix = path.name.removesuffix('.result.json')
            assert record['started_monotonic_ns'] <= record['dispatched_monotonic_ns'] <= record['finished_monotonic_ns']
            for stream in ('stdout', 'stderr'):
                assert record[stream+'_sha256'] == core.digest(path.with_name(prefix+'.'+stream).read_bytes())


def test_missing_diagnostic_intent_cannot_dispatch_child(child_setup, monkeypatch):
    from scripts import owner_week_production_backend as backend
    fixture = child_setup

    def refused(*arguments):
        raise OSError('offline diagnostic persistence failure')

    monkeypatch.setattr(backend, 'write_file', refused)
    with pytest.raises(OSError, match='diagnostic persistence failure'):
        install(fixture)
    assert fixture.children.calls == [] and fixture.children.process is None


@pytest.mark.parametrize('defect,reason', [('unit-verify','AUTOSTART_UNIT_VERIFY_FAILED_USE_STATUS'),
    ('enable','AUTOSTART_INSTALL_REFUSED_USE_STATUS'), ('owner-drift','LIVE_OWNER_CHANGED_DURING_INSTALL')])
def test_partial_install_preserves_child_diagnostics_and_independent_unknown(child_setup, defect, reason):
    fixture = child_setup
    fixture.children.defect = defect
    with pytest.raises(core.Rejected, match='^LOGIN_INSTALL_UNKNOWN_USE_READBACK$'):
        install(fixture)
    raw = (fixture.root/'evidence/login-install.stdout').read_bytes()
    assert json.loads(raw)['reason'] == reason
    result = json.loads((fixture.root/'evidence/login-install.result.json').read_bytes())
    assert result['returncode'] == 1 and result['stdout_sha256'] == core.digest(raw)
    assert result['finished_monotonic_ns'] >= result['started_monotonic_ns'] and result['outcome'] == 'UNKNOWN'
    independent = json.loads((fixture.root/'evidence/login-install.independent.json').read_bytes())
    assert independent['outcome'] == 'UNKNOWN' and independent['failure'] == 'LOGIN_READBACK_INCOMPLETE'
    assert len(list((fixture.root/'evidence').glob('login-readback-*.result.json'))) == 1
    calls = len(fixture.children.calls)
    with pytest.raises(FileExistsError):
        install(fixture)
    assert len(fixture.children.calls) == calls


@pytest.mark.parametrize('failure', ['timeout', 'spawn'])
def test_unconfirmed_child_preserves_partial_bytes_and_cannot_accept(child_setup, monkeypatch, failure):
    fixture = child_setup
    calls = []

    def failed(argv, **options):
        calls.append(argv)
        if failure == 'timeout':
            raise subprocess.TimeoutExpired(argv, options['timeout'], output=b'partial stdout', stderr=b'partial stderr')
        raise OSError('offline child spawn failure')

    monkeypatch.setattr(primitives.subprocess, 'run', failed)
    with pytest.raises(core.Rejected, match='LOGIN_INSTALL_UNKNOWN_USE_READBACK'):
        install(fixture)
    assert len(calls) == 2 and calls[0][-1] == '--install' and calls[1][2] == '-c'
    diagnostic = json.loads((fixture.root/'evidence/login-install.result.json').read_bytes())
    assert diagnostic['returncode'] is None and diagnostic['failure'] == ('TimeoutExpired' if failure == 'timeout' else 'OSError')
    assert (fixture.root/'evidence/login-install.stderr').read_bytes() == (b'partial stderr' if failure == 'timeout' else b'')


def test_failure_span_is_not_an_applied_receipt(tmp_path):
    def refused():
        raise core.Rejected('OFFLINE_REFUSAL')

    with pytest.raises(core.Rejected, match='OFFLINE_REFUSAL'):
        tail.measured(tmp_path, 'login-install', refused, [])
    failure = json.loads((tmp_path/'login-install.failure.json').read_bytes())
    assert failure['outcome'] == 'UNKNOWN' and failure['elapsed_ns'] > 0 and not failure['full_r2_stage']
    assert not (tmp_path/'login-install.component-receipt.json').exists()


def test_nonzero_child_is_not_upgraded_by_successful_independent_read(child_setup, monkeypatch):
    fixture = child_setup
    original = fixture.children.run

    def unconfirmed(argv, **options):
        result = original(argv, **options)
        if argv[-1] == '--install':
            assert result.returncode == 0
            result.returncode = 1
        return result

    monkeypatch.setattr(primitives.subprocess, 'run', unconfirmed)
    with pytest.raises(core.Rejected, match='LOGIN_INSTALL_UNKNOWN_USE_READBACK'):
        install(fixture)
    independent = json.loads((fixture.root/'evidence/login-install.independent.json').read_bytes())
    assert independent['observed']['status']['result'] == 'OWNER_LOGIN_AUTOSTART_INSTALLED'
    assert independent['outcome'] == 'UNKNOWN' and independent['acceptance'] is False
    assert sum(value.get('argv', [])[-1:] == ['--install'] for value in fixture.children.children) == 1


@pytest.mark.parametrize('defect', ['script', 'installed-file', 'owner-dead'])
def test_real_reader_rejects_changed_resources_and_process(child_setup, defect):
    fixture = child_setup
    observed = install(fixture)['readback']
    if defect == 'script':
        script = fixture.root/'owner-package/scoped-login.py'
        script.chmod(0o600)
        script.write_bytes(script.read_bytes()+b'\n')
        script.chmod(0o400)
    elif defect == 'installed-file':
        settings = Path(observed['actual_resources']['settings']['path'])
        settings.chmod(0o600)
        settings.write_bytes(b'{}')
        settings.chmod(0o400)
    else:
        fixture.children.process.terminate()
        fixture.children.process.wait(timeout=5)
    with pytest.raises(core.Rejected, match='LOGIN_SOURCE_CHANGED|LOGIN_VERIFY_FAILED'):
        primitives.read_bound_login(*fixture.arguments)
