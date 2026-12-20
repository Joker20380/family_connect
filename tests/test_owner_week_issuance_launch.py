"""Synthetic structure/logic contracts, explicitly NOT physical or cryptographic acceptance."""

import copy
import hashlib
import base64
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import uuid

import pytest

from scripts import owner_week_issuance_launch as launch
from scripts import owner_week_issuance_validator as validator
from scripts import owner_week_issuance_acceptance as acceptance
from scripts import owner_week_issuance_execution as execution
from test_owner_week_issuance_observer import evidence as route_evidence


def test_retained_raw_image_keeps_original_hash_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(launch.audit, 'BASE', tmp_path)
    (tmp_path/'RU.img').write_bytes(b'original retained evidence')
    expected = hashlib.sha256(b'original retained evidence').hexdigest()
    assert launch.historical_image_entries('/e/RU.img', retained_sha256=expected) == [
        dict(path='/e/RU.img', category='retained', expected=dict(sha256=expected))]


@pytest.mark.parametrize('wrong_digest', [False, True])
def test_retained_cas_preserves_decoded_hash_without_restore(tmp_path, monkeypatch, wrong_digest):
    monkeypatch.setattr(launch.audit, 'BASE', tmp_path)
    store = tmp_path/'physical-successor-20261210/retained-image-chunks-v1'
    store.mkdir(parents=True)
    checksum = '1'*64
    manifest_path = store.parent/'RU.img.cas.json'
    manifest = dict(schema='fc-private-retained-disk-cas-v1', store=str(store),
        original_archive=str(tmp_path/'RU.img'), decoded_bytes=2147483648,
        decoded_sha256='2'*64, chunks=[checksum]*512)
    launch.sandbox.save(manifest_path, manifest)
    launch.sandbox.save(tmp_path/'RU.storage-cleanup-evening.cas.json',
        dict(manifest=str(manifest_path), manifest_sha256=launch.sha(manifest_path)))
    if wrong_digest:
        with pytest.raises(Exception, match='ISSUANCE_RETAINED_CAS_DIGEST'):
            launch.historical_image_entries('/e/RU.img', retained_sha256='3'*64)
    else:
        entries = launch.historical_image_entries('/e/RU.img', retained_sha256='2'*64)
        assert len(entries) == 4
        assert entries[-2]['category'] == 'retained_cas'
        assert entries[-1] == dict(path='/e/physical-successor-20261210/retained-image-chunks-v1/'+checksum+'.zst',
            category='historical')
        assert not (tmp_path/'RU.img').exists()


def test_native_fixture_never_falls_through_component_only_launch(tmp_path, monkeypatch):
    from types import SimpleNamespace
    (tmp_path / 'source').mkdir()
    (tmp_path / 'source/issuance-sources.json').write_text('{}')
    (tmp_path / 'issuance-mode.json').write_text('{}')
    (tmp_path / 'native-executor.json').touch()
    monkeypatch.setattr(launch.runtime, 'verify_capsule', lambda *args: None)
    monkeypatch.setattr(launch.sandbox, 'run', lambda argv: SimpleNamespace(
        stdout=b'' if 'route' in argv else b'[{"ifname":"lo"}]'))
    monkeypatch.setattr(launch.sandbox, 'boot_guests', lambda *args: pytest.fail('must not launch component rehearsal'))
    with pytest.raises(ValueError, match='NATIVE_FULL_PATH_PREBOOT_REQUIRED'):
        launch.inside(tmp_path)
    assert not (tmp_path / 'run.intent.json').exists()
    assert not (tmp_path / 'boot.intent.json').exists()


