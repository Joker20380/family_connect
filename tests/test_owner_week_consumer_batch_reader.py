import copy
import json

import pytest

from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_consumer_batch_reader as batch
from scripts import owner_week_successor as core
from test_owner_week_full_timer_binding import full_disposable_executor
from test_owner_week_native_plan import native_package
from test_owner_week_generation import emergency


REMOTE = '''def cr_validate_unit(unit,stage,installed):
 current=cr_state(unit);before=stage['pre'][unit]['state']
 require(current['ExecStart']==before['ExecStart'],'EXEC_START_CHANGED')
 return current
'''


def test_derived_validator_keeps_predicates_and_baseline():
    source = batch.derive(REMOTE, acceptance.CONSUMERS_READBACK, acceptance.CONSUMER_UNITS_READBACK)
    assert "require(current['ExecStart']==before['ExecStart'],'EXEC_START_CHANGED')" in source
    assert 'current=cr_state(unit)' not in source
    assert 'consumer_sample(writers)' in source
    assert 'after={unit:cr_validate_unit' in acceptance.CONSUMER_UNITS_READBACK
    with pytest.raises(core.Rejected, match='PREIMAGE'):
        batch.derive(REMOTE.replace('current=cr_state(unit);', 'current = cr_state(unit);'),
                     acceptance.CONSUMERS_READBACK, acceptance.CONSUMER_UNITS_READBACK)


def test_derived_dependency_is_in_executor_import_manifest_and_capsule():
    from scripts import owner_week_production_backend as backend
    from scripts import owner_week_issuance_runtime as runtime
    from pathlib import Path
    name = Path(batch.__file__).name
    assert backend.source_manifest()[name] == core.digest(Path(batch.__file__).read_bytes())
    assert 'scripts/' + name in runtime.SOURCE_FILES


def scope_for(raw):
    calls = []
    scope = dict(require=core.require, time=__import__('time'), CR_PROPS=['Id', 'LoadState', 'ExecStart'],
                 run=lambda argv: calls.append(argv) or raw)
    exec(batch.SAMPLE, scope)
    return scope, calls


def test_one_query_preserves_named_results_not_order():
    scope, calls = scope_for('Id=second.service\nLoadState=loaded\nExecStart=two\n\n'
                            'Id=first.service\nLoadState=loaded\nExecStart=one\n')
    result = scope['consumer_sample'](['first.service', 'second.service'])
    assert len(calls) == 1
    assert result['first.service']['ExecStart'] == 'one'
    scope['consumer_sample'](['first.service', 'second.service'])
    assert len(calls) == 2
    assert [value['sequence'] for value in scope['consumer_samples']] == [0, 1]


@pytest.mark.parametrize('raw', [
    '', 'Id=first.service\nLoadState=loaded',
    'Id=first.service\nLoadState=loaded\n\nId=first.service\nLoadState=loaded',
    'Id=foreign.service\nLoadState=loaded', 'Id=first.service\nLoadState=not-found',
    'Id=first.service\nId=first.service\nLoadState=loaded',
    'Id=first.service\nLoadState=loaded\nMALFORMED',
    'Id=first.service\nLoadState=loaded\nForeign=value',
])
def test_incomplete_or_foreign_sample_fails(raw):
    scope, calls = scope_for(raw)
    with pytest.raises(core.Rejected, match='CONSUMER_SAMPLE'):
        scope['consumer_sample'](['first.service', 'second.service'])
    assert len(calls) == 1
    assert not scope['consumer_samples']


def test_system_manager_monotonic_array_preserves_every_entry():
    raw = ('Id=writer.timer\nLoadState=loaded\n'
           'TimersMonotonic={ OnUnitInactiveUSec=30s ; next_elapse=0 }\n'
           'TimersMonotonic={ OnActiveUSec=3s ; next_elapse=0 }\n')
    scope, calls = scope_for(raw)
    scope['CR_PROPS'].append('TimersMonotonic')
    state = scope['consumer_sample'](['writer.timer'])['writer.timer']
    assert state['TimersMonotonic'].splitlines() == [
        '{ OnUnitInactiveUSec=30s ; next_elapse=0 }', '{ OnActiveUSec=3s ; next_elapse=0 }']
    assert len(calls) == 1
    assert scope['consumer_samples'][0]['states']['writer.timer'] == state


@pytest.mark.parametrize('lines,reason', [
    ('TimersMonotonic={ OnActiveUSec=3s ; next_elapse=0 }\n' * 2, 'DUPLICATE_PROPERTY'),
    ('TimersMonotonic={ OnActiveUSec=3s ; next_elapse=0 }\n'
     'TimersMonotonic={ OnActiveUSec=5s ; next_elapse=0 }\n', 'DUPLICATE_PROPERTY'),
    ('TimersMonotonic=\nTimersMonotonic={ OnActiveUSec=3s ; next_elapse=0 }\n', 'DUPLICATE_PROPERTY'),
    ('TimersMonotonic=\nTimersMonotonic=\n', 'DUPLICATE_PROPERTY'),
    ('TimersMonotonic={ Foreign=3s ; next_elapse=0 }\n', 'MONOTONIC_SHAPE'),
    ('ExecStart=one\nExecStart=two\n', 'DUPLICATE_PROPERTY'),
    ('Foreign=secret\n', 'UNEXPECTED_PROPERTY'),
    ('broken\n', 'MALFORMED_LINE'),
])
def test_refusal_has_specific_bounded_diagnostics(lines, reason, capsys):
    scope, calls = scope_for('Id=writer.timer\nLoadState=loaded\n' + lines)
    scope['CR_PROPS'].append('TimersMonotonic')
    with pytest.raises(core.Rejected, match=reason):
        scope['consumer_sample'](['writer.timer'])
    diagnostic = json.loads(capsys.readouterr().err.split('CONSUMER_SAMPLE_DIAGNOSTIC ')[1])
    assert diagnostic['sequence'] == 0 and diagnostic['unit'] == 'writer.timer'
    assert diagnostic['block_index'] == 0 and diagnostic['line_index'] >= 2
    assert diagnostic['stdout']['length'] > 0 and diagnostic['stderr'] is None
    assert diagnostic['requested_units'] == ['writer.timer']
    assert len(calls) == 1 and not scope['consumer_samples']


