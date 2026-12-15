"""Synthetic structure/logic contracts, explicitly NOT physical or cryptographic acceptance."""

import copy
import importlib.util
from pathlib import Path
import uuid

import pytest

from scripts import owner_week_issuance_launch as launch
from scripts import owner_week_issuance_validator as validator
from scripts import owner_week_issuance_acceptance as acceptance
from scripts import owner_week_issuance_execution as execution
from test_owner_week_issuance_observer import evidence as route_evidence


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


def test_offline_native_full_launcher_composes_initial_schedule_existing_executor_and_reader(tmp_path, monkeypatch):
    calls = []
    operation = 'scheduled-100-0123456789abcdef'
    baseline = dict(root='/home/fc-login/native/initial-fixture-offline', manifest_sha256='1' * 64)
    seed = dict(seed_root=baseline['root'], plan=dict(scope='OFFLINE_ONLY'), plan_sha256='2' * 64)
    cycle = dict(units={execution.RENEWAL: dict(ExecMainExitTimestampMonotonic='100')})
    class OfflineGuest:
        def __init__(self, role):
            self.role = role

        def request(self, action, **kwargs):
            calls.append((self.role, action, kwargs))
            if action == 'issuance-native-initial-seed':
                return seed
            if action == 'issuance-native-initial-baseline':
                return baseline
            if action == 'issuance-snapshot':
                return dict(transaction=dict(operation_id=operation)) if self.role == 'RU' else {}
            if action == 'issuance-native-materials':
                return dict(next_due=100, scope='OFFLINE_ONLY')
            if action == 'issuance-native-runner-prepare':
                return dict(path='/home/fc-login/native/offline.request.json')
            if action == 'issuance-native-runner-status':
                return dict(running=False, result=dict(status='NATIVE_CHAIN_ACCEPTED', scope='OFFLINE_ONLY'))
            return dict(scope='OFFLINE_ONLY')
    guests = {role: OfflineGuest(role) for role in launch.issuance.ROLES}
    launch.issuance.write(tmp_path / 'new.json', dict(ports=dict(nl1=52212, nl2=52196)))
    monkeypatch.setattr(launch, 'wait_cycle', lambda *args, **kwargs: cycle)
    monkeypatch.setattr(launch, 'native_configuration', lambda root, observations, profile, name:
        dict(scope='DISPOSABLE_NATIVE_QUALIFICATION_ONLY', operation=name))
    report = launch.native_initial_execution(tmp_path, guests, dict(scope='OFFLINE_ONLY'))
    assert report['status'] == 'NATIVE_CHAIN_ACCEPTED_NOT_FULL_QUALIFICATION'
    assert [entry[2]['generation'] for entry in calls if entry[1] == 'stage'] == ['old']
    assert [entry[2]['consumer'] for entry in calls if entry[1] == 'issuance-native-initial-schedule'] == ['directory', 'renewal']
    assert [entry[0] for entry in calls if entry[1] == 'issuance-native-initial-expiry'] == list(launch.issuance.ROLES)
    assert [entry[1] for entry in calls].count('issuance-native-runner-start') == 1
    assert calls[-1][1] == 'issuance-native-generation-read'
    request = next(entry[2]['value'] for entry in calls if entry[1] == 'issuance-native-runner-prepare')
    assert request['production_effects'] is False
    assert request['predecessor_root'] == baseline['root']
    assert not list(tmp_path.glob('*terminal*')) and not list(tmp_path.glob('*ledger*'))


def test_launch_intent_is_create_only(tmp_path):
    path = tmp_path / 'intent.json'
    launch.durable_intent(path, dict(operation='one'))
    with pytest.raises(FileExistsError):
        launch.durable_intent(path, dict(operation='two'))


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
