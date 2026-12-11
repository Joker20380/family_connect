import copy
import json
import os
from pathlib import Path
import signal
import sqlite3
import time

import pytest

from scripts import mesh_successor_admission as admission
from scripts import mesh_transfer_operation as operation
from scripts import mesh_target_apply as target_apply
from scripts import mesh_whole_state as transfer
from test_mesh_transfer_operation import composed, step_fixture, write_json
from test_mesh_whole_state import prepared, isolated_machine_id


def inactive_unit_observation(prefix='fc-mesh-successor-test'):
    suffixes = dict(signer='signer.service', api='api.service', coordinator='coordinator.service',
                    schedule='coordinator.timer', **{'namespace-probe': 'namespace-probe.service'})
    suffixes.update({name: name for name in ('chat.service', 'chat.timer', 'directory.service', 'directory.timer',
        'paid.service', 'paid.timer', 'tls-reload.service', 'tls-reload.path', 'tls-reload.timer',
        'load.service', 'load.timer', 'load-probe.service')})
    observed = {}
    for role, suffix in suffixes.items():
        unit = dict(ActiveState='inactive', LoadState='loaded', NeedDaemonReload='no', DropInPaths='',
                    FragmentPath='/etc/systemd/system/' + prefix + '-' + suffix, InvocationID='')
        if suffix.endswith('.service'):
            unit.update(MainPID='0', Restart='on-failure' if role in ('signer', 'api') else 'no')
        observed[role] = unit
    return observed


def test_actual_shaped_inactive_service_timer_and_path_units():
    value = dict(units=inactive_unit_observation())
    config = dict(unit_prefix='fc-mesh-successor-test', auxiliary_units={}, publishers={}, load_publisher={})
    assert len(value['units']) == 17
    assert 'MainPID' not in value['units']['schedule']
    assert value['units']['schedule']['FragmentPath'].endswith('-coordinator.timer')
    assert 'MainPID' not in value['units']['tls-reload.path']
    assert value['units']['load-probe.service']['MainPID'] == '0'
    assert value['units']['load-probe.service']['FragmentPath'].endswith('-load-probe.service')
    admission.inactive_runtime(value, config)


@pytest.mark.parametrize('role', ['signer', 'namespace-probe', 'chat.service', 'load-probe.service'])
@pytest.mark.parametrize('pid', [None, '', '123'])
def test_inactive_service_requires_explicit_zero_pid(role, pid):
    value = dict(units=inactive_unit_observation())
    if pid is None:
        value['units'][role].pop('MainPID')
    else:
        value['units'][role]['MainPID'] = pid
    with pytest.raises(ValueError, match='ADMISSION_FRESH_INACTIVE_RUNTIME'):
        admission.inactive_runtime(value, dict(unit_prefix='fc-mesh-successor-test', publishers={}, load_publisher={}))


@pytest.mark.parametrize('field,value', [
    ('ActiveState', 'active'), ('ActiveState', 'activating'), ('ActiveState', 'failed'), ('ActiveState', 'unknown'),
    ('LoadState', 'not-found'), ('NeedDaemonReload', 'yes'), ('DropInPaths', '/unbound.conf'),
    ('MainPID', None), ('MainPID', '55'),
    ('FragmentPath', '/etc/systemd/system/fc-mesh-successor-test-coordinator.service'),
    ('FragmentPath', '/etc/systemd/system/fc-mesh-successor-other-coordinator.timer'),
    ('FragmentPath', 'fc-mesh-successor-test-coordinator.timer'),
])
def test_timer_alias_never_bypasses_identity_or_inactive_guards(field, value):
    observed = dict(units=inactive_unit_observation())
    observed['units']['schedule'][field] = value
    with pytest.raises(ValueError, match='ADMISSION_FRESH_INACTIVE_RUNTIME'):
        admission.inactive_runtime(observed, dict(unit_prefix='fc-mesh-successor-test', publishers={}, load_publisher={}))


