"""Real executor/ledger/semantics; external transport and admission use SOURCE fixtures."""

from collections import Counter
from contextlib import contextmanager
import importlib.util
import json
import multiprocessing
import os
from pathlib import Path
import sys
import time

import pytest

from scripts import owner_week_production_backend as backend
from scripts import owner_week_successor as core
from test_owner_week_pending_boundary import boundary_runtime, pending_stage
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package
from test_owner_week_initial_acceptance import initial, live
from test_owner_week_route_acceptance import prepared_route, forwarded_route, route_observation


@contextmanager
def measured(fixture, delay=0):
    counts = Counter()
    previous = sys.getprofile()
    started = time.perf_counter_ns()

    def profile(frame, event, argument):
        name = frame.f_code.co_name
        if event == 'call':
            if name in ('inspect', 'inspect_locked', '_bound_stage_proof_from_state',
                        'read', 'canonical', 'sha', 'digest', '_checked_history'):
                counts[name] += 1
            if name == 'evaluate':
                historical = frame.f_locals.get('historical', False)
                counts['historical' if historical else 'new_evidence'] += 1
                if historical:
                    fixture.clock[0] += delay
        if event == 'c_call' and argument is os.fsync:
            counts['fsync'] += 1
        if event == 'c_call' and getattr(argument, '__name__', '') == 'read':
            counts['file_read_calls'] += 1
        if event == 'return' and name == '_bound_stage_proof_from_state' and 'chains' in frame.f_locals:
            counts['terminal_prefix_evaluations'] += 1

    try:
        sys.setprofile(profile)
        yield counts
    finally:
        sys.setprofile(previous)
        counts['elapsed_ns'] = time.perf_counter_ns() - started


def deepen(fixture, dispatch, count):
    for _ in range(count):
        state = dispatch.inspect()
        readings = [(index, fixture.executor.native.read_command(command, state['intents'][index],
                    stage_intent=dispatch.stage_intent)) for index, command in enumerate(dispatch.commands)
                    if index < len(state['intents'])]
        dispatch.refresh_readbacks(readings, state, pending=True)


@pytest.mark.parametrize('prefix', [0, 1, 2])
@pytest.mark.parametrize('depth', [7, 14])
@pytest.mark.parametrize('delay', [0, .08])
def test_completed_history_and_actual_next_command(boundary_runtime, prefix, depth, delay, record_property):
    fixture = boundary_runtime
    executor = fixture.executor
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', prefix)
    state = executor.store.inspect_operation(executor.candidate.value['operation'])
    intent = state['intents'][2]
    completed = backend.DurableDispatch(executor.root/'02-dispatch', executor.candidate, executor.admission,
        executor.native.commands(executor.candidate)['PREPARE_NEW_GENERATION'],
        acceptance=executor.native.command_acceptance(intent), stage_intent=intent)
    deepen(fixture, completed, depth)
    deepen(fixture, dispatch, depth)
    before = len(completed.inspect()['resolutions']) + len(dispatch.inspect()['resolutions'])
    fixture.clock[0] = int(fixture.clock[0]) + .25
    effects = list(fixture.effects)
    baseline = os.environ.get('FC_HISTORY_BASELINE') == '1ad71cc6' and delay > 0 and prefix < 2
    with measured(fixture, delay=delay) as counts:
        if baseline:
            with pytest.raises(core.Rejected, match='NATIVE_RESOURCE_READBACK_STALE'):
                executor.dispatch_reserved_native_stage('STAGE_NEW_ROUTE', int(fixture.clock[0]), None)
        else:
            result = executor.dispatch_reserved_native_stage('STAGE_NEW_ROUTE', int(fixture.clock[0]), None)
            assert result['phase'] == 'STAGE_APPLIED'
    if baseline:
        assert fixture.effects == effects
        assert len(dispatch.inspect()['intents']) == prefix
    else:
        assert dispatch.inspect()['effective'] == ['APPLIED', 'APPLIED']
        assert len(fixture.effects) == len(set(fixture.effects))
        assert len([value for value in fixture.effects if value[0] == 'STAGE_NEW_ROUTE']) == 2
    record_property('history_resolutions_before', before)
    record_property('counts', json.dumps(counts, sort_keys=True))
    record_property('effect_calls', json.dumps(fixture.effects))


