"""Offline native-readback schema tests; no grant installation is performed."""

import base64
import copy
from dataclasses import asdict, replace
import datetime
import json
import multiprocessing
from pathlib import Path
import time
from types import SimpleNamespace

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_adapter as adapter
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_transition_evidence as transition


@pytest.fixture
def grant():
    operation = 'recovery-20261214-170000-01234567'
    paths = dict(owner_unit='fc-owner-' + operation + '.service', expiry_base='fc-route-' + operation,
        grant_expiry_base='fc-test-' + operation, grants_audit='/offline/grants-' + operation,
        audit='/offline/route-' + operation, guard_package='/offline/guard-' + operation,
        sockets={node: '/offline/' + node + '.sock' for node in ('nl1', 'nl2')},
        socket_units={node: 'fc-test-' + node + '.socket' for node in ('nl1', 'nl2')},
        proxy_units={node: 'fc-test-' + node + '.service' for node in ('nl1', 'nl2')})
    generation = dict(operation=operation, paths=paths, components={}, components_sha256='5' * 64,
        ports=dict(nl1=53212, nl2=53196), carriers=dict(load_view='/offline/view',
            roots={role: '/offline/' + role for role in ('root', 'load', 'http')}))
    candidate = contract.FrozenDocument.freeze(dict(operation=operation, generation=generation))
    key = b'offline-non-key-fixture'
    before = b'from="185.251.89.19",restrict,command="test-command" ssh-ed25519 ' + base64.b64encode(key) + b' offline\n'
    path = '/offline/nl/authorized_keys'
    bound = dict(path=path, sha256=core.digest(before), uid=0, gid=0, mode=0o600)
    plan = dict(operation=operation, _sha256='1' * 64, r1=dict(candidate_sha256=candidate.sha256), expires_at=1000,
        paths=paths,
        prestate={node: dict(authorized_keys={path: dict(bound, bytes_b64=base64.b64encode(before).decode())})
                  for node in ('NL1', 'NL2')},
        grant_specs={node: [dict(path=path, fingerprint=core.digest(key), command='test-command')]
                     for node in ('NL1', 'NL2')})
    verifier = acceptance.NativeCommandAcceptance(candidate, plan, 'cleanup-fixture')
    command = primitives.Command('PREPARE_NEW_GENERATION', 'grants-NL1', 'NL1',
        'PINNED_SCOPED_STDIN_PROGRAM', (), (path,), True, '2' * 64, plan['_sha256'])
    intent = dict(operation=operation, recorded_at=100, admission_sha256='3' * 64,
                  stage_intent_sha256='4' * 64, command=asdict(command))
    spec = acceptance.expected_grants(plan, 'NL1')[path]
    audit = plan['paths']['grants_audit']
    grant_intent = dict(operation=operation, plan_sha256=plan['_sha256'], expires_at=1000,
        entries=[dict(bound, index=0, added_sha256=spec['added_sha256'], after_sha256=spec['after_sha256'])])
    base = plan['paths']['grant_expiry_base']
    units = {suffix: dict(Id=base + suffix, LoadState='loaded',
        InvocationID='a' * 32 if suffix == '.timer' else '',
        FragmentPath='/run/systemd/transient/' + base + suffix) for suffix in ('.timer', '.service')}
    units['.timer'].update(ActiveState='active', SubState='waiting', Triggers=base + '.service',
                          TimersCalendar='{ OnCalendar=1970-01-01 00:16:40 UTC ; next_elapse=0 }')
    units['.service'].update(ActiveState='inactive', MainPID='0', ExecStart='path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -I ' +
        audit + '/grant_cleanup.py ' + audit + ' ; ignore_errors=no')
    observed = dict(operation=operation, plan_sha256=plan['_sha256'], node='NL1', observed_at=101,
        boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', monotonic_ns=1000000000, read_only=True,
        audit=dict(directory=True, uid=0, gid=0, mode=0o700, inode=1), intent=grant_intent,
        intent_binding=dict(path=audit + '/grant-intent.json', sha256=contract.sha(grant_intent), uid=0, gid=0, mode=0o600),
        cleanup=dict(path=audit + '/grant_cleanup.py', sha256=verifier.cleanup_sha256, uid=0, gid=0, mode=0o600),
        units=units, unit_files={suffix: dict(
            binding=dict(path=units[suffix]['FragmentPath'], uid=0, gid=0, mode=0o644, sha256='6' * 64),
            metadata=dict(regular=True, nlink=1, inode=4, uid=0, gid=0, mode=0o644))
            for suffix in ('.timer', '.service')}, files={path: dict(current=dict(bound, sha256=spec['after_sha256']),
            metadata=dict(regular=True, nlink=1, inode=3, uid=0, gid=0, mode=0o600), line_hashes=spec['line_hashes'],
            before=dict(path=audit + '/0-before', sha256=bound['sha256'], uid=0, gid=0, mode=0o600),
            after=dict(path=audit + '/0-after', sha256=spec['after_sha256'], uid=0, gid=0, mode=0o600))})
    return verifier, command, intent, verifier.envelope(command, intent, observed)