@pytest.mark.parametrize('field', ['ActiveState', 'LoadState', 'NeedDaemonReload', 'DropInPaths', 'FragmentPath'])
def test_nonprocess_unit_still_requires_all_identity_metadata(field):
    observed = dict(units=inactive_unit_observation())
    observed['units']['tls-reload.path'].pop(field)
    with pytest.raises(ValueError, match='ADMISSION_FRESH_INACTIVE_RUNTIME'):
        admission.inactive_runtime(observed, dict(unit_prefix='fc-mesh-successor-test', publishers={}, load_publisher={}))


@pytest.mark.parametrize('role', ['signer', 'schedule', 'tls-reload.path', 'load-probe.service'])
def test_readiness_cannot_omit_configured_unit(role):
    observed = dict(units=inactive_unit_observation())
    observed['units'].pop(role)
    with pytest.raises(ValueError, match='ADMISSION_FRESH_INACTIVE_RUNTIME'):
        admission.inactive_runtime(observed, dict(unit_prefix='fc-mesh-successor-test', publishers={}, load_publisher={}))


def test_readiness_cannot_add_unknown_nonprocess_unit():
    observed = dict(units=inactive_unit_observation())
    observed['units']['unbound.timer'] = dict(observed['units']['schedule'],
        FragmentPath='/etc/systemd/system/fc-mesh-successor-test-unbound.timer')
    with pytest.raises(ValueError, match='ADMISSION_FRESH_INACTIVE_RUNTIME'):
        admission.inactive_runtime(observed, dict(unit_prefix='fc-mesh-successor-test', publishers={}, load_publisher={}))


@pytest.mark.parametrize('field,value', [
    ('ActiveState', 'active'), ('ActiveState', 'unknown'),
    ('FragmentPath', '/etc/systemd/system/fc-mesh-successor-test-load-probe.timer'),
    ('FragmentPath', '/etc/systemd/system/fc-mesh-successor-other-load-probe.service'),
    ('FragmentPath', 'fc-mesh-successor-test-load-probe.service'),
])
def test_load_probe_requires_exact_inactive_service_identity(field, value):
    observed = dict(units=inactive_unit_observation())
    observed['units']['load-probe.service'][field] = value
    with pytest.raises(ValueError, match='ADMISSION_FRESH_INACTIVE_RUNTIME'):
        admission.inactive_runtime(observed, dict(unit_prefix='fc-mesh-successor-test', publishers={}, load_publisher={}))


def test_load_probe_is_only_allowed_with_configured_load_publisher():
    observed = dict(units=inactive_unit_observation())
    probe = observed['units'].pop('load-probe.service')
    for role in ('load.service', 'load.timer'):
        observed['units'].pop(role)
    config = dict(unit_prefix='fc-mesh-successor-test', publishers={})
    admission.inactive_runtime(observed, config)
    observed['units']['load-probe.service'] = probe
    with pytest.raises(ValueError, match='ADMISSION_FRESH_INACTIVE_RUNTIME'):
        admission.inactive_runtime(observed, config)