def composition(monkeypatch):
    route, records, operation = route_evidence()
    sandbox_operation = 'preview-sandbox-' + '3' * 16
    report = launch.base_report(sandbox_operation)
    boots = {role: str(uuid.uuid4()) for role in launch.issuance.ROLES}
    route['identity'].update(boot=boots['RU'], operation=sandbox_operation)
    route.update(ready_monotonic_ns=2000000000, first_sample=dict(monotonic_ns=2000000000, flows=[]))
    for role in ('NL1', 'NL2'):
        route['receiver_windows'][role]['boot_id'] = boots[role]
        for name, value in records[role].items():
            if name.startswith('process-'):
                value['process']['boot_id'] = boots[role]
    report['predecessor_readback'] = {}
    for role in ('NL1', 'NL2'):
        node = role.lower()
        baseline = dict(records[role]['readback-9'], connection='old-' + role, at=99)
        records[role]['snapshot-baseline.json'] = baseline
        route['receiver_windows'][role].update(initial_record_count=1, initial_records={
            'snapshot-baseline.json': launch.issuance.core.digest(launch.issuance.core.canonical(baseline))})
        old = route['predecessor'][node]
        report['predecessor_readback'][node] = dict(returncode=0, response_sha256=baseline['response_sha256'],
            dispatch=dict(status='PASS', before=old, after=copy.deepcopy(old), flows=[dict(connection=baseline['connection'])]))
    initial, final = {}, {}
    materials = {}
    for phase in ('before', 'after'):
        changed = phase == 'after'
        materials[phase] = dict(nodes={role: dict(gateway=role, anchor_sha256='a' * 64, normal_ttl=14400,
            crl_sequence=2 if changed else 1, minimum_crl=2 if changed else 1, minimum_revision=1,
            crl_sha256=('c' if changed else 'd') * 64, leaf_sha256=('e' if changed else 'f') * 64,
            leaf_expires_at=18000 if changed else 4000, crl_expires_at=18000 if changed else 4000,
            directory_sha256=('a' if changed else 'b') * 64) for role in ('NL1', 'NL2')})
        snapshots = final if changed else initial
        for role in launch.issuance.ROLES:
            snapshots[role] = dict(scope='PHYSICAL', role=role, pid1='systemd', owner_present=False,
                boot_id=boots[role], observed_at=1005 if changed else 1000, observed_monotonic_ns=15500000000,
                phase=phase, publisher=dict(ActiveState='active', InvocationID=phase))
            if changed:
                snapshots[role]['terminal'] = dict(result='CLEANED', operation_id=operation, member_count=4,
                                                   manifest_sha256='a' * 64)
    final['RU']['transaction'] = dict(operation_id=operation, state='COMMITTED', commit_decided=True, first_cause=None)
    monkeypatch.setattr(validator, 'public_materials', lambda reports, **kwargs: materials[reports['RU']['phase']])
    renewal, directory = execution.RENEWAL, execution.DIRECTORY
    units = {name: dict(Id=name, LoadState='loaded', ActiveState='inactive', MainPID='0', Result='success',
        ExecMainStatus='0', InvocationID='', ControlGroup='', LastTriggerUSecMonotonic='0',
        ExecMainStartTimestampMonotonic='0', ExecMainExitTimestampMonotonic='0',
        TriggeredBy=name.replace('.service', '.timer')) for name in execution.UNITS}
    samples = [dict(monotonic_ns=1000000000, boot_id=boots['RU'], units=copy.deepcopy(units))]
    units[directory.replace('.service', '.timer')]['ActiveState'] = 'active'
    samples.append(dict(monotonic_ns=5000000000, boot_id=boots['RU'], units=copy.deepcopy(units)))
    units[renewal].update(MainPID='100', InvocationID='a' * 32, ControlGroup='/system.slice/' + renewal,
                         ExecMainStartTimestampMonotonic='9100000', ExecMainPID='100')
    units[renewal.replace('.service', '.timer')]['LastTriggerUSecMonotonic'] = '9000000'
    units[directory.replace('.service', '.timer')]['ActiveState'] = 'inactive'
    samples.append(dict(monotonic_ns=10000000000, boot_id=boots['RU'], units=copy.deepcopy(units)))
    units[renewal].update(MainPID='0', ExecMainExitTimestampMonotonic='11000000')
    units[directory].update(ExecMainStartTimestampMonotonic='13100000', ExecMainExitTimestampMonotonic='14000000')
    units[directory.replace('.service', '.timer')].update(ActiveState='active', LastTriggerUSecMonotonic='13000000')
    samples.append(dict(monotonic_ns=15000000000, boot_id=boots['RU'], units=copy.deepcopy(units)))
    interpreter = '/opt/apps/family_connect/friends-access/venv/bin/python'
    parent = dict(pid=100, ppid=1, starttime='910', cgroup='0::/system.slice/' + renewal,
        boot_id=boots['RU'], invocation_id='a' * 32, clock_ticks_per_second=100, observed_monotonic_ns=9110000000,
        argv=[interpreter, '-I', launch.issuance.LAUNCHER, '--runtime', launch.runtime.native.RUNTIME,
              '--config', launch.runtime.native.BASE + '/controller-fleet.json'])
    child = dict(parent, pid=101, ppid=100, starttime='920', observed_monotonic_ns=9210000000,
        argv=[interpreter, '-E', '-s', '-B', launch.runtime.native.RUNTIME + '/runtime_controller.py',
              '--config', launch.runtime.native.BASE + '/controller-fleet.json', '--mode', 'scheduled'])
    image = dict(device=1, inode=2, size=3, sha256='e' * 64)
    for process in (parent, child):
        process.update(observation_start_ns=process['observed_monotonic_ns'] - 1000, executable=image,
            fork_no_exec=False, exec_evidence='LINUX_PROC_STABLE_V1', memory_sha256='a' * 64)
    identity = dict(boot=boots['RU'], operation=sandbox_operation, pid=99, starttime='100',
                    units=list(execution.UNITS), connection=':1.55')
    timer = dict(status='PASS', identity=identity, samples=samples, runtime_processes=[parent, child], expected_executable=image,
        process_journal=dict(schema='process-journal-v2', events=[], complete=True, sample_count=2,
            sha256=execution.process_evidence.digest([])),
        transactions=[dict(operation_id=operation, state='COMMITTED', commit_decided=True,
                           monotonic_ns=10500000000, boot_id=boots['RU'])],
        references=dict(identity=identity, referenced=list(execution.UNITS)),
        release=dict(identity=identity, released=list(execution.UNITS), referenced=[]), observer_exited=True)
    from test_owner_week_lifecycle import issuance_document
    timer['process_lifecycle'] = issuance_document(parent, child, boots['RU'], sandbox_operation)
    timer['executable_catalog'] = [dict(path=interpreter, executable=image, interpreter=None),
        dict(path='/usr/bin/systemctl', executable=dict(image, inode=3, sha256='c' * 64), interpreter=None),
        dict(path='/usr/bin/ssh', executable=dict(image, inode=4, sha256='d' * 64), interpreter=None),
        dict(path='/usr/lib/systemd/systemd-executor', executable=dict(image, inode=5, sha256='f' * 64), interpreter=None)]
    closed = {role: dict(window=route['receiver_windows'][role], records=records[role]) for role in records}
    launch.assemble_observations(report, dict(route=route, timer=timer), closed)
    commands = [['systemctl', 'start', directory.replace('.service', '.timer')],
                ['systemctl', 'start', renewal.replace('.service', '.timer')]]
    activations = [dict(command=command, boot_id=boots['RU'], ready_monotonic_ns=2100000000,
        before_monotonic_ns=timestamp, after_monotonic_ns=timestamp + 10000000)
        for command, timestamp in zip(commands, (3000000000, 6000000000))]
    activations[1]['freshness'] = dict(boot_id=boots['RU'], monotonic_ns=5900000000, observed_at=1000)
    report.update(operation=operation, initial_snapshots=initial, final_snapshots=final, activation_commands=commands,
        activations=activations, preservation=dict(pins=42, historical_images=19, retained_failure_images=3, unchanged=True,
            before_sha256='b' * 64, after_sha256='b' * 64), unconfirmed_effects=[], unknown_dispatches=[],
        process_cleanup=True, process_evidence='PASS', flush={role: dict(result='PASS', acknowledged=True) for role in boots},
        cleanup=dict(runtime_removed=True, authority_removed=True, container_absent=True, sockets_removed=True,
                     disks_removed=True, unknown_images_retained=False), status='PASS', actual_scheduled_issuance='PASS',
        native_consumers=dict(renewal='PASS', directory='PASS'),
        guests={role: dict(role=role, boot_id=identity, pid1='systemd', acceleration='kvm') for role, identity in boots.items()})
    from test_owner_week_final_acceptance import final_receipts
    return final_receipts(report)


