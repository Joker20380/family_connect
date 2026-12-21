"""SOURCE integration: transport, resource inventory and authorization are doubles.

Catalog, execution, semantic acceptance, clocks and durable journals are real.
No production connection or full disposable admission is exercised here.
"""

import copy
from dataclasses import asdict
import json
import multiprocessing
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_transition_evidence as transition
from scripts import owner_week_issuance_execution as execution
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package
from test_owner_week_initial_acceptance import initial, live
from test_owner_week_route_acceptance import prepared_route, forwarded_route, route_observation


@pytest.fixture
def boundary_runtime(live, native_package, emergency, route_observation, prepared_route,
                     forwarded_route, tmp_path, monkeypatch):
    reader, _, _, initial_envelope = live
    native = primitives.PinnedPrimitives(emergency['tools'], emergency['root'], native_package['directory'],
        emergency['manifest']['login_source']['path'], scoped=dict(candidate=reader.candidate,
        previous=native_package['previous'], sources=native_package['sources']),
        live_inventory=reader.initial_context['live_inventory'])
    commands = native.commands(reader.candidate)
    request = backend.operator_approval.ProductionApprovalRequest(tmp_path/'unsigned', tmp_path/'unsigned.sig',
        reader.candidate, native_package['previous'],
        {stage: [asdict(command) for command in batch] for stage, batch in commands.items()}, tmp_path)
    native.authorization = request
    root = tmp_path/'execution'
    root.mkdir(mode=0o700)
    executor = backend.StageExecutor(native, reader.candidate, native_package['previous'], reader.inventory,
        reader.initial_context['admission'], root, authorization=request)
    clock = [float(executor.admission.value['admitted_at'])]
    monotonic_start = native.live_inventory._started_monotonic_ns
    wall_start = clock[0]
    monkeypatch.setattr(backend.time, 'time', lambda: clock[0])
    monkeypatch.setattr(backend.time, 'monotonic_ns',
        lambda: monotonic_start + int((clock[0]-wall_start)*1_000_000_000))
    effects, reads, present, hooks = [], [], set(), {}
    catalog = transition.resource_catalog(executor.candidate.value['generation'])
    observations = {}
    grants = route_observation[3]['observation']['dependencies']['PREPARE_NEW_GENERATION']['commands']
    for command, value in zip(commands['PREPARE_NEW_GENERATION'], grants):
        observations[(command.stage, command.name)] = value['evidence']['observation']
    for value in (prepared_route, forwarded_route):
        observations[(value[1].stage, value[1].name)] = value[3]['observation']

    def authorize():
        contract.validate_admission(executor.admission, executor.candidate, executor.inventory,
            executor.previous, int(clock[0]))

    def read_command(command, intent, *, stage_intent):
        reads.append((command.stage, intent['index']))
        if command.stage in ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT'):
            observation = copy.deepcopy(initial_envelope['observation'])
        elif command.stage == 'VERIFY_NEW_ROUTE':
            observation = copy.deepcopy(route_observation[3]['observation'])
            observation['observations_started_at'] = int(clock[0])
            dependencies = native.command_acceptance(stage_intent).dependencies
            observation['dependencies'] = {stage: dict(terminal_sha256=dependency['terminal_sha256'],
                commands=[dict(intent=entry['intent'], evidence=read_command(entry['command'], entry['intent'],
                    stage_intent=dependency['stage_intent'])) for entry in dependency['commands']])
                for stage, dependency in dependencies.items()}
        else:
            assert (command.stage, command.name) in effects
            observation = copy.deepcopy(observations[(command.stage, command.name)])
        observation['observed_at'] = int(clock[0])
        for role in ('OWNER', 'RU'):
            if role in observation:
                observation[role]['observed_at'] = int(clock[0])
                if 'observed_wall_ns' in observation[role]:
                    observation[role]['observed_wall_ns'] = int(clock[0]*1_000_000_000)
        envelope = native.command_acceptance(stage_intent).envelope(command, intent, observation)
        return hooks.get('read', lambda command, intent, value: value)(command, intent, envelope)

    def effect(stage, name):
        assert (stage, name) not in effects
        effects.append((stage, name))
        for identity, spec in catalog.items():
            owned = spec['stage'] == stage
            if stage == 'PREPARE_NEW_GENERATION':
                owned = owned and spec['host'] == name.removeprefix('grants-')
            elif name == 'prepare':
                owned = owned and spec['host'] == 'RU' and spec['category'] != 'ports'
            if owned:
                present.add(identity)
        return dict(transport_ack=True)

    def inventory(*args, **kwargs):
        parent = copy.deepcopy(executor.inventory['collector'])
        parent['NL_inventory'] = {role: dict(occupied={category: [] for category in contract.CATEGORIES})
            for role in ('NL1', 'NL2')}
        parent['RU']['occupied'] = {category: [] for category in contract.CATEGORIES}
        for identity in present:
            spec = catalog[identity]
            if spec['host'] == 'OWNER':
                continue
            target = parent['RU'] if spec['host'] == 'RU' else parent['NL_inventory'][spec['host']]
            target['occupied'][spec['category']].append(spec['name'])
        return parent

    def unit(name):
        found = any(catalog[identity]['host'] == 'OWNER' and catalog[identity]['name'] == name
            for identity in present)
        return dict(LoadState='loaded' if found else 'not-found')

    def bind(target):
        nonlocal executor, native
        executor, native = target, target.native
        monkeypatch.setattr(executor, 'authorize', authorize)
        monkeypatch.setattr(native, 'read_command', read_command)
        monkeypatch.setattr(native, 'read_predecessor', lambda: (executor.previous, emergency['manifest']))
        monkeypatch.setattr(native, 'install_successor_grant',
            lambda node: effect('PREPARE_NEW_GENERATION', 'grants-'+node))
        monkeypatch.setattr(native, 'install_ru_route', lambda: effect('STAGE_NEW_ROUTE', 'prepare'))
        monkeypatch.setattr(native, 'start_parallel_owner', lambda: effect('STAGE_NEW_ROUTE', 'forward'))
        monkeypatch.setattr(native, 'verify_new_route', lambda: dict(transport_ack=True))

    bind(executor)
    monkeypatch.setattr(primitives.preflight, 'observe_boundary', inventory)
    monkeypatch.setattr(primitives.preflight, 'unit_state', unit)
    executor.reserve(int(clock[0]))
    for stage in ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT'):
        result = executor.execute_native_stage(stage, int(clock[0]), None)
        assert result['phase'] == 'STAGE_APPLIED', result
    return SimpleNamespace(executor=executor, clock=clock, effects=effects, reads=reads, present=present,
        bind=bind, catalog=catalog, hooks=hooks, observations=observations)


