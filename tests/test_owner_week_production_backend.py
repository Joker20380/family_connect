import base64
import copy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import socket
import shlex
import subprocess
import time
from types import SimpleNamespace

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_production_contract import (
    admission, current_for, evidence, execution_evidence, journal_for,
    receipt_for, scenario, switch_for,
)


@pytest.fixture(autouse=True)
def no_native_effects(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('NATIVE_EFFECT_FORBIDDEN')
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)


@pytest.fixture
def native(scenario, tmp_path):
    login = Path(os.environ.get('FC_WEEK_SUCCESSOR_LOGIN_SOURCE',
        str(Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py')))
    if not login.is_file():
        pytest.skip('Retained accepted login source required')
    return primitives.PinnedPrimitives(scenario['tools'], scenario['root'], tmp_path / 'successor', login)


@pytest.fixture
def controller(scenario, native, tmp_path):
    root = tmp_path / 'ledger'
    root.mkdir(mode=0o700)
    return backend.StageExecutor(native, scenario['plan'], scenario['previous'], scenario['final'],
                           admission(scenario), root)


def test_native_generation_writer_never_bypasses_effect_authorization(controller):
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        controller.write_native_generation()
    assert not (controller.native.successor_root / 'accepted-native.json').exists()


@pytest.mark.parametrize('pending', [False, True])
def test_offline_native_traversal_starts_at_ledger_frontier_not_command_zero(controller, scenario, monkeypatch, pending):
    journal = journal_for(scenario, scenario['now'] + 10)
    controller.store.reserve_operation_id(controller.candidate.value['operation'], controller.candidate.sha256,
                                         controller.admission.sha256)
    for terminal in journal[:2]:
        controller.store.persist_intent(terminal['intent'])
        controller.store.persist_terminal(terminal)
    if pending:
        controller.store.persist_intent(journal[2]['intent'])
    controller.native.scoped = dict(scope='OFFLINE_TRAVERSAL_TEST')
    calls = []
    def observe_only(stage, now):
        calls.append(stage)
        return dict(outcome='UNKNOWN', replay='FORBIDDEN')
    monkeypatch.setattr(controller, 'execute_native_stage', observe_only)
    result = controller.continue_native_execution()
    assert calls == ['PREPARE_NEW_GENERATION']
    assert result['continuation'] == 'INDEPENDENT_RESOLUTION_REQUIRED'
    assert result['replay'] == 'FORBIDDEN'
    assert result['state']['effective_terminals'] == journal[:2]


def test_native_generation_production_reader_cannot_accept_disposable_scope(controller, monkeypatch):
    controller.authorization = object.__new__(backend.operator_approval.DisposableApprovalRequest)
    def forbidden():
        pytest.fail('WRONG_SCOPE_MUST_STOP_BEFORE_READBACK')
    monkeypatch.setattr(controller, 'read_native_generation_observation', forbidden)
    with pytest.raises(core.Rejected, match='NATIVE_GENERATION_READER_SCOPE'):
        controller.read_native_generation(expected_scope='PRODUCTION_NATIVE_GENERATION')


def test_offline_callable_boundary_uses_completion_clock_without_extending_admission(controller, scenario, monkeypatch):
    original = controller.admission.raw
    now = [scenario['now']]
    monkeypatch.setattr(backend.time, 'time', lambda: now[0])
    def collect():
        now[0] = controller.admission.value['expires_at']
        return current_for(scenario, [], now[0])
    with pytest.raises(core.Rejected):
        controller.fresh_boundary(adapter.STAGES[0], scenario['now'], collect, None)
    assert controller.admission.raw == original
    assert controller.store.inspect_operation(controller.candidate.value['operation'])['intents'] == []


@pytest.mark.parametrize('provided', [False, True])
def test_offline_new_native_stage_passes_only_its_direct_boundary(controller, scenario, monkeypatch, provided):
    controller.native.scoped = {'offline_fixture': True}
    snapshot = current_for(scenario, [], scenario['now'])
    expected = (scenario['now'], snapshot, None)
    monkeypatch.setattr(controller, 'authorize', lambda: None)
    monkeypatch.setattr(controller, 'fresh_boundary', lambda *args: expected)
    monkeypatch.setattr(controller, 'persist_intent', lambda *args: None)
    calls = []
    def dispatch(*args, **kwargs):
        calls.append(kwargs)
        return 'OFFLINE_NO_EFFECT'
    monkeypatch.setattr(controller, 'dispatch_reserved_native_stage', dispatch)
    result = controller.execute_native_stage(adapter.STAGES[0], scenario['now'],
        current=(lambda: snapshot) if provided else None)
    assert result == 'OFFLINE_NO_EFFECT'
    assert calls == [{'prepared_boundary': None if provided else expected}]


@pytest.mark.parametrize('wall_age,mono_age,pending,expected_reads,expired', [
    (0, 0, False, 1, False), (1, 1, False, 1, False), (2, 0, False, 2, False),
    (0, 2, False, 2, False), (-1, 0, False, 2, False), (0, -1, False, 2, False),
    (0, 0, True, 2, False), (0, 0, False, 0, True)])
def test_offline_boundary_handoff_is_single_use_and_bounded(
        controller, scenario, monkeypatch, wall_age, mono_age, pending, expected_reads, expired):
    stage = adapter.STAGES[0]
    now = controller.admission.value['expires_at'] if expired else scenario['now']
    snapshot = dict(observed_at=now, collection_completed_at=now - wall_age,
        collection_completed_monotonic_ns=(now - mono_age) * 1000000000)
    controller.native.scoped = {'offline_fixture': True}
    monkeypatch.setattr(backend.time, 'time', lambda: now)
    monkeypatch.setattr(backend.time, 'monotonic_ns', lambda: now * 1000000000)
    monkeypatch.setattr(controller.store, 'inspect_operation', lambda *args: dict(
        unknown=False, intents=[dict(stage=stage)], effective_terminals=[]))
    monkeypatch.setattr(controller, 'authorize', lambda: None)
    monkeypatch.setattr(controller, 'native_actions', lambda: {stage: (lambda: None, lambda: None)})
    monkeypatch.setattr(controller.native, 'commands', lambda *args: {stage: (object(), object())})
    monkeypatch.setattr(controller.native, 'command_acceptance', lambda *args: None)
    reads, checks = [], []
    def collect(*args, **kwargs):
        reads.append(kwargs)
        return now, dict(observed_at=now), None
    monkeypatch.setattr(controller, 'fresh_boundary', collect)
    monkeypatch.setattr(contract, 'check_stage_boundary', lambda *args, **kwargs: checks.append(args[6]))
    class Dispatch:
        def __init__(self, *args, **kwargs):
            pass
        def inspect(self):
            return dict(intents=[{}] if pending else [])
        def accepted_resources(self):
            return {}
        def continue_commands(self, actions, observe, boundary, **kwargs):
            boundary(0, now)
            boundary(1, now)
            return dict(substantive_acceptance=False, dispatch={}, state='OFFLINE_NO_EFFECT')
    monkeypatch.setattr(backend, 'DurableDispatch', Dispatch)
    if expired:
        with pytest.raises(core.Rejected, match='STALE_ADMISSION'):
            controller.dispatch_reserved_native_stage(stage, now, None,
                prepared_boundary=(now, snapshot, None))
        assert reads == checks == []
        return
    result = controller.dispatch_reserved_native_stage(stage, now, None,
        prepared_boundary=(now, snapshot, None))
    assert result['phase'] == 'OFFLINE_NO_EFFECT'
    assert len(reads) == expected_reads
    assert len(checks) == 2
    assert checks[1] is not snapshot
    assert (checks[0] is snapshot) is (expected_reads == 1)


def test_offline_native_boundary_postprocessing_cannot_cross_admission(controller, scenario, monkeypatch):
    deadline = controller.admission.value['expires_at']
    snapshot = dict(current_for(scenario, [], deadline - 1), observed_at=deadline - 1)
    monkeypatch.setattr(controller, 'collect_boundary', lambda *args, **kwargs: snapshot)
    monkeypatch.setattr(backend.time, 'time', lambda: deadline)
    with pytest.raises(core.Rejected, match='STALE_ADMISSION'):
        controller.fresh_boundary(adapter.STAGES[0], scenario['now'], None, None)


@pytest.mark.parametrize('assembly_seconds,delivery_seconds', [(0, 0), (3, 0), (3, 2)])
def test_offline_boundary_completion_preserves_observation_times_and_original_admission(
        controller, scenario, monkeypatch, assembly_seconds, delivery_seconds):
    controller.native.scoped = {'offline_fixture': True}
    parent = copy.deepcopy(scenario['raw'])
    parent['NL_inventory'] = {node: dict(occupied={category: [] for category in
        ('ports', 'units', 'sockets', 'directories')}) for node in ('NL1', 'NL2')}
    monkeypatch.setattr(primitives.preflight, 'observe_boundary', lambda *args, **kwargs: parent)
    monkeypatch.setattr(primitives.preflight, 'unit_state', lambda name: dict(LoadState='not-found'))
    clock = [scenario['now']]
    monkeypatch.setattr(backend.time, 'time', lambda: clock[0])
    monkeypatch.setattr(backend.time, 'monotonic_ns', lambda: clock[0] * 1000000000)
    inspect = controller.store.inspect_operation
    reads = []
    def inspect_state(operation):
        value = inspect(operation)
        reads.append(operation)
        if len(reads) == 2:
            clock[0] += assembly_seconds
        return value
    monkeypatch.setattr(controller.store, 'inspect_operation', inspect_state)
    collect = controller.collect_boundary
    def deliver(*args, **kwargs):
        value = collect(*args, **kwargs)
        clock[0] += delivery_seconds
        return value
    monkeypatch.setattr(controller, 'collect_boundary', deliver)
    admission_before = copy.deepcopy(controller.admission.value)
    if delivery_seconds:
        with pytest.raises(core.Rejected, match='NATIVE_BOUNDARY_COMPLETION_STALE'):
            controller.fresh_boundary(adapter.STAGES[0], scenario['now'], None, None)
    else:
        checked_at, snapshot, confirmed = controller.fresh_boundary(adapter.STAGES[0], scenario['now'], None, None)
        controller.check_boundary(adapter.STAGES[0], checked_at, snapshot)
        assert snapshot['observed_at'] == scenario['now']
        assert all(value['observed_at'] == scenario['now'] for value in snapshot['resources'].values())
        assert checked_at == scenario['now']
        assert confirmed is None
    assert controller.admission.value == admission_before
    assert inspect(controller.candidate.value['operation'])['intents'] == []


def test_offline_effect_entry_rechecks_original_clock_after_boundary(controller, scenario, monkeypatch):
    controller.reserve(scenario['now'])
    intent = journal_for(scenario, scenario['now'] + 1)[0]['intent']
    controller.store.persist_intent(intent)
    controller.native.scoped = dict(previous=controller.previous)
    controller.native.execution_context = (controller.root, controller.candidate, controller.admission)
    controller.native.execution_inventory = controller.inventory
    monkeypatch.setattr(backend.time, 'time', lambda: controller.admission.value['expires_at'])
    with pytest.raises(core.Rejected, match='STALE_ADMISSION'):
        controller.native.check_effect_window()
    assert controller.store.inspect_operation(controller.candidate.value['operation'])['effective_terminals'] == []


@pytest.mark.parametrize('foreign', [False, True])
def test_offline_boundary_composition_observes_absence_without_fabricating_command_outcomes(
        controller, scenario, monkeypatch, foreign):
    controller.native.scoped = {'offline_fixture': True}
    parent = copy.deepcopy(scenario['raw'])
    parent['NL_inventory'] = {node: dict(occupied={category: [] for category in
        ('ports', 'units', 'sockets', 'directories')}) for node in ('NL1', 'NL2')}
    catalog = backend.transition.resource_catalog(controller.candidate.value['generation'])
    resource = next(value for value in catalog.values() if value['host'] == 'RU' and value['category'] == 'units')
    if foreign:
        parent['RU']['occupied']['units'].append(resource['name'])
    monkeypatch.setattr(primitives.preflight, 'observe_boundary', lambda *args, **kwargs: parent)
    monkeypatch.setattr(primitives.preflight, 'unit_state', lambda name: dict(LoadState='not-found'))
    monkeypatch.setattr(backend.time, 'time', lambda: scenario['now'])
    snapshot = controller.collect_boundary(adapter.STAGES[0])
    assert snapshot['native_resource_readbacks'] == {}
    assert snapshot['journal'] == []
    if foreign:
        with pytest.raises(core.Rejected, match='FOREIGN_OR_UNKNOWN_RESOURCE'):
            controller.check_boundary(adapter.STAGES[0], scenario['now'], snapshot)
    else:
        controller.check_boundary(adapter.STAGES[0], scenario['now'], snapshot)
    assert controller.store.inspect_operation(controller.candidate.value['operation'])['intents'] == []


def test_offline_post_switch_presence_collection_does_not_require_expired_parent_live(
        controller, scenario, monkeypatch, tmp_path):
    from scripts import owner_week_generation as generation
    requests = []
    def observe(plan, host, program, arguments, **options):
        assert program == primitives.preflight.REMOTE_INVENTORY
        assert arguments['files'] == arguments['units'] == []
        assert 'grants_receipt' not in arguments
        requests.append(host)
        return dict(occupied={category: [] for category in arguments['resources']})
    route = SimpleNamespace(load_plan=lambda root: {}, get_route=lambda plan: None, remote_json=observe)
    monkeypatch.setattr(generation, 'predecessor_modules', lambda *args: (route, None, None))
    def forbidden(*args):
        pytest.fail('POST_SWITCH_MUST_NOT_REAUTHORIZE_EXPIRED_PARENT')
    monkeypatch.setattr(primitives.preflight, 'owner_observation', forbidden)
    result = primitives.preflight.observe_boundary(scenario['previous'].descriptor.value,
        scenario['plan'].value['generation'], scenario['tools'], tmp_path, tmp_path, tmp_path, verify_parent=False)
    assert result['parent_live_checked'] is False
    assert sorted(requests) == ['NL1', 'NL2', 'RU']
    assert 'owner' not in result and 'grants' not in result and 'route' not in result


@pytest.mark.parametrize('defect', [None, 'remote-failure', 'owner-change', 'file-change'])
def test_boundary_reads_hosts_concurrently_but_preserves_fail_closed_checks(
        scenario, monkeypatch, tmp_path, defect):
    import threading
    from scripts import owner_week_generation as generation
    previous = scenario['previous'].descriptor.value
    barrier = threading.Barrier(3, timeout=2)
    completed = set()
    requests = {host: [] for host in ('RU', 'NL1', 'NL2')}
    def observe(plan, host, program, arguments, **options):
        requests[host].append(program)
        if len(requests[host]) == 1:
            barrier.wait()
        if program != primitives.preflight.REMOTE_INVENTORY:
            return dict(observed_at=1, verified=True)
        completed.add(host)
        if defect == 'remote-failure' and host == 'NL1':
            raise RuntimeError('READ_FAILED')
        files = copy.deepcopy(previous['carriers']['files']) if host == 'RU' else {}
        if defect == 'file-change' and host == 'RU':
            next(iter(files.values()))['sha256'] = '0' * 64
        return dict(files=files, occupied={category: [] for category in arguments['resources']})
    route = SimpleNamespace(load_plan=lambda root: {}, get_route=lambda plan: SimpleNamespace(
        VERIFY_RU='route', VERIFY_GRANTS='grant'), remote_json=observe)
    monkeypatch.setattr(generation, 'predecessor_modules', lambda *args: (route, None, None))
    monkeypatch.setattr(primitives.preflight, 'parent_grant_inventory', lambda *args: {})
    owners = []
    def owner(*args):
        owners.append(len(owners))
        assert not completed if len(owners) == 1 else completed == {'RU', 'NL1', 'NL2'}
        return dict(identity=len(owners) if defect == 'owner-change' else 1)
    monkeypatch.setattr(primitives.preflight, 'owner_observation', owner)
    def read():
        return primitives.preflight.observe_boundary(previous, scenario['plan'].value['generation'],
            scenario['tools'], tmp_path, tmp_path, tmp_path)
    if defect:
        expected = {'remote-failure': 'READ_FAILED', 'owner-change': 'BOUNDARY_PREDECESSOR_OWNER_CHANGED',
                    'file-change': 'BOUNDARY_PREDECESSOR_FILE_CHANGED'}[defect]
        with pytest.raises((RuntimeError, core.Rejected), match=expected):
            read()
    else:
        result = read()
        assert result['parent_live_checked'] is True
        assert set(result['grants']) == set(result['NL_inventory']) == {'NL1', 'NL2'}
    assert completed == {'RU', 'NL1', 'NL2'}
    assert requests == {host: ['route' if host == 'RU' else 'grant', primitives.preflight.REMOTE_INVENTORY]
                        for host in ('RU', 'NL1', 'NL2')}


def test_real_package_bytes_private_and_no_replay(scenario, tmp_path):
    root = tmp_path / 'package'
    root.mkdir(mode=0o700)
    result = backend.prepare_package(root, scenario['plan'], scenario['previous'], scenario['tools'], scenario['root'])
    assert result['installation_allowed'] is False
    assert result == backend.verify_package(root, scenario['plan'])
    assert result['files'] == len(scenario['plan'].value['generation']['components'])
    assert all(entry.stat().st_mode & 0o777 == 0o600 for entry in root.iterdir())
    before = {entry.name: entry.read_bytes() for entry in root.iterdir()}
    with pytest.raises(core.Rejected, match='NO_REPLAY'):
        backend.prepare_package(root, scenario['plan'], scenario['previous'], scenario['tools'], scenario['root'])
    assert before == {entry.name: entry.read_bytes() for entry in root.iterdir()}


@pytest.mark.parametrize('kind', ['missing', 'changed', 'foreign', 'symlink', 'mode', 'unknown', 'manifest'])
def test_package_rejects_missing_or_foreign_resource(scenario, tmp_path, kind):
    root = tmp_path / 'package'
    root.mkdir(mode=0o700)
    backend.prepare_package(root, scenario['plan'], scenario['previous'], scenario['tools'], scenario['root'])
    component = next(root.glob('component-*.bin'))
    if kind == 'missing':
        component.unlink()
    elif kind == 'changed':
        component.write_bytes(b'changed')
    elif kind == 'foreign':
        component.unlink()
        os.link(root / 'candidate.json', component)
    elif kind == 'symlink':
        component.unlink()
        component.symlink_to(root / 'candidate.json')
    elif kind == 'mode':
        component.chmod(0o644)
    elif kind == 'unknown':
        (root / 'foreign').write_text('foreign')
    else:
        manifest = json.loads((root / 'package.manifest.json').read_bytes())
        manifest['operation'] = 'foreign'
        (root / 'package.manifest.json').write_bytes(core.canonical(manifest))
    with pytest.raises((core.Rejected, OSError)):
        backend.verify_package(root, scenario['plan'])


def test_pinned_sources_legacy_scope_and_authorization_remain_blocked(controller, scenario):
    readiness = controller.readiness()
    assert readiness['status'] == 'NOT_READY'
    assert readiness['production_plan_available'] is False
    assert {'OWNER_AUTHORIZATION_PROVIDER', 'LEGACY_WEEK_GUARD_OPERATION',
            'LEGACY_WEEK_GUARD_PLAN_SHA256', 'LEGACY_WEEK_GUARD_PORTS',
            'SWITCH_LINEARIZATION_TTL_GUARD'} <= set(readiness['blockers'])
    before = scenario['plan'].raw
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        controller.execute_native_stage('STAGE_NEW_ROUTE', scenario['now'], {})
    assert scenario['plan'].raw == before
    assert not list(controller.root.glob('*.json'))


@pytest.mark.parametrize('switched', [False, True])
def test_offline_readiness_rejects_stale_pre_switch_but_keeps_confirmed_switch_window(controller, scenario, monkeypatch, switched):
    native = controller.native
    native.scoped = dict(previous=scenario['previous'])
    native.execution_context = (controller.root, controller.candidate, controller.admission)
    native.execution_inventory = scenario['final']
    if switched:
        controller.store.reserve_operation_id(controller.candidate.value['operation'], controller.candidate.sha256,
            controller.admission.sha256)
        terminals = journal_for(scenario, scenario['now'] + 10)
        for terminal in terminals[:adapter.STAGES.index('SWITCH_CONSUMERS') + 1]:
            controller.store.persist_intent(terminal['intent'])
            controller.store.persist_terminal(terminal)
    monkeypatch.setattr(primitives.time, 'time', lambda: controller.admission.value['expires_at'] + 1)
    if switched:
        assert native.verify_readiness_window() == 'CONFIRMED_SWITCH_INDEPENDENT_CONTINUATION'
    else:
        with pytest.raises(core.Rejected, match='STALE_ADMISSION'):
            native.verify_readiness_window()


@pytest.mark.parametrize('method', ['native_plan', 'install_successor_grants', 'install_ru_route',
    'start_parallel_owner', 'verify_new_route', 'stage_consumers', 'qualify_consumers',
    'switch_consumers_once', 'verify_live_bindings', 'restore_owned_timers'])
def test_direct_primitive_cannot_bypass_authorization(native, method):
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        getattr(native, method)()


def test_actual_frozen_week_guard_rejects_week_successor(native, scenario):
    scope = dict(os=SimpleNamespace(geteuid=lambda: 0), require=core.require,
                 time=SimpleNamespace(time=lambda: scenario['now']))
    exec(compile(native.route.WEEK_GUARDS, '<unchanged-pinned-guard>', 'exec'), scope)
    generation = scenario['plan'].value['generation']
    plan = dict(schema='fc-active-week-route-plan-v1', week=dict(schema='fc-owner-week-handover-v1', ports=generation['ports']),
        created_at=generation['created_at'], expires_at=generation['expires_at'],
        forward_expires_at=generation['forward_expires_at'], predecessor=dict(
            operation=scenario['previous'].descriptor.value['operation'], plan_sha256=scenario['previous'].plan_sha256))
    with pytest.raises(core.Rejected, match='WEEK_PORT_SCOPE'):
        scope['week_transport_guard'](plan, 'RU')
    plan['week']['ports'] = native.route.PORTS
    with pytest.raises(core.Rejected, match='PREDECESSOR_SCOPE'):
        scope['week_transport_guard'](plan, 'RU')


def test_frozen_carrier_builder_is_day_to_week_not_week_to_week(native, scenario):
    generation = scenario['plan'].value['generation']
    plan = dict(operation='recovery-20261214-000000-01234567', _sha256='1' * 64,
        created_at=generation['created_at'], expires_at=generation['expires_at'],
        carriers=scenario['previous'].descriptor.value['carriers'])
    before = core.canonical(plan)
    with pytest.raises(RuntimeError, match='DAY_SOURCE_PREIMAGE'):
        native.services.build_carriers(plan)
    assert core.canonical(plan) == before
    assert primitives.component_bytes(scenario['plan'])


def test_exact_native_command_contracts(native, scenario):
    commands = native.commands(scenario['plan'])
    assert tuple(commands) == adapter.STAGES
    assert [entry.arguments[-1] for entry in commands['STAGE_NEW_ROUTE']] == ['prepare', 'forward']
    assert commands['PREPARE_NEW_GENERATION'][0].target == 'NL1+NL2'
    assert commands['SWITCH_CONSUMERS'][0].arguments == (
        '/usr/bin/python3', '-E', '-s', '-B', str(native.tools / 'fc_week_services.py'),
        '--plan', str(native.successor_root), 'rebind')
    assert commands['RESTORE_OWN_TIMERS'][0].arguments[-1] == 'finish-current'
    assert commands['PREPARE_LOGIN_LAUNCHER'] == []
    assert all(entry.source_sha256 in core.TOOL_HASHES.values()
               for entries in commands.values() for entry in entries)
    assert primitives.login_preimage(native.login_source)['install_allowed'] is False


@pytest.mark.parametrize('method,phase', [('install_successor_grants', 'grants'),
    ('install_ru_route', 'prepare'), ('start_parallel_owner', 'forward')])
def test_route_dispatch_uses_pinned_helper_without_rewriting(native, monkeypatch, method, phase):
    calls = []
    plan = {'operation': 'fixture-only'}
    monkeypatch.setattr(native, 'native_plan', lambda: plan)
    monkeypatch.setattr(native.route, 'apply_phase', lambda *args: calls.append(args) or {'phase': phase})
    assert getattr(native, method)() == {'phase': phase}
    assert calls == [(native.successor_root, phase)]


@pytest.mark.parametrize('method,primitive', [('stage_consumers', 'stage'), ('qualify_consumers', 'qualify'),
    ('switch_consumers_once', 'rebind')])
def test_consumer_dispatch_exact_calls(native, monkeypatch, method, primitive):
    calls = []
    recovery = SimpleNamespace(**{primitive: lambda: calls.append(primitive) or {'result': primitive}})
    monkeypatch.setattr(native, 'consumers', lambda: recovery)
    assert getattr(native, method)() == {'result': primitive}
    assert calls == [primitive]


def timer_fixture(restored=False):
    scope = dict(operation='offline-timer-fixture', plan_sha256='1' * 64)
    timers = {adapter.UNITS[name].replace('.service', '.timer'):
              dict(ActiveState='active', UnitFileState='enabled' if name == 'renewal' else 'disabled')
              for name in ('renewal', 'directory')}
    records = {'timers-hold-intent': dict(scope, timers=timers),
               'timers-held': dict(scope, result='OWN_TIMERS_HELD'),
               'rebind-prestate.private': dict(scope, timers=copy.deepcopy(timers)),
               'consumers-rebound': dict(scope, result='CONSUMERS_REBOUND')}
    if restored:
        records.update({'timers-restore-intent': dict(scope, timers=list(timers)),
                        'timers-restored': dict(scope, result='OWN_TIMERS_RESTORED', restored=list(timers))})
    return dict(scope, remote_mutations=False, records=records,
        record_bindings={name: dict(path='/audit/consumers/' + name + '.json', uid=0, gid=0, mode=0o600, sha256='2' * 64)
                         for name in records},
        timers={name: dict(value, ActiveState='active' if restored else 'inactive') for name, value in timers.items()})


@pytest.mark.parametrize('restored', [False, True])
def test_native_timer_ownership_and_enablement(restored):
    readback = timer_fixture(restored)
    result = primitives.verify_native_timer_holds(readback, readback['operation'], readback['plan_sha256'], restored=restored)
    assert result['state'] == ('RESTORED' if restored else 'OWN_HELD')
    assert {value['UnitFileState'] for value in result['originals'].values()} == {'enabled', 'disabled'}


@pytest.mark.parametrize('kind', ['foreign', 'missing', 'changed_original', 'unknown_enablement',
    'changed_enablement', 'already_attempted', 'foreign_restored', 'false_remote_mutations', 'file_mode', 'inactive_original'])
def test_timer_unknown_and_foreign_receipts_refuse(kind):
    restored = kind == 'foreign_restored'
    value = timer_fixture(restored)
    timer = adapter.UNITS['renewal'].replace('.service', '.timer')
    if kind == 'foreign':
        value['records']['timers-held']['operation'] = 'foreign'
    elif kind == 'missing':
        del value['records']['timers-held']
    elif kind == 'changed_original':
        value['records']['rebind-prestate.private']['timers'][timer]['UnitFileState'] = 'static'
    elif kind == 'unknown_enablement':
        del value['records']['timers-hold-intent']['timers'][timer]['UnitFileState']
    elif kind == 'changed_enablement':
        value['timers'][timer]['UnitFileState'] = 'static'
    elif kind == 'already_attempted':
        value['records']['timers-restore-intent'] = dict(operation=value['operation'], plan_sha256=value['plan_sha256'])
    elif kind == 'foreign_restored':
        value['records']['timers-restored']['restored'] = ['foreign.timer', timer]
    elif kind == 'false_remote_mutations':
        value['remote_mutations'] = 0
    elif kind == 'file_mode':
        value['record_bindings']['timers-held']['mode'] = 0o644
    else:
        for record in ('timers-hold-intent', 'rebind-prestate.private'):
            value['records'][record]['timers'][timer]['ActiveState'] = 'inactive'
    with pytest.raises((core.Rejected, KeyError)):
        primitives.verify_native_timer_holds(value, value['operation'], value['plan_sha256'], restored=restored)


def test_restore_uses_exact_helper_and_two_independent_readbacks(native, monkeypatch):
    before, after = timer_fixture(), timer_fixture(True)
    calls = []
    observations = iter((before, after))
    monkeypatch.setattr(native, 'native_plan', lambda: dict(operation=before['operation'], _sha256=before['plan_sha256']))
    monkeypatch.setattr(native, 'read_timer_holds', lambda: next(observations))
    monkeypatch.setattr(native, 'consumers', lambda: SimpleNamespace(finish_current=lambda:
        calls.append('finish_current') or {'result': 'OWN_TIMERS_RESTORED'}))
    result = native.restore_owned_timers()
    assert calls == ['finish_current']
    assert result['before'] == before and result['after'] == after


def test_foreign_hold_never_reaches_restore_helper(native, monkeypatch):
    before = timer_fixture()
    before['records']['timers-held']['operation'] = 'foreign'
    monkeypatch.setattr(native, 'native_plan', lambda: dict(operation=before['operation'], _sha256=before['plan_sha256']))
    monkeypatch.setattr(native, 'read_timer_holds', lambda: before)
    monkeypatch.setattr(native, 'consumers', lambda: pytest.fail('NATIVE_RESTORE_REACHED'))
    with pytest.raises(core.Rejected, match='FOREIGN_OR_UNPROVEN_HOLD'):
        native.restore_owned_timers()


def test_timer_readback_does_not_export_environment_or_private_prestate(tmp_path, capsys):
    fixture = timer_fixture()
    records = copy.deepcopy(fixture['records'])
    records['rebind-prestate.private']['units'] = {'private': {'Environment': 'secret-marker'}}
    for record in records.values():
        for value in record.get('timers', {}).values():
            value['Environment'] = 'secret-marker'
    for name in records:
        (tmp_path / (name + '.json')).write_text('{}')
    fragment = tmp_path / 'fixture.timer'
    fragment.write_bytes(b'[Timer]\nOnUnitActiveSec=1h\n')
    def timer_state(unit, fields):
        value = dict(fixture['timers'][unit], Environment='secret-marker', FragmentPath=str(fragment), DropInPaths='')
        return {key: value[key] for key in fields if key in value}
    scope = dict(os=os, json=json, Path=Path, shlex=shlex, base64=base64, time=time,
        require=core.require, secure_read=lambda path: Path(path).read_bytes(), cr_audit=lambda: tmp_path,
        cr_json=lambda path: records[path.name.removesuffix('.json')],
        unit_state=timer_state,
        cr_stamp=lambda **fields: dict(operation=fixture['operation'], plan_sha256=fixture['plan_sha256'], **fields),
        CR_TIMERS=list(fixture['timers']), binding=lambda path: dict(path=str(path), sha256='1' * 64, uid=0, gid=0, mode=0o600))
    exec(compile(primitives.TIMER_READBACK, '<bounded-timer-readback>', 'exec'), scope)
    output = capsys.readouterr().out
    assert 'secret-marker' not in output and 'Environment' not in output
    actual = json.loads(output)
    assert actual['bounded_record_projection'] is True
    assert actual['record_contents'] == actual['records']
    assert actual['record_reads'] == {name: dict(before=value, after=value)
                                     for name, value in actual['record_bindings'].items()}
    primitives.verify_native_timer_holds(actual, actual['operation'], actual['plan_sha256'], restored=False)


def test_binding_program_uses_four_approved_readbacks_without_exporting_argv(tmp_path, capsys):
    calls = []
    state = dict(ActiveState='active', MainPID='123', InvocationID='fixture',
                 ExecStart='private-argv-marker', Environment='private-environment-marker')
    def validate(unit, stage, installed):
        assert installed is True
        calls.append(('validate', unit))
        return state
    def live(unit, stage, manifest):
        calls.append(('live', unit))
        return dict(state=state, sockets={})
    scope = dict(json=json, cr_audit=lambda: tmp_path, cr_manifest=lambda: {}, cr_json=lambda path: {},
        cr_validate_unit=validate, cr_live=live, cr_hash=lambda raw: core.digest(raw),
        cr_stamp=lambda **fields: fields, P=dict(manifest_sha256='1' * 64),
        CR_UNITS=adapter.UNITS.values(), CR_LOAD=adapter.UNITS['load'], CR_HTTP=adapter.UNITS['http'])
    exec(compile(primitives.BINDING_READBACK, '<bounded-binding-readback>', 'exec'), scope)
    output = capsys.readouterr().out
    assert 'private-argv-marker' not in output and 'private-environment-marker' not in output
    assert calls == [('validate', unit) for unit in adapter.UNITS.values()] + [
        ('live', adapter.UNITS['load']), ('live', adapter.UNITS['http'])]
    parsed = json.loads(output)
    assert set(parsed['units']) == set(adapter.UNITS.values())
    assert parsed['units'][adapter.UNITS['http']]['exec_start_sha256'] == core.digest(b'private-argv-marker')


@pytest.mark.parametrize('kind', ['valid', 'pid_changed', 'invocation_changed', 'manifest_changed', 'missing_unit', 'false_boolean'])
def test_independent_bindings_reject_races_and_partial_reads(native, monkeypatch, kind):
    plan = dict(operation='offline-binding-fixture', _sha256='1' * 64)
    live = {adapter.UNITS[name]: dict(verified=True, state=dict(MainPID='123', InvocationID='old'))
            for name in ('load', 'http')}
    rebound = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], result='CONSUMERS_REBOUND', live=live)
    independent = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], manifest_sha256='2' * 64,
        units=dict.fromkeys(adapter.UNITS.values(), {}), live=copy.deepcopy(live), remote_mutations=False)
    if kind == 'pid_changed':
        independent['live'][adapter.UNITS['http']]['state']['MainPID'] = '124'
    elif kind == 'invocation_changed':
        independent['live'][adapter.UNITS['http']]['state']['InvocationID'] = 'new'
    elif kind == 'manifest_changed':
        independent['manifest_sha256'] = '3' * 64
    elif kind == 'missing_unit':
        del independent['units'][adapter.UNITS['renewal']]
    elif kind == 'false_boolean':
        independent['remote_mutations'] = 0
    calls = []
    def read(program, *, timeout):
        calls.append((program, timeout))
        return independent
    recovery = SimpleNamespace(status=lambda: dict(rebound=rebound), remote=read, manifest_sha256='2' * 64)
    monkeypatch.setattr(native, 'consumers', lambda: recovery)
    monkeypatch.setattr(native, 'native_plan', lambda: plan)
    if kind == 'valid':
        assert native.verify_live_bindings()['independent'] == independent
    else:
        with pytest.raises(core.Rejected):
            native.verify_live_bindings()
    assert calls == [(primitives.BINDING_READBACK, 60)]