def test_positive_producer_report_validator_contract_not_physical(monkeypatch):
    report = composition(monkeypatch)
    gates = validator.validate_physical(report)
    report['validator'] = dict(kind='independent-three-vm', complete=True,
        report_sha256=acceptance.report_digest(report), gates=gates)
    assert acceptance.classify(0, report, report['cleanup'])['launcher_exit_code'] == 0


@pytest.mark.parametrize('defect', ['stale-trigger', 'foreign-invocation', 'early-dispatch', 'missing-receiver',
    'unmatched-flow', 'lost-ack', 'repeat-effect', 'cleanup', 'old-starttime', 'foreign-transaction', 'changed-baseline'])
def test_actual_issuance_integration_seam_corruption(monkeypatch, defect):
    report = composition(monkeypatch)
    final = report['timer_observation']['samples'][-1]['units']
    if defect == 'stale-trigger':
        final[execution.RENEWAL.replace('.service', '.timer')]['LastTriggerUSecMonotonic'] = '100'
    elif defect == 'foreign-invocation':
        final[execution.RENEWAL]['InvocationID'] = 'f' * 32
    elif defect == 'early-dispatch':
        report['route_observation']['ready_monotonic_ns'] = 99999999999
    elif defect == 'missing-receiver':
        del report['receiver_records']['NL1']['readback-0']
    elif defect == 'unmatched-flow':
        report['route_observation']['flows'].pop()
    elif defect == 'lost-ack':
        report['receiver_records']['NL1']['dangling.intent.json'] = dict(action='acquire')
    elif defect == 'repeat-effect':
        report['receiver_records']['NL1']['readback-7']['action'] = 'acquire'
    elif defect == 'cleanup':
        report['cleanup']['authority_removed'] = False
    elif defect == 'old-starttime':
        report['runtime_processes'][0]['starttime'] = '1'
    elif defect == 'foreign-transaction':
        report['timer_observation']['transactions'][0]['operation_id'] = 'other'
    elif defect == 'changed-baseline':
        window = report['route_observation']['receiver_windows']['NL1']
        window.update(initial_record_count=1, initial_records={'missing.json': 'd' * 64})
    with pytest.raises(Exception):
        validator.validate_physical(report)


