import inspect
import json
from pathlib import Path

import pytest
from test_owner_week_disposable_admission import network

from scripts import owner_week_tail_component as tail
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_native_plan as native
from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_launch as launch


def input_documents():
    operation = 'recovery-20261216-120000-01234567'
    config = dict(scope=tail.approval.DISPOSABLE_SCOPE, operation=operation,
        fixture_operation='fresh-test-only', technical_pre_switch=True, production_credentials=[],
        targets={role: dict(role=role, links={mac: dict(address=address, peer=peer)
            for unused_name, mac, address, peer, unused_backend in links})
            for role, links in tail.sandbox.NATIVE_LINKS.items()})
    value = dict(configuration=config, production_effects=False, tail_component=True,
        ledger_root=str(tail.HOME/'native'/operation), tools='/opt/fc-native/tools',
        login_source='/opt/fc-native/login/fc_owner_autostart.py', test_signing_key=str(tail.HOME/'test-signing-key'))
    marker = dict(scope=tail.approval.DISPOSABLE_SCOPE, component_scope=tail.SCOPE,
        fixture_operation='fresh-test-only', tail_component=True, production_credentials=[])
    return value, marker


def test_exact_disposable_input_is_not_full_admission():
    value, marker = input_documents()
    assert tail.input_scope(value, marker, 993, tail.HOME) is None
    assert tail.SCOPE != tail.approval.DISPOSABLE_SCOPE
    assert tail.NAMESPACE not in (tail.approval.NAMESPACE, tail.approval.DISPOSABLE_NAMESPACE)


@pytest.mark.parametrize('failed_role', ('RU', 'NL1', 'NL2'))
def test_native_prerequisite_failure_precedes_every_grant_intent_and_write(tmp_path, failed_role):
    from types import SimpleNamespace
    reads, effects = [], []
    def remote(plan, role, source, payload, **kwargs):
        reads.append(role)
        assert 'native_tail_prerequisites' in source and payload == dict(role=role)
        assert source.index('sys.dont_write_bytecode=True') < source.index('from scripts')
        if role == failed_role:
            raise RuntimeError('exact sshd prerequisite refused')
        return dict(role=role)
    with pytest.raises(RuntimeError, match='exact sshd prerequisite refused'):
        tail.setup_grants(SimpleNamespace(remote_json=remote), {}, tmp_path,
                          lambda *arguments: effects.append(arguments))
    assert reads == ['RU', 'NL1', 'NL2'][:['RU', 'NL1', 'NL2'].index(failed_role)+1]
    assert effects == [] and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('change', ['uid', 'home', 'production', 'credential', 'marker', 'scope',
                                  'signer', 'root', 'targets', 'network', 'fixture'])
def test_component_refuses_production_or_unbound_scope(change):
    value, marker = input_documents()
    uid, home = 993, tail.HOME
    if change == 'uid': uid = 0
    elif change == 'home': home = Path('/home/owner')
    elif change == 'production': value['production_effects'] = True
    elif change == 'credential': marker['production_credentials'] = ['production-key']
    elif change == 'marker': marker['tail_component'] = False
    elif change == 'scope': marker['component_scope'] = tail.approval.DISPOSABLE_SCOPE
    elif change == 'signer': value['test_signing_key'] = '/root/.ssh/id_ed25519'
    elif change == 'root': value['ledger_root'] = '/opt/apps/family_connect'
    elif change == 'targets': del value['configuration']['targets']['NL2']
    elif change == 'network': value['configuration']['targets']['RU']['links'] = {}
    elif change == 'fixture': marker['fixture_operation'] = 'historical-41'
    with pytest.raises(tail.core.Rejected):
        tail.input_scope(value, marker, uid, home)


def test_measured_component_has_real_resource_and_independent_read(tmp_path):
    spans = []
    resource = tmp_path/'resource'
    def effect():
        resource.write_text('actual test-only resource')
        return dict(independent=resource.read_text())
    observed = tail.measured(tmp_path, 'setup-resource', effect, spans)
    assert observed == dict(independent='actual test-only resource')
    receipt = json.loads((tmp_path/'setup-resource.component-receipt.json').read_bytes())
    assert receipt['full_r2_stage'] is False
    assert receipt['result'] == 'COMPONENT_ACTION_RETURNED'
    assert spans[0]['elapsed_ns'] > 0
    with pytest.raises(FileExistsError):
        tail.measured(tmp_path, 'setup-resource', effect, spans)


def test_failed_effect_remains_unknown_without_terminal(tmp_path):
    def fail():
        raise RuntimeError('lost ACK')
    with pytest.raises(RuntimeError, match='lost ACK'):
        tail.measured(tmp_path, 'switch', fail, [])
    assert json.loads((tmp_path/'switch.intent.json').read_bytes())['outcome'] == 'UNKNOWN'
    assert not (tmp_path/'switch.component-receipt.json').exists()


def test_worker_accounting_is_separate_and_disjoint():
    records = {name:dict(mtime_ns=stamp) for name,stamp in (
        ('rebind-launch-intent', 100), ('rebind-worker-entered', 110), ('consumers-rebound', 250),
        ('http-stop-intent', 120), ('http-old-stopped', 170))}
    result = tail.worker_metrics(records)
    assert result['worker_receipt_interval_ns'] == 150
    assert result['drain_receipt_interval_ns'] == 50
    assert result['worker_excluding_drain_ns'] == 90
    assert result['actual_worker_interval_ns'] == 140
    assert result['dispatch_before_worker_ns'] == 10
    records['http-old-stopped']['mtime_ns'] = 300
    with pytest.raises(tail.core.Rejected, match='TAIL_WORKER_TIMELINE'):
        tail.worker_metrics(records)