@pytest.fixture
def offline_stage(grant, tmp_path, monkeypatch):
    original, first_command, _, envelope = grant
    candidate = contract.FrozenDocument.freeze(dict(original.candidate.value, cleanup=dict(preserve={})))
    plan = copy.deepcopy(original.plan)
    plan['r1']['candidate_sha256'] = candidate.sha256
    admission = contract.FrozenDocument.freeze(dict(admitted_at=99, expires_at=220))
    commands = tuple(replace(first_command, target=node, name='grants-' + node) for node in ('NL1', 'NL2'))
    stage = first_command.stage
    root = tmp_path / 'ledger'
    root.mkdir(mode=0o700)
    native = object.__new__(primitives.PinnedPrimitives)
    native.scoped = dict(candidate=candidate)
    monkeypatch.setattr(native, 'commands', lambda selected: {stage: list(commands)})
    controller = backend.StageExecutor(native, candidate, SimpleNamespace(origin='SOURCE_OFFLINE'), {}, admission, root)
    controller.store.reserve_operation_id(plan['operation'], candidate.sha256, admission.sha256)
    catalog = transition.resource_catalog(candidate.value['generation'])
    intent = dict(operation=plan['operation'], plan_sha256=candidate.sha256,
        admission_sha256=admission.sha256, stage=stage, ledger_id=admission.sha256, sequence=21,
        recorded_at=100, preserve_sha256=contract.sha({}), runtime_units={},
        resource_expectations={identity: spec for identity, spec in catalog.items() if spec['stage'] == stage})
    for index, preceding in enumerate(adapter.STAGES[:2]):
        earlier = dict(intent, stage=preceding, sequence=index * 10 + 1, recorded_at=99, resource_expectations={})
        controller.store.persist_intent(earlier)
        terminal = dict(operation=plan['operation'], plan_sha256=candidate.sha256,
            admission_sha256=admission.sha256, stage=preceding, ledger_id=admission.sha256,
            intent=earlier, intent_sha256=contract.sha(earlier), outcome='APPLIED', independent_readback=True,
            effect_sequence=earlier['sequence'] + 1, terminal_sequence=earlier['sequence'] + 2,
            effect_at=99, terminal_at=99, observed_at=99, resources={})
        terminal['terminal_sha256'] = contract.sha(terminal)
        terminal['read_at'] = 99
        controller.store.persist_terminal(terminal)
    controller.store.persist_intent(intent)
    verifier = acceptance.NativeCommandAcceptance(candidate, plan, 'cleanup-fixture', intent)
    monkeypatch.setattr(native, 'command_acceptance', lambda selected: verifier)
    directory = root / '02-dispatch'
    directory.mkdir(mode=0o700)
    dispatch = backend.DurableDispatch(directory, candidate, admission, commands,
        acceptance=verifier, stage_intent=intent)
    clock = [102]
    observation = copy.deepcopy(envelope['observation'])
    def read_command(command, command_intent, *, stage_intent):
        assert stage_intent == intent
        current = copy.deepcopy(observation)
        current.update(node=command.target, observed_at=clock[0] - 1)
        return verifier.envelope(command, command_intent, current)
    monkeypatch.setattr(native, 'read_command', read_command)
    monkeypatch.setattr(backend.time, 'time', lambda: clock[0])
    for index, command in enumerate(commands):
        command_intent = dispatch.begin(index, 100)
        dispatch.finish(command_intent, None, None, dict(reason='OFFLINE_LOST_ACK_FIXTURE'))
        dispatch.resolve(index, read_command(command, command_intent, stage_intent=intent), clock[0])
    def forbidden(*args, **kwargs):
        pytest.fail('OFFLINE_NATIVE_EFFECT_OR_AUTHORIZATION_FORBIDDEN')
    monkeypatch.setattr(controller, 'authorize', forbidden)
    monkeypatch.setattr(native, 'install_successor_grant', forbidden)
    return controller, dispatch, intent, clock, observation


@pytest.mark.parametrize('original_outcome', [None, 'UNKNOWN', 'PARTIAL'])
def test_offline_native_stage_closes_from_both_command_chains_without_replay(offline_stage, original_outcome):
    controller, dispatch, intent, clock, _ = offline_stage
    original = dict(intent, intent_sha256=contract.sha(intent), outcome=original_outcome)
    if original_outcome:
        controller.store.persist_terminal(original)
    command_files = {path: path.read_bytes() for path in dispatch.store.root.glob('*.result.json')}
    result = controller.execute_native_stage(intent['stage'], clock[0], None)
    assert result['phase'] == 'STAGE_APPLIED'
    assert result['terminal']['effect_time_kind'] == 'INDEPENDENT_OBSERVATION_UPPER_BOUND'
    state = controller.store.inspect_operation(intent['operation'])
    assert state['effective_terminals'][-1] == result['terminal']
    assert len(result['terminal']['resources']) == 6
    assert not state['unknown']
    if original_outcome:
        assert state['terminals'][-1] == original
        assert len(state['resolutions']) == 1
    assert all(path.read_bytes() == raw for path, raw in command_files.items())
    before = {path: path.read_bytes() for path in dispatch.store.root.glob('*.json')}
    clock[0] = 400
    repeated = controller.execute_native_stage(intent['stage'], clock[0], None)
    assert repeated['phase'] == 'STAGE_ALREADY_APPLIED'
    assert repeated['terminal'] == result['terminal']
    assert before == {path: path.read_bytes() for path in dispatch.store.root.glob('*.json')}