@pytest.fixture
def admission_plan(composed, monkeypatch):
    plan, path, pin = composed
    root = path.parent
    authority = root / 'authority'
    authority.mkdir(mode=0o700)
    monkeypatch.setattr(admission, 'AUTHORITY_ROOT', authority)
    runtime_root = root / 'native-runtime'
    native_config = root / 'native-config.json'
    template = json.loads(Path(plan['capture']['template']['path']).read_bytes())
    target_root = template['projection']['target']['root']
    config_pin = write_json(native_config, dict(root=str(runtime_root), target_root=target_root,
        unit_prefix='fc-mesh-successor-test', auxiliary_units={}, publishers={}, load_publisher={}))
    actor = root / 'actor.py'
    runtime = step_fixture(root, plan, 'runtime', actor)
    native_path = Path(runtime['plan']['path'])
    native = json.loads(native_path.read_bytes())
    native['pinnedconfigs'] = dict(normal_target=dict(path=str(native_config), sha256=config_pin))
    old = runtime['plan']['sha256']
    runtime['plan']['sha256'] = write_json(native_path, native)
    for action in ('run', 'status'):
        runtime[action] = [runtime['plan']['sha256'] if value == old else value for value in runtime[action]]
    runtime['run'][-1], runtime['status'][-1] = 'stage', 'readiness'
    runtime['success_result'] = 'READY_INACTIVE'
    activate = copy.deepcopy(runtime)
    activate['run'][-1], activate['status'][-1] = 'activate', 'status'
    activate['success_result'] = 'ACTIVATION_DISPATCHED'
    live = step_fixture(root, plan, 'live', actor)
    live_input = root / 'live-only-input'
    live_input.write_bytes(b'only required for fresh live-fence observation')
    live_input.chmod(0o600)
    live['files'][str(live_input)] = operation.digest(live_input.read_bytes())
    live['success_result'] = 'LIVE_FENCES_OBSERVED'
    plan['admission'] = dict(source_sha256=operation.digest(Path(admission.__file__).read_bytes()),
                             authority_root=str(authority), runtime=runtime, activate=activate, live_fences=live)
    pin = write_json(path, plan)
    monkeypatch.setattr(admission, 'MACHINE_ID', target_apply.MACHINE_ID)
    original_component = operation.component
    calls = []

    def native_component(step, action, loaded, budget, *, admission=None):
        if step['plan']['path'] not in (runtime['plan']['path'], live['plan']['path']):
            return original_component(step, action, loaded, budget)
        calls.append((step[action][-1], action))
        shared = dict(operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
                      expires_at=plan['expires_at'], source_sha256=step['source_sha256'])
        if step['plan']['path'] == live['plan']['path']:
            capture = operation.capture_plan(loaded)
            proofs = {role: dict(json.loads(Path(binding['path']).read_bytes()), observed_at=time.time())
                      for role, binding in capture['proofs'].items()}
            return dict(shared, result='LIVE_FENCES_OBSERVED', proofs=proofs,
                        participants=plan['participants'], observed_at=time.time())
        snapshot = json.loads((Path(plan['state_root']) / 'snapshot.json').read_bytes())['snapshot']
        node = runtime_root / 'config/node.json'
        artifacts = {'config/node.json': operation.digest(node.read_bytes())} if node.exists() else {}
        value = dict(shared, **snapshot, effect_id='test-effect', pins=dict(signer_source='e' * 64, artifacts=artifacts))
        if step[action][-1] == 'stage':
            runtime_root.mkdir(mode=0o700)
            (runtime_root / 'records').mkdir(mode=0o700)
            (runtime_root / 'config').mkdir(mode=0o700)
            write_json(node, dict(role='RU', source_sha256='e' * 64, state=str(Path(target_root) / 'state/access/maintenance')))
            return dict(value, result='STAGED_INACTIVE')
        if step[action][-1] == 'readiness':
            return dict(value, result='READY_INACTIVE', units=inactive_unit_observation())
        if step[action][-1] == 'activate':
            permit = json.loads(Path(admission).read_bytes())
            assert permit['snapshot'] == snapshot and permit['operation_plan_sha256'] == pin
            assert permit['plan_sha256'] == runtime['plan']['sha256']
            operation.save(runtime_root / 'activated.json', dict(effect_id='test-effect'))
        state = 'ACTIVATION_DISPATCHED' if (runtime_root / 'activated.json').exists() else 'ACTIVATION_UNKNOWN'
        records = runtime_root / 'records'
        intent, receipt = records / 'first-effect-intent.json', records / 'first-effect-result.json'
        evidence = dict(result='NOT_ATTEMPTED')
        if intent.exists():
            evidence = dict(result='UNKNOWN', intent_path=str(intent), intent_sha256=operation.digest(intent.read_bytes()))
            if receipt.exists():
                evidence.update(result='FIRST_EFFECT_OBSERVED', receipt_path=str(receipt),
                                receipt_sha256=operation.digest(receipt.read_bytes()))
        return dict(value, result=state, first_effect=evidence)

    monkeypatch.setattr(operation, 'component', native_component)
    operation.run(path, pin)
    return plan, path, pin, calls