def test_component_authorization_expiry_does_not_extend_any_window():
    authorization = dict(document=dict(scope=tail.SCOPE, full_r2_admission=False,
        production_authorization=False, not_before=100, not_after=220))
    for now in (99, 220, 1000):
        with pytest.raises(tail.core.Rejected, match='TAIL_AUTHORIZATION'):
            tail.authorization_current(authorization, now)


def test_production_login_still_calls_full_guard_before_shared_installer(monkeypatch):
    instance = object.__new__(primitives.PinnedPrimitives)
    def refuse():
        raise tail.core.Rejected('ORIGINAL_PRODUCTION_GUARD')
    monkeypatch.setattr(instance, 'native_plan', refuse)
    monkeypatch.setattr(primitives, 'install_bound_login', lambda *args: pytest.fail('guard bypass'))
    with pytest.raises(tail.core.Rejected, match='ORIGINAL_PRODUCTION_GUARD'):
        instance.prepare_login_launcher()


def test_component_never_issues_full_admission_or_fabricates_terminals():
    source = inspect.getsource(tail)
    assert 'StageExecutor(' not in source
    assert 'issue_offline_admission(' not in source
    assert 'persist_terminal(' not in source
    assert "outcome='APPLIED'" not in source
    assert 'COMPONENT_IS_NOT_FULL_R2_EXECUTION' in inspect.getsource(execution.native_executor_request)
    assert '120000000000' in native.SWITCH_GUARD
    assert "require(started<=now<expires,'SWITCH_ADMISSION_EXPIRED')" in native.SWITCH_GUARD
    assert 'scripts/owner_week_tail_component.py' in runtime.SOURCE_FILES


def test_real_component_signature_is_test_only_and_custody_bound(tmp_path, monkeypatch):
    import subprocess
    key = tmp_path/'test-key'
    subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True)
    public = key.with_suffix('.pub')
    original_binding, original_read = tail.core.binding, tail.core.read_bound
    anchor = Path('/etc/fc-tail-component.pub')
    monkeypatch.setattr(tail.core, 'binding', lambda path: dict(original_binding(public), uid=0, mode=0o644)
        if Path(path) == anchor else original_binding(path))
    monkeypatch.setattr(tail.core, 'read_bound', lambda path, binding: public.read_bytes()
        if Path(path) == anchor else original_read(path, binding))
    authorization = tail.signed_authorization(tmp_path, 'setup', dict(not_before=100, not_after=200), key)
    tail.authorization_current(authorization, 150)
    assert authorization['document']['namespace'] == tail.NAMESPACE
    assert authorization['document']['full_r2_admission'] is False
    Path(authorization['statement']['path']).write_text('{}')
    with pytest.raises(tail.core.Rejected):
        tail.authorization_current(authorization, 150)


@pytest.mark.parametrize('elapsed', [0, 29_999_999_999, -1, 30_000_000_000])
def test_component_remote_clock_skew_uses_existing_authenticated_roundtrip_guard(network, monkeypatch, elapsed):
    from types import SimpleNamespace
    observed, expected = network
    observed['observed_at'] = 102
    config = dict(targets={role:dict(expected, role=role) for role in ('RU','NL1','NL2')}, authority_sha256='2'*64)
    ticks = iter([0,elapsed]*3)
    monkeypatch.setattr(tail.time, 'monotonic_ns', lambda: next(ticks))
    monkeypatch.setattr(tail.time, 'time', lambda: 101)
    route = SimpleNamespace(remote_json=lambda plan,role,*args,**kwargs: dict(observed,role=role))
    if 0 <= elapsed < 30_000_000_000:
        result = tail.network(config,route,{},None)
        assert all(value['authenticated_elapsed_ns']==elapsed for value in result.values())
        assert all(value['observed_at']==102 for value in result.values())
    else:
        with pytest.raises(tail.core.Rejected, match='freshness'):
            tail.network(config,route,{},None)


def test_component_local_clock_still_requires_wall_freshness(network, monkeypatch):
    from types import SimpleNamespace
    observed, expected = network
    observed.update(role='RU', observed_at=102)
    monkeypatch.setattr(tail.time, 'time', lambda:101)
    monkeypatch.setattr(tail.subprocess, 'run', lambda *args,**kwargs: SimpleNamespace(stdout=json.dumps(observed).encode()))
    with pytest.raises(tail.core.Rejected, match='freshness'):
        tail.network(dict(targets=dict(RU=dict(expected,role='RU')),authority_sha256='2'*64))


def test_failed_component_is_not_mislabeled_as_unknown_cleanup(tmp_path):
    (tmp_path/'result.json').write_text(json.dumps(dict(tail_component=dict(result={}))))
    with pytest.raises(ValueError, match='TAIL_HOST_EXECUTION_FAILED'):
        launch.tail_host_verdict(tmp_path,1,dict(unchanged=True),dict(container_absent=True,
            runner_exited=True,errors=[]))