def test_offline_applied_stage_survives_appended_independent_readback(offline_stage):
    controller, dispatch, intent, clock, _ = offline_stage
    accepted = controller.execute_native_stage(intent['stage'], clock[0], None)
    terminal_files = {path: path.read_bytes() for path in controller.root.glob('*.terminal.json')}
    clock[0] += 1
    for index, command in enumerate(dispatch.commands):
        command_intent = dispatch.inspect()['intents'][index]
        evidence = controller.native.read_command(command, command_intent, stage_intent=intent)
        dispatch.resolve(index, evidence, clock[0])
    repeated = controller.execute_native_stage(intent['stage'], clock[0], None)
    assert repeated['phase'] == 'STAGE_ALREADY_APPLIED'
    assert repeated['terminal'] == accepted['terminal']
    assert terminal_files == {path: path.read_bytes() for path in controller.root.glob('*.terminal.json')}


def test_offline_legacy_terminal_hash_still_selects_its_historical_prefix(offline_stage):
    controller, dispatch, intent, clock, _ = offline_stage
    accepted = controller.execute_native_stage(intent['stage'], clock[0], None)
    historical = dict(accepted['terminal'])
    historical.pop('command_resolution_counts')
    before = dispatch.bound_stage_proof(historical)
    for index, command in enumerate(dispatch.commands):
        command_intent = dispatch.inspect()['intents'][index]
        evidence = controller.native.read_command(command, command_intent, stage_intent=intent)
        dispatch.resolve(index, evidence, clock[0])
    assert dispatch.bound_stage_proof(historical) == before


def test_offline_new_contradiction_blocks_effective_stage_without_erasing_history(offline_stage):
    controller, dispatch, intent, clock, observation = offline_stage
    accepted = controller.execute_native_stage(intent['stage'], clock[0], None)
    clock[0] += 1
    command = dispatch.commands[0]
    command_intent = dispatch.inspect()['intents'][0]
    evidence = controller.native.read_command(command, command_intent, stage_intent=intent)
    evidence['observation']['read_only'] = False
    dispatch.resolve(0, evidence, clock[0])
    assert dispatch.recovery()['substantive_acceptance'] is False
    with pytest.raises(core.Rejected, match='STAGE_COMMANDS_NOT_ACCEPTED'):
        controller.accept_command_stage(dispatch)
    state = controller.store.inspect_operation(intent['operation'])
    assert state['effective_terminals'][-1] == accepted['terminal']
    assert dispatch.bound_stage_proof(accepted['terminal'])['effective'] == ['APPLIED', 'APPLIED']


@pytest.mark.parametrize('change', ['counts', 'hash', 'resources'])
def test_offline_prefix_cannot_substitute_a_different_terminal_proof(offline_stage, change):
    controller, dispatch, intent, clock, _ = offline_stage
    accepted = controller.execute_native_stage(intent['stage'], clock[0], None)
    terminal = copy.deepcopy(accepted['terminal'])
    if change == 'counts':
        terminal['command_resolution_counts'][0] = 1000000
    elif change == 'hash':
        terminal['command_chain_sha256'] = '0' * 64
    else:
        terminal['resources'] = {}
    with pytest.raises(core.Rejected):
        dispatch.bound_stage_proof(terminal)


