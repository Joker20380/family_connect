"""Offline timer/scheduled readback regressions, never physical qualification."""

import base64
import copy
import json
import os
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_consumer_acceptance import consumers
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


@pytest.fixture
def restored(consumers):
    reader, command, intent, evidence = consumers
    now = intent['recorded_at'] + 10
    units = {adapter.UNITS[role].replace('.service', '.timer') for role in ('renewal', 'directory')}
    states = {unit: dict(Id=unit, LoadState='loaded', NeedDaemonReload='no', ActiveState='active',
        SubState='waiting', MainPID='0', InvocationID='a' * 32, UnitFileState='enabled',
        FragmentPath='/etc/systemd/system/' + unit, DropInPaths='') for unit in units}
    definitions = {}
    for unit, state in states.items():
        path = state['FragmentPath']
        raw = ('[Timer]\nOnUnitActiveSec=15min\nUnit=' + unit.replace('.timer', '.service') + '\n').encode()
        definitions[unit] = dict(fragment=path, dropins=[], files={path: dict(bytes_b64=base64.b64encode(raw).decode(),
            binding=dict(path=path, sha256=core.digest(raw), uid=0, gid=0, mode=0o644))})
    public = lambda value: {key: value[key] for key in ('Id', 'LoadState', 'ActiveState', 'SubState',
        'MainPID', 'InvocationID', 'UnitFileState')}
    original = {unit: public(value) for unit, value in states.items()}
    stamp = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], at=now - 3)
    contents = {'timers-hold-intent': dict(stamp, timers=original),
        'rebind-prestate.private': dict(stamp, timers=original),
        'timers-held': dict(stamp, result='OWN_TIMERS_HELD'),
        'consumers-rebound': dict(stamp, result='CONSUMERS_REBOUND'),
        'timers-restore-intent': dict(stamp, at=now - 1, timers=sorted(units)),
        'timers-restored': dict(stamp, at=now, result='OWN_TIMERS_RESTORED', restored=sorted(units))}
    observed = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'],
        read_only=True, remote_mutations=False, observed_at=now, monotonic_ns=30_000_000_000,
        boot_id=evidence['observation']['boot_id'], records=copy.deepcopy(contents), record_contents=contents,
        record_bindings={name: dict(path=reader.plan['paths']['audit'] + '/consumers/' + name + '.json',
            sha256=contract.sha(value), uid=0, gid=0, mode=0o600) for name, value in contents.items()},
        timers=original, timer_states=states, definitions=definitions)
    switch_intent = dict(timer_originals={unit: dict(active_state='active', unit_file_state='enabled') for unit in units},
        timer_definitions=copy.deepcopy(definitions))
    reader.dependencies = {'SWITCH_CONSUMERS': dict(stage_intent=switch_intent, terminal_sha256='e' * 64)}
    command = replace(command, stage='RESTORE_OWN_TIMERS', name='restore')
    intent = dict(intent, command=asdict(command), recorded_at=now - 2)
    reader.stage_intent = dict(stage=command.stage, recorded_at=now - 2)
    reader.stage_intent_sha256 = contract.sha(reader.stage_intent)
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_restoration_checks_own_definition_and_original_state(restored):
    reader, command, intent, evidence = restored
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert facts['resources'] == {}
    assert len(facts['originals']) == 2
    compile(primitives.TIMER_READBACK, '<timer-readback>', 'exec')


@pytest.mark.parametrize('change', [None, 'leaf_sha256', 'crl_sha256', 'leaf_expires_at', 'crl_expires_at',
    'minimum_crl', 'minimum_revision', 'directory', 'missing_floor'])
def test_offline_material_advancement_needs_actual_leaf_floor_and_directory_fields(restored, change):
    reader = restored[0]
    old = dict(leaf_sha256='1' * 64, crl_sha256='2' * 64, leaf_expires_at=100,
        crl_expires_at=100, crl_sequence=10, minimum_crl=10, minimum_revision=4)
    new = dict(leaf_sha256='3' * 64, crl_sha256='4' * 64, leaf_expires_at=200,
        crl_expires_at=200, crl_sequence=11, minimum_crl=11, minimum_revision=4)
    prior = dict(nodes={node: copy.deepcopy(old) for node in ('NL1', 'NL2')},
                 directories={node: '5' * 64 for node in ('NL1', 'NL2')})
    current = dict(nodes={node: dict(material=copy.deepcopy(new), directory=dict(sha256='6' * 64))
                          for node in ('NL1', 'NL2')})
    if change == 'missing_floor':
        current['nodes']['NL2']['material'].pop('minimum_crl')
        assert reader.material_advancement(current, prior) is None
    elif change is not None:
        if change == 'directory':
            current['nodes']['NL2']['directory']['sha256'] = '5' * 64
        else:
            current['nodes']['NL2']['material'][change] = old[change] - 1 if change == 'minimum_revision' else old[change]
        with pytest.raises(core.Rejected, match='MATERIAL_'):
            reader.material_advancement(current, prior)
    else:
        assert set(reader.material_advancement(current, prior)) == {'NL1', 'NL2'}