@pytest.mark.parametrize('technical,due_offset,interrupted', [(False, None, False), (True, None, False),
    (False, 320, False), (True, None, True)])
def test_offline_native_full_launcher_composes_initial_schedule_existing_executor_and_reader(tmp_path, monkeypatch, technical, due_offset, interrupted):
    calls = []
    sleeps = []
    clock = [1000000.0]
    operation = 'scheduled-100-0123456789abcdef'
    baseline = dict(root='/home/fc-login/native/initial-fixture-offline', manifest_sha256='1' * 64)
    seed = dict(seed_root=baseline['root'], plan=dict(scope='OFFLINE_ONLY'), plan_sha256='2' * 64)
    cycle = dict(units={execution.RENEWAL: dict(ExecMainExitTimestampMonotonic='100')})
    class OfflineGuest:
        def __init__(self, role):
            self.role = role

        def request(self, action, **kwargs):
            calls.append((self.role, action, kwargs))
            if action == 'login-native-open':
                assert type(kwargs['attempt']) is int and kwargs['attempt'] in (1, 2)
            if action == 'issuance-native-login-ready':
                return dict(status='PAM_AND_TEST_AGENT_OBSERVED', scope='OFFLINE_ONLY')
            if action == 'issuance-native-initial-seed':
                return seed
            if action == 'issuance-native-initial-baseline':
                return baseline
            if action == 'issuance-snapshot':
                return dict(transaction=dict(operation_id=operation)) if self.role == 'RU' else {}
            if action == 'issuance-native-materials':
                return dict(next_due=launch.time.time() + due_offset if due_offset else
                    launch.time.time() + 10000 if technical else 100, scope='OFFLINE_ONLY')
            if action == 'issuance-native-status':
                return dict(units=cycle['units'])
            if action == 'issuance-native-runner-prepare':
                return dict(path='/home/fc-login/native/offline.request.json')
            if action == 'issuance-native-runner-status':
                if interrupted:
                    return dict(running=False, result=None, interruptions=[dict(process_exited=True)])
                return dict(running=False, result=dict(status='NATIVE_TECHNICAL_COMPLETE_NOT_QUALIFIED'
                    if technical else 'NATIVE_CHAIN_ACCEPTED', scope='OFFLINE_ONLY'))
            return dict(scope='OFFLINE_ONLY')
    guests = {role: OfflineGuest(role) for role in launch.issuance.ROLES}
    launch.issuance.write(tmp_path / 'new.json', dict(ports=dict(nl1=52212, nl2=52196)))
    launch.issuance.write(tmp_path / 'native-executor.json', dict(technical_pre_switch=technical))
    monkeypatch.setattr(launch, 'wait_cycle', lambda *args, **kwargs: cycle)
    monkeypatch.setattr(launch, 'wait_native_collect_boundary', lambda root, controller:
        calls.append(('RU', 'offline-collect-boundary', {})) or dict(scope='OFFLINE_ONLY'))
    monkeypatch.setattr(launch, 'native_configuration', lambda root, observations, profile, name:
        dict(scope='DISPOSABLE_NATIVE_QUALIFICATION_ONLY', operation=name))
    monkeypatch.setattr(launch, 'complete_native_execution', lambda root, guests, report, filename:
        dict(report, status='OFFLINE_COMPOSITION_ONLY', completion_filename=filename))
    monkeypatch.setattr(launch, 'wait_native_login_evidence', lambda *args, **kwargs: dict(scope='OFFLINE_ONLY'))
    monkeypatch.setattr(launch.time, 'sleep', lambda seconds: pytest.fail('must not wait for a technical natural due'))
    if due_offset:
        cycle['units'][execution.RENEWAL]['ActiveState'] = 'inactive'
        def sleep(seconds):
            sleeps.append(seconds)
            clock[0] += seconds
        monkeypatch.setattr(launch, 'time', SimpleNamespace(time=lambda: clock[0], monotonic=lambda: clock[0],
            monotonic_ns=lambda: int(clock[0] * 1000000000), time_ns=lambda: int(clock[0] * 1000000000),
            sleep=sleep, strftime=launch.time.strftime, gmtime=launch.time.gmtime))
    if interrupted:
        with pytest.raises(Exception, match='ISSUANCE_NATIVE_TECHNICAL_NOT_COMPLETED_NO_REPLAY'):
            launch.native_initial_execution(tmp_path, guests, dict(scope='OFFLINE_ONLY'))
        assert [entry[1] for entry in calls].count('issuance-native-runner-start') == 1
        return
    report = launch.native_initial_execution(tmp_path, guests, dict(scope='OFFLINE_ONLY'))
    if due_offset:
        assert sleeps == [20]
        assert report['native_due_wait_finished_at'] == 1000020
        assert report['native_initial_schedule']['material']['next_due'] == 1000320
    assert report['status'] == ('NATIVE_TECHNICAL_COMPLETE_NOT_QUALIFIED' if technical else 'OFFLINE_COMPOSITION_ONLY')
    assert [entry[2]['generation'] for entry in calls if entry[1] == 'stage'] == ['old']
    actions = [entry[1] for entry in calls]
    assert actions.index('issuance-native-boundary') < actions.index('issuance-native-initial-seed')
    assert actions.count('issuance-native-boundary') == 6
    assert report['native_boundary_precheck']['configuration']['operation'] is None
    assert report['native_boundary_precheck']['physical_acceptance'] is False
    assert actions.index('issuance-native-initial-routes') < actions.index('issuance-native-initial-seed')
    assert actions.index('offline-collect-boundary') < actions.index('issuance-native-runner-prepare')
    assert [entry[2]['consumer'] for entry in calls if entry[1] == 'issuance-native-initial-schedule'] == ['directory', 'renewal']
    assert [entry[0] for entry in calls if entry[1] == 'issuance-native-initial-expiry'] == list(launch.issuance.ROLES)
    assert [entry[1] for entry in calls].count('issuance-native-runner-start') == 1
    assert calls[-1][1] == ('login-native-close' if technical else 'issuance-native-runner-status')
    if technical:
        assert report['physical_qualification'] is False
        assert 'completion_filename' not in report
    else:
        assert report['completion_filename'] == '/home/fc-login/native/offline.request.json'
    request = next(entry[2]['value'] for entry in calls if entry[1] == 'issuance-native-runner-prepare')
    assert request['production_effects'] is False
    assert request['predecessor_root'] == baseline['root']
    assert not list(tmp_path.glob('*terminal*')) and not list(tmp_path.glob('*ledger*'))