def test_offline_fresh_resource_lifetime_requires_verified_command_readback(offline_stage):
    controller, dispatch, intent, clock, observation = offline_stage
    accepted = controller.execute_native_stage(intent['stage'], clock[0], None)
    terminal = accepted['terminal']
    observation['audit']['inode'] = 999
    clock[0] += 1
    for index, command in enumerate(dispatch.commands):
        evidence = controller.native.read_command(command, dispatch.inspect()['intents'][index], stage_intent=intent)
        dispatch.resolve(index, evidence, clock[0])
    proof = dispatch.resource_readback(terminal, clock[0])
    resources = dispatch.accepted_resources()
    catalog = transition.resource_catalog(controller.candidate.value['generation'])
    current = dict(resources={}, occupied={category: [] for category in ('ports', 'units', 'sockets', 'directories')},
        journal=controller.store.inspect_operation(intent['operation'])['effective_terminals'])
    for identity, spec in catalog.items():
        current['resources'][identity] = dict(present=identity in resources, observed_at=clock[0])
        if identity in resources:
            current['resources'][identity].update(facts=resources[identity], operation=intent['operation'],
                plan_sha256=controller.candidate.sha256, terminal_sha256=terminal['terminal_sha256'],
                intent_sha256=terminal['intent_sha256'])
            current['occupied'][spec['category']].append(spec['name'])
    current['occupied'] = {key: sorted(set(value)) for key, value in current['occupied'].items()}
    with pytest.raises(core.Rejected, match='OWN_RESOURCE_PROOF_MISMATCH'):
        transition.verify_resources(controller.candidate, controller.admission, 'STAGE_NEW_ROUTE', current,
                                    current['journal'], clock[0])
    current['native_resource_readbacks'] = {intent['stage']: proof}
    result = transition.verify_resources(controller.candidate, controller.admission, 'STAGE_NEW_ROUTE', current,
                                         current['journal'], clock[0])
    assert set(result.values()) == {'ABSENT', 'VERIFIED_OWN_STAGED'}
    assert controller.execute_native_stage(intent['stage'], clock[0], None)['terminal'] == terminal
    current['native_resource_readbacks'][intent['stage']] = json.loads(proof.raw)
    with pytest.raises(core.Rejected, match='OWN_RESOURCE_PROOF_MISMATCH'):
        transition.verify_resources(controller.candidate, controller.admission, 'STAGE_NEW_ROUTE', current,
                                    current['journal'], clock[0])
    with pytest.raises(core.Rejected, match='NATIVE_RESOURCE_READBACK_STALE'):
        dispatch.resource_readback(terminal, clock[0] + 2)


@pytest.mark.parametrize('batched', [False, True])
def test_boundary_refresh_second_rollover_with_real_ledger(offline_stage, monkeypatch, batched):
    controller, dispatch, intent, clock, _ = offline_stage
    terminal = controller.execute_native_stage(intent['stage'], clock[0], None)['terminal']
    state = dispatch.inspect()
    readings = [(index, controller.native.read_command(command, state['intents'][index], stage_intent=intent))
                for index, command in enumerate(dispatch.commands)]
    clock[0] = 110.9
    inspections = []
    original = dispatch.inspect_locked
    def inspect(directory):
        inspections.append(clock[0])
        result = original(directory)
        clock[0] += .4
        return result
    monkeypatch.setattr(dispatch, 'inspect_locked', inspect)
    if batched:
        records = dispatch.refresh_readbacks(readings, state)
        assert all(record['evaluation']['outcome'] == 'APPLIED' for record in records)
        assert len(inspections) == 2
        proof = dispatch.resource_readback(terminal, int(clock[0]))
        assert json.loads(proof.raw)['resources'] == terminal['resources']
    else:
        for index, evidence in readings:
            assert dispatch.resolve(index, evidence, int(clock[0]))['evaluation']['outcome'] == 'APPLIED'
        assert len(inspections) == 4
        with pytest.raises(core.Rejected, match='NATIVE_RESOURCE_READBACK_STALE'):
            dispatch.resource_readback(terminal, int(clock[0]))
    assert len(list(dispatch.store.root.glob('*.result.json'))) == 2


@pytest.mark.parametrize('change', ['old', 'missing', 'identity', 'ledger', 'during_acceptance', 'delay'])
def test_boundary_refresh_rejects_stale_lost_changed_and_delayed(offline_stage, monkeypatch, change):
    controller, dispatch, intent, clock, _ = offline_stage
    terminal = controller.execute_native_stage(intent['stage'], clock[0], None)['terminal']
    state = dispatch.inspect()
    readings = [(index, controller.native.read_command(command, state['intents'][index], stage_intent=intent))
                for index, command in enumerate(dispatch.commands)]
    if change == 'old':
        clock[0] += 121
    elif change == 'missing':
        readings[0] = (0, None)
    elif change == 'identity':
        readings[0][1]['observation']['units']['.timer']['InvocationID'] = ''
    elif change == 'ledger':
        dispatch.resolve(*readings[0], clock[0])
    elif change == 'during_acceptance':
        original = dispatch.evaluate
        def evaluate(index, command_intent, evidence, now, **kwargs):
            result = original(index, command_intent, evidence, now, **kwargs)
            if not kwargs.get('historical') and index == 0:
                monkeypatch.setattr(dispatch, 'evaluate', original)
                dispatch.resolve_locked(index, evidence, now)
            return result
        monkeypatch.setattr(dispatch, 'evaluate', evaluate)
    if change in ('ledger', 'during_acceptance'):
        with pytest.raises(core.Rejected, match='RESOLUTION_CONCURRENT_CHANGE'):
            dispatch.refresh_readbacks(readings, state)
    else:
        records = dispatch.refresh_readbacks(readings, state)
        if change == 'delay':
            clock[0] += 2
            with pytest.raises(core.Rejected, match='NATIVE_RESOURCE_READBACK_STALE'):
                dispatch.resource_readback(terminal, clock[0])
        else:
            assert records[0]['evaluation']['outcome'] == 'UNKNOWN'
            assert not dispatch.recovery()['substantive_acceptance']
    assert len(list(dispatch.store.root.glob('*.result.json'))) == 2