def dispatch_fixture(tmp_path, count=2):
    root = tmp_path / 'dispatch'
    root.mkdir(mode=0o700)
    plan = contract.FrozenDocument.freeze(dict(operation='source-only-dispatch'))
    admitted = contract.FrozenDocument.freeze(dict(scope=contract.SCOPE))
    commands = [primitives.Command('STAGE_NEW_ROUTE', str(index), 'RU', 'fixture-write', (), (), True, '1' * 64)
                for index in range(count)]
    return backend.DurableDispatch(root, plan, admitted, commands)


def test_real_dispatch_intent_before_file_effect_independent_readback(tmp_path):
    dispatch = dispatch_fixture(tmp_path)
    target = tmp_path / 'resource'
    calls = []

    def action():
        assert len(dispatch.inspect()['intents']) == 1
        target.write_bytes(b'own-staged-resource')
        calls.append('effect')
        return dict(written=True)

    def readback():
        calls.append('readback')
        return dict(sha256=core.digest(target.read_bytes()), bytes=target.stat().st_size)

    result = dispatch.invoke(0, action, readback, 100)
    assert result['outcome'] == 'OBSERVED' and result['substantive_acceptance'] is False
    assert calls == ['effect', 'readback']
    assert dispatch.recovery()['automatic_replay'] is False
    with pytest.raises(core.Rejected):
        dispatch.invoke(0, action, readback, 101)
    assert calls == ['effect', 'readback']


