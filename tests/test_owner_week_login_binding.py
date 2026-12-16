import inspect
import ast
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_login_binding as binding
from scripts import owner_week_login_contract as lifetime
from scripts import owner_week_login_contract_adapter as derivative
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_tail_component as tail


def test_complete_import_closure_is_in_actual_guest_capsule(tmp_path):
    manifest = runtime.stage_capsule(tmp_path/'source')
    closure = binding.import_closure()
    assert len(closure) >= 7
    assert all(record['sha256'] == manifest[record['path']] for record in closure.values())
    assert runtime.verify_capsule(tmp_path/'source', manifest) == manifest
    for name in ('owner_week_login_invariance_review', 'owner_week_login_systemd_probe', 'owner_week_login_lifecycle'):
        assert 'scripts.'+name in closure and 'scripts.'+name in derivative.provenance()['sources']
    for name in binding.ROOT_MODULES[:-1]:
        source = Path(__file__).parents[1]/'scripts'/(name+'.py')
        for node in ast.walk(ast.parse(source.read_bytes())):
            if isinstance(node, ast.ImportFrom) and node.module == 'scripts':
                assert all('scripts.'+alias.name in closure for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('scripts.'):
                assert node.module in closure


def test_import_origin_substitution_is_rejected(monkeypatch):
    monkeypatch.setattr(derivative, '__file__', '/foreign/owner_week_login_contract_adapter.py')
    with pytest.raises(Exception, match='LOGIN_IMPORT_ORIGIN'):
        binding.import_closure()


@pytest.mark.parametrize('context', [None, {}, {'mode':'DISPOSABLE_COMPONENT'}, SimpleNamespace(collect_ns=1)])
def test_mode_or_json_does_not_authorize_component(context, tmp_path):
    with pytest.raises(RuntimeError, match='VERIFIED_COMPONENT_CONTEXT_REQUIRED'):
        lifetime.LifetimeController(tmp_path, {}, 'source', 'config', collect_ns=1,
                                   mode='DISPOSABLE_COMPONENT', execution_context=context)
    with pytest.raises(Exception, match='LOGIN_VERIFIED_CONTEXT_REQUIRED'):
        binding.execute(context, [])
    assert list(tmp_path.iterdir()) == []


def test_disposable_entry_cannot_accept_source_offline_context(tmp_path):
    offline = object.__new__(binding.SourceOfflineContext)
    with pytest.raises(RuntimeError, match='VERIFIED_COMPONENT_CONTEXT_REQUIRED'):
        lifetime.LifetimeController(tmp_path, {}, 'source', 'config', collect_ns=1,
                                   mode='DISPOSABLE_COMPONENT', execution_context=offline)


def test_exact_component_has_no_legacy_login_dispatch_and_keeps_clock():
    source = inspect.getsource(tail.component_tail)
    assert 'install_bound_login' not in source and 'read_bound_login' not in source
    assert source.index('DisposableLoginContext') < source.index('login_binding.execute') < source.index('recovery.rebind')
    executor = inspect.getsource(binding.execute)
    assert 'collect_ns=context.collect_ns' in executor and 'collect_ns=time.monotonic' not in executor
    assert 'native-command.intent.json' in executor and 'native-command.resolution.json' in executor
    assert 'context.child_boundary' in executor and 'if not physical:' in executor
    assert 'derivative.DisposableComponentAcceptance if physical else derivative.SourceOfflineAcceptance' in executor


def test_actual_command_and_payload_contract(tmp_path):
    core = binding.core
    plan = dict(operation='recovery-20261216-180000-00000001', created_at=100, expires_at=100+core.WEEK,
        forward_expires_at=99+core.WEEK, _sha256='1'*64, local=dict(root=str(tmp_path)),
        paths=dict(owner_unit='fixture.service'), r1=dict(ports=dict(nl1=53212, nl2=53196)))
    source = Path.home()/'.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py'
    observed = binding.manifest(plan, '2'*64, source.read_bytes())
    assert observed['installer_argv'] == ['/usr/bin/python3','-I',str(tmp_path/'owner-package/scoped-login.py'),'--install']
    assert observed['reader_argv'] == ['/usr/bin/python3','-I','-c',derivative.LOGIN_READBACK]
    assert observed['reader_payload'] == dict(script=observed['installer_argv'][2],source_sha256=observed['derived_sha256'])
    assert observed['acceptance_method_sha256'] == derivative.SourceOfflineAcceptance.login.source_sha256
    assert observed['frozen_login_sha256'] == core.LOGIN_SOURCE_SHA256


def test_prerequisites_reject_actual_host_without_effects():
    with pytest.raises(Exception, match='LOGIN_DISPOSABLE_USER_RUNTIME'):
        binding.prerequisites({})


def test_saved_function_reference_substitution_is_rejected(monkeypatch):
    monkeypatch.setattr(lifetime, 'command_record', lambda value: ({}, []))
    with pytest.raises(Exception, match='LOGIN_REVIEW_FUNCTION_BINDINGS'):
        binding.manifest({}, '', b'')


def test_source_verdict_cannot_be_promoted_by_using_component_acceptance():
    checker = object.__new__(derivative.DisposableComponentAcceptance)
    checker.login_contract = SimpleNamespace(execution_context={'mode':'DISPOSABLE_COMPONENT'}, collect_ns=1)
    with pytest.raises(RuntimeError, match='LOGIN_DISPOSABLE_ACCEPTANCE_CONTEXT'):
        checker.verify(None, None, None, 1)


def test_production_implementation_still_does_not_import_binding():
    root = Path(__file__).parents[1]/'scripts'
    for name in ('owner_week_production_backend.py','owner_week_backend_primitives.py','owner_week_command_acceptance.py'):
        assert 'owner_week_login_binding' not in (root/name).read_text()
