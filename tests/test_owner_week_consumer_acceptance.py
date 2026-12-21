"""Offline native consumer observations, not physical systemd qualification."""

import copy
import base64
import json
from types import SimpleNamespace
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_backend as backend
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_native_plan as native
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


@pytest.mark.parametrize('condition', ['idle', 'busy-before', 'busy-during', 'busy-forever', 'failed', 'stopped-timer'])
def test_native_stage_captures_only_coherent_original_timer_prestate(native_package, condition):
    recovery = native.composition(**native_package)['recovery']
    program = recovery.stage_source.split("'ACCEPTED_CARRIER_PLAN_CHANGED')\n", 1)[1].split('for unit,item in pre.items():', 1)[0]
    sleeps = []
    writers = [adapter.UNITS['renewal'], adapter.UNITS['directory']]
    timers = [unit.replace('.service', '.timer') for unit in writers]
    def writer_state(after=False):
        busy = condition == 'busy-forever' or (not sleeps and condition == ('busy-during' if after else 'busy-before'))
        return dict(ActiveState='failed' if condition == 'failed' else 'activating' if busy else 'inactive',
                    SubState='start' if busy else 'dead', MainPID='71' if busy else '0', Result='success', ExecMainStatus='0')
    def read_state(unit):
        if unit in writers:
            return writer_state(after=True)
        stopped = condition == 'stopped-timer' or (not sleeps and condition.startswith('busy-'))
        return dict(ActiveState='inactive' if stopped else 'active', SubState='dead' if stopped else 'waiting')
    namespace = dict(CR_TIMERS=timers, cr_state=read_state, require=core.require,
        cr_snapshot=lambda: {unit: dict(state=writer_state(), cat='unchanged definition') for unit in writers},
        time=SimpleNamespace(monotonic=lambda: len(sleeps), sleep=sleeps.append))
    refusal = {'busy-forever': 'CONSUMER_SNAPSHOT_WRITER_BUSY', 'failed': 'CONSUMER_SNAPSHOT_WRITER_FAILED',
               'stopped-timer': 'CONSUMER_STAGE_TIMERS_NOT_WAITING'}.get(condition)
    if refusal:
        with pytest.raises(core.Rejected, match=refusal):
            exec(program, namespace)
    else:
        exec(program, namespace)
        assert bool(sleeps) == condition.startswith('busy-')
        assert all(value['ActiveState'] == 'active' for value in namespace['timers'].values())
        assert all(value['state']['MainPID'] == '0' for value in namespace['pre'].values())


@pytest.mark.parametrize('busy_reads', [1, 2, 5])
def test_consumer_producer_waits_for_actual_writer_idle_without_changing_timers(busy_reads):
    readbacks, sleeps = [], []
    writers = [adapter.UNITS['renewal'], adapter.UNITS['directory']]
    def read_unit(unit, stage, installed):
        readbacks.append(unit)
        busy = len(readbacks) <= busy_reads
        return dict(ActiveState='activating' if busy else 'inactive', SubState='start' if busy else 'dead',
                    MainPID='71' if busy else '0', Result='success', ExecMainStatus='0')
    timers = {unit.replace('.service', '.timer'): dict(ActiveState='active') for unit in writers}
    namespace = dict(CR_UNITS=writers, CR_TIMERS=timers, cr_validate_unit=read_unit, cr_state=timers.__getitem__,
        stage={}, installed=False, require=core.require,
        time=SimpleNamespace(monotonic=lambda: len(sleeps) * .1, sleep=sleeps.append))
    exec(acceptance.CONSUMER_UNITS_READBACK, namespace)
    assert sleeps and all(value['MainPID'] == '0' for value in namespace['units'].values())
    assert namespace['timer_states'] == timers


def test_consumer_producer_busy_wait_is_bounded_and_never_accepts_a_stopped_timer():
    writers = [adapter.UNITS['renewal'], adapter.UNITS['directory']]
    sleeps = []
    namespace = dict(CR_UNITS=writers, CR_TIMERS=[], stage={}, installed=False, require=core.require,
        cr_validate_unit=lambda *args: dict(ActiveState='activating', SubState='start', MainPID='71'),
        cr_state=lambda unit: {}, time=SimpleNamespace(monotonic=lambda: len(sleeps), sleep=sleeps.append))
    with pytest.raises(core.Rejected, match='CONSUMER_SNAPSHOT_WRITER_BUSY'):
        exec(acceptance.CONSUMER_UNITS_READBACK, namespace)
    assert len(sleeps) == 10
    namespace.update(cr_validate_unit=lambda *args: dict(ActiveState='inactive', SubState='dead', MainPID='0',
        Result='success', ExecMainStatus='0'), CR_TIMERS=['stopped.timer'], cr_state=lambda unit: dict(ActiveState='inactive'))
    exec(acceptance.CONSUMER_UNITS_READBACK, namespace)
    assert namespace['timer_states']['stopped.timer']['ActiveState'] == 'inactive'
    assert len(sleeps) == 10