def signer_evidence(plan, *, action='acquire', outcome='ACQUIRED', completed=True):
    loaded = operation.load_plan(Path(plan['capture']['template']['path']).parent / 'operation-plan.json',
                                 operation.digest((Path(plan['capture']['template']['path']).parent / 'operation-plan.json').read_bytes()), history=True)
    config, _ = admission.normal_config(loaded)
    records = Path(config['root']) / 'records'
    process = dict(pid=os.getpid(), start_ticks=Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19],
                   boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), invocation_id='b' * 32)
    request = dict(schema=1, role='RU', action=action, operation_id='actual-next-renewal',
                   expected_source_sha256='e' * 64, payload={})
    cycle = records / 'cycles' / request['operation_id']
    cycle.mkdir(parents=True, mode=0o700)
    cycle.parent.chmod(0o700)
    created = time.time()
    write_json(cycle / 'intent.json', dict(effect_id='test-effect', operation_id=request['operation_id'],
        transfer_operation=plan['operation'], process=process, at=created, created_at=created,
        expires_at=created + config.get('cycle_seconds', 600),
        admission_sha256=operation.digest((Path(plan['state_root']) / 'permit.json').read_bytes())))
    request_pin = operation.digest(transfer.canonical(request))
    rpc_intent, rpc_result = records / ('rpc-' + request_pin + '-intent.json'), records / ('rpc-' + request_pin + '-result.json')
    write_json(rpc_intent, dict(request=request, request_sha256=request_pin, effect_id='test-effect',
                                action=action, process=process, at=time.time()))
    first = records / 'first-effect-intent.json'
    first_pin = write_json(first, dict(effect_id='test-effect', operation=plan['operation'], kind='SIGNER_DISPATCH',
                                       request_sha256=request_pin, process=process, at=time.time()))
    if completed:
        owner = dict(schema=1, operation_id=request['operation_id'], state=outcome, expected_state={}, first_cause=None)
        result_pin = write_json(rpc_result, dict(intent_sha256=operation.digest(rpc_intent.read_bytes()), value=owner))
        write_json(records / 'first-effect-result.json', dict(effect_id='test-effect', intent_sha256=first_pin,
                   kind='SIGNER_DISPATCH', at=time.time(), observed=dict(action=action, request_path=str(rpc_intent),
                   request_sha256=request_pin, result_path=str(rpc_result), result_sha256=result_pin, process=process)))
        native = json.loads((Path(config['root']) / 'config/node.json').read_bytes())
        state = Path(native['state'])
        state.mkdir(mode=0o700)
        (state / 'operation.lock').write_bytes(b'')
        (state / 'operation.lock').chmod(0o600)
        write_json(state / 'owner.json', owner)
    return records


def test_separate_admission_then_actual_ledger_recovery(admission_plan):
    plan, path, pin, calls = admission_plan
    assert not any(action == 'activate' for action, _ in calls)
    assert admission.run(path, pin, 'admit')['result'] == 'FIRST_EFFECT_NOT_ATTEMPTED'
    signer_evidence(plan)
    result = admission.run(path, pin, 'first-effect')
    assert result['result'] == 'FIRST_AUTHORITATIVE_WRITE'
    assert result['kind'] == 'OWNER_ACQUIRED'
    assert result['business_completion'] == 'ACQUIRED_ONLY_NOT_MIGRATION_COMMITTED'
    assert admission.run(path, pin, 'admit')['result'] == result['result']
    assert calls.count(('activate', 'run')) == 1


def test_missing_native_effect_never_proves_no_api_effects_or_allows_old_writer(admission_plan):
    plan, path, pin, calls = admission_plan
    for action in ('status', 'admit', 'status', 'first-effect'):
        result = admission.run(path, pin, action)
        assert result['first_effect_scope'] == 'NATIVE_OWNER_ONLY'
        assert result['earlier_api_publication_effects_possible'] is True
        assert result['authoritative_effect_absence_proven'] is False
        assert result['old_writer_reopen_permitted'] is False
    signer_evidence(plan, completed=False)
    result = admission.run(path, pin, 'status')
    assert result['result'] == 'FIRST_EFFECT_UNKNOWN_NO_REPLAY'
    assert result['old_writer_reopen_permitted'] is False
    assert result['authoritative_effect_absence_proven'] is False