@pytest.mark.parametrize('kind', ['lost_ack', 'readback_failure', 'contradictory', 'no_ack', 'no_readback', 'both'])
def test_unknown_stops_effect_sequence_without_replay(tmp_path, kind):
    dispatch = dispatch_fixture(tmp_path)
    target = tmp_path / 'resource'
    calls = []

    def action():
        calls.append('effect')
        target.write_bytes(b'applied')
        if kind in ('lost_ack', 'both'):
            raise TimeoutError('ACK_LOST')
        return None if kind == 'no_ack' else dict(acknowledged=True)

    def readback():
        calls.append('readback')
        if kind in ('readback_failure', 'both', 'contradictory'):
            raise core.Rejected('READBACK_CONFLICT')
        return None if kind == 'no_readback' else dict(applied=target.read_bytes() == b'applied')

    result = dispatch.invoke(0, action, readback, 100)
    assert result['outcome'] == 'UNKNOWN' and result['substantive_acceptance'] is False
    assert dispatch.recovery()['state'] == 'RECONCILIATION_REQUIRED'
    with pytest.raises(core.Rejected):
        dispatch.invoke(1, action, readback, 101)
    assert calls == ['effect', 'readback']
    if kind == 'both':
        assert result['failure']['primary']['reason'] == 'ACK_LOST'
        assert result['failure']['secondary']['reason'] == 'READBACK_CONFLICT'