def test_consumer_producer_post_switch_does_not_wait_for_owned_holds():
    namespace = dict(CR_UNITS=['service'], CR_TIMERS=['timer'], stage={}, installed=True, require=core.require,
        cr_validate_unit=lambda *args: dict(ActiveState='active'), cr_state=lambda unit: dict(ActiveState='inactive'),
        time=SimpleNamespace(monotonic=lambda: 0, sleep=lambda seconds: pytest.fail('Post-switch wait')))
    exec(acceptance.CONSUMER_UNITS_READBACK, namespace)
    assert namespace['timer_states']['timer']['ActiveState'] == 'inactive'


@pytest.mark.parametrize('state', [dict(ActiveState='failed'),
    dict(ActiveState='inactive', SubState='dead', MainPID='0', Result='exit-code', ExecMainStatus='1')])
def test_consumer_producer_refuses_failed_writers_without_waiting(state):
    writers = [adapter.UNITS['renewal'], adapter.UNITS['directory']]
    namespace = dict(CR_UNITS=writers, CR_TIMERS=[], stage={}, installed=False, require=core.require,
        cr_validate_unit=lambda *args: state, cr_state=lambda unit: {},
        time=SimpleNamespace(monotonic=lambda: 0, sleep=lambda seconds: pytest.fail('Failed writer wait')))
    with pytest.raises(core.Rejected, match='CONSUMER_SNAPSHOT_WRITER_FAILED'):
        exec(acceptance.CONSUMER_UNITS_READBACK, namespace)


@pytest.fixture
def consumers(native_package):
    composition = native.composition(**native_package)
    candidate, plan = native_package['candidate'], composition['plan']
    manifest = composition['recovery'].manifest
    reader = acceptance.NativeCommandAcceptance(candidate, plan, composition['route'].GRANT_CLEANUP,
        consumer_manifest=manifest, consumer_provenance=composition['recovery'].provenance,
        worker_parts=(composition['route'].REMOTE_COMMON, composition['recovery'].remote_source,
                      composition['recovery'].rebind_worker_source))
    paths = plan['paths']
    audit = paths['audit'] + '/consumers'
    def file_entry(path, entry):
        bound = {key: entry[key] for key in ('sha256', 'uid', 'gid', 'mode')}
        return dict(binding=dict(bound, path=path), metadata=dict(path=path, uid=bound['uid'], gid=bound['gid'],
            mode=bound['mode'], regular=True, directory=False, nlink=1, inode=123, device=456))
    files = {path: file_entry(path, entry) for path, entry in manifest['files'].items()}
    nested = str(Path(manifest['load_view']) / Path(manifest['roots']['load']).name)
    view = {str(Path(nested) / Path(path).name): file_entry(str(Path(nested) / Path(path).name), entry)
            for path, entry in manifest['files'].items() if Path(path).parent == Path(manifest['roots']['load'])}
    roles = dict(manifest['roots'], load_view=manifest['load_view'], nested=nested)
    modes = {role: 0o700 if role in ('root', 'http') else 0o755 for role in roles}
    directories = {path: dict(metadata=dict(path=path, uid=0, gid=0, mode=modes[role], inode=1, directory=True),
        children=([Path(nested).name] if path == manifest['load_view'] else
                  sorted(Path(name).name for name in {**files, **view} if str(Path(name).parent) == path)))
        for role, path in roles.items()}
    before = {unit: dict(state=copy.deepcopy(entry['before']), cat='offline unit text')
              for unit, entry in candidate.value['consumer_transition']['units'].items()}
    units = {unit: dict(entry['state'], LoadState='loaded', NeedDaemonReload='no') for unit, entry in before.items()}
    timers = {adapter.UNITS[role].replace('.service', '.timer'): dict(ActiveState='active',
        UnitFileState='enabled', LoadState='loaded') for role in ('renewal', 'directory')}
    bound = dict(path='/offline/controller.json', sha256='6' * 64, uid=0, gid=0, mode=0o600)
    stage = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], manifest_sha256=contract.sha(manifest),
        pre=before, timers=timers, mounts={unit: entry['mounts'] for unit, entry in
        candidate.value['consumer_transition']['units'].items()}, controller_binding=bound, application_binding=bound,
        load_view_files=[entry['binding'] for entry in view.values()])
    records = {'manifest': manifest, 'staged': stage, 'stage-intent': {key: stage[key]
        for key in ('operation', 'plan_sha256', 'manifest_sha256')},
        'consumer-prestate.private': before, 'timer-prestate.private': timers}
    observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
        observed_at=plan['created_at'] + 1, monotonic_ns=1000000000,
        boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', records=records,
        record_bindings={name: dict(path=audit + '/' + name + '.json', sha256=contract.sha(value),
                                   uid=0, gid=0, mode=0o600) for name, value in records.items()},
        directories=directories, original_directories={role: dict(path=path, uid=0, gid=0, mode=modes[role])
            for role, path in dict(plan['carriers']['roots'], load_view=plan['predecessor']['load_view']).items()},
        files=files, view_files=view, units=units, live={}, dropins={}, controller_binding=bound,
        application_binding=bound, timers=timers)
    command = primitives.Command('STAGE_CONSUMERS', 'stage_consumers', 'RU', 'PINNED_SCOPED_STDIN_PROGRAM',
        (), tuple(manifest['roots'].values()), True, '2' * 64, plan['_sha256'])
    intent = dict(operation=plan['operation'], recorded_at=plan['created_at'], admission_sha256='3' * 64,
                  stage_intent_sha256='4' * 64, command=asdict(command))
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_consumer_stage_uses_actual_files_and_unchanged_units(consumers):
    reader, command, intent, evidence = consumers
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert len(facts['resources']) == 4
    private = {evidence['observation']['records']['manifest']['roots'][role] for role in ('root', 'http')}
    assert all(value['mode'] == (0o700 if value['path'] in private else 0o755)
               for value in facts['resources'].values())
    assert not facts['installed']
    compile(acceptance.CONSUMERS_READBACK, '<native-consumer-readback>', 'exec')