def offline_collect_boundary():
    units = {}
    for service in (execution.RENEWAL, execution.DIRECTORY):
        units[service] = dict(Id=service, LoadState='loaded', ActiveState='inactive', SubState='dead',
            MainPID='0', Result='success', ExecMainStatus='0', ExecMainStartTimestampMonotonic='100',
            ExecMainExitTimestampMonotonic='200')
        timer = service.replace('.service', '.timer')
        units[timer] = dict(Id=timer, LoadState='loaded', ActiveState='active', SubState='waiting')
    return dict(boot_id='11111111-1111-1111-1111-111111111111', monotonic_ns=400000, units=units)


def test_offline_precollect_wait_preserves_busy_observation_without_dispatch(tmp_path, monkeypatch):
    busy = offline_collect_boundary()
    busy['units'][execution.RENEWAL].update(ActiveState='activating', SubState='start', MainPID='19626')
    busy['units'][execution.DIRECTORY.replace('.service', '.timer')].update(ActiveState='inactive', SubState='dead')
    ready = offline_collect_boundary()
    ready['monotonic_ns'] = 600000
    samples = iter([busy, ready])
    calls = []
    class OfflineController:
        def request(self, action, **kwargs):
            calls.append(action)
            return next(samples)
    monkeypatch.setattr(launch.time, 'sleep', lambda delay: None)
    result = launch.wait_native_collect_boundary(tmp_path, OfflineController())
    assert result['scope'] == 'PRECOLLECT_OBSERVATION_NOT_ADMISSION'
    assert result['last'] == ready and result['sample_count'] == 2
    assert calls == ['issuance-native-status'] * 2
    assert len(list(tmp_path.glob('native-collect-boundary-*.json'))) == 2
    assert not list(tmp_path.glob('*intent*')) and not list(tmp_path.glob('*terminal*'))