@pytest.mark.parametrize('mutation', ['source', 'target', 'argv', 'result', 'partial', 'missing'])
def test_dispatch_tampering_and_missing_ack_retain_unknown(tmp_path, mutation):
    dispatch = dispatch_fixture(tmp_path)
    dispatch.invoke(0, lambda: {'applied': True}, lambda: {'observed': True}, 100)
    if mutation in ('source', 'target', 'argv'):
        changes = dict(source=dict(source_sha256='2' * 64), target=dict(target='NL2'), argv=dict(arguments=('different',)))
        changed = [replace(dispatch.commands[0], **changes[mutation]), dispatch.commands[1]]
        dispatch = backend.DurableDispatch(dispatch.store.root, dispatch.candidate, dispatch.admission, changed)
    elif mutation == 'result':
        target = dispatch.store.root / dispatch.record_name(0, 'result')
        value = json.loads(target.read_bytes())
        value['intent_sha256'] = '9' * 64
        target.write_bytes(core.canonical(value))
    elif mutation == 'partial':
        (dispatch.store.root / (dispatch.record_name(0, 'result') + '.pending')).write_bytes(b'')
    else:
        (dispatch.store.root / dispatch.record_name(0, 'result')).unlink()
    assert dispatch.recovery()['state'] == 'RECONCILIATION_REQUIRED'
    with pytest.raises(core.Rejected):
        dispatch.begin(1, 101)