def pending_stage(fixture, stage, prefix):
    executor = fixture.executor
    if stage == 'STAGE_NEW_ROUTE' and len(executor.store.inspect_operation(
            executor.candidate.value['operation'])['effective_terminals']) < 3:
        result = executor.execute_native_stage('PREPARE_NEW_GENERATION', int(fixture.clock[0]), None)
        assert result['phase'] == 'STAGE_APPLIED'
    fixture.clock[0] += .75
    now, snapshot, confirmed = executor.fresh_boundary(stage, int(fixture.clock[0]), None, None)
    intent = executor.persist_intent(stage, now, snapshot)
    directory = executor.root/(str(backend.adapter.STAGES.index(stage)).zfill(2)+'-dispatch')
    directory.mkdir(mode=0o700)
    commands = executor.native.commands(executor.candidate)[stage]
    dispatch = backend.DurableDispatch(directory, executor.candidate, executor.admission, commands,
        acceptance=executor.native.command_acceptance(intent), stage_intent=intent)
    for index in range(prefix):
        result = dispatch.invoke(index, executor.native_actions()[stage][index],
            lambda: executor.native.read_command(commands[index], dispatch.inspect()['intents'][index], stage_intent=intent), now)
        resolved = dispatch.resolve(index, result['readback'], now)
        assert resolved['evaluation']['outcome'] == 'APPLIED', resolved['evaluation']
    return dispatch, (now, snapshot, confirmed)