@pytest.mark.parametrize('changed', [False, True])
def test_offline_bounded_record_projection_requires_unchanged_actual_file_read(restored, changed):
    reader, command, intent, evidence = restored
    observed = evidence['observation']
    observed['bounded_record_projection'] = True
    observed['record_contents'] = copy.deepcopy(observed['records'])
    observed['record_reads'] = {name: dict(before=copy.deepcopy(value), after=copy.deepcopy(value))
                                for name, value in observed['record_bindings'].items()}
    if changed:
        observed['record_reads']['timers-restored']['after']['sha256'] = 'f' * 64
        with pytest.raises(core.Rejected, match='RESTORE_RECORD_READ_CHANGED'):
            reader.verify(command, intent, evidence, observed['observed_at'])
    else:
        assert len(reader.verify(command, intent, evidence, observed['observed_at'])['originals']) == 2


@pytest.mark.parametrize('change', ['missing', 'foreign', 'content', 'projection', 'ownership', 'path',
    'definition', 'stale_loaded', 'enablement', 'inactive', 'invocation', 'time', 'extra_timer'])
def test_offline_restoration_rejects_unproven_or_changed_resources(restored, change):
    reader, command, intent, evidence = restored
    observed = evidence['observation']
    unit = next(iter(observed['timers']))
    if change == 'missing':
        observed['record_contents'].pop('timers-restored')
    elif change == 'foreign':
        observed['record_contents']['timers-restored']['operation'] = 'foreign'
    elif change == 'content':
        observed['record_contents']['timers-restored']['extra'] = True
    elif change == 'projection':
        observed['records']['timers-restored']['at'] -= 1
    elif change == 'ownership':
        observed['record_bindings']['timers-restored']['uid'] = 1
    elif change == 'path':
        observed['record_bindings']['timers-restored']['path'] += '.foreign'
    elif change == 'definition':
        observed['definitions'][unit]['files'][observed['definitions'][unit]['fragment']]['bytes_b64'] = 'WA=='
    elif change == 'stale_loaded':
        observed['timer_states'][unit]['NeedDaemonReload'] = 'yes'
    elif change == 'enablement':
        observed['timers'][unit]['UnitFileState'] = 'disabled'
    elif change == 'inactive':
        observed['timers'][unit]['ActiveState'] = 'inactive'
    elif change == 'invocation':
        observed['timer_states'][unit]['InvocationID'] = ''
    elif change == 'time':
        observed['observed_at'] -= 1
    else:
        observed['timer_states']['foreign.timer'] = observed['timer_states'][unit]
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.fixture
def scheduled(restored):
    reader, command, intent, evidence = restored
    timers = evidence['observation']
    baseline = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'],
        observed_at=intent['recorded_at'], remote_mutations=False, boot_id=timers['boot_id'], units={})
    for role in ('renewal', 'directory'):
        unit = adapter.UNITS[role]
        baseline['units'][unit] = dict(Id=unit, MainPID='0', ActiveState='inactive', InvocationID='a' * 32)
        baseline['units'][unit.replace('.service', '.timer')] = dict(ActiveState='inactive', UnitFileState='enabled',
            LastTriggerUSec='old')
    restore_intent = dict(reader.stage_intent, scheduled_baseline=baseline)
    reader.dependencies['RESTORE_OWN_TIMERS'] = dict(stage_intent=restore_intent, terminal_sha256='f' * 64)
    current = copy.deepcopy(baseline)
    current['observed_at'] = timers['observed_at'] + 1
    for role in ('renewal', 'directory'):
        unit = adapter.UNITS[role]
        current['units'][unit].update(LoadState='loaded', NeedDaemonReload='no', Result='success', ExecMainStatus='0',
            InvocationID='b' * 32, **reader.candidate.value['consumer_transition']['units'][unit]['mounts'])
        current['units'][unit.replace('.service', '.timer')].update(LoadState='loaded', NeedDaemonReload='no',
            ActiveState='active', Result='success', LastTriggerUSec='new')
    observed = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], read_only=True,
        observed_at=current['observed_at'], monotonic_ns=31_000_000_000, boot_id=timers['boot_id'],
        timers=timers, scheduled=current)
    command = replace(command, stage='OBSERVE_SCHEDULED_SERVICES', name='scheduled', modifying=False)
    intent = dict(intent, command=asdict(command), recorded_at=current['observed_at'])
    reader.stage_intent = dict(stage=command.stage, recorded_at=current['observed_at'])
    reader.stage_intent_sha256 = contract.sha(reader.stage_intent)
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_scheduled_readback_is_observation_not_issuance_claim(scheduled):
    reader, command, intent, evidence = scheduled
    result = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert result['resources'] == {}
    assert result['issuance_proven'] is False


