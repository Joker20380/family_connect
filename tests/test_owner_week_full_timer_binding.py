import copy
import inspect
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_full_timer_binding as full
from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_production_backend as backend
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package, offline_runtime_profile
from test_owner_week_production_contract import scenario, admission


def previous():
    return SimpleNamespace(origin='DISPOSABLE_BASELINE', descriptor=SimpleNamespace(
        value=dict(disposable_runtime=offline_runtime_profile(), simulation_only=True)))


def unbuilt():
    native = object.__new__(full.primitives.PinnedPrimitives)
    native.scoped = dict(previous=previous())
    native._composition = None
    return native


def prestate():
    names = {role: full.adapter.UNITS[role] for role in ('renewal', 'directory')}
    originals = {unit.replace('.service', '.timer'): dict(ActiveState='active', UnitFileState='enabled')
        for unit in names.values()}
    current = copy.deepcopy(originals)
    current[names['renewal']] = dict(ActiveState='activating', MainPID='42', InvocationID='renewal-invocation')
    current[names['directory']] = dict(ActiveState='inactive', MainPID='0', InvocationID='')
    current[names['directory'].replace('.service', '.timer')]['ActiveState'] = 'inactive'
    return dict(operation='operation', plan_sha256='1'*64, remote_mutations=False, records={},
        timers={unit: current[unit] for unit in originals}, ordered_prestate=dict(schema=full.SCHEMA,
            operation='operation', plan_sha256='1'*64, own_hold=False, read_only=True,
            originals=originals, current=current, stage_binding={}))


def test_current_renewal_inactive_directory_is_not_an_owned_hold():
    observed = prestate()
    result = full.intent_originals(observed, 'operation', '1'*64)
    assert all(value['active_state'] == 'active' for value in result.values())
    assert observed['ordered_prestate']['own_hold'] is False
    assert observed['timers'][full.adapter.UNITS['directory'].replace('.service', '.timer')]['ActiveState'] == 'inactive'
    with pytest.raises(Exception, match='OWN_HOLD_RECEIPT_MISSING'):
        full.primitives.verify_native_timer_holds(observed, 'operation', '1'*64, restored=False)


@pytest.mark.parametrize('fault', ['inactive-renewal', 'no-process', 'no-invocation', 'no-writer',
    'foreign-operation', 'changed-plan', 'claimed-hold', 'old-hold', 'inactive-original', 'enablement'])
def test_full_prestate_rejects_unproven_or_foreign_inactive_timer(fault):
    observed = prestate()
    proof = observed['ordered_prestate']
    writer = full.adapter.UNITS['renewal']
    renewal = writer.replace('.service', '.timer')
    if fault == 'inactive-renewal': proof['current'][renewal]['ActiveState'] = 'inactive'
    elif fault == 'no-process': proof['current'][writer]['MainPID'] = '0'
    elif fault == 'no-invocation': proof['current'][writer]['InvocationID'] = ''
    elif fault == 'no-writer': proof['current'][writer]['ActiveState'] = 'inactive'
    elif fault == 'foreign-operation': proof['operation'] = 'foreign'
    elif fault == 'changed-plan': proof['plan_sha256'] = '2'*64
    elif fault == 'claimed-hold': proof['own_hold'] = True
    elif fault == 'old-hold': observed['records']['timers-held'] = {}
    elif fault == 'inactive-original': proof['originals'][renewal]['ActiveState'] = 'inactive'
    else: observed['timers'][renewal]['UnitFileState'] = 'disabled'
    with pytest.raises(full.core.Rejected):
        full.intent_originals(observed, 'operation', '1'*64)


def test_binding_is_per_instance_idempotent_and_does_not_change_frozen_class():
    native = unbuilt()
    original = full.primitives.PinnedPrimitives.read_timer_holds
    full.bind(native)
    full.bind(native)
    assert native.read_timer_holds.__func__ is full.read_holds
    assert native._commands.__func__ is full.commands
    assert native._build_scoped_composition.__func__ is full.build_composition
    assert full.primitives.PinnedPrimitives.read_timer_holds is original
    foreign = unbuilt()
    foreign.scoped['previous'].origin = 'SCOPED_FINITE_EMERGENCY'
    with pytest.raises(full.core.Rejected, match='FULL_TIMERS_DISPOSABLE_ONLY'):
        full.bind(foreign)
    assert foreign.read_timer_holds.__func__ is original


def test_late_binding_or_method_replacement_is_rejected():
    native = unbuilt()
    native._composition = {}
    with pytest.raises(full.core.Rejected, match='FULL_TIMER_COMPOSITION_ALREADY_BUILT'):
        full.bind(native)
    native._composition = None
    full.bind(native)
    native.read_timer_holds = SimpleNamespace(__func__=object())
    with pytest.raises(full.core.Rejected, match='FULL_TIMER_BINDING_CHANGED'):
        full.bind(native)