def test_stage_boundary_freshness_and_no_replay(controller, scenario):
    controller.reserve(scenario['now'])
    current = current_for(scenario, [], scenario['now'])
    intent = controller.persist_intent(adapter.STAGES[0], scenario['now'], current)
    assert controller.store.load_pending(scenario['plan'].value['operation']) == [intent]
    assert controller.recovery()['state'] == 'RECONCILIATION_REQUIRED'
    with pytest.raises(core.Rejected):
        controller.persist_intent(adapter.STAGES[0], scenario['now'], current)
    with pytest.raises(core.Rejected):
        controller.check_boundary('SWITCH_CONSUMERS', controller.admission.value['expires_at'], current)


def test_runtime_listener_unit_is_not_guessed(controller, scenario):
    now = scenario['now'] + 1
    journal = journal_for(scenario, now)
    controller.reserve(scenario['now'])
    for terminal in journal[:3]:
        controller.store.persist_intent(terminal['intent'])
        controller.store.persist_terminal(terminal)
    current = current_for(scenario, journal[:3], now)
    with pytest.raises(core.Rejected, match='RUNTIME_UNITS_READBACK_REQUIRED'):
        controller.persist_intent('STAGE_NEW_ROUTE', now, current)
    current['runtime_units'] = journal[3]['intent']['runtime_units']
    assert controller.persist_intent('STAGE_NEW_ROUTE', now, current)['runtime_units'] == current['runtime_units']