@pytest.mark.parametrize('role', ['root', 'http', 'load', 'load_view', 'nested'])
def test_offline_consumer_directory_modes_cannot_be_inherited_unsafely(consumers, role):
    reader, command, intent, evidence = consumers
    observed = evidence['observation']
    manifest = observed['records']['manifest']
    nested = str(Path(manifest['load_view']) / Path(manifest['roots']['load']).name)
    roles = dict(manifest['roots'], load_view=manifest['load_view'], nested=nested)
    changed_mode = 0o755 if role in ('root', 'http') else 0o700
    observed['directories'][roles[role]]['metadata']['mode'] = changed_mode
    observed['original_directories']['load' if role == 'nested' else role]['mode'] = changed_mode
    with pytest.raises(core.Rejected, match='CONSUMER_DIRECTORY_OWNERSHIP'):
        reader.verify(command, intent, evidence, observed['observed_at'])


@pytest.fixture
def installed_consumers(consumers):
    reader, command, intent, evidence = consumers
    observed = copy.deepcopy(evidence['observation'])
    stage = observed['records']['staged']
    stage['dropins'] = {}
    stage['dropin_bindings'] = {}
    stage['sockets'] = {node: dict(path=path, dev=1, inode=10 + index, uid=0, gid=982, mode=0o660)
                        for index, (node, path) in enumerate(reader.plan['paths']['sockets'].items())}
    for unit, expected in reader.candidate.value['consumer_transition']['units'].items():
        path = '/etc/systemd/system/' + unit + '.d/' + 'z' * 24 + '-fc-' + reader.plan['operation'] + '.conf'
        stage['dropins'][unit] = path
        stage['dropin_bindings'][unit] = dict(path=path, sha256=expected['sha256'], uid=0, gid=0, mode=0o644)
        observed['units'][unit].update(expected['mounts'])
    observed['dropins'] = copy.deepcopy(stage['dropin_bindings'])
    for role in ('load', 'http'):
        unit = adapter.UNITS[role]
        stage['pre'][unit]['state'].setdefault('InvocationID', 'a' * 32)
        observed['units'][unit].update(ActiveState='active', MainPID='111', InvocationID='b' * 32)
        observed['live'][unit] = dict(state=observed['units'][unit], sockets={node: {key: value[key]
            for key in ('dev', 'inode', 'uid', 'gid', 'mode')} for node, value in stage['sockets'].items()})
    for name in observed['records']:
        observed['record_bindings'][name]['sha256'] = contract.sha(observed['records'][name])
    command = replace(command, stage='VERIFY_BINDINGS', name='verify_bindings', modifying=False)
    intent = dict(intent, command=asdict(command))
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_bindings_observe_all_four_units_and_live_consumers(installed_consumers):
    reader, command, intent, evidence = installed_consumers
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert facts['resources'] == {}
    assert facts['installed']
    assert set(facts['live']) == {adapter.UNITS['load'], adapter.UNITS['http']}


@pytest.mark.parametrize('fixture', ['consumers', 'installed_consumers'])
@pytest.mark.parametrize('fault', [None, 'source', 'response', 'missing', 'config'])
def test_batched_consumer_semantics_remain_independent(request, fixture, fault):
    from scripts import owner_week_consumer_batch_reader as batch
    reader, command, intent, evidence = request.getfixturevalue(fixture)
    reader = batch.ConsumerAcceptance(reader.candidate, reader.plan, '',
        consumer_manifest=reader.consumer_manifest, consumer_provenance=reader.consumer_provenance,
        worker_parts=reader.worker_parts)
    observed = evidence['observation']
    observed['units'] = copy.deepcopy(observed['units'])
    observed['timers'] = copy.deepcopy(observed['timers'])
    for states in (observed['units'], observed['timers']):
        for name, state in states.items():
            state.update(Id=name, LoadState='loaded')
    for name, live in observed['live'].items():
        live['state'] = copy.deepcopy(observed['units'][name])
    reader.consumer_reader_source = batch.derive(reader.worker_parts[1],
        acceptance.CONSUMERS_READBACK, acceptance.CONSUMER_UNITS_READBACK)
    samples = [dict(sequence=0, started=1, finished=2,
        states=copy.deepcopy(dict(observed['units'], **observed['timers'])))]
    if fixture == 'consumers':
        samples.append(dict(sequence=1, started=3, finished=4, states={
            name:copy.deepcopy(observed['units'][name]) for name in
            (adapter.UNITS['renewal'], adapter.UNITS['directory'])}))
    for sample in samples:
        for state in sample['states'].values():
            state.update(ExecMainStartTimestampMonotonic='1', ExecMainExitTimestampMonotonic='2')
    observed['unit_samples'] = dict(provenance=json.loads(batch.source_provenance(reader.consumer_reader_source)),
                                   samples=samples, waits=[])
    if fault == 'source': observed['unit_samples']['provenance']['remote_sha256'] = '0' * 64
    if fault == 'response': observed['units'][adapter.UNITS['renewal']]['ExecStart'] = 'foreign'
    if fault == 'missing': observed.pop('unit_samples')
    if fault == 'config': observed['controller_binding']['sha256'] = '0' * 64
    if fault:
        with pytest.raises(core.Rejected):
            reader.verify(command, intent, evidence, observed['observed_at'])
    else:
        first = reader.verify(command, intent, evidence, observed['observed_at'])
        assert reader.verify(command, intent, evidence, observed['observed_at']) == first
        assert first['installed'] == (fixture == 'installed_consumers')