def proof():
    source = batch.derive(REMOTE, acceptance.CONSUMERS_READBACK, acceptance.CONSUMER_UNITS_READBACK)
    import ast
    provenance = ast.literal_eval(ast.parse(source).body[-1].value.keywords[0].value)
    names = ['family-connect-credential-renewal.service', 'family-connect-restricted-directory-sync.service']
    states = {name: dict(Id=name, LoadState='loaded', ActiveState='inactive', SubState='dead',
                        MainPID='0', Result='success', ExecMainStatus='0', InvocationID='fixed',
                        ExecMainStartTimestampMonotonic='1', ExecMainExitTimestampMonotonic='2') for name in names}
    observed = dict(units=states, timers={}, monotonic_ns=30, live={}, unit_samples=dict(
        provenance=provenance, waits=[], samples=[dict(sequence=0, started=1, finished=10, states=copy.deepcopy(states)),
                                       dict(sequence=1, started=11, finished=20, states=copy.deepcopy(states))]))
    for state in observed['units'].values():
        state.pop('ExecMainStartTimestampMonotonic')
        state.pop('ExecMainExitTimestampMonotonic')
    return source, observed


def test_history_is_pure_and_not_a_fresh_sample():
    source, observed = proof()
    before = json.dumps(observed, sort_keys=True)
    batch.verify(observed, source)
    batch.verify(observed, source)
    assert json.dumps(observed, sort_keys=True) == before


def test_writer_wait_intervals_are_disjoint_and_bound_to_samples():
    source, observed = proof()
    samples = observed['unit_samples']['samples']
    first = copy.deepcopy(samples)
    for sample in samples:
        sample['sequence'] += 2
        sample['started'] += 40
        sample['finished'] += 40
    observed['unit_samples']['samples'] = first + samples
    observed['monotonic_ns'] = 80
    observed['unit_samples']['waits'] = [dict(after_sequence=1, started=21, finished=40)]
    batch.verify(observed, source)
    observed['unit_samples']['waits'][0]['finished'] = 42
    with pytest.raises(core.Rejected, match='CONSUMER_WAIT_INTERVAL'):
        batch.verify(observed, source)


@pytest.mark.parametrize('fault', ['source', 'sequence', 'time', 'identity', 'completed-run', 'result', 'busy', 'missing'])
def test_sample_proof_binding_failures(fault):
    source, observed = proof()
    samples = observed['unit_samples']['samples']
    state = next(iter(samples[-1]['states'].values()))
    if fault == 'source': observed['unit_samples']['provenance']['body_sha256'] = '0' * 64
    if fault == 'sequence': samples[-1]['sequence'] = 0
    if fault == 'time': samples[-1]['started'] = 9
    if fault == 'identity': state['InvocationID'] = 'other'
    if fault == 'completed-run': state['ExecMainExitTimestampMonotonic'] = '3'
    if fault == 'result': next(iter(observed['units'].values()))['ExecStart'] = 'other'
    if fault == 'busy': state['MainPID'] = '123'
    if fault == 'missing': samples.pop()
    with pytest.raises(core.Rejected, match='CONSUMER_SAMPLE'):
        batch.verify(observed, source)


@pytest.mark.parametrize('fault', [None, 'type', 'executor', 'stage', 'source', 'program', 'plan'])
@pytest.mark.parametrize('stage', batch.STAGES)
def test_full_executor_selects_only_source_bound_consumer_verifier(full_disposable_executor, fault, stage):
    executor = full_disposable_executor
    if stage == 'STAGE_CONSUMERS':
        from scripts.owner_week_durable_ledger import DurableLedger
        root, candidate, admission = executor.native.execution_context
        root.mkdir(mode=0o700)
        DurableLedger(root).reserve_operation_id(candidate.value['operation'], candidate.sha256, admission.sha256)
    intent = dict(stage=stage, recorded_at=100)
    verifier = executor.native.command_acceptance(intent)
    assert type(verifier) is batch.ConsumerAcceptance
    assert type(executor.native.command_acceptance()) is acceptance.NativeCommandAcceptance
    if fault == 'type':
        assert batch.verifier_allowed(executor, object()) is False
        return
    if fault == 'executor': verifier.initial_context['executor'] = object()
    if fault == 'stage': verifier.stage_intent['stage'] = 'RESTORE_OWN_TIMERS'
    if fault == 'source': verifier.source_sha256 = '0' * 64
    if fault == 'program': verifier.consumer_reader_source += '\npass\n'
    if fault == 'plan': verifier.plan = dict(verifier.plan, operation='foreign')
    if fault:
        with pytest.raises(core.Rejected, match='CONSUMER_VERIFIER'):
            batch.verifier_allowed(executor, verifier)
    else:
        assert batch.verifier_allowed(executor, verifier)