def test_post_first_write_does_not_require_unchanged_target_database(admission_plan):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    loaded = operation.load_plan(path, pin)
    capture = operation.capture_plan(loaded)
    database = Path(capture['projection']['target']['root']) / 'state/access/access.db'
    table = capture['registry_tables'][0]
    with sqlite3.connect(database) as connection:
        connection.execute('UPDATE "' + table + '" SET floor=floor+1')
    signer_evidence(plan)
    assert admission.run(path, pin, 'status')['result'] == 'FIRST_AUTHORITATIVE_WRITE'
    assert operation.run(path, pin, 'status')['result'] == 'FIRST_AUTHORITATIVE_WRITE'
    with pytest.raises(ValueError, match='ADMISSION_STARTED'):
        operation.run(path, pin)


def test_unsettled_first_write_is_not_replayed(admission_plan):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    signer_evidence(plan, completed=False)
    before = len(calls)
    assert admission.run(path, pin, 'first-effect')['result'] == 'FIRST_EFFECT_UNKNOWN_NO_REPLAY'
    assert admission.run(path, pin, 'admit')['result'] == 'FIRST_EFFECT_UNKNOWN_NO_REPLAY'
    assert calls.count(('activate', 'run')) == 1
    assert all(action == 'status' for action, _ in calls[before:])


@pytest.mark.parametrize('action,outcome', [('acquire', 'REFUSED'), ('commit-decision', 'COMMIT_DECIDED')])
def test_nonacquire_dispatch_is_not_firstwrite_or_migration_pass(admission_plan, action, outcome):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    signer_evidence(plan, action=action, outcome=outcome)
    result = admission.run(path, pin, 'first-effect')
    assert result['result'] == 'FIRST_SUCCESSOR_DISPATCH_RECORDED'
    assert result['business_completion'] == 'NOT_INFERRED_FROM_DISPATCH'


def test_first_effect_receipt_needs_real_dispatch_bytes(admission_plan):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    records = signer_evidence(plan)
    rpc = next(records.glob('rpc-*-result.json'))
    value = json.loads(rpc.read_bytes())
    value['value']['state'] = 'REWRITTEN'
    write_json(rpc, value)
    with pytest.raises(ValueError, match='ACTUAL_DISPATCH_HASHES'):
        admission.run(path, pin, 'first-effect')


@pytest.mark.parametrize('fault', ['stale', 'missing', 'partial', 'identity'])
def test_fresh_old_live_full_fences_required(admission_plan, monkeypatch, fault):
    plan, path, pin, calls = admission_plan
    original = operation.component
    def changed(step, action, loaded, budget, **kwargs):
        value = original(step, action, loaded, budget, **kwargs)
        if step == loaded['admission']['live_fences']:
            if fault == 'stale':
                value['observed_at'] -= 30
            elif fault == 'missing':
                del value['proofs']['NL2']
            elif fault == 'identity':
                value['participants'] = dict(value['participants'], RU=dict(machine_id='f' * 32))
            else:
                value['proofs']['cohort']['outstanding_workloads'] = ['unsettled-worker']
        return value
    monkeypatch.setattr(operation, 'component', changed)
    with pytest.raises(ValueError, match='ADMISSION_'):
        admission.run(path, pin, 'admit')
    assert ('activate', 'run') not in calls
    assert admission.run(path, pin, 'status')['result'] == 'ADMISSION_UNKNOWN_NO_REPLAY'


@pytest.mark.parametrize('remote,offset,accepted', [(True, -.1, True), (False, -.1, False),
                                                  (True, -6, False), (True, .1, False)])
def test_fresh_admission_respects_independent_rpc_clock_bounds(admission_plan, monkeypatch, remote, offset, accepted):
    plan, path, pin, calls = admission_plan
    plan = operation.load_plan(path, pin)
    original_component, original_capture = operation.component, operation.capture_plan
    def captured(loaded):
        value = original_capture(loaded)
        if remote:
            value['proofs']['NL2']['rpc'] = dict(peer=dict(path='/pinned/peer', sha256='d'*64),
                                              observation='closure-proof-nl-two')
        return value
    def observed(step, action, loaded, budget):
        value = original_component(step, action, loaded, budget)
        value['proofs']['NL2']['observed_at'] = time.time()+offset
        return value
    monkeypatch.setattr(operation, 'capture_plan', captured)
    monkeypatch.setattr(operation, 'component', observed)
    if accepted:
        assert admission.live_fences(plan, {}, operation.Budget(plan['expires_at']))['result'] == 'LIVE_FENCES_OBSERVED'
    else:
        with pytest.raises(ValueError, match='ADMISSION_LIVE_PROOF_BINDING'):
            admission.live_fences(plan, {}, operation.Budget(plan['expires_at']))
    assert ('activate', 'run') not in calls