def test_offline_staged_carriers_can_be_reobserved_after_confirmed_switch(installed_consumers):
    reader, command, intent, evidence = installed_consumers
    command = replace(command, stage='STAGE_CONSUMERS', name='stage')
    intent = dict(intent, command=asdict(command))
    reader.dependencies = {'SWITCH_CONSUMERS': dict(terminal_sha256='e' * 64)}
    observed = dict(evidence['observation'], confirmed_switch_sha256='e' * 64)
    evidence = reader.envelope(command, intent, observed)
    result = reader.verify(command, intent, evidence, observed['observed_at'])
    assert result['installed'] is True
    assert len(result['resources']) == 4
    reader.dependencies = None
    with pytest.raises(core.Rejected):
        reader.verify(command, intent, evidence, observed['observed_at'])


def test_versioned_reader_resolves_real_ledger_and_keeps_history_pure(installed_consumers, tmp_path):
    from scripts import owner_week_consumer_batch_reader as batch
    original, command, unused, envelope = installed_consumers
    observed = envelope['observation']
    observed['units'] = copy.deepcopy(observed['units'])
    observed['timers'] = copy.deepcopy(observed['timers'])
    for states in (observed['units'], observed['timers']):
        for name, state in states.items():
            state.update(Id=name, LoadState='loaded')
    for name, live in observed['live'].items():
        live['state'] = copy.deepcopy(observed['units'][name])
    admission = contract.FrozenDocument.freeze(dict(scope='OFFLINE_SEMANTIC_LEDGER_FIXTURE'))
    stage = dict(operation=original.plan['operation'], plan_sha256=original.candidate.sha256,
        admission_sha256=admission.sha256, stage=command.stage, recorded_at=observed['observed_at']-1)
    reader = batch.ConsumerAcceptance(original.candidate, original.plan, '', stage,
        consumer_manifest=original.consumer_manifest, consumer_provenance=original.consumer_provenance,
        worker_parts=original.worker_parts)
    observed['unit_samples'] = dict(provenance=json.loads(batch.source_provenance(reader.consumer_reader_source)),
        waits=[],
        samples=[dict(sequence=0, started=1, finished=2,
                      states=copy.deepcopy(dict(observed['units'], **observed['timers'])))])
    for state in observed['unit_samples']['samples'][0]['states'].values():
        state.update(ExecMainStartTimestampMonotonic='1', ExecMainExitTimestampMonotonic='2')
    following = replace(command, name='must-not-dispatch', modifying=True)
    (tmp_path/'dispatch').mkdir(mode=0o700)
    dispatch = backend.DurableDispatch(tmp_path/'dispatch', reader.candidate, admission,
        [command, following], acceptance=reader, stage_intent=stage)
    intent = dispatch.begin(0, stage['recorded_at'])
    evidence = reader.envelope(command, intent, observed)
    dispatch.resolve(0, evidence, observed['observed_at'])
    first = dispatch.inspect()
    assert first['effective'] == ['APPLIED'] and not first['unknown']
    assert dispatch.inspect() == dispatch.inspect() == first
    altered = copy.deepcopy(evidence)
    altered['observation']['unit_samples']['provenance']['body_sha256'] = '0'*64
    dispatch.resolve(0, altered, observed['observed_at'])
    assert dispatch.inspect()['effective'] == ['UNKNOWN']
    with pytest.raises(core.Rejected, match='PRIOR_EFFECT_NOT_INDEPENDENTLY_ACCEPTED'):
        dispatch.begin(1, observed['observed_at'])