def test_reader_compiles_and_does_not_apply_or_restore():
    source = full.reader_source()
    compile(source, 'full-timer-reader', 'exec')
    assert "if os.path.lexists(cr_audit()/'timers-restored.json')" in source
    assert 'tc_before=tc_readback(True)' in source
    assert 'tc_after=tc_readback(True)' in source
    assert 'tc_readback()' in source
    assert 'own_hold=False' in source
    assert not any(command in source for command in ('durable_json(', "run(['systemctl'", 'r1_switch_guard()'))


def test_catalog_binds_hold_worker_and_readers_without_changing_original(monkeypatch):
    command = full.primitives.Command('SWITCH_CONSUMERS', 'switch', 'RU', 'old', ('ssh',), (), True, '1'*64, '2'*64)
    original = dict(SWITCH_CONSUMERS=[command])
    monkeypatch.setattr(full.primitives.PinnedPrimitives, '_commands', lambda *args: dict(original))
    composition = dict(route=SimpleNamespace(REMOTE_COMMON='common'), services=SimpleNamespace(HOLD_TIMERS='hold'),
        recovery=SimpleNamespace(remote_source='remote', rebind_start_source='start', rebind_worker_source='worker',
            provenance=dict(ordered_timers={'schema': 'ordered'})))
    result = full.commands(None, None, composition)['SWITCH_CONSUMERS'][0]
    assert result.arguments == command.arguments and result.native_plan_sha256 == command.native_plan_sha256
    assert result.primitive == 'FULL_DISPOSABLE_ORDERED_SWITCH'
    assert result.source_sha256 != command.source_sha256
    assert original['SWITCH_CONSUMERS'] == [command]
    composition['services'].HOLD_TIMERS = 'changed'
    assert full.commands(None, None, composition)['SWITCH_CONSUMERS'][0].source_sha256 != result.source_sha256


def test_full_entrypoints_bind_before_signed_catalog_and_reconstruction():
    source = inspect.getsource(execution.native_executor_request)
    assert source.index('backend.full_timers.bind(pinned)') < source.index('pinned.commands(candidate)')
    restored = inspect.getsource(backend.StageExecutor.from_native_context)
    assert restored.index('full_timers.bind(native)') < restored.index('native.commands(candidate)')
    intent = inspect.getsource(backend.StageExecutor.persist_intent)
    assert 'full_timers.intent_originals' in intent
    assert 'scripts/owner_week_full_timer_binding.py' in runtime.SOURCE_FILES
    manifest = backend.source_manifest()
    for name in ('owner_week_full_timer_binding.py', 'owner_week_timer_coordination.py'):
        assert manifest[name] == full.core.digest(Path('scripts', name).read_bytes())


def test_full_reader_invokes_verified_ordered_restoration(monkeypatch):
    observation = dict(operation='operation', plan_sha256='1'*64, remote_mutations=False,
        records={'timers-restored': {}}, record_bindings={'timers-restored': dict(path='/audit/consumers/timers-restored.json')})
    calls = []
    native = SimpleNamespace(read_only_consumers=lambda: SimpleNamespace(remote=lambda source, timeout: observation),
        read_only_plan=lambda: dict(operation='operation', _sha256='1'*64, paths=dict(audit='/audit')))
    def reject(*args):
        calls.append(args)
        raise full.core.Rejected('TC_RESTORE_ACK')
    monkeypatch.setattr(full.timers, 'verify_restored', reject)
    with pytest.raises(full.core.Rejected, match='TC_RESTORE_ACK'):
        full.read_holds(native)
    assert len(calls) == 1


def test_actual_stage_intent_accepts_renewal_finally_but_not_an_unbound_inactive_timer(scenario):
    executor = object.__new__(backend.StageExecutor)
    executor.candidate = scenario['plan']
    executor.admission = admission(scenario)
    executor.check_boundary = lambda *args: None
    stored = []
    executor.store = SimpleNamespace(persist_intent=stored.append)
    executor.native = object.__new__(full.primitives.PinnedPrimitives)
    executor.native.scoped = {}
    observed = prestate()
    operation = executor.candidate.value['operation']
    observed['operation'] = observed['ordered_prestate']['operation'] = operation
    observed['definitions'] = {'bound': 'definition'}
    executor.native.read_timer_holds = lambda: observed
    executor.native.scoped_composition = lambda: dict(plan={'_sha256': '1'*64})
    with pytest.raises(full.core.Rejected, match='SWITCH_ORIGINAL_TIMERS'):
        executor.persist_intent('SWITCH_CONSUMERS', scenario['now'], {})
    assert stored == []
    executor.native._full_timer_binding = full.SCHEMA
    result = executor.persist_intent('SWITCH_CONSUMERS', scenario['now'], {})
    assert stored == [result]
    assert result['timer_definitions'] == observed['definitions']
    assert all(value['active_state'] == 'active' for value in result['timer_originals'].values())
    assert observed['records'] == {} and observed['ordered_prestate']['own_hold'] is False