@pytest.mark.parametrize('fault', ['none', 'legacy', 'missing', 'no_batch', 'short', 'identity', 'ledger', 'process_ledger', 'delay'])
def test_source_collect_boundary_uses_real_grant_resolutions(offline_stage, monkeypatch, fault):
    controller, dispatch, intent, clock, _ = offline_stage
    terminal = controller.execute_native_stage(intent['stage'], clock[0], None)['terminal']
    journal = controller.store.inspect_operation(intent['operation'])['effective_terminals']
    parent = dict(owner={}, route={}, grants={}, RU=dict(files={},units={},occupied={
        category: [] for category in ('ports','units','sockets','directories')}), NL_inventory={})
    for node in ('NL1','NL2'):
        parent['NL_inventory'][node] = dict(occupied={category: [] for category in ('ports','units','sockets','directories')})
    controller.previous.descriptor = contract.FrozenDocument.freeze({'operation':'source-fixture-predecessor'})
    for name in ('tools','predecessor_root','login_source'):
        monkeypatch.setattr(controller.native, name, None, raising=False)
    monkeypatch.setattr(controller.native, 'verify_sources', lambda: None)
    monkeypatch.setattr(controller.native, 'commands', lambda selected: {
        **{stage: [] for stage in adapter.STAGES[:2]}, intent['stage']: list(dispatch.commands)})
    def fixture_dispatch(root, *args, **kwargs):
        if Path(root).name == '02-dispatch':
            return dispatch
        assert Path(root).name in ('00-dispatch','01-dispatch')
        return SimpleNamespace(inspect=lambda: dict(unknown=[],effective=[]), bound_stage_proof=lambda value: journal.index(value))
    monkeypatch.setattr(backend, 'DurableDispatch', fixture_dispatch)
    def baseline_journal(actual, *args):
        assert actual == journal
    monkeypatch.setattr(transition, 'verify_journal', baseline_journal)
    monkeypatch.setattr(primitives.preflight, 'observe_boundary', lambda *args, **kwargs: parent)
    monkeypatch.setattr(primitives.preflight, 'unit_state', lambda name: {'LoadState':'not-found'})
    original_inspect = dispatch.inspect_locked
    counting = [False]
    def inspect(directory):
        state = original_inspect(directory)
        if counting[0]:
            clock[0] += .4
        return state
    monkeypatch.setattr(dispatch, 'inspect_locked', inspect)
    def read_batch(requests):
        assert len(requests) == 2
        early = controller.native.read_command(requests[0]['command'], requests[0]['intent'], stage_intent=intent)
        clock[0] = 110
        late = controller.native.read_command(requests[1]['command'], requests[1]['intent'], stage_intent=intent)
        if fault == 'ledger':
            dispatch.resolve(0, early, clock[0])
        if fault == 'process_ledger':
            worker = multiprocessing.get_context('fork').Process(target=dispatch.resolve, args=(0, early, clock[0]))
            worker.start()
            try:
                worker.join(5)
                assert worker.exitcode == 0
            finally:
                if worker.is_alive():
                    worker.terminate()
                    worker.join(5)
        if fault == 'identity':
            late['observation']['files']['/offline/nl/authorized_keys']['current']['sha256'] = '0'*64
        clock[0] = 110.9
        counting[0] = True
        if fault == 'missing':
            return [early, None]
        if fault == 'no_batch':
            return None
        if fault == 'short':
            return [early]
        return [early, late]
    monkeypatch.setattr(controller.native, 'read_command_batch', read_batch)
    if fault == 'legacy':
        monkeypatch.setattr(dispatch, 'refresh_readbacks', lambda readings, expected, **kwargs: [
            dispatch.resolve(index, evidence, int(clock[0])) for index, evidence in readings])
    if fault == 'delay':
        original_refresh = dispatch.refresh_readbacks
        def delayed(*args, **kwargs):
            records = original_refresh(*args, **kwargs)
            if not kwargs.get('reserved'):
                clock[0] += 2
            return records
        monkeypatch.setattr(dispatch, 'refresh_readbacks', delayed)
    reason = {'legacy':'NATIVE_RESOURCE_READBACK_STALE','missing':'NATIVE_BOUNDARY_RESOURCE_UNKNOWN',
        'short':'NATIVE_BOUNDARY_READBACK_COUNT','no_batch':'NATIVE_BOUNDARY_READBACK_COUNT',
        'identity':'NATIVE_BOUNDARY_RESOURCE_UNKNOWN',
        'ledger':'RESOLUTION_CONCURRENT_CHANGE','process_ledger':'RESOLUTION_CONCURRENT_CHANGE',
        'delay':'NATIVE_RESOURCE_READBACK_STALE'}
    if fault == 'none':
        result = controller.collect_boundary('STAGE_NEW_ROUTE')
        assert json.loads(result['native_resource_readbacks'][intent['stage']].raw)['resources'] == terminal['resources']
    else:
        with pytest.raises(core.Rejected, match=reason[fault]):
            controller.collect_boundary('STAGE_NEW_ROUTE')
    assert len(controller.store.inspect_operation(intent['operation'])['intents']) == 3
    assert len(list(dispatch.store.root.glob('*.result.json'))) == 2