@pytest.fixture
def switched_consumers(installed_consumers):
    reader, command, intent, evidence = installed_consumers
    observed = copy.deepcopy(evidence['observation'])
    stage = observed['records']['staged']
    plan = reader.plan
    audit = plan['paths']['audit'] + '/consumers'
    reader.inventory = dict(candidate_sha256=reader.candidate.sha256, collector=dict(RU_window=dict(
        boot_id=observed['boot_id'], monotonic_ns=1_000_000_000, window_ns=120_000_000_000)))
    admission = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], boot_id=observed['boot_id'],
        collected_monotonic_ns=1_000_000_000, expires_monotonic_ns=121_000_000_000,
        inventory_sha256=contract.sha(reader.inventory['collector']),
        collector_source_sha256=contract.SOURCE_HASHES['owner_week_preflight.py'])
    observed['monotonic_ns'] = 120_000_000_000
    payload = dict(plan=plan, switch_admission=admission, manifest_sha256=contract.sha(reader.consumer_manifest),
                   provenance=reader.consumer_provenance)
    common, helpers, worker = reader.worker_parts
    raw = (common + '\nP=json.loads(' + repr(core.canonical(payload).decode()) + ')\n' + helpers + worker).encode()
    bound = dict(path=audit + '/rebind-worker.py', sha256=core.digest(raw), uid=0, gid=0, mode=0o600)
    originals = {unit: dict(active_state=value['ActiveState'], unit_file_state=value['UnitFileState'])
                 for unit, value in stage['timers'].items()}
    reader.stage_intent = dict(stage='SWITCH_CONSUMERS', timer_originals=originals)
    reader.stage_intent_sha256 = contract.sha(reader.stage_intent)
    def stamp(**fields):
        return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], at=observed['observed_at'], **fields)
    def guard(tick):
        return dict(boot_id=admission['boot_id'], collected_monotonic_ns=admission['collected_monotonic_ns'],
            expires_monotonic_ns=admission['expires_monotonic_ns'], effect_monotonic_ns=tick,
            admission_sha256=contract.sha(admission))
    before = copy.deepcopy(stage['pre'])
    old_http = before[adapter.UNITS['http']]['state']
    old_http.update(KillMode='mixed', SendSIGKILL='no', TimeoutStopUSec='infinity')
    records = {'rebind-launch-intent': stamp(unit='fc-consumers-' + plan['operation'] + '.service', worker=bound),
        'rebind-worker-entered': stamp(), 'rebind-prestate.private': stamp(units=before, timers=stage['timers']),
        'timers-hold-intent': stamp(timers=stage['timers']), 'timers-held': stamp(result='OWN_TIMERS_HELD'),
        'actual-switch-intent': stamp(**guard(2_000_000_000)),
        'actual-http-switch-intent': stamp(**guard(29_000_000_000)),
        'overrides-intent': stamp(dropins=stage['dropin_bindings']), 'load-rebound': stamp(),
        'http-stop-intent': stamp(before=old_http),
        'http-old-stopped': stamp(cgroup_empty=True, state=dict(ActiveState='inactive', MainPID='0',
                                                               Result='success', ExecMainStatus='0')),
        'http-start-intent': stamp(), 'http-rebound': stamp(),
        'consumers-rebound': stamp(result='CONSUMERS_REBOUND', manifest_sha256=contract.sha(reader.consumer_manifest))}
    for index, unit in enumerate(adapter.UNITS.values()):
        tick = (index + 1) * 10_000_000_000
        records['override-applied-' + unit] = stamp(unit=unit, guard=guard(tick),
            completed_monotonic_ns=tick + 1_000_000, dropin=stage['dropin_bindings'][unit],
            pid=123, start_ticks=456, invocation_id='c' * 32)
    records['actual-http-switch-intent'] = stamp(**guard(39_000_000_000))
    for role in ('renewal', 'directory'):
        observed['units'][adapter.UNITS[role]].update(ActiveState='inactive', MainPID='0')
    observed['timers'] = {unit: dict(value, ActiveState='inactive') for unit, value in observed['timers'].items()}
    observed['switch'] = dict(records=records, bindings={name: dict(path=audit + '/' + name + '.json',
        sha256=contract.sha(value), uid=0, gid=0, mode=0o600) for name, value in records.items()},
        worker_b64=base64.b64encode(raw).decode(), worker_binding=bound,
        old_processes={adapter.UNITS[role]: False for role in ('load', 'http')}, contradictions=[])
    command = replace(command, stage='SWITCH_CONSUMERS', name='switch_consumers', modifying=True)
    intent = dict(intent, command=asdict(command), stage_intent_sha256=reader.stage_intent_sha256)
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_switch_validates_actual_deadline_bindings_and_http_drain(switched_consumers):
    reader, command, intent, evidence = switched_consumers
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert facts['switch']['collect_to_switch_ns'] == 39_001_000_000
    assert facts['switch']['expires_monotonic_ns'] - facts['switch']['collected_monotonic_ns'] == 120_000_000_000
    assert facts['resources'] == {}
    compile(acceptance.CONSUMERS_READBACK + acceptance.SWITCH_READBACK + '\nprint(json.dumps(observation))',
            '<switch-readback>', 'exec')


@pytest.mark.parametrize('changed', ['deadline', 'boot', 'old_process', 'writer', 'drain', 'force_kill',
                                    'foreign_hold', 'held_timer', 'worker_program', 'missing_override',
                                    'different_worker', 'partial', 'hash'])