@pytest.mark.parametrize('fault', ['same-size', 'other-process', 'replace', 'delete', 'append',
                                  'catalog', 'admission', 'source', 'terminal', 'sequence'])
def test_boundary_history_mutation_blocks_next_effect(boundary_runtime, fault):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 1)
    effects = list(fixture.effects)
    executor = fixture.executor

    def change(command, intent, evidence):
        if command.stage != 'STAGE_NEW_ROUTE':
            return evidence
        paths = sorted(dispatch.store.root.glob('*.resolution-*.json'))
        path = paths[0]
        if fault == 'same-size':
            raw = path.read_bytes()
            assert b'APPLIED' in raw
            path.write_bytes(raw.replace(b'APPLIED', b'UNKNOWN', 1))
        elif fault == 'other-process':
            process = multiprocessing.get_context('spawn').Process(target=replace_old_record, args=(str(path),))
            process.start()
            process.join(5)
            assert process.exitcode == 0
        elif fault == 'replace':
            raw = path.read_bytes()
            path.unlink()
            path.write_bytes(raw)
            path.chmod(0o600)
        elif fault == 'delete':
            path.unlink()
        elif fault == 'append':
            extra = dispatch.store.root/'unexpected.json'
            extra.write_text('{}')
            extra.chmod(0o600)
        elif fault == 'sequence':
            value = json.loads(path.read_bytes())
            value['resolution_sequence'] = 999
            extra = dispatch.store.root/dispatch.resolution_name(0, 999)
            extra.write_bytes(core.canonical(value))
            extra.chmod(0o600)
        elif fault == 'catalog':
            dispatch.command_sha256 = 'f'*64
        elif fault == 'admission':
            dispatch.stage_intent['admission_sha256'] = 'f'*64
        elif fault == 'source':
            dispatch.acceptance.source_sha256 = 'f'*64
        else:
            terminal = next(executor.root.glob('*.02.terminal.json'))
            value = json.loads(terminal.read_bytes())
            value['command_chain_sha256'] = 'f'*64
            terminal.write_bytes(core.canonical(value))
        return evidence

    fixture.hooks['read'] = change
    reason = 'NATIVE_BOUNDARY_STAGE_CHAIN_CHANGED' if fault == 'terminal' else 'BOUNDARY_HISTORY_CHANGED'
    with dispatch.executing(), pytest.raises(core.Rejected, match=reason):
        executor.collect_boundary('STAGE_NEW_ROUTE', pending_dispatch=dispatch)
    assert fixture.effects == effects
    assert not (dispatch.store.root/dispatch.record_name(1, 'intent')).exists()
    assert dispatch._boundary_history is None


@pytest.mark.parametrize('historical', [False, True])
def test_unknown_records_use_complete_verification_not_interval_only(boundary_runtime, historical):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 1)
    before = list(fixture.effects)
    unknown = dict(readback_error='SOURCE_MISSING_READBACK')
    now = int(fixture.clock[0])
    if historical:
        assert dispatch.resolve(0, unknown, now)['evaluation']['outcome'] == 'UNKNOWN'
        reading = fixture.executor.native.read_command(dispatch.commands[0], dispatch.inspect()['intents'][0],
            stage_intent=dispatch.stage_intent)
        assert dispatch.resolve(0, reading, now)['evaluation']['outcome'] == 'APPLIED'
    with dispatch.executing(), dispatch.verified_boundary_history():
        if historical:
            assert dispatch._boundary_history is None
            state = dispatch.inspect()
            assert state['effective'] == ['APPLIED']
            assert any(record['evaluation']['outcome'] == 'UNKNOWN' for record in state['resolutions'])
        else:
            assert dispatch._boundary_history is not None
            history = dispatch._boundary_history
            assert dispatch.resolve_locked(0, unknown, now)['evaluation']['outcome'] == 'UNKNOWN'
            assert dispatch._boundary_history is None and history['active'] is False
            assert dispatch.inspect()['effective'] == ['UNKNOWN']
            assert dispatch.recovery()['state'] == 'RECONCILIATION_REQUIRED'
    assert fixture.effects == before
    assert not (dispatch.store.root/dispatch.record_name(1, 'intent')).exists()
    assert dispatch._boundary_history is None