@pytest.mark.parametrize('batched', [False, True])
def test_boundary_refresh_measures_history_work_without_skipping_fsync(offline_stage, monkeypatch, batched, record_property):
    controller, dispatch, intent, clock, _ = offline_stage
    terminal = controller.execute_native_stage(intent['stage'], clock[0], None)['terminal']
    for unused in range(5):
        state = dispatch.inspect()
        for index, command in enumerate(dispatch.commands):
            evidence = controller.native.read_command(command, state['intents'][index], stage_intent=intent)
            dispatch.resolve(index, evidence, clock[0])
    state = dispatch.inspect()
    readings = [(index, controller.native.read_command(command, state['intents'][index], stage_intent=intent))
                for index, command in enumerate(dispatch.commands)]
    counts = dict(inspect=0, historical=0, live=0, fsync=0)
    original_inspect, original_evaluate, original_fsync = dispatch.inspect_locked, dispatch.evaluate, backend.os.fsync
    def inspect(directory):
        counts['inspect'] += 1
        return original_inspect(directory)
    def evaluate(*args, **kwargs):
        counts['historical' if kwargs.get('historical') else 'live'] += 1
        return original_evaluate(*args, **kwargs)
    def fsync(descriptor):
        counts['fsync'] += 1
        return original_fsync(descriptor)
    monkeypatch.setattr(dispatch, 'inspect_locked', inspect)
    monkeypatch.setattr(dispatch, 'evaluate', evaluate)
    monkeypatch.setattr(backend.os, 'fsync', fsync)
    started = time.monotonic_ns()
    if batched:
        dispatch.refresh_readbacks(readings, state)
    else:
        for index, evidence in readings:
            dispatch.resolve(index, evidence, clock[0])
    finished = time.monotonic_ns()
    assert counts['live'] == 2 and counts['fsync'] == 10
    assert counts['inspect'] == (2 if batched else 4)
    assert counts['historical'] == (2*len(state['resolutions']) if batched else 4*len(state['resolutions'])+2)
    record_property('source_fixture_local_resolution_ns', finished-started)
    record_property('counts', json.dumps(counts))
    assert json.loads(dispatch.resource_readback(terminal, clock[0]).raw)['resources'] == terminal['resources']


def test_boundary_refresh_partial_fsync_remains_unknown_no_replay(offline_stage, monkeypatch):
    controller, dispatch, intent, clock, _ = offline_stage
    controller.execute_native_stage(intent['stage'], clock[0], None)
    state = dispatch.inspect()
    readings = [(index, controller.native.read_command(command, state['intents'][index], stage_intent=intent))
                for index, command in enumerate(dispatch.commands)]
    original = backend.os.fsync
    calls = [0]
    def fail_second_record(descriptor):
        calls[0] += 1
        if calls[0] == 6:
            raise OSError('SOURCE_FIXTURE_SECOND_RESOLUTION_FLUSH')
        return original(descriptor)
    monkeypatch.setattr(backend.os, 'fsync', fail_second_record)
    with pytest.raises(backend.ledger.LedgerUncertain, match='UNKNOWN_NO_REPLAY'):
        dispatch.refresh_readbacks(readings, state)
    assert dispatch.inspect()['unknown']
    assert not dispatch.recovery()['substantive_acceptance']
    with pytest.raises(core.Rejected):
        dispatch.begin(0, clock[0])
    assert len(list(dispatch.store.root.glob('*.result.json'))) == 2


@pytest.mark.parametrize('changed', ['fresh-conflict', 'late-terminal', 'missing-resource', 'wrong-command-proof'])
def test_offline_stage_cannot_promote_old_acceptance_without_exact_fresh_proof(offline_stage, changed):
    controller, dispatch, intent, clock, observation = offline_stage
    original = dict(intent, intent_sha256=contract.sha(intent), outcome='UNKNOWN')
    controller.store.persist_terminal(original)
    if changed == 'fresh-conflict':
        observation['units']['.timer']['ActiveState'] = 'inactive'
    elif changed == 'late-terminal':
        clock[0] = 220
        observation['unit_files']['.service']['metadata']['inode'] += 1
    elif changed == 'missing-resource':
        del observation['unit_files']['.service']
    else:
        dispatch.commands = tuple(replace(command, source_sha256='0' * 64) for command in dispatch.commands)
    with pytest.raises(core.Rejected):
        controller.accept_command_stage(dispatch)
    state = controller.store.inspect_operation(intent['operation'])
    assert state['terminals'] == state['effective_terminals']
    assert state['terminals'][-1] == original
    assert state['resolutions'] == []


def test_late_missing_stage_terminal_uses_prior_unchanged_acceptance_not_new_deadline(offline_stage):
    controller, dispatch, intent, clock, _ = offline_stage
    clock[0] = 400
    result = controller.execute_native_stage(intent['stage'], clock[0], None)
    assert result['phase'] == 'STAGE_APPLIED'
    assert result['terminal']['effect_at'] == 102
    assert result['terminal']['terminal_at'] == 400
    assert controller.admission.value['expires_at'] == 220
    assert dispatch.effect_upper_bounds() == {0: 102, 1: 102}