@pytest.mark.parametrize('defect', ['failed', 'missing', 'exit-failure', 'boot-change', 'timeout'])
def test_offline_precollect_wait_refuses_unknown_or_unhealthy_boundary(tmp_path, monkeypatch, defect):
    initial = offline_collect_boundary()
    initial['units'][execution.RENEWAL].update(ActiveState='activating', SubState='start', MainPID='19626')
    invalid = offline_collect_boundary()
    if defect == 'failed':
        invalid['units'][execution.RENEWAL]['ActiveState'] = 'failed'
    elif defect == 'missing':
        invalid['units'].pop(execution.DIRECTORY)
    elif defect == 'exit-failure':
        invalid['units'][execution.RENEWAL]['ExecMainStatus'] = '1'
    elif defect == 'boot-change':
        invalid['boot_id'] = '22222222-2222-2222-2222-222222222222'
    else:
        invalid = copy.deepcopy(initial)
    invalid['monotonic_ns'] = 600000
    samples = iter([initial, invalid])
    class OfflineController:
        def request(self, action, **kwargs):
            assert action == 'issuance-native-status'
            return next(samples)
    clock = iter([0, 0, 0, 0, 1, 1, 1, 91])
    monkeypatch.setattr(launch.time, 'monotonic', lambda: next(clock))
    monkeypatch.setattr(launch.time, 'sleep', lambda delay: None)
    with pytest.raises((ValueError, TimeoutError), match='ISSUANCE_NATIVE_PRECOLLECT'):
        launch.wait_native_collect_boundary(tmp_path, OfflineController())
    assert not list(tmp_path.glob('*intent*')) and not list(tmp_path.glob('*terminal*'))


def test_historical_native_schedule_snapshot_shape_is_not_live_admission(tmp_path):
    filename = os.environ.get('FC_NATIVE_RETAINED_SCHEDULE')
    if not filename:
        pytest.skip('requires preserved native schedule receipt, never live acceptance')
    sample = json.loads(Path(filename).read_bytes())['cycle']
    class HistoricalController:
        def request(self, action, **kwargs):
            assert action == 'issuance-native-status'
            return sample
    result = launch.wait_native_collect_boundary(tmp_path, HistoricalController())
    assert result['last'] == sample
    assert result['scope'] == 'PRECOLLECT_OBSERVATION_NOT_ADMISSION'


def test_launch_intent_is_create_only(tmp_path):
    path = tmp_path / 'intent.json'
    launch.durable_intent(path, dict(operation='one'))
    with pytest.raises(FileExistsError):
        launch.durable_intent(path, dict(operation='two'))


@pytest.mark.parametrize('defect', [None, 'ack', 'exit', 'timeout'])
def test_graceful_shutdown_requires_request_and_clean_guest_exit(defect):
    from types import SimpleNamespace
    import subprocess
    calls = []
    def request(action, _timeout):
        calls.append(action)
        return {} if defect == 'ack' else dict(accepted=True, mechanism='systemd-poweroff')
    def wait(timeout):
        calls.append(('wait', timeout))
        if defect == 'timeout':
            raise subprocess.TimeoutExpired('offline-qemu', timeout)
        return 1 if defect == 'exit' else 0
    guest = SimpleNamespace(request=request, process=SimpleNamespace(wait=wait))
    if defect:
        with pytest.raises((ValueError, subprocess.TimeoutExpired)):
            launch.graceful_poweroff(guest)
    else:
        assert launch.graceful_poweroff(guest) == 'GRACEFUL_POWEROFF'
    assert calls == ['poweroff'] + ([] if defect == 'ack' else [('wait', 15)])