@pytest.mark.parametrize('stage', ['PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'])
@pytest.mark.parametrize('prefix', [0, 1, 2])
@pytest.mark.parametrize('sample', ['absent', 'split-clocks'])
def test_real_pending_fallback(boundary_runtime, prefix, sample, stage, record_property):
    fixture = boundary_runtime
    executor = fixture.executor
    dispatch, (now, snapshot, confirmed) = pending_stage(fixture, stage, prefix)
    commands = dispatch.commands
    prepared = None
    if sample == 'split-clocks':
        fixture.clock[0] += 1.5
        assert int(fixture.clock[0])-snapshot['collection_completed_at'] == 2
        assert backend.time.monotonic_ns()-snapshot['collection_completed_monotonic_ns'] == 1_500_000_000
        prepared = (now, snapshot, confirmed)
        record_property('prepared_wall_age', 2)
        record_property('prepared_monotonic_age_ns', 1_500_000_000)
    if os.environ.get('FC_PENDING_BASELINE') == 'b077c0d21d26b2ed85bb80ae7edd1cb808ebf91d':
        effects_before = list(fixture.effects)
        with pytest.raises(core.Rejected, match='BOUNDARY_REFRESH_REQUIRES_ACCEPTED_COMMANDS'):
            executor.dispatch_reserved_native_stage(stage, int(fixture.clock[0]), None,
                prepared_boundary=prepared)
        assert fixture.effects == effects_before
        assert len(dispatch.inspect()['intents']) == prefix
        assert len(dispatch.inspect()['results']) == prefix
        record_property('expected_original_refusal', 'BOUNDARY_REFRESH_REQUIRES_ACCEPTED_COMMANDS')
        record_property('next_effect_calls', 0)
        return
    result = executor.dispatch_reserved_native_stage(stage, int(fixture.clock[0]), None,
        prepared_boundary=prepared)
    assert result['phase'] == 'STAGE_APPLIED'
    assert [value for value in fixture.effects if value[0] == stage] == [(stage, command.name) for command in commands]
    assert dispatch.inspect()['effective'] == ['APPLIED', 'APPLIED']
    assert len(dispatch.inspect()['intents']) == 2
    record_property('effect_calls', json.dumps([value for value in fixture.effects if value[0] == stage]))
    record_property('effective_prefix', json.dumps(dispatch.inspect()['effective']))


@pytest.mark.parametrize('stage', ['PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'])
@pytest.mark.parametrize('prefix', [0, 1])
def test_real_fallback_diagnostics(boundary_runtime, stage, prefix, tmp_path, monkeypatch):
    fixture = boundary_runtime
    dispatch, prepared = pending_stage(fixture, stage, prefix)
    fixture.clock[0] += 1.5
    request = tmp_path/'timing-request.json'
    request.write_text('{}')
    request.chmod(0o600)
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))
    with execution.native_execution_timing(request):
        result = fixture.executor.dispatch_reserved_native_stage(stage, int(fixture.clock[0]), None,
            prepared_boundary=prepared)
    assert result['phase'] == 'STAGE_APPLIED'
    records = [json.loads(line) for line in next(tmp_path.glob('execution-timing-*.jsonl')).read_text().splitlines()]
    boundaries = [value for value in records if 'prepared_boundary' in value]
    assert boundaries[0]['binding']['index'] == prefix
    assert boundaries[0]['prepared_boundary']['prepared_wall_age'] == 2
    assert boundaries[0]['prepared_boundary']['prepared_age_ns'] == 1_500_000_000
    assert boundaries[0]['prepared_boundary']['prepared_reason'] == ('EXPIRED_OR_FUTURE' if prefix == 0 else 'NOT_FIRST_COMMAND')
    refreshed = [value for value in records if 'readback_refresh' in value and
        value['dispatch_binding']['stage'] == stage]
    assert refreshed[0]['readback_refresh'] == dict(pending=True, requested_indexes=list(range(prefix)),
        accepted_indexes=list(range(prefix)), completed=True)
    states = [value['dispatch_state'] for value in records if 'dispatch_state' in value and
        value['dispatch_binding']['stage'] == stage]
    assert any(value['effective'] == ['APPLIED']*prefix for value in states)
    proofs = [value['resource_freshness'] for value in records if value.get('resource_freshness') is not None]
    assert proofs
    for proof in proofs:
        assert proof['scope'] == 'DIAGNOSTIC_NOT_AUTHORITY'
        assert proof['checked_monotonic_ns'] >= proof['started_monotonic_ns']
        assert proof['checked_wall_ns'] > 0
        assert proof['historical_evaluations'] >= 0
        assert proof['terminal_prefix_evaluations'] >= 0
        for resolution in proof['resolutions']:
            assert resolution['age'] == proof['guard_now'] - resolution['recorded_at']
            assert 0 <= resolution['age'] < 2
            assert len(resolution['resolution_sha256']) == 64
    assert [value for value in fixture.effects if value[0] == stage] == [(stage, command.name) for command in dispatch.commands]