def test_unknown_between_readbacks_cannot_reuse_old_effect_time(offline_stage):
    controller, dispatch, intent, clock, _ = offline_stage
    dispatch.resolve(0, dict(readback_error='OFFLINE_TEMPORARY_UNKNOWN'), 103)
    clock[0] = 400
    with pytest.raises(core.Rejected, match='EFFECT_AFTER_ADMISSION'):
        controller.execute_native_stage(intent['stage'], clock[0], None)
    assert dispatch.effect_upper_bounds() == {0: 400, 1: 102}
    assert len(controller.store.inspect_operation(intent['operation'])['terminals']) == 2


@pytest.mark.parametrize('forged', [False, True])
def test_stage_resolution_api_uses_observed_snapshot_not_proposed_acceptance(offline_stage, forged):
    controller, dispatch, intent, clock, _ = offline_stage
    original = dict(intent, intent_sha256=contract.sha(intent), outcome='UNKNOWN')
    controller.store.persist_terminal(original)
    journal = controller.store.inspect_operation(intent['operation'])['effective_terminals']
    if forged:
        with pytest.raises(core.Rejected, match='STAGE_RESOLUTION_SNAPSHOT_REQUIRED'):
            controller.resolve_stage_terminal(dict(original, outcome='APPLIED'), journal, clock[0], dispatch)
        assert controller.store.inspect_operation(intent['operation'])['effective_terminals'][-1] == original
    else:
        state = controller.resolve_stage_terminal(original, journal, clock[0], dispatch)
        assert state['terminals'][-1] == original
        assert state['effective_terminals'][-1]['outcome'] == 'APPLIED'
        assert len(state['resolutions']) == 1


def test_complete_readback_requires_actual_grants_and_cleanup_not_ack(grant):
    verifier, command, intent, evidence = grant
    result = verifier.verify(command, intent, evidence, 101)
    assert result['target'] == 'NL1'
    assert 'ack' not in evidence and 'result' not in evidence['observation']
    assert result['grants']
    assert len(result['resources']) == 3
    assert 'MainPID' not in evidence['observation']['units']['.timer']