def contract_backend(controller, scenario):
    now = scenario['now'] + 1
    journal = journal_for(scenario, now)
    controller.reserve(scenario['now'])
    for terminal in journal[:2]:
        controller.store.persist_intent(terminal['intent'])
        controller.store.persist_terminal(terminal)
    observations = contract.FrozenDocument.freeze(dict(scope=contract.SCOPE, execution_authorization='NONE',
        now=now, current=current_for(scenario, journal[:2], now)))
    bridge = backend.Backend(controller, observations)
    intent = contract.build_intent(scenario['plan'], 'PREPARE_NEW_GENERATION', now)
    receipt = contract.FrozenDocument.freeze(dict(scope=contract.SCOPE, execution_authorization='NONE',
        now=now, journal=journal[:3], terminal=journal[2]))
    return bridge, intent, receipt


def test_r11_backend_protocol_has_real_durable_implementation(controller, scenario):
    bridge, intent, receipt = contract_backend(controller, scenario)
    bridge.persist_intent(intent)
    assert bridge.inspect(intent).value['recovery']['state'] == 'RECONCILIATION_REQUIRED'
    assert bridge.verify_readback(intent, receipt) == receipt
    bridge.persist_terminal(intent, receipt)
    assert bridge.inspect(intent).value['recovery']['state'] == 'READBACK_ONLY'
    with pytest.raises(core.Rejected):
        bridge.persist_intent(intent)
    assert len(controller.store.inspect_operation(intent.operation)['terminals']) == 3