@pytest.mark.parametrize('stage', ['PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'])
@pytest.mark.parametrize('prefix', [0, 1])
def test_reconstructed_pending_keeps_clock_catalog_and_no_replay(boundary_runtime, stage, prefix):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, stage, prefix)
    original = fixture.executor
    context = original.native_context()
    restarted = backend.StageExecutor.from_native_context(original.root, original.candidate.value['operation'])
    assert restarted.native_context() == context
    assert restarted.native.live_inventory._started_monotonic_ns == original.native.live_inventory._started_monotonic_ns
    assert restarted.native.commands(restarted.candidate) == original.native.commands(original.candidate)
    fixture.bind(restarted)
    state = dispatch.inspect()
    with pytest.raises(core.Rejected, match='BOUNDARY_REFRESH_REQUIRES_ACCEPTED_COMMANDS'):
        dispatch.refresh_readbacks([], state)
    assert dispatch.inspect() == state
    for _ in range(2):
        before = dispatch.inspect()
        now, current, _ = restarted.fresh_boundary(stage, int(fixture.clock[0]), None, None)
        contract.check_stage_boundary(stage, restarted.admission, restarted.candidate, restarted.inventory,
            restarted.previous, now, current, command_resources=dispatch.accepted_resources())
        after = dispatch.inspect()
        assert after['intents'] == before['intents'] and after['results'] == before['results']
        if prefix == 0:
            assert after == before and not dispatch.recovery()['substantive_acceptance']
        else:
            assert len(after['resolutions']) == len(before['resolutions'])+prefix
            assert {entry['index'] for entry in after['resolutions']} == set(range(prefix))
    result = restarted.dispatch_reserved_native_stage(stage, int(fixture.clock[0]), None)
    assert result['phase'] == 'STAGE_APPLIED'
    assert [value for value in fixture.effects if value[0] == stage] == [(stage, command.name) for command in dispatch.commands]


def write_foreign_record(root, operation):
    store = backend.ledger.DurableLedger(root)
    with store.locked() as directory:
        store.write(directory, operation+'.foreign.json', dict(independent_writer=True))


@pytest.mark.parametrize('stage', ['PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'])
def test_empty_prefix_does_not_replace_resource_inventory(boundary_runtime, stage):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, stage, 0)
    before = dispatch.inspect()
    effects_before = list(fixture.effects)
    fixture.present.add(next(identity for identity, spec in fixture.catalog.items()
        if spec['stage'] == stage and spec['host'] != 'OWNER'))
    with pytest.raises(core.Rejected, match='FOREIGN_OR_UNKNOWN_RESOURCE'):
        fixture.executor.dispatch_reserved_native_stage(stage, int(fixture.clock[0]), None)
    assert dispatch.inspect() == before
    assert fixture.effects == effects_before
    assert not dispatch.recovery()['substantive_acceptance']


@pytest.mark.parametrize('stage', ['PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'])
@pytest.mark.parametrize('fault', ['missing-result', 'unresolved', 'lost-ack', 'stale-evidence', 'lost-response',
    'skip-index', 'duplicate-index', 'operation', 'admission', 'candidate', 'stage-intent', 'source', 'concurrent-process',
    'partial-fsync', 'write-failure', 'resolution-stale', 'disappeared', 'foreign-resource', 'deadline'])