def test_readonly_original_clock_cannot_be_used_to_refresh_effect_admission():
    candidate = full.contract.FrozenDocument.freeze({'generation': {'fixture': True}})
    descriptor = full.contract.FrozenDocument.freeze({'fixture': True})
    parent = SimpleNamespace(descriptor=descriptor)
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    collected = dict(candidate_sha256=full.contract.sha(candidate.value['generation']),
        predecessor_sha256=descriptor.sha256, local_clock=dict(boot_id=boot, started_monotonic_ns=1),
        RU_window=dict(boot_id=boot, monotonic_ns=2, window_ns=120_000_000_000))
    live = full.primitives.preflight.LiveInventory(collected,
        full.contract.SOURCE_HASHES['owner_week_preflight.py'], 1, full.primitives.preflight._LIVE_COLLECTION_TOKEN)
    native = SimpleNamespace(live_inventory=live, scoped=dict(candidate=candidate, previous=parent))
    plan = dict(operation='operation', _sha256='1'*64, r1=dict(candidate_sha256=candidate.sha256))
    result = full.original_admission(native, plan)
    assert result['collected_monotonic_ns'] == 2
    assert result['expires_monotonic_ns'] == 120_000_000_002
    with pytest.raises(full.core.Rejected, match='LIVE_SWITCH_COLLECTION_EXPIRED'):
        live.switch_admission(candidate, parent, plan)


@pytest.fixture
def full_disposable_executor(native_package, emergency, tmp_path):
    package = native_package
    original = json.loads((package['directory']/'plan.json').read_bytes())
    retained = Path(original['local']['owner_config_input']['path']).parent.parent
    parent_root = tmp_path/'offline-parent'
    (parent_root/'owner-package').mkdir(mode=0o700, parents=True)
    for name in ('owner.json', 'continuity_transport.py'):
        target = parent_root/'owner-package'/name
        target.write_bytes((retained/'owner-package'/name).read_bytes())
        target.chmod(0o600)
    parent = json.loads((retained/'plan.json').read_bytes())
    parent['local']['root'] = str(parent_root)
    parent['disposable_runtime'] = offline_runtime_profile()
    parent_raw = full.core.canonical(parent)
    (parent_root/'plan.json').write_bytes(parent_raw)
    (parent_root/'plan.sha256').write_text(full.core.digest(parent_raw)+'\n')
    descriptor = package['previous'].descriptor.value
    descriptor.update(disposable_runtime=parent['disposable_runtime'], simulation_only=True,
        plan_sha256=full.core.digest(parent_raw))
    previous = full.contract.Predecessor(full.contract.FrozenDocument.freeze(descriptor), descriptor['plan_sha256'],
        package['previous'].evidence_sha256, package['previous'].lineage, 'DISPOSABLE_BASELINE')
    observations = json.loads(Path(os.environ['FC_SCOPED_NATIVE_OBSERVATIONS']).read_bytes())
    observations['RU']['predecessor']['plan_sha256'] = previous.plan_sha256
    candidate = full.contract.issue_candidate(previous, descriptor['created_at']+100,
        'recovery-20261214-160000-01234567', dict(nl1=53212, nl2=53196),
        observations['RU']['prestate']['units'], package['tools'], parent_root)
    directory = tmp_path/'disposable-native'
    plan = full.native_plan.issue(previous, candidate, parent, observations, directory, package['sources'])
    directory.mkdir(mode=0o700)
    for name in ('journal', 'receipts', 'evidence'):
        (directory/name).mkdir(mode=0o700)
    raw = full.core.canonical(plan)
    (directory/'plan.json').write_bytes(raw)
    (directory/'plan.sha256').write_text(full.core.digest(raw)+'\n')
    for name in ('plan.json', 'plan.sha256'):
        (directory/name).chmod(0o600)
    native = full.primitives.PinnedPrimitives(package['tools'], parent_root, directory,
        emergency['manifest']['login_source']['path'], scoped=dict(previous=previous, candidate=candidate, sources=package['sources']))
    executor = backend.StageExecutor(native, candidate, previous, {},
        full.contract.FrozenDocument.freeze({}), tmp_path/'preboot-ledger')
    return executor


def test_actual_full_disposable_preboot_composes_ordered_bytes_without_effects(full_disposable_executor):
    executor = full_disposable_executor
    native = executor.native
    proof = executor.native_preboot()
    assert proof['scope'] == 'SOURCE_COMPLETENESS_ONLY'
    assert proof['effects_executed'] is proof['physical_acceptance'] is proof['production_authorization'] is False
    composition = native.scoped_composition()
    recovery = composition['recovery']
    assert recovery.rebind.__func__ is full.timers.ordered_rebind
    assert native.read_timer_holds.__func__ is full.read_holds
    assert recovery.manifest_sha256 == full.contract.sha(recovery.manifest)
    assert recovery.provenance['full_executor_timers']['schema'] == full.SCHEMA
    assert 'tc_restore(restore)' in recovery.finish_source
    assert 'NATIVE_RUNTIME_CONFIG_CHANGED' in recovery.remote_source
    assert 'SWITCH_ADMISSION_EXPIRED' in recovery.rebind_worker_source
    assert native.commands(executor.candidate)['SWITCH_CONSUMERS'][0].primitive == 'FULL_DISPOSABLE_ORDERED_SWITCH'
    with pytest.raises(full.core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        executor.authorize()