@pytest.mark.parametrize('remote_at', [99, 102])
def test_remote_grant_clock_is_not_local_causal_read_interval(grant, remote_at):
    verifier, command, intent, evidence = grant
    observed = evidence['observation']
    observed['observed_at'] = remote_at
    reading = dict(node='NL1', response_sha256=core.digest(core.canonical(observed)),
        started_at=100, finished_at=101, started_elapsed_ns=1000, finished_elapsed_ns=2000,
        started_monotonic_ns=time.monotonic_ns() - 3000000,
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    evidence = verifier.envelope(command, intent, observed, authenticated_read=reading)
    assert verifier.verify(command, intent, evidence, 101)['observed_at'] == remote_at
    assert evidence['observation']['observed_at'] == remote_at


def test_native_remote_reader_keeps_original_bytes_and_measures_local_receipt(grant, tmp_path, monkeypatch):
    from types import SimpleNamespace
    verifier, command, intent, evidence = grant
    observed = copy.deepcopy(evidence['observation'])
    observed['observed_at'] = 102
    calls = []
    def remote_json(plan, node, program, payload, **keywords):
        calls.append((plan, node, program, payload, keywords))
        return observed
    native = object.__new__(primitives.PinnedPrimitives)
    native.scoped = dict(candidate=verifier.candidate)
    native.successor_root = tmp_path
    monkeypatch.setattr(native, 'verify_sources', lambda: None)
    composition = dict(plan=verifier.plan, route=SimpleNamespace(remote_json=remote_json))
    monkeypatch.setattr(native, 'scoped_composition', lambda: composition)
    monkeypatch.setattr(native, '_commands', lambda candidate, current: {command.stage: [command]})
    monkeypatch.setattr(native, '_command_acceptance', lambda stage, current, catalog: verifier)
    before = int(time.time())
    result = native.read_command(command, intent)
    reading = result['authenticated_read']
    assert result['observation'] is observed and observed['observed_at'] == 102
    assert reading['node'] == 'NL1' and reading['response_sha256'] == core.digest(core.canonical(observed))
    assert before <= reading['started_at'] <= reading['finished_at'] <= int(time.time())
    assert 0 <= reading['started_elapsed_ns'] <= reading['finished_elapsed_ns']
    assert calls == [(verifier.plan, 'NL1', acceptance.GRANTS_READBACK,
        dict(plan=verifier.plan, node='NL1'), dict(timeout=30, evidence_dir=tmp_path / 'evidence'))]


@pytest.mark.parametrize('changed', ['node', 'hash', 'boot', 'before-intent', 'future', 'stale',
    'monotonic-reversed', 'monotonic-future', 'monotonic-stale', 'boolean'])
def test_remote_grant_interval_cannot_replace_authentication_or_extend_freshness(grant, changed):
    verifier, command, intent, evidence = grant
    observed = evidence['observation']
    reading = dict(node='NL1', response_sha256=core.digest(core.canonical(observed)),
        started_at=100, finished_at=101, started_elapsed_ns=1000, finished_elapsed_ns=2000,
        started_monotonic_ns=time.monotonic_ns() - 3000000,
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    now = 101
    if changed == 'node': reading['node'] = 'NL2'
    elif changed == 'hash': reading['response_sha256'] = '0' * 64
    elif changed == 'boot': reading['boot_id'] = 'foreign'
    elif changed == 'before-intent': reading['started_at'] = 99
    elif changed == 'future': reading['finished_at'] = 102
    elif changed == 'stale': now = 221
    elif changed == 'monotonic-reversed': reading['started_elapsed_ns'] = 2001
    elif changed == 'monotonic-future': reading['started_monotonic_ns'] = time.monotonic_ns() + 1000000000
    elif changed == 'monotonic-stale': reading['started_monotonic_ns'] -= 120000000000
    else: reading['started_at'] = True
    evidence = verifier.envelope(command, intent, observed, authenticated_read=reading)
    with pytest.raises(core.Rejected, match='COMMAND_AUTHENTICATED_READ'):
        verifier.verify(command, intent, evidence, now)


@pytest.mark.parametrize('change', ['operation', 'candidate', 'plan', 'admission', 'stage', 'command',
    'target', 'source', 'intent', 'clock', 'future', 'boot', 'node', 'grant', 'duplicate', 'old',
    'metadata', 'saved-before', 'intent-file', 'cleanup-source', 'timer', 'calendar', 'trigger',
    'unit-owner', 'exec', 'partial', 'verdict-only', 'bool-uid', 'bool-index', 'unit-file', 'unit-process'])
def test_incomplete_foreign_or_conflicting_readback_is_not_applied(grant, change):
    verifier, command, intent, evidence = grant
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    path = next(iter(observed['files']))
    keys = dict(operation='operation', candidate='candidate_sha256', plan='native_plan_sha256',
        admission='admission_sha256', stage='stage', command='command_sha256', target='target',
        source='source_sha256', intent='intent_sha256')
    if change in keys: evidence[keys[change]] = 'foreign'
    elif change == 'clock': observed['observed_at'] = 99
    elif change == 'future': observed['observed_at'] = 102
    elif change == 'boot': observed['boot_id'] = ''
    elif change == 'node': observed['node'] = 'NL2'
    elif change == 'grant': observed['files'][path]['current']['sha256'] = 'f' * 64
    elif change == 'duplicate': observed['files'][path]['line_hashes'].append(observed['files'][path]['line_hashes'][-1])
    elif change == 'old': observed['files'][path]['line_hashes'].pop(0)
    elif change == 'metadata': observed['files'][path]['metadata']['nlink'] = 2
    elif change == 'saved-before': observed['files'][path]['before']['sha256'] = 'f' * 64
    elif change == 'intent-file': observed['intent_binding']['sha256'] = 'f' * 64
    elif change == 'cleanup-source': observed['cleanup']['sha256'] = 'f' * 64
    elif change == 'timer': observed['units']['.timer']['ActiveState'] = 'inactive'
    elif change == 'calendar': observed['units']['.timer']['TimersCalendar'] = '{ OnCalendar=daily ; }'
    elif change == 'trigger': observed['units']['.timer']['Triggers'] = 'foreign.service'
    elif change == 'unit-owner': observed['units']['.service']['FragmentPath'] = '/etc/systemd/system/foreign.service'
    elif change == 'exec': observed['units']['.service']['ExecStart'] += ' foreign'
    elif change == 'partial': observed['files'] = {}
    elif change == 'verdict-only': evidence = {'ack': True, 'exit': 0, 'result': 'APPLIED'}
    elif change == 'bool-uid': observed['audit']['uid'] = False
    elif change == 'bool-index': observed['intent']['entries'][0]['index'] = False
    elif change == 'unit-file': observed['unit_files']['.timer']['binding']['path'] += '.foreign'
    elif change == 'unit-process': observed['units']['.service']['MainPID'] = '12'
    with pytest.raises((core.Rejected, KeyError, TypeError)):
        verifier.verify(command, intent, evidence, 101)


def test_different_native_plan_command_cannot_reuse_readback(grant):
    verifier, command, intent, evidence = grant
    changed = replace(command, native_plan_sha256='f' * 64)
    with pytest.raises(core.Rejected, match='NATIVE_PLAN_CHANGED'):
        verifier.verify(changed, intent, evidence, 101)


def test_switch_semantics_never_infer_pass_from_grant_evidence(grant):
    verifier, command, intent, evidence = grant
    command = replace(command, stage='SWITCH_CONSUMERS')
    intent = dict(intent, command=asdict(command))
    evidence = verifier.envelope(command, intent, evidence['observation'])
    with pytest.raises(core.Rejected, match='SWITCH_EXECUTION_CONTEXT_REQUIRED'):
        verifier.verify(command, intent, evidence, 101)