@pytest.mark.parametrize('offset,accepted', [(-.1, True), (-6, False), (.1, False)])
def test_physical_admission_independent_reader_uses_bounded_clock_skew(admission_plan, monkeypatch, offset, accepted):
    plan, path, pin, calls = admission_plan
    plan = operation.load_plan(path, pin)
    plan['controller'] = 'NL1'
    original = operation.component
    def observed(step, action, loaded, budget):
        value = original(step, action, loaded, budget)
        value['proofs']['NL2']['observed_at'] = time.time()+offset
        return value
    monkeypatch.setattr(operation, 'component', observed)
    if accepted:
        assert admission.live_fences(plan, {}, operation.Budget(plan['expires_at']))['result'] == 'LIVE_FENCES_OBSERVED'
    else:
        with pytest.raises(ValueError, match='ADMISSION_LIVE_PROOF_BINDING'):
            admission.live_fences(plan, {}, operation.Budget(plan['expires_at']))
    assert ('activate', 'run') not in calls


def test_admission_fence_window_uses_monotonic_elapsed_time(admission_plan, monkeypatch):
    from types import SimpleNamespace
    plan, path, pin, calls = admission_plan
    plan = operation.load_plan(path, pin)
    ticks = iter((10, 16))
    monkeypatch.setattr(admission, 'time', SimpleNamespace(time=time.time, monotonic=lambda: next(ticks)))
    with pytest.raises(ValueError, match='ADMISSION_FRESH_OLD_LIVE_FENCES'):
        admission.live_fences(plan, {}, operation.Budget(plan['expires_at']))
    assert ('activate', 'run') not in calls


def test_actual_machine_and_existing_successor_refuse(admission_plan, monkeypatch):
    plan, path, pin, calls = admission_plan
    machine = path.parent / 'wrong-machine'
    machine.write_text('f' * 32)
    machine.chmod(0o600)
    monkeypatch.setattr(admission, 'MACHINE_ID', machine)
    with pytest.raises(ValueError, match='ACTUAL_MACHINE'):
        admission.run(path, pin, 'admit')
    monkeypatch.setattr(admission, 'MACHINE_ID', target_apply.MACHINE_ID)
    claim = Path(plan['admission']['authority_root']) / 'successor.json'
    write_json(claim, dict(schema='fc-mesh-successor-admission-v1', operation=plan['operation'],
                           manifest_sha256=plan['manifest_sha256'], expires_at=plan['expires_at'],
                           successor='NL2', plan_sha256='f' * 64))
    with pytest.raises(ValueError, match='LEDGER_OWNER'):
        admission.run(path, pin, 'admit')
    assert ('activate', 'run') not in calls


def test_activation_lost_response_and_completed_repeat(admission_plan, monkeypatch):
    plan, path, pin, calls = admission_plan
    original = operation.component
    def lose_response(step, action, loaded, budget, **kwargs):
        value = original(step, action, loaded, budget, **kwargs)
        if action == 'run' and 'activate' in step[action]:
            raise TimeoutError('response lost after dispatch')
        return value
    monkeypatch.setattr(operation, 'component', lose_response)
    with pytest.raises(TimeoutError):
        admission.run(path, pin, 'admit')
    assert not (Path(plan['state_root']) / 'admission-terminal.json').exists()
    assert admission.run(path, pin, 'admit')['result'] == 'FIRST_EFFECT_NOT_ATTEMPTED'
    assert (Path(plan['state_root']) / 'admission-terminal.json').exists()
    assert calls.count(('activate', 'run')) == 1