def test_offline_switch_never_accepts_partial_or_extended_effect(switched_consumers, changed):
    reader, command, intent, evidence = switched_consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    proof = observed['switch']
    records = proof['records']
    last = records['override-applied-' + adapter.UNITS['http']]
    if changed == 'deadline':
        last['completed_monotonic_ns'] = last['guard']['expires_monotonic_ns']
    elif changed == 'boot':
        last['guard']['boot_id'] = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    elif changed == 'old_process':
        proof['old_processes'][adapter.UNITS['http']] = True
    elif changed == 'writer':
        observed['units'][adapter.UNITS['renewal']]['MainPID'] = '123'
    elif changed == 'drain':
        records['http-old-stopped']['cgroup_empty'] = False
    elif changed == 'force_kill':
        records['rebind-prestate.private']['units'][adapter.UNITS['http']]['state']['SendSIGKILL'] = 'yes'
    elif changed == 'foreign_hold':
        records['timers-held']['operation'] = 'foreign'
    elif changed == 'held_timer':
        next(iter(observed['timers'].values()))['ActiveState'] = 'active'
    elif changed == 'worker_program':
        proof['worker_b64'] = base64.b64encode(base64.b64decode(proof['worker_b64']) + b'\nprint("PASS")').decode()
    elif changed == 'missing_override':
        records.pop('override-applied-' + adapter.UNITS['http'])
    elif changed == 'different_worker':
        last['invocation_id'] = 'd' * 32
    elif changed == 'partial':
        proof['contradictions'] = ['rebind-refused']
    else:
        proof['worker_binding']['sha256'] = '9' * 64
    for name, value in records.items():
        proof['bindings'][name]['sha256'] = contract.sha(value)
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.mark.parametrize('changed', ['foreign_dropin', 'dropin_hash', 'old_invocation', 'pid_zero',
                                    'foreign_socket', 'missing_consumer', 'changed_mount', 'daemon_reload'])
def test_offline_bindings_reject_changed_native_resources(installed_consumers, changed):
    reader, command, intent, evidence = installed_consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    unit = adapter.UNITS['http']
    if changed == 'foreign_dropin':
        observed['dropins'][unit]['path'] = '/etc/systemd/system/foreign.conf'
    elif changed == 'dropin_hash':
        observed['dropins'][unit]['sha256'] = '9' * 64
    elif changed == 'old_invocation':
        observed['live'][unit]['state']['InvocationID'] = observed['records']['staged']['pre'][unit]['state']['InvocationID']
    elif changed == 'pid_zero':
        observed['live'][unit]['state']['MainPID'] = '0'
    elif changed == 'foreign_socket':
        observed['live'][unit]['sockets']['nl1']['inode'] += 1
    elif changed == 'missing_consumer':
        observed['live'].pop(unit)
    elif changed == 'changed_mount':
        observed['units'][unit]['BindReadOnlyPaths'] = '/foreign:/usr/bin/ssh'
    else:
        observed['units'][unit]['NeedDaemonReload'] = 'yes'
    with pytest.raises(core.Rejected):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.fixture