@pytest.mark.parametrize('fault', ['missing', 'short', 'contradictory'])
def test_verified_history_does_not_accept_bad_new_evidence(boundary_runtime, fault):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 1)
    before = list(fixture.effects)

    def observe(command, intent, evidence):
        if command.stage != 'STAGE_NEW_ROUTE':
            return evidence
        if fault == 'missing':
            return None
        if fault == 'short':
            return {}
        evidence['observation']['operation'] = 'another-operation'
        return evidence

    fixture.hooks['read'] = observe
    with pytest.raises(core.Rejected, match='NATIVE_BOUNDARY_RESOURCE_UNKNOWN'):
        fixture.executor.dispatch_reserved_native_stage('STAGE_NEW_ROUTE', int(fixture.clock[0]), None)
    assert fixture.effects == before
    assert not (dispatch.store.root/dispatch.record_name(1, 'intent')).exists()
    assert dispatch.recovery()['state'] == 'RECONCILIATION_REQUIRED'


def test_history_scope_repeated_inspect_and_reconstruction(boundary_runtime):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 1)
    with measured(fixture) as counts:
        with dispatch.verified_boundary_history():
            state = dispatch.inspect()
            initial_count = counts['historical']
            assert initial_count == len(state['resolutions'])
            assert dispatch.inspect() == state
            assert dispatch.accepted_resources()
            assert counts['historical'] == initial_count
        assert dispatch._boundary_history is None
        assert dispatch.inspect() == state
        assert counts['historical'] == initial_count * 2
    rebuilt = backend.DurableDispatch(dispatch.store.root, dispatch.candidate, dispatch.admission,
        dispatch.commands, acceptance=dispatch.acceptance, stage_intent=dispatch.stage_intent)
    with measured(fixture) as counts:
        assert rebuilt.inspect() == state
        assert counts['historical'] == len(state['resolutions'])
    assert len(fixture.effects) == len(set(fixture.effects))


@pytest.mark.parametrize('depth', [3, 8])
@pytest.mark.parametrize('delay', [0, .08])
def test_retained_shape_completed_boundary(boundary_runtime, depth, delay, record_property):
    fixture = boundary_runtime
    executor = fixture.executor
    route, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 2)
    assert executor.accept_command_stage(route)['phase'] == 'STAGE_APPLIED'
    assert executor.execute_native_stage('VERIFY_NEW_ROUTE', int(fixture.clock[0]), None)['phase'] == 'STAGE_APPLIED'
    initial = executor.store.inspect_operation(executor.candidate.value['operation'])
    assert [entry['stage'] for entry in initial['effective_terminals']] == list(backend.adapter.STAGES[:5])
    shape = {}
    for position, retained_counts in ((2, (8, 7)), (3, (6, 5))):
        intent = initial['intents'][position]
        dispatch = backend.DurableDispatch(executor.root/(str(position).zfill(2)+'-dispatch'),
            executor.candidate, executor.admission, executor.native.commands(executor.candidate)[intent['stage']],
            acceptance=executor.native.command_acceptance(intent), stage_intent=intent)
        for index, count in enumerate(retained_counts):
            while True:
                state = dispatch.inspect()
                present = sum(value['index'] == index for value in state['resolutions'])
                if present >= count + depth:
                    assert present == count + depth
                    break
                reading = executor.native.read_command(dispatch.commands[index], state['intents'][index], stage_intent=intent)
                assert dispatch.resolve(index, reading, int(fixture.clock[0]))['evaluation']['outcome'] == 'APPLIED'
        shape[intent['stage']] = [count+depth for count in retained_counts]
    fixture.clock[0] = int(fixture.clock[0]) + .25
    before = list(fixture.effects)
    size = sum(path.stat().st_size for path in executor.root.glob('*-dispatch/*.json'))
    records = sum(1 for _ in executor.root.glob('*-dispatch/*.resolution-*.json'))
    assert size >= 1661855 and records >= 32
    baseline = os.environ.get('FC_HISTORY_BASELINE') == '1ad71cc6' and delay > 0
    with measured(fixture, delay=delay) as counts:
        if baseline:
            with pytest.raises(core.Rejected, match='NATIVE_RESOURCE_READBACK_STALE'):
                executor.fresh_boundary('STAGE_CONSUMERS', int(fixture.clock[0]), None, None)
        else:
            now, snapshot, _ = executor.fresh_boundary('STAGE_CONSUMERS', int(fixture.clock[0]), None, None)
            backend.contract.check_stage_boundary('STAGE_CONSUMERS', executor.admission, executor.candidate,
                executor.inventory, executor.previous, now, snapshot, command_resources={})
    assert fixture.effects == before
    assert executor.store.inspect_operation(executor.candidate.value['operation']) == initial
    record_property('history_bytes', size)
    record_property('history_resolutions', records)
    record_property('history_shape', json.dumps(shape, sort_keys=True))
    record_property('counts', json.dumps(counts, sort_keys=True))