def test_pending_failure_prevents_next_command(boundary_runtime, monkeypatch, stage, fault, record_property):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, stage, 1)
    before_effects = list(fixture.effects)
    if fault == 'missing-result':
        (dispatch.store.root/dispatch.record_name(0, 'result')).unlink()
    elif fault in ('unresolved', 'lost-ack'):
        (dispatch.store.root/dispatch.resolution_name(0, 0)).unlink()
        fixture.hooks['read'] = lambda command, intent, envelope: None if command.stage == stage else envelope
        if fault == 'lost-ack':
            target = dispatch.store.root/dispatch.record_name(0, 'result')
            value = json.loads(target.read_bytes())
            value.update(outcome='UNKNOWN', response=None, readback=None, response_sha256=None,
                readback_sha256=None, failure=dict(reason='SOURCE_LOST_ACK'))
            target.write_bytes(core.canonical(value))
    elif fault in ('skip-index', 'operation', 'admission', 'candidate', 'stage-intent', 'source'):
        target = dispatch.store.root/dispatch.record_name(0, 'intent')
        value = json.loads(target.read_bytes())
        key = {'skip-index':'index', 'operation':'operation', 'admission':'admission_sha256',
            'candidate':'plan_sha256', 'stage-intent':'stage_intent_sha256', 'source':'acceptance_source_sha256'}[fault]
        value[key] = 1 if fault == 'skip-index' else '0'*64
        target.write_bytes(core.canonical(value))
    elif fault == 'duplicate-index':
        target = dispatch.store.root/dispatch.record_name(1, 'intent')
        target.write_bytes((dispatch.store.root/dispatch.record_name(0, 'intent')).read_bytes())
        target.chmod(0o600)
    elif fault == 'disappeared':
        fixture.present.remove(next(identity for identity in fixture.present if fixture.catalog[identity]['stage'] == stage))
    elif fault == 'foreign-resource':
        fixture.present.add(next(identity for identity in fixture.catalog if identity not in fixture.present and
            fixture.catalog[identity]['host'] != 'OWNER'))
    elif fault in ('partial-fsync', 'write-failure', 'resolution-stale'):
        original_fsync = os.fsync
        original_write = os.fdopen
        def sync(descriptor):
            path = os.readlink('/proc/self/fd/'+str(descriptor))
            if str(dispatch.store.root) in path and path.endswith('.resolution-001.json'):
                if fault == 'resolution-stale':
                    result = original_fsync(descriptor)
                    fixture.clock[0] += 2
                    return result
                raise OSError('SOURCE_INJECTED_FSYNC_FAILURE')
            return original_fsync(descriptor)
        def opened(descriptor, *args, **kwargs):
            path = os.readlink('/proc/self/fd/'+str(descriptor))
            if str(dispatch.store.root) in path and '.resolution-001.json' in path:
                raise OSError('SOURCE_INJECTED_WRITE_FAILURE')
            return original_write(descriptor, *args, **kwargs)
        monkeypatch.setattr(os, 'fdopen' if fault == 'write-failure' else 'fsync',
            opened if fault == 'write-failure' else sync)
    else:
        fired = []
        def read(command, intent, envelope):
            if command.stage != stage or fired:
                return envelope
            fired.append(True)
            if fault == 'lost-response':
                return None
            if fault == 'stale-evidence':
                envelope['observation']['observed_at'] -= 121
                return dispatch.acceptance.envelope(command, intent, envelope['observation'])
            if fault == 'deadline':
                fixture.clock[0] = fixture.executor.admission.value['expires_at']
            if fault == 'concurrent-process':
                process = multiprocessing.get_context('spawn').Process(target=write_foreign_record,
                    args=(dispatch.store.root, dispatch.operation))
                process.start()
                process.join(5)
                assert process.exitcode == 0
            return envelope
        fixture.hooks['read'] = read
    try:
        result = fixture.executor.dispatch_reserved_native_stage(stage, int(fixture.clock[0]), None)
    except (core.Rejected, backend.ledger.LedgerUncertain) as error:
        expected = {'stale-evidence':'NATIVE_BOUNDARY_RESOURCE_UNKNOWN',
            'lost-response':'NATIVE_BOUNDARY_RESOURCE_UNKNOWN', 'concurrent-process':'BOUNDARY_HISTORY_CHANGED',
            'partial-fsync':'UNKNOWN_NO_REPLAY', 'write-failure':'UNKNOWN_NO_REPLAY',
            'resolution-stale':'NATIVE_RESOURCE_READBACK_STALE', 'disappeared':'CONFIRMED_RESOURCE_DISAPPEARED',
            'foreign-resource':'FOREIGN_OR_UNKNOWN_RESOURCE', 'deadline':'STALE_ADMISSION'}
        assert expected.get(fault, 'COMMAND_CHAIN_UNKNOWN_NO_REPLAY') in str(error)
        record_property('refusal', str(error).split(':', 1)[0])
    else:
        assert fault in ('unresolved', 'lost-ack')
        assert result['phase'] == 'RECONCILIATION_REQUIRED'
        assert result['substantive_acceptance'] is False
        record_property('refusal', result['phase'])
    assert fixture.effects == before_effects
    record_property('next_effect_calls', 0)
    assert not (dispatch.store.root/dispatch.record_name(1, 'result')).exists()
    if fault != 'duplicate-index':
        assert not (dispatch.store.root/dispatch.record_name(1, 'intent')).exists()
    if fault in ('partial-fsync', 'write-failure'):
        monkeypatch.setattr(os, 'fsync', original_fsync)
        monkeypatch.setattr(os, 'fdopen', original_write)
        assert dispatch.inspect()['unknown']
        assert dispatch.recovery()['state'] == 'RECONCILIATION_REQUIRED'