def test_offline_native_completion_requires_real_logout_and_later_health_calls(tmp_path, monkeypatch):
    calls = []
    def owner(label, attempt):
        return dict(operation=label, expires_at=10000, ports=dict(nl1=12001, nl2=12002), plan_sha256='1' * 64,
            boot_id='offline-boot', pid=100 + attempt, starttime=attempt, unit=dict(InvocationID=str(attempt)))
    initial = {role: dict(scope='OFFLINE_ONLY') for role in launch.issuance.ROLES}
    initial['RU']['transaction'] = dict(operation_id='scheduled-offline-first')
    later = copy.deepcopy(initial)
    later['RU']['transaction'] = dict(operation_id='scheduled-offline-later', state='COMMITTED')
    class OfflineController:
        def request(self, action, **kwargs):
            calls.append((action, kwargs))
            if action == 'issuance-native-login-capture':
                attempt = kwargs['attempt']
                return dict(status='LIVE_OWNERS_AND_PAM_CAPTURED', owners={label: owner(label, attempt) for label in ('old', 'new')})
            if action == 'issuance-native-login-closed':
                return dict(status='PAM_LOGOUT_AND_BOTH_OWNERS_EXITED', scope='OFFLINE_ONLY')
            if action == 'issuance-native-login-ready':
                return dict(status='PAM_AND_TEST_AGENT_OBSERVED', scope='OFFLINE_ONLY')
            if action == 'issuance-native-materials':
                return dict(next_due=0, material=dict(scope='OFFLINE_ONLY', reports=kwargs['reports']))
            if action == 'issuance-native-clock':
                return dict(scope='OFFLINE_ONLY')
            if action == 'issuance-native-status':
                return dict(units={name: dict(MainPID='0', Result='success', ExecMainStatus='0',
                    ExecMainExitTimestampMonotonic='100') for name in (execution.RENEWAL, execution.DIRECTORY)})
            if action == 'issuance-snapshot':
                return later['RU']
            assert action in ('login-native-close', 'login-native-open')
            return dict(scope='OFFLINE_ONLY')
    controller = OfflineController()
    snapshots = iter((initial, later))
    monkeypatch.setattr(launch, 'snapshots', lambda *args: next(snapshots))
    monkeypatch.setattr(launch, 'wait_cycle', lambda *args, **kwargs: calls.append(('automatic-directory', kwargs)))
    monkeypatch.setattr(launch.issuance, 'verify_material_change', lambda before, after:
        calls.append(('offline-material-change', dict(before=before, after=after))))
    def offline_export(root, guest, filename, label, **kwargs):
        calls.append(('offline-export', dict(label=label, **kwargs)))
        return dict(scope='OFFLINE_ONLY', physical_acceptance=False)
    monkeypatch.setattr(launch, 'export_native_readback', offline_export)
    report = launch.complete_native_execution(tmp_path, {role: controller for role in launch.issuance.ROLES},
        {}, '/offline/request.json')
    assert report['status'] == 'NATIVE_EXECUTION_COMPLETE_UNVALIDATED'
    assert sum(action == 'issuance-native-clock' for action, arguments in calls) == 6
    assert [arguments['attempt'] for action, arguments in calls if action == 'login-native-close'] == [1, 2]
    assert [arguments['attempt'] for action, arguments in calls if action == 'login-native-open'] == [2]
    assert [arguments['label'] for action, arguments in calls if action == 'offline-export'] == ['accepted', 'relogin', 'next-week']
    assert next(arguments for action, arguments in calls if action == 'offline-export' and arguments['label'] == 'next-week')['next_week'] is True
    assert all(not action.startswith('issuance-activate') for action, arguments in calls)


@pytest.mark.parametrize('bad', [None, 'offset', 'digest', 'early_eof'])
def test_offline_native_readback_export_verifies_every_chunk(tmp_path, bad):
    raw = launch.issuance.core.canonical(dict(scope='OFFLINE_ONLY', padding='x' * 70000))
    checksum = launch.issuance.core.digest(raw)
    record = dict(path='/guest/native-readback-0123456789abcdef.json', sha256=checksum, bytes=len(raw))
    class OfflineGuest:
        def request(self, action, **kwargs):
            if action == 'issuance-native-generation-read':
                return dict(artifacts=dict(reader=record), scope='OFFLINE_ONLY')
            assert action == 'issuance-native-artifact-read'
            offset = kwargs['offset']
            chunk = raw[offset:offset + 65536]
            end = offset + len(chunk)
            return dict(offset=offset + (1 if bad == 'offset' else 0), data=base64.b64encode(chunk).decode(),
                next_offset=None if end == len(raw) or bad == 'early_eof' else end,
                sha256='0' * 64 if bad == 'digest' else checksum)
    if bad:
        with pytest.raises(Exception, match='ISSUANCE_NATIVE_EXPORT_SEQUENCE'):
            launch.export_native_readback(tmp_path, OfflineGuest(), '/offline/input.json', 'accepted')
    else:
        result = launch.export_native_readback(tmp_path, OfflineGuest(), '/offline/input.json', 'accepted')
        assert (tmp_path / result['exports']['reader']['path']).read_bytes() == raw
        with pytest.raises(FileExistsError):
            launch.export_native_readback(tmp_path, OfflineGuest(), '/offline/input.json', 'accepted')