@pytest.mark.parametrize('change', ['old_invocation', 'running', 'failed', 'old_trigger', 'old_bindings',
    'stale', 'reboot', 'extra_unit', 'unheld', 'timer_disabled', 'timer_failed'])
def test_offline_scheduled_readback_rejects_unproven_invocations(scheduled, change):
    reader, command, intent, evidence = scheduled
    observed = evidence['observation']
    current = observed['scheduled']
    unit = current['units'][adapter.UNITS['renewal']]
    timer = current['units'][adapter.UNITS['renewal'].replace('.service', '.timer')]
    now = observed['observed_at']
    if change == 'old_invocation':
        unit['InvocationID'] = 'a' * 32
    elif change == 'running':
        unit['MainPID'] = '123'
    elif change == 'failed':
        unit['ExecMainStatus'] = '1'
    elif change == 'old_trigger':
        timer['LastTriggerUSec'] = 'old'
    elif change == 'old_bindings':
        unit['BindPaths'] = '/wrong:/usr/bin/ssh'
    elif change == 'stale':
        now += 60
    elif change == 'reboot':
        current['boot_id'] = 'b' * 36
    elif change == 'extra_unit':
        current['units']['foreign.service'] = unit
    elif change == 'unheld':
        reader.dependencies['RESTORE_OWN_TIMERS']['stage_intent']['scheduled_baseline']['units'][
            adapter.UNITS['renewal'].replace('.service', '.timer')]['ActiveState'] = 'active'
    elif change == 'timer_disabled':
        timer['UnitFileState'] = 'disabled'
    else:
        timer['Result'] = 'failed'
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, now)


@pytest.mark.parametrize('change', [None, 'noop', 'old_operation', 'foreign_plan', 'uncommitted', 'owner', 'expired'])
def test_offline_historical_strict_receipt_format_and_new_material(scheduled, change):
    location = os.environ.get('FC_NATIVE_HISTORICAL_MATERIAL')
    if not location:
        pytest.skip('Retained historical strict material required, never a live collection')
    reader, command, intent, evidence = scheduled
    observed = evidence['observation']
    material = json.loads(Path(location).read_bytes())
    started = contract.timestamp(material['started_at'])
    now = contract.timestamp(material['observed_at'])
    observed['observed_at'] = now
    observed['scheduled']['observed_at'] = now
    observed['timers']['observed_at'] = now
    material['retained_plan_sha256'] = reader.plan['_sha256']
    restore = reader.dependencies['RESTORE_OWN_TIMERS']['stage_intent']
    restore['material_baseline'] = dict(operation_id='scheduled-1-0000000000000000',
        crl_sequence=material['nodes']['RU']['material']['crl_sequence'] - 1)
    observed['material'] = material
    command = replace(command, stage='VERIFY_CURRENT_MATERIAL', name='material')
    intent = dict(intent, command=asdict(command), recorded_at=started)
    reader.stage_intent = dict(stage=command.stage, recorded_at=started)
    reader.stage_intent_sha256 = contract.sha(reader.stage_intent)
    if change == 'noop':
        restore['material_baseline']['crl_sequence'] += 1
    elif change == 'old_operation':
        restore['material_baseline']['operation_id'] = material['operation_id']
    elif change == 'foreign_plan':
        material['retained_plan_sha256'] = '0' * 64
    elif change == 'uncommitted':
        material['nodes']['RU']['transaction']['state'] = 'NL_QUIESCED'
    elif change == 'owner':
        material['nodes']['NL2']['owner'] = 'foreign'
    elif change == 'expired':
        material['nodes']['NL1']['material']['crl_expires_at'] = now
    evidence = reader.envelope(command, intent, observed)
    if change is not None:
        with pytest.raises((core.Rejected, KeyError)):
            reader.verify(command, intent, evidence, now)
    else:
        result = reader.verify(command, intent, evidence, now)
        assert result['crl_sequence'] == material['nodes']['RU']['material']['crl_sequence']
        assert result['issuance_proven'] is False