@pytest.mark.parametrize('authorization', [None, True, {'approved': True}, {'sha256': '1' * 64}, 'apply', 'offline-pass'])
def test_no_json_flag_sha_or_offline_acceptance_can_authorize(controller, scenario, authorization):
    bridge, intent, receipt = contract_backend(controller, scenario)
    bridge.persist_intent(intent)
    before = bridge.inspect(intent).raw
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        bridge.execute_once(intent, authorization)
    assert bridge.inspect(intent).raw == before


@pytest.mark.parametrize('kind', ['terminal_hash', 'scope', 'unknown', 'lineage', 'false_ack'])
def test_protocol_rejects_untrusted_or_contradictory_terminal(controller, scenario, kind):
    bridge, intent, receipt = contract_backend(controller, scenario)
    bridge.persist_intent(intent)
    value = receipt.value
    if kind == 'terminal_hash':
        value['terminal']['terminal_sha256'] = '2' * 64
    elif kind == 'scope':
        value['execution_authorization'] = 'PRODUCTION'
    elif kind == 'unknown':
        value['terminal']['outcome'] = 'UNKNOWN'
    elif kind == 'lineage':
        value['terminal']['intent']['plan_sha256'] = '2' * 64
    else:
        value['terminal']['independent_readback'] = 'true'
    with pytest.raises(core.Rejected):
        bridge.persist_terminal(intent, contract.FrozenDocument.freeze(value))
    assert controller.recovery()['state'] == 'RECONCILIATION_REQUIRED'


@pytest.mark.parametrize('kind', ['missing', 'foreign', 'foreign_hold', 'partial_switch', 'late_switch'])
def test_boundary_recovery_drift_and_foreign_holds(controller, scenario, kind):
    receipt = receipt_for(scenario)
    journal = receipt['journal']
    now = scenario['now'] + 4
    if kind in ('missing', 'foreign'):
        stage = 'VERIFY_NEW_ROUTE'
        current = current_for(scenario, journal[:4], now)
        identity = next(key for key, value in current['resources'].items() if value['present'])
        if kind == 'missing':
            current['resources'][identity]['present'] = False
        else:
            current['resources'][identity]['operation'] = 'foreign'
        with pytest.raises(core.Rejected):
            controller.check_boundary(stage, now, current)
    else:
        current = current_for(scenario, journal[:10], now)
        switch = copy.deepcopy(receipt['switch'])
        if kind == 'foreign_hold':
            first = next(iter(current['own_holds']))
            current['own_holds'][first]['operation'] = 'foreign'
        elif kind == 'partial_switch':
            switch['bindings']['http'] = scenario['previous'].descriptor.value['operation']
        else:
            switch['terminal']['effect_at'] = controller.admission.value['expires_at']
        with pytest.raises(core.Rejected):
            controller.check_boundary('RESTORE_OWN_TIMERS', now, current, switch)