@pytest.mark.parametrize('closed,status', [(False, 'NOT_APPLIED'), (True, 'VM_POWEROFF')])
def test_native_login_wait_never_accepts_exit0_or_vm_shutdown(closed, status):
    class OfflineGuest:
        def request(self, *args, **kwargs):
            return dict(status=status, returncode=0)
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_LOGIN_EVIDENCE_UNKNOWN'):
        launch.wait_native_login_evidence(OfflineGuest(), '/offline/request.json', 1, closed=closed)


def test_native_host_never_qualifies_source_only_or_missing_run(tmp_path):
    result = dict(status='SOURCE_ONLY', physical_attempts=0)
    launch.sandbox.save(tmp_path / 'result.json', result)
    launch.sandbox.save(tmp_path / 'native-host-input.json', dict(producer_sha256=launch.sha(tmp_path / 'result.json'),
        inside_exit_code=0, shutdown=dict(container_absent=True, runner_exited=True, errors=[]),
        preservation=dict(unchanged=True, pins=42)))
    with pytest.raises(Exception, match='NATIVE_PHYSICAL_PATH_INCOMPLETE'):
        launch.validate_native_file(tmp_path / 'native-host-input.json')


def test_native_initial_owner_login_unit_preserves_original_configuration():
    unit = execution.native_initial_owner_unit('/home/fc-login/native/offline/owner-package', '1' * 64)
    assert 'WantedBy=default.target' in unit and 'Requires=fc-native-test-agent.service' in unit
    assert '--sha256 ' + '1' * 64 in unit and 'TimeoutStopSec=infinity' in unit
    assert 'SendSIGKILL=no' in unit and 'KillMode=mixed' in unit
    assert 'refresh' not in unit and 'renew' not in unit


def test_native_historical_preservation_checks_bytes_without_renewing_admission(tmp_path):
    import os
    tmp_path.chmod(0o700)
    files = {}
    for index in range(42):
        filename = 'historical-' + str(index) + '.json'
        path = tmp_path / filename
        launch.sandbox.save(path, dict(scope='OFFLINE_EXPIRED_PIN', expires_at=1))
        files[filename] = launch.issuance.core.binding(path)
    trust = dict(schema=launch.issuance.core.TRUST_SCHEMA, root=str(tmp_path), uid=os.getuid(), gid=os.getgid(), files=files)
    observed = launch.historical_pin_snapshot(trust)
    assert observed['scope'] == 'HISTORICAL_PIN_PRESERVATION_ONLY' and observed['predecessor_admission'] is False
    assert observed['files'] == files
    (tmp_path / 'historical-0.json').write_bytes(b'changed')
    with pytest.raises(Exception, match='FILE_HASH'):
        launch.historical_pin_snapshot(trust)


def test_substantive_validation_does_not_forge_future_cleanup(monkeypatch):
    report = composition(monkeypatch)
    del report['cleanup']
    del report['flush']
    del report['process_cleanup']
    assert 'RUNTIME_AND_AUTHORITY_CLEANUP' not in validator.validate_substantive(report)
    with pytest.raises(Exception):
        validator.validate_physical(report)


def test_final_image_builder_exports_verified_boot_pair(tmp_path):
    specification = importlib.util.spec_from_file_location('issuance_image_builder',
        Path(__file__).parent / 'fixtures/owner_week_issuance_images_preboot.py')
    builder = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(builder)
    source = tmp_path / 'clean-base/boot'
    source.mkdir(parents=True)
    for name in ('vmlinuz-fixture', 'initrd.img-fixture'):
        (source / name).write_bytes(name.encode())
    result = builder.stage_boot(tmp_path)
    assert result == {name: launch.sha(tmp_path / 'boot' / name) for name in result}
    assert set(result) == {'vmlinuz-fixture', 'initrd.img-fixture'}
    with pytest.raises(FileExistsError):
        builder.stage_boot(tmp_path)


def test_publisher_readiness_requires_changed_actual_directory(monkeypatch):
    snapshots = iter([dict(directory='original', publisher=dict(ActiveState='active')),
                      dict(directory='published', publisher=dict(ActiveState='active'))])
    monkeypatch.setattr(validator, 'snapshot_role', lambda role: next(snapshots))
    monkeypatch.setattr(execution.time, 'sleep', lambda delay: None)
    assert execution.publisher_ready('NL1', 'original')['snapshot']['directory'] == 'published'


def test_failed_publisher_cannot_start_timer_sequence(monkeypatch):
    monkeypatch.setattr(validator, 'snapshot_role', lambda role: dict(directory='original', publisher=dict(ActiveState='failed')))
    with pytest.raises(Exception, match='ISSUANCE_PUBLISHER_FAILED'):
        execution.publisher_ready('NL2', 'original')