def qualified_consumers(consumers):
    reader, command, intent, evidence = consumers
    observed = copy.deepcopy(evidence['observation'])
    stage = observed['records']['staged']
    stage['unit_uids'], stage['probe_routes_by_unit'], stage['source_by_host'] = {}, {}, {}
    manifest = reader.consumer_manifest
    audit = reader.plan['paths']['audit'] + '/consumers'
    now = observed['observed_at']
    results, attempts = {}, []
    for kind, role, unit in (('root', 'root', adapter.UNITS['renewal']), ('root-directory', 'root', adapter.UNITS['directory']),
                             ('load', 'load', adapter.UNITS['load']), ('http', 'http', adapter.UNITS['http'])):
        routes = manifest['configs'][role]['routes']
        uid = routes[0].get('uid', 0)
        routes = [route for route in routes if route.get('uid', 0) == uid]
        stage['probe_routes_by_unit'][unit] = routes
        stage['unit_uids'][unit] = uid
        answers = []
        for route in routes:
            target = route['argv'][-2]
            stage['source_by_host'][target] = '7' * 64
            request, stdout, stderr = b'', b'load output', b''
            if role == 'root':
                question = dict(schema=1, role='NL', action='inspect', operation_id=reader.plan['operation'] + '-inspect',
                                expected_source_sha256='7' * 64, payload=None)
                request = core.canonical(dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=question))
                stdout = core.canonical(dict(schema=1, role='NL', action='inspect',
                    operation_id=question['operation_id'], source_sha256='7' * 64, result='PASS', payload={}))
            elif role == 'http':
                stdout, stderr = b'', b'Open AWG service unavailable\n'
            for attempt in range(3 if role == 'load' else 1):
                answers.append(dict(argv=route['argv'], target=target, action=route['argv'][-1], attempt=attempt + 1,
                    request_b64=base64.b64encode(request).decode(), stdout_b64=base64.b64encode(stdout).decode(),
                    stderr_b64=base64.b64encode(stderr).decode(), stdout_bytes=len(stdout), stderr_bytes=len(stderr),
                    stdout_sha256=core.digest(stdout), stderr_sha256=core.digest(stderr),
                    exit=1 if role == 'http' else 0, elapsed_seconds=0.1))
        probe = dict(kind=role, uid=uid, results=answers, read_only=True, identity=dict(pid=123,
            start_ticks=456, cgroup='0::/system.slice/fc-qual-' + reader.plan['operation'] + '-' + kind + '-successor.service',
            mount_namespace='mnt:[123]', wrapper_sha256=manifest['files'][manifest['roots'][role] + '/ssh']['sha256']))
        stdout, stderr = core.canonical(probe), b''
        summary = dict(exit=0, elapsed_seconds=0.5, stdout_sha256=core.digest(stdout), stderr_sha256=core.digest(stderr))
        prefix = 'qualification-' + kind + '-123'
        record = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], at=now,
            result='PROBE_EXIT_RECORDED', kind=kind, evidence_prefix=prefix, probe_attempt=1, **summary)
        attempts.append(dict(record=record, stdout_b64=base64.b64encode(stdout).decode(), stderr_b64='',
            record_binding=dict(path=audit + '/' + prefix + '.json', sha256=contract.sha(record), uid=0, gid=0, mode=0o600),
            stdout_binding=dict(path=audit + '/' + prefix + '.stdout', sha256=core.digest(stdout), uid=0, gid=0, mode=0o600),
            stderr_binding=dict(path=audit + '/' + prefix + '.stderr', sha256=core.digest(stderr), uid=0, gid=0, mode=0o600)))
        results[kind] = dict(summary, probe=probe, retry=None)
    sources = {node: dict(node=node, read_only=True, observed_at=now, register_parse_before_effects=True,
        exact_eof_handler=True, source_binding=dict(path='/offline/gateway.py', uid=0, gid=0, mode=0o755,
        sha256=reader.consumer_provenance['gateway_sha256'])) for node in ('NL1', 'NL2')}
    pending = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], at=now,
        result='PROBES_COMPLETE_SOURCE_RECHECK_PENDING', manifest_sha256=contract.sha(manifest),
        results=results, provenance=reader.consumer_provenance)
    final = dict(pending, result='READ_ONLY_QUALIFIED', source_before=sources, source_after=sources)
    qualification_intent = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], at=now)
    observed['gateway_sources'] = copy.deepcopy(sources)
    observed['unit_uids'] = copy.deepcopy(stage['unit_uids'])
    observed['qualification'] = dict(final=final, pending=pending, intent=qualification_intent, attempts=attempts,
        bindings={name: dict(path=audit + '/' + name + '.json', sha256=contract.sha(value), uid=0, gid=0, mode=0o600)
            for name, value in (('qualification', final), ('qualification-successor-pending', pending),
                                 ('qualification-successor-intent', qualification_intent))},
        units={'fc-qual-' + reader.plan['operation'] + '-' + kind + '.service':
            dict(ActiveState='inactive', MainPID='0', cgroup_pids=[]) for kind in
            ('root-successor', 'root-directory-successor', 'load-successor', 'http-successor', 'load-successor-loadretry')})
    observed['record_bindings']['staged']['sha256'] = contract.sha(stage)
    command = replace(command, stage='QUALIFY_CONSUMERS', name='qualify_consumers')
    intent = dict(intent, command=asdict(command))
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_qualification_requires_raw_native_probe_evidence(qualified_consumers):
    reader, command, intent, evidence = qualified_consumers
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert set(facts['qualification']) == {'root', 'root-directory', 'load', 'http'}
    assert facts['issuance_proven'] is facts['http_registration_proven'] is False
    compile(acceptance.CONSUMERS_READBACK + acceptance.QUALIFICATION_READBACK + '\nprint(json.dumps(observation))',
            '<qualification-readback>', 'exec')


def test_offline_qualification_survives_durable_resolution_roundtrip(qualified_consumers, tmp_path):
    reader, command, _, evidence = qualified_consumers
    now = evidence['observation']['observed_at']
    admission = contract.FrozenDocument.freeze(dict(admitted_at=now - 1, expires_at=now + 120))
    stage_intent = dict(operation=reader.candidate.value['operation'], plan_sha256=reader.candidate.sha256,
        admission_sha256=admission.sha256, stage=command.stage, recorded_at=now - 1)
    reader.stage_intent = stage_intent
    reader.stage_intent_sha256 = contract.sha(stage_intent)
    root = tmp_path / 'qualification-dispatch'
    root.mkdir(mode=0o700)
    dispatch = backend.DurableDispatch(root, reader.candidate, admission, [command],
        acceptance=reader, stage_intent=stage_intent)
    intent = dispatch.begin(0, now)
    envelope = reader.envelope(command, intent, evidence['observation'])
    dispatch.finish(intent, dict(transport_ack=True), envelope)
    resolution = dispatch.resolve(0, envelope, now)
    assert resolution['evaluation']['outcome'] == 'APPLIED'
    reopened = backend.DurableDispatch(root, reader.candidate, admission, [command],
        acceptance=reader, stage_intent=stage_intent)
    assert reopened.inspect()['unknown'] == []
    assert reopened.recovery()['substantive_acceptance'] is True