def test_confirmed_timely_switch_allows_readbacks_after_inventory_expiry(controller, scenario):
    receipt = receipt_for(scenario)
    now = controller.admission.value['expires_at'] + 1
    current = current_for(scenario, receipt['journal'][:10], now)
    assert controller.check_boundary('RESTORE_OWN_TIMERS', now, current, receipt['switch']) == contract.SCOPE


def test_persist_accepted_generation_is_offline_only(scenario, tmp_path):
    tmp_path.chmod(0o700)
    receipt = receipt_for(scenario)
    evidence_value = contract.OfflineEvidence(contract.sha(receipt), contract.sha(contract.SOURCE_HASHES),
                                             executions=execution_evidence(receipt))
    result = backend.write_accepted_generation(tmp_path, receipt, scenario['plan'], scenario['previous'], scenario['final'],
        admission(scenario), evidence(scenario['raw']), evidence_value, scenario['now'] + 4, scenario['tools'], scenario['root'])
    assert result.origin == 'OFFLINE_ACCEPTED_GENERATION'
    saved = next(tmp_path.glob('*.accepted-offline.json'))
    assert saved.read_bytes() == core.canonical(receipt)
    assert saved.stat().st_mode & 0o777 == 0o600
    with pytest.raises(core.Rejected):
        contract.authorize_production(result)


def scheduled_pair(candidate, now):
    old_units, new_units = {}, {}
    for consumer in ('renewal', 'directory'):
        unit = adapter.UNITS[consumer]
        timer = unit.replace('.service', '.timer')
        old_units[unit] = dict(MainPID='0', ActiveState='inactive', InvocationID='before')
        old_units[timer] = dict(ActiveState='inactive', UnitFileState='enabled', LastTriggerUSec='before')
        new_units[unit] = dict(MainPID='0', ActiveState='inactive', InvocationID='after', Result='success',
                               ExecMainStatus='0', new_route_binding_verified=True)
        new_units[timer] = dict(ActiveState='active', UnitFileState='enabled', Result='success', LastTriggerUSec='after')
    base = dict(operation=candidate.value['operation'], plan_sha256=candidate.sha256, boot_id='offline-boot',
                observed_at=now, remote_mutations=False)
    return dict(base, units=old_units), dict(base, units=new_units)


@pytest.mark.parametrize('kind', ['pending', 'noop', 'new', 'failed', 'foreign_timer'])
def test_waiting_is_bounded_and_noop_is_not_issuance(controller, scenario, monkeypatch, kind):
    now = scenario['now'] + 4
    baseline, current = scheduled_pair(scenario['plan'], now)
    monkeypatch.setattr(controller.native.verifier.time, 'time', lambda: now)
    receipt = receipt_for(scenario)
    material = receipt['scheduled'] if kind == 'new' else None
    evidence_args = dict(stage_readback=current_for(scenario, receipt['journal'][:11], now),
                         switch_receipt=receipt['switch'])
    if kind == 'pending':
        current['units'][adapter.UNITS['renewal']]['InvocationID'] = 'before'
    elif kind == 'failed':
        current['units'][adapter.UNITS['renewal']]['ExecMainStatus'] = '1'
    elif kind == 'foreign_timer':
        current['units'][adapter.UNITS['renewal'].replace('.service', '.timer')]['UnitFileState'] = 'disabled'
    if kind in ('failed', 'foreign_timer'):
        with pytest.raises(RuntimeError):
            controller.observe_natural_receipt(baseline, current, material, now, **evidence_args)
    else:
        result = controller.observe_natural_receipt(baseline, current, material, now, **evidence_args)
        assert result['issuance_proven'] is False
        assert result['phase'] == ('SCHEDULED_MATERIAL_OBSERVED' if kind == 'new' else 'WAITING_FOR_SCHEDULED_RECEIPT')


def test_waiting_after_old_expiry_requires_confirmed_timely_switch(controller, scenario, monkeypatch):
    now = scenario['previous'].descriptor.value['forward_expires_at'] + 1
    receipt = receipt_for(scenario)
    baseline, current = scheduled_pair(scenario['plan'], now)
    monkeypatch.setattr(controller.native.verifier.time, 'time', lambda: now)
    stage_readback = current_for(scenario, receipt['journal'][:11], now)
    result = controller.observe_natural_receipt(baseline, current, None, now,
        stage_readback=stage_readback, switch_receipt=receipt['switch'])
    assert result['phase'] == 'WAITING_FOR_SCHEDULED_RECEIPT' and result['predecessor_expired'] is True
    with pytest.raises(core.Rejected):
        controller.observe_natural_receipt(baseline, current, None, now,
            stage_readback=stage_readback, switch_receipt=None)


@pytest.mark.parametrize('kind', ['valid', 'noop', 'no_crl_growth', 'false_trust', 'wrong_source'])
def test_strict_material_helper_exact_call_and_fail_closed(native, scenario, monkeypatch, kind):
    material = receipt_for(scenario)['scheduled']
    now = scenario['now'] + 4
    baseline = scenario['raw']['health']
    baseline_operation = baseline['operation_id']
    baseline_crl = baseline['nodes']['RU']['material']['crl_sequence']
    if kind == 'noop':
        baseline_operation = material['operation_id']
    elif kind == 'no_crl_growth':
        baseline_crl = material['nodes']['RU']['material']['crl_sequence']
    elif kind == 'false_trust':
        material['nodes']['NL2']['material']['trust_anchor_verified'] = 'true'
    elif kind == 'wrong_source':
        material['nodes']['NL1']['source_sha256'] = '0' * 64
    calls = []
    plan = {'operation': 'offline-material-fixture'}
    monkeypatch.setattr(native, 'native_plan', lambda: plan)
    monkeypatch.setattr(native.verifier, 'strict_verify_current', lambda actual: calls.append(actual) or material)
    if kind == 'valid':
        assert native.verify_current_material(baseline_operation, baseline_crl, now) == material
    else:
        with pytest.raises(core.Rejected):
            native.verify_current_material(baseline_operation, baseline_crl, now)
    assert calls == [plan]