def test_durable_death_before_activation_response_recovers(admission_plan):
    plan, path, pin, calls = admission_plan
    process = os.fork()
    if process == 0:
        original = admission.save
        def terminate(destination, value):
            if destination.name == 'admission-terminal.json':
                os.kill(os.getpid(), signal.SIGKILL)
            original(destination, value)
        admission.save = terminate
        admission.run(path, pin, 'admit')
        os._exit(1)
    _, status = os.waitpid(process, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    assert admission.run(path, pin, 'admit')['result'] == 'FIRST_EFFECT_NOT_ATTEMPTED'
    assert ('activate', 'run') not in calls


def test_expiry_only_allows_byte_preserving_historical_status(admission_plan, monkeypatch):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    signer_evidence(plan)
    before = {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 10)
    with pytest.raises(ValueError, match='ORIGINAL_DEADLINE'):
        admission.run(path, pin, 'admit')
    result = admission.run(path, pin, 'first-effect', history=True)
    assert result['result'] == 'FIRST_AUTHORITATIVE_WRITE'
    assert result['mode'] == 'HISTORICAL_READ_ONLY'
    assert before == {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    with pytest.raises(ValueError, match='HISTORY_CANNOT_AUTHORIZE_EFFECTS'):
        admission.run(path, pin, 'admit', history=True)


@pytest.mark.parametrize('defect', ['missing', 'changed'])
@pytest.mark.parametrize('admitted', [False, True])
def test_historical_status_does_not_preflight_unexecuted_live_fence_inputs(admission_plan, monkeypatch, defect, admitted):
    plan, path, pin, calls = admission_plan
    if admitted:
        admission.run(path, pin, 'admit')
    future = path.parent / 'live-only-input'
    if defect == 'missing':
        future.unlink()
    else:
        future.write_bytes(b'changed after retained snapshot')
    before = {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    calls.clear()
    monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 10)
    monkeypatch.setattr(operation, 'preflight_files', lambda *args: pytest.fail('readonly whole-plan preflight'))
    result = admission.run(path, pin, 'status', history=True)
    assert result['result'] == ('FIRST_EFFECT_NOT_ATTEMPTED' if admitted else 'ADMISSION_NOT_STARTED')
    assert result['mode'] == 'HISTORICAL_READ_ONLY'
    assert calls == ([('status', 'status')] if admitted else [])
    assert before == {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}


def test_pre_admission_tampered_target_refuses(admission_plan):
    plan, path, pin, calls = admission_plan
    loaded = operation.load_plan(path, pin)
    target = Path(operation.capture_plan(loaded)['projection']['target']['root'])
    (target / 'state/restricted/floors.json').write_bytes(b'changed floor')
    with pytest.raises(ValueError, match='TARGET_BYTES_CHANGED'):
        admission.run(path, pin, 'admit')
    assert ('activate', 'run') not in calls


def test_new_bounded_cycle_first_write_after_transfer_deadline(admission_plan, monkeypatch):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 1000)
    signer_evidence(plan)
    before = {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    result = admission.run(path, pin, 'first-effect', history=True)
    assert result['result'] == 'FIRST_AUTHORITATIVE_WRITE'
    assert result['kind'] == 'OWNER_ACQUIRED'
    assert result['cycle']['created_at'] > plan['expires_at']
    assert result['cycle']['expires_at'] == result['cycle']['created_at'] + 600
    assert result['native_owner']['result'] == 'OWNER_PRESENT'
    assert before == {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    assert calls.count(('activate', 'run')) == 1


@pytest.mark.parametrize('fault', ['extended', 'wrong-permit', 'late', 'listener', 'wrong-owner'])
def test_cycle_and_native_first_effect_evidence_cannot_be_substituted(admission_plan, fault):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    signer_evidence(plan)
    config, _ = admission.normal_config(operation.load_plan(path, pin))
    records = Path(config['root']) / 'records'
    if fault == 'wrong-owner':
        native = json.loads((Path(config['root']) / 'config/node.json').read_bytes())
        destination = Path(native['state']) / 'owner.json'
        value = json.loads(destination.read_bytes())
        value['expected_state'] = {'different': 'generation'}
    elif fault == 'listener':
        destination = records / 'first-effect-result.json'
        value = json.loads(destination.read_bytes())
        value['kind'] = 'API_START_AND_TLS_LISTEN'
    else:
        destination = records / 'cycles/actual-next-renewal/intent.json'
        value = json.loads(destination.read_bytes())
        if fault == 'extended':
            value['expires_at'] += 1
        elif fault == 'wrong-permit':
            value['admission_sha256'] = 'f' * 64
        else:
            value['created_at'] -= 601
            value['at'] -= 601
            value['expires_at'] -= 601
    write_json(destination, value)
    with pytest.raises(ValueError, match='FIRST_EFFECT_'):
        admission.run(path, pin, 'first-effect')
    assert calls.count(('activate', 'run')) == 1


def test_second_plan_cannot_choose_another_authority_registry(admission_plan):
    plan, path, pin, calls = admission_plan
    admission.run(path, pin, 'admit')
    other = copy.deepcopy(plan)
    other['state_root'] = str(path.parent / 'second-controller')
    Path(other['state_root']).mkdir(mode=0o700)
    template = json.loads(Path(other['capture']['template']['path']).read_bytes())
    template['projection']['target']['root'] = str(path.parent / 'second-target')
    template['projection_sha256'] = operation.digest(transfer.canonical(template['projection']))
    template_path = path.parent / 'second-template.json'
    other['capture']['template'] = dict(path=str(template_path), sha256=write_json(template_path, template))
    registry = path.parent / 'second-authority'
    registry.mkdir(mode=0o700)
    other['admission']['authority_root'] = str(registry)
    destination = path.parent / 'second-plan.json'
    other_pin = write_json(destination, other)
    with pytest.raises(ValueError, match='CANONICAL_AUTHORITY_REGISTRY'):
        admission.run(destination, other_pin, 'admit')
    other['admission']['authority_root'] = plan['admission']['authority_root']
    other_pin = write_json(destination, other)
    with pytest.raises(ValueError, match='LEDGER_OWNER'):
        admission.run(destination, other_pin, 'admit')
    assert calls.count(('activate', 'run')) == 1
    assert not (registry / 'successor.json').exists()


def test_ready_runtime_with_live_invocation_cannot_receive_permit(admission_plan, monkeypatch):
    plan, path, pin, calls = admission_plan
    original = operation.component
    def active_unit(step, action, loaded, budget, **kwargs):
        value = original(step, action, loaded, budget, **kwargs)
        if value.get('result') == 'READY_INACTIVE':
            value['units']['signer'].update(ActiveState='active', MainPID='555')
        return value
    monkeypatch.setattr(operation, 'component', active_unit)
    with pytest.raises(ValueError, match='FRESH_INACTIVE_RUNTIME'):
        admission.run(path, pin, 'admit')
    assert not (Path(plan['state_root']) / 'permit.json').exists()
    assert ('activate', 'run') not in calls


def test_last_read_crossing_deadline_retains_terminal_without_success(admission_plan, monkeypatch):
    plan, path, pin, calls = admission_plan
    original = admission.actual_effect
    def cross_deadline(*args):
        value = original(*args)
        monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 1)
        return value
    monkeypatch.setattr(admission, 'actual_effect', cross_deadline)
    with pytest.raises(ValueError, match='DEADLINE'):
        admission.run(path, pin, 'admit')
    terminal = Path(plan['state_root']) / 'admission-terminal.json'
    retained = terminal.read_bytes()
    monkeypatch.setattr(admission, 'actual_effect', original)
    assert admission.run(path, pin, 'status', history=True)['result'] == 'FIRST_EFFECT_NOT_ATTEMPTED'
    assert terminal.read_bytes() == retained
    assert calls.count(('activate', 'run')) == 1


def test_admission_preflight_refuses_changed_inputs_before_shared_intents(admission_plan):
    plan, path, pin, calls = admission_plan
    root = Path(plan['state_root'])
    before = {item.name: item.read_bytes() for item in root.iterdir()}
    actor = path.parent / 'actor.py'
    actor.write_bytes(actor.read_bytes() + b'\nchanged = True\n')
    with pytest.raises(ValueError, match='CAPTURE_BINDING_REFUSED'):
        admission.run(path, pin, 'admit')
    assert {item.name: item.read_bytes() for item in root.iterdir()} == before
    assert list(Path(plan['admission']['authority_root']).iterdir()) == []
    assert calls == []