def replace_old_record(filename):
    from pathlib import Path
    path = Path(filename)
    path.write_bytes(path.read_bytes().replace(b'APPLIED', b'UNKNOWN', 1))


def test_new_resolution_cannot_hide_changed_old_record(boundary_runtime, monkeypatch):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 1)
    old = dispatch.store.root/dispatch.resolution_name(0, 0)
    before = list(fixture.effects)
    original = os.fsync
    changed = []

    def sync(descriptor):
        result = original(descriptor)
        path = os.readlink('/proc/self/fd/'+str(descriptor))
        if path == str(dispatch.store.root/dispatch.resolution_name(0, 1)) and not changed:
            replace_old_record(str(old))
            changed.append(True)
        return result

    monkeypatch.setattr(os, 'fsync', sync)
    with pytest.raises(core.Rejected, match='BOUNDARY_HISTORY_APPEND_CHANGED'):
        fixture.executor.dispatch_reserved_native_stage('STAGE_NEW_ROUTE', int(fixture.clock[0]), None)
    assert changed and fixture.effects == before
    assert not (dispatch.store.root/dispatch.record_name(1, 'intent')).exists()
    assert dispatch.inspect()['unknown']


def test_alias_cannot_carry_verified_history_out_of_boundary(boundary_runtime):
    fixture = boundary_runtime
    executor = fixture.executor
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 1)
    aliases = []

    def observe(command, intent, evidence):
        if command.stage == 'STAGE_NEW_ROUTE':
            alias = backend.DurableDispatch(dispatch.store.root, dispatch.candidate, dispatch.admission,
                dispatch.commands, acceptance=executor.native.command_acceptance(dispatch.stage_intent),
                stage_intent=dispatch.stage_intent)
            assert alias._boundary_history is dispatch._boundary_history
            assert alias.inspect()['effective'] == ['APPLIED']
            assert alias._historical_evaluations == 0
            aliases.append(alias)
        return evidence

    fixture.hooks['read'] = observe
    with dispatch.executing():
        executor.collect_boundary('STAGE_NEW_ROUTE', pending_dispatch=dispatch)
    assert aliases and executor._boundary_dispatches is None
    for alias in aliases:
        assert alias._boundary_history['active'] is False
        state = alias.inspect()
        assert alias._boundary_history is None
        assert alias._historical_evaluations == len(state['resolutions'])


@pytest.mark.parametrize('fault', ['payload', 'origin'])
def test_dependency_source_change_blocks_actual_next_command(boundary_runtime, tmp_path, monkeypatch, fault):
    fixture = boundary_runtime
    dispatch, _ = pending_stage(fixture, 'STAGE_NEW_ROUTE', 1)
    before = list(fixture.effects)
    module = backend.command_acceptance.preflight
    copied = tmp_path/'owner_week_preflight.py'
    original = Path(module.__file__)
    source = original.read_bytes()
    copied.write_bytes(source[:-1] + (b' ' if source[-1:] != b' ' else b'\n'))
    copied.chmod(0o600)
    changed = []

    def observe(command, intent, evidence):
        if command.stage == 'STAGE_NEW_ROUTE':
            if fault == 'payload':
                monkeypatch.setattr(module, '__file__', str(copied))
            monkeypatch.setattr(module, '__spec__', importlib.util.spec_from_file_location(module.__name__, copied))
            changed.append(fault)
        return evidence

    fixture.hooks['read'] = observe
    reason = 'BOUNDARY_HISTORY_CHANGED' if fault == 'payload' else 'BOUNDARY_HISTORY_IMPORT_ORIGIN'
    with pytest.raises(core.Rejected, match=reason):
        fixture.executor.dispatch_reserved_native_stage('STAGE_NEW_ROUTE', int(fixture.clock[0]), None)
    assert changed == [fault]
    assert original.read_bytes() == source
    assert fixture.effects == before
    assert not (dispatch.store.root/dispatch.record_name(1, 'intent')).exists()