@pytest.mark.parametrize('defect', [None, 'hash', 'qualification', 'early', 'late', 'elapsed', 'duration', 'clock'])
def test_offline_qualification_uses_causal_gateway_batch_not_foreign_clock(qualified_consumers, defect):
    reader, command, intent, evidence = qualified_consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    observed['gateway_sources']['NL2']['observed_at'] = observed['observed_at'] + 1
    reading = dict(response_sha256=contract.sha(observed['gateway_sources']),
        qualification_sha256=contract.sha(observed['qualification']),
        started_at=observed['qualification']['final']['at'], finished_at=observed['observed_at'],
        started_monotonic_ns=1, elapsed_ns=2, boot_id=observed['boot_id'])
    observed['gateway_source_read'] = reading
    if defect == 'hash': reading['response_sha256'] = '0' * 64
    elif defect == 'qualification': reading['qualification_sha256'] = '0' * 64
    elif defect == 'early': reading['started_at'] = intent['recorded_at'] - 1
    elif defect == 'late': reading['finished_at'] += 1
    elif defect == 'elapsed': reading['elapsed_ns'] = -1
    elif defect == 'duration': reading['elapsed_ns'] = 120000000000
    elif defect == 'clock': reading['boot_id'] = 'unknown'
    if defect is None:
        facts = reader.verify(command, intent, evidence, observed['observed_at'])
        assert set(facts['qualification']) == {'root', 'root-directory', 'load', 'http'}
        assert observed['gateway_sources']['NL2']['observed_at'] == observed['observed_at'] + 1
    else:
        with pytest.raises(core.Rejected, match='QUALIFICATION_GATEWAY'):
            reader.verify(command, intent, evidence, observed['observed_at'])


@pytest.mark.parametrize('changed', ['missing_attempt', 'duplicate_attempt', 'raw_hash', 'foreign_gateway',
                                    'remaining_process', 'missing_unit', 'uid', 'producer_only'])
def test_offline_qualification_does_not_accept_summary_or_stale_resource(qualified_consumers, changed):
    reader, command, intent, evidence = qualified_consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    proof = observed['qualification']
    if changed == 'missing_attempt':
        proof['attempts'].pop()
    elif changed == 'duplicate_attempt':
        proof['attempts'].append(copy.deepcopy(proof['attempts'][0]))
    elif changed == 'raw_hash':
        proof['attempts'][0]['stdout_b64'] = base64.b64encode(b'{"result":"PASS"}').decode()
    elif changed == 'foreign_gateway':
        observed['gateway_sources']['NL1']['source_binding']['sha256'] = '8' * 64
    elif changed == 'remaining_process':
        next(iter(proof['units'].values()))['cgroup_pids'] = ['123']
    elif changed == 'missing_unit':
        proof['units'].pop(next(iter(proof['units'])))
    elif changed == 'uid':
        observed['unit_uids'][adapter.UNITS['load']] += 1
    else:
        observed['qualification'] = dict(result='PASS')
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.mark.parametrize('changed', ['file_hash', 'hardlink', 'missing_file', 'foreign_child', 'directory_mode',
    'view_hash', 'missing_view', 'prestate', 'foreign_intent', 'manifest', 'unit_mount', 'unit_exec',
    'unit_missing', 'timer_enablement', 'timer_stopped', 'record_hash', 'producer_only'])
def test_offline_consumer_stage_rejects_conflicting_or_partial_observations(consumers, changed):
    reader, command, intent, evidence = consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    first = next(iter(observed['files']))
    view = next(iter(observed['view_files']))
    directory = next(iter(observed['directories']))
    unit = adapter.UNITS['load']
    timer = adapter.UNITS['renewal'].replace('.service', '.timer')
    if changed == 'file_hash':
        observed['files'][first]['binding']['sha256'] = '9' * 64
    elif changed == 'hardlink':
        observed['files'][first]['metadata']['nlink'] = 2
    elif changed == 'missing_file':
        observed['files'].pop(first)
    elif changed == 'foreign_child':
        observed['directories'][directory]['children'].append('foreign')
    elif changed == 'directory_mode':
        observed['directories'][directory]['metadata']['mode'] ^= 0o055
    elif changed == 'view_hash':
        observed['view_files'][view]['binding']['sha256'] = '9' * 64
    elif changed == 'missing_view':
        observed['view_files'].pop(view)
    elif changed == 'prestate':
        observed['records']['consumer-prestate.private'][unit]['state']['ExecStart'] = 'foreign'
    elif changed == 'foreign_intent':
        observed['records']['stage-intent']['operation'] = 'foreign'
    elif changed == 'manifest':
        observed['records']['manifest']['operation'] = 'foreign'
    elif changed == 'unit_mount':
        observed['units'][unit]['BindReadOnlyPaths'] = '/foreign:/usr/bin/ssh'
    elif changed == 'unit_exec':
        observed['units'][unit]['ExecStart'] = 'foreign'
    elif changed == 'unit_missing':
        observed['units'].pop(unit)
    elif changed == 'timer_enablement':
        observed['timers'][timer]['UnitFileState'] = 'disabled'
    elif changed == 'timer_stopped':
        observed['timers'][timer]['ActiveState'] = 'inactive'
    elif changed == 'record_hash':
        observed['record_bindings']['staged']['sha256'] = '9' * 64
    else:
        observed = dict(result='PASS')
    evidence = reader.envelope(command, intent, observed)
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)
