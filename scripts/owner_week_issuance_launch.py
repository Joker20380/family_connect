"""One-shot actual issuance entrypoints; consumes final role images without rebuilding them."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_acceptance as acceptance
from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_validator as validator
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_preservation_audit as audit


NATIVE_PRECOLLECT_LEAD_SECONDS = 300


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def durable_intent(path, value):
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, 'wb', closefd=False) as stream:
            stream.write(issuance.core.canonical(value))
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(descriptor)
    directory = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def snapshots(guests, operation=None):
    return {role: guest.request('issuance-snapshot', operation=operation) for role, guest in guests.items()}


def native_materials(guests, reports, *, before=None):
    started = time.monotonic_ns()
    clocks = {role: guests[role].request('issuance-native-clock') for role in issuance.ROLES}
    sandbox.require(time.monotonic_ns() - started < 15_000_000_000, 'ISSUANCE_NATIVE_CLOCK_COLLECTION_STALE')
    request = dict(reports=reports, clocks=clocks)
    if before is not None:
        request['before'] = before
    return guests['RU'].request('issuance-native-materials', **request)


def wait_cycle(controller, consumer, activation, *, after_exit=0, timeout=100, status_action='issuance-status'):
    service = execution.DIRECTORY if consumer == 'directory' else execution.RENEWAL
    timer = service.replace('.service', '.timer')
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        sample = controller.request(status_action, _timeout=20)
        state = sample['units'][service]
        sandbox.require(state['ActiveState'] != 'failed', 'ISSUANCE_SERVICE_FAILED:' + consumer)
        start = int(state['ExecMainStartTimestampMonotonic'])
        if start > max(activation['after_monotonic_ns'] // 1000, after_exit) and state['MainPID'] == '0':
            sandbox.require(state['Result'] == 'success' and state['ExecMainStatus'] == '0' and
                int(state['ExecMainExitTimestampMonotonic']) >= start and
                int(sample['units'][timer]['LastTriggerUSecMonotonic']) >= activation['after_monotonic_ns'] // 1000,
                'ISSUANCE_AUTOMATIC_CYCLE_UNCONFIRMED:' + consumer)
            return sample
        time.sleep(.2)
    raise TimeoutError('ISSUANCE_CYCLE_DEADLINE:' + consumer)


def wait_native_collect_boundary(root, controller):
    deadline = time.monotonic() + 90
    previous = None
    count = 0
    while time.monotonic() < deadline:
        started = time.monotonic()
        sample = controller.request('issuance-native-status', _timeout=20)
        finished = time.monotonic()
        durable_intent(Path(root) / ('native-collect-boundary-' + str(count) + '.json'), sample)
        count += 1
        sandbox.require(finished < deadline and 0 <= finished - started < 15,
                        'ISSUANCE_NATIVE_PRECOLLECT_OBSERVATION_STALE')
        sandbox.require(isinstance(sample, dict) and set(sample.get('units', {})) == set(execution.UNITS) and
            isinstance(sample.get('boot_id'), str) and str(uuid.UUID(sample['boot_id'])) == sample['boot_id'] and
            type(sample.get('monotonic_ns')) is int and sample['monotonic_ns'] > 0,
            'ISSUANCE_NATIVE_PRECOLLECT_INCOMPLETE')
        sandbox.require(previous is None or sample['boot_id'] == previous['boot_id'] and
            sample['monotonic_ns'] > previous['monotonic_ns'], 'ISSUANCE_NATIVE_PRECOLLECT_CLOCK_CHANGED')
        units = sample['units']
        sandbox.require(all(value.get('Id') == name and value.get('LoadState') == 'loaded' and
            value.get('ActiveState') != 'failed' for name, value in units.items()), 'ISSUANCE_NATIVE_PRECOLLECT_UNIT_FAILED')
        ready = True
        for service in (execution.RENEWAL, execution.DIRECTORY):
            state = units[service]
            timer = units[service.replace('.service', '.timer')]
            idle = state.get('ActiveState') == 'inactive' and state.get('SubState') == 'dead' and state.get('MainPID') == '0'
            if idle:
                started_us = state.get('ExecMainStartTimestampMonotonic', '')
                exited_us = state.get('ExecMainExitTimestampMonotonic', '')
                sandbox.require(state.get('Result') == 'success' and state.get('ExecMainStatus') == '0' and
                    isinstance(started_us, str) and started_us.isdecimal() and
                    isinstance(exited_us, str) and exited_us.isdecimal() and
                    0 <= int(started_us) <= int(exited_us) <= sample['monotonic_ns'] // 1000,
                    'ISSUANCE_NATIVE_PRECOLLECT_WRITER_RESULT')
            ready = ready and idle and timer.get('ActiveState') == 'active' and timer.get('SubState') == 'waiting'
        if ready:
            return dict(scope='PRECOLLECT_OBSERVATION_NOT_ADMISSION', sample_count=count, last=sample)
        previous = sample
        time.sleep(.2)
    raise TimeoutError('ISSUANCE_NATIVE_PRECOLLECT_IDLE_TIMEOUT')


def graceful_poweroff(guest):
    response = guest.request('poweroff', _timeout=5)
    sandbox.require(response == dict(accepted=True, mechanism='systemd-poweroff'),
                    'ISSUANCE_POWEROFF_REQUEST_UNCONFIRMED')
    sandbox.require(guest.process.wait(timeout=15) == 0, 'ISSUANCE_POWEROFF_NONZERO_EXIT')
    return 'GRACEFUL_POWEROFF'


def base_report(operation):
    return dict(status='FAIL', selected_native_consumer='actual-issuance', actual_scheduled_issuance='NOT_RUN',
        process_evidence='UNKNOWN', renewal_dispatch_attempted=False,
        sandbox_operation=operation, production_connections=0, production_mutations=0, physical_attempts=1,
        native_consumers=dict(renewal='NOT_RUN', directory='NOT_RUN'), activation_commands=[], activations=[],
        runtime=dict(modules=14, source_sha256=runtime.native.SOURCE_SHA, launcher_sha256=issuance.LAUNCHER_SHA, ttl=14400),
        guests={}, unconfirmed_effects=['PHYSICAL_OUTCOME_NOT_YET_VALIDATED'], unknown_dispatches=[])


def native_image_custody(root):
    from scripts import owner_week_production_contract as contract
    from scripts.owner_week_issuance_images import native_specification
    root = Path(root)
    sandbox.require((root / 'native-preparation-custody.json').is_file(), 'NATIVE_FULL_PATH_PREBOOT_REQUIRED')
    sandbox.require(native_specification(root) is not None, 'ISSUANCE_NATIVE_SCOPE')
    contract.verify_sources()
    prepared = issuance.read(root / 'final-images.json')
    capsule = issuance.read(root / 'source/issuance-sources.json')
    custody = issuance.read(root / 'native-preparation-custody.json')
    runtime.verify_capsule(root / 'source', capsule)
    sandbox.require(custody['network']['mode'] == 'none' and custody['network']['host_interfaces'] == ['lo'] and
        custody['network']['published_ports'] == [] and custody['mounts'] == custody['approved_mounts'] and
        custody['source_capsule_sha256'] == issuance.core.digest(issuance.core.canonical(capsule)) and
        prepared['final_role_images'] == 'PASS', 'ISSUANCE_NATIVE_PREPARATION_CUSTODY')
    return prepared, capsule, custody


def native_configuration(root, observations, runtime_bindings, operation):
    from scripts import owner_week_operator_approval as approval
    from scripts import owner_week_production_backend as backend
    root = Path(root)
    prepared, capsule, custody = native_image_custody(root)
    specification = issuance.read(root / 'native-executor.json')
    technical = specification.get('technical_pre_switch', False)
    sandbox.require(type(technical) is bool, 'ISSUANCE_NATIVE_TECHNICAL_MODE')
    runner_sha = capsule['scripts/owner_week_issuance_execution.py']
    runner = observations['RU'].get('runner')
    sandbox.require(type(runner) is dict and set(runner) == {'path', 'sha256', 'uid', 'gid', 'mode'} and
        runner['path'] == '/opt/fc-source/scripts/owner_week_issuance_execution.py' and
        runner['sha256'] == runner_sha and type(runner['uid']) is int and runner['uid'] > 0 and
        type(runner['gid']) is int and runner['gid'] > 0 and runner['mode'] == 0o644,
        'ISSUANCE_NATIVE_RUNNER_BINDING')
    authority = {value['offline']['hashes']['etc/fc-native-authority.pem'] for value in prepared['roles'].values()}
    sandbox.require(len(authority) == 1, 'ISSUANCE_NATIVE_IMAGE_AUTHORITY_DIVERGED')
    authority_sha = next(iter(authority))
    targets, images = {}, {}
    for role, links in sandbox.NATIVE_LINKS.items():
        image = prepared['roles'][role]
        observed = observations[role]
        sandbox.require(image['source_capsule'] == capsule and image['custody']['native_disposable'] is True and
            image['offline']['native_disposable'] is True and image['custody']['foreign_private_keys'] is False and
            image['offline']['foreign_private_keys'] is False and
            image['custody']['private_key_files'] == image['offline']['private_key_files'],
            'ISSUANCE_NATIVE_IMAGE_CREDENTIAL_CENSUS')
        target = dict(role=role, boot_id=observed['boot_id'],
            host_public_sha256=image['offline']['hashes']['etc/fc-native-host.pub'],
            links={mac: dict(address=address, peer=peer) for unused_name, mac, address, peer, unused_backend in links})
        approval.verify_disposable_network(observed, target, authority_sha, int(time.time()))
        targets[role] = target
        images[role] = dict(role=role, boot_id=target['boot_id'],
            source_capsule_sha256=issuance.core.digest(issuance.core.canonical(runtime.executor_source_manifest(capsule))),
            runner_sha256=runner_sha, foreign_credentials=[], private_key_files=image['custody']['private_key_files'],
            network=custody['network'], mounts=custody['mounts'],
            full_source_capsule_sha256=issuance.core.digest(issuance.core.canonical(capsule)),
            offline_image_sha256=issuance.read(root / 'launch.intent.json')['images'][role])
    return dict(scope=approval.DISPOSABLE_SCOPE, operation=operation, technical_pre_switch=technical,
        fixture_operation=issuance.read(root / 'issuance-mode.json')['operation'],
        network_mode='QEMU_DIRECT_LINKS_NO_DEFAULT_ROUTE', production_credentials=[],
        preparation_custody_sha256=issuance.core.digest(issuance.core.canonical(custody)),
        authority_sha256=authority_sha, source_capsule=capsule, runtime_bindings=runtime_bindings,
        runner=runner,
        targets=targets, image_preboot=images, approved_mounts=custody['approved_mounts'],
        concurrency_probe=None if technical else dict(stage='PREPARE_NEW_GENERATION', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK'),
        interruptions=[] if technical else [dict(stage='PREPARE_NEW_GENERATION', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK'),
            dict(stage='PREPARE_NEW_GENERATION', index=1, boundary='COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL'),
            dict(stage='STAGE_NEW_ROUTE', index=0, boundary='COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL'),
            dict(stage='SWITCH_CONSUMERS', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK')],
        credential_public_keys=[observations['RU']['operator_public_key']])


def native_boundary_configuration(root, guests, profile, label, operation):
    sandbox.require(label in ('initial', 'admission'), 'ISSUANCE_NATIVE_BOUNDARY_LABEL')
    observations = {role: guest.request('issuance-native-boundary') for role, guest in guests.items()}
    sandbox.save(Path(root) / ('native-' + label + '-boundaries.json'), observations)
    return native_configuration(root, observations, profile, operation)


def wait_native_login(controller):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        observed = controller.request('issuance-native-login-ready')
        if observed['status'] == 'PAM_AND_TEST_AGENT_OBSERVED':
            return observed
        sandbox.require(observed['status'] == 'WAITING_FOR_PAM_USER_MANAGER_AND_AGENT',
                        'ISSUANCE_NATIVE_PAM_OBSERVATION_UNKNOWN')
        time.sleep(.2)
    raise TimeoutError('ISSUANCE_NATIVE_PAM_NOT_READY')


def wait_native_login_evidence(controller, filename, attempt, *, closed=False):
    action = 'issuance-native-login-closed' if closed else 'issuance-native-login-capture'
    expected = 'PAM_LOGOUT_AND_BOTH_OWNERS_EXITED' if closed else 'LIVE_OWNERS_AND_PAM_CAPTURED'
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        observed = controller.request(action, filename=filename, attempt=attempt)
        if observed['status'] == expected:
            return observed
        sandbox.require(observed['status'] in ('WAITING_FOR_PAM_AND_OWNER_DRAIN', 'WAITING_FOR_WRITER_DRAIN',
            'WAITING_FOR_LOGIN_OWNERS'), 'ISSUANCE_NATIVE_LOGIN_EVIDENCE_UNKNOWN')
        time.sleep(.2)
    raise TimeoutError('ISSUANCE_NATIVE_LOGIN_DRAIN_DEADLINE')


def export_native_readback(root, controller, filename, label, *, next_week=False):
    result = controller.request('issuance-native-next-week-read' if next_week else 'issuance-native-generation-read',
        filename=filename, _timeout=130)
    destination = Path(root) / 'native-evidence' / label
    destination.mkdir(mode=0o700, parents=True)
    exports = {}
    for kind, record in result['artifacts'].items():
        sandbox.require(kind in ('reader', 'receipt') and 0 < record['bytes'] <= 32 * 1024**2,
                        'ISSUANCE_NATIVE_EXPORT_SCOPE')
        path = destination / (kind + '.json')
        offset, digest = 0, hashlib.sha256()
        with path.open('xb') as output:
            path.chmod(0o600)
            while offset is not None:
                chunk = controller.request('issuance-native-artifact-read', filename=filename, record=record, offset=offset)
                raw = base64.b64decode(chunk['data'], validate=True)
                expected = offset + len(raw)
                sandbox.require(chunk['offset'] == offset and chunk['sha256'] == record['sha256'] and
                    0 < len(raw) <= 65536 and expected <= record['bytes'] and
                    chunk['next_offset'] == (None if expected == record['bytes'] else expected),
                    'ISSUANCE_NATIVE_EXPORT_SEQUENCE')
                output.write(raw)
                digest.update(raw)
                offset = chunk['next_offset']
            output.flush()
            os.fsync(output.fileno())
        sandbox.require(path.stat().st_size == record['bytes'] and digest.hexdigest() == record['sha256'],
                        'ISSUANCE_NATIVE_EXPORT_DIGEST')
        exports[kind] = dict(path=str(path.relative_to(root)), sha256=digest.hexdigest(), bytes=record['bytes'])
    return dict(result, exports=exports)


def complete_native_execution(root, guests, report, filename):
    controller = guests['RU']
    report['native_generation_readback'] = export_native_readback(root, controller, filename, 'accepted')
    report['native_phase'] = 'REAL_LOGOUT_RELOGIN'
    captured = wait_native_login_evidence(controller, filename, 1)
    close = controller.request('login-native-close', attempt=1)
    closed = wait_native_login_evidence(controller, filename, 1, closed=True)
    opened = controller.request('login-native-open', attempt=2)
    ready = wait_native_login(controller)
    restored = wait_native_login_evidence(controller, filename, 2)
    for label in ('old', 'new'):
        before, after = captured['owners'][label], restored['owners'][label]
        sandbox.require(all(before[field] == after[field] for field in ('operation', 'expires_at', 'ports', 'plan_sha256', 'boot_id')) and
            (before['pid'], before['starttime']) != (after['pid'], after['starttime']) and
            before['unit']['InvocationID'] != after['unit']['InvocationID'], 'ISSUANCE_NATIVE_RELOGIN_IDENTITY')
    report['native_login_lifecycle'] = dict(before=captured, close=close, closed=closed,
        opened=opened, ready=ready, after=restored)
    report['native_relogin_readback'] = export_native_readback(root, controller, filename, 'relogin')
    report['native_phase'] = 'INTERMEDIATE_NATURAL_RENEWAL'
    initial = snapshots(guests)
    report['native_accepted_snapshot'] = initial
    current = native_materials(guests, initial)
    report['native_accepted_material'] = current
    previous_operation = initial['RU']['transaction']['operation_id']
    deadline = time.monotonic() + 10000
    while time.time() < current['next_due'] - 10:
        sandbox.require(time.monotonic() < deadline, 'ISSUANCE_NATIVE_INTERMEDIATE_DUE_WAIT_EXHAUSTED')
        time.sleep(min(30, max(.1, current['next_due'] - 10 - time.time())))
        status = controller.request('issuance-native-status')
        sandbox.require(all(value['ActiveState'] != 'failed' for value in status['units'].values()),
                        'ISSUANCE_NATIVE_INTERMEDIATE_SERVICE_FAILED')
    while True:
        sandbox.require(time.monotonic() < deadline, 'ISSUANCE_NATIVE_INTERMEDIATE_RENEWAL_MISSING')
        status = controller.request('issuance-native-status')
        current_ru = controller.request('issuance-snapshot')
        operation = current_ru.get('transaction', {}).get('operation_id')
        if operation != previous_operation and operation and current_ru['transaction']['state'] == 'COMMITTED' and all(
                status['units'][name]['MainPID'] == '0' and status['units'][name]['Result'] == 'success' and
                status['units'][name]['ExecMainStatus'] == '0' for name in (execution.RENEWAL, execution.DIRECTORY)):
            wait_cycle(controller, 'directory', dict(after_monotonic_ns=int(
                status['units'][execution.RENEWAL]['ExecMainExitTimestampMonotonic']) * 1000),
                status_action='issuance-native-status')
            break
        time.sleep(1)
    report['native_post_renewal_snapshot'] = snapshots(guests, operation)
    report['native_post_renewal_material'] = native_materials(guests, report['native_post_renewal_snapshot'])
    issuance.verify_material_change(current['material'], report['native_post_renewal_material']['material'])
    report['native_phase'] = 'FRESH_NEXT_WEEK_PREDECESSOR_READBACK'
    report['native_next_week_readback'] = export_native_readback(root, controller, filename, 'next-week', next_week=True)
    report['native_final_status'] = controller.request('issuance-native-status')
    sandbox.require(all(report['native_final_status']['units'][name]['MainPID'] == '0'
        for name in (execution.RENEWAL, execution.DIRECTORY)), 'ISSUANCE_NATIVE_FINAL_WRITERS_PRESENT')
    report['native_final_close'] = controller.request('login-native-close', attempt=2)
    report['native_final_logout'] = wait_native_login_evidence(controller, filename, 2, closed=True)
    report['native_phase'] = 'FULL_PATH_REQUIRES_INDEPENDENT_HOST_VALIDATION'
    report['status'] = 'NATIVE_EXECUTION_COMPLETE_UNVALIDATED'
    sandbox.save(Path(root) / 'native-execution.json', report)
    return report


def native_initial_execution(root, guests, report):
    initial_started = time.monotonic_ns()
    controller = guests['RU']
    report['native_scope'] = 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY'
    specification = issuance.read(Path(root) / 'native-executor.json')
    technical = specification.get('technical_pre_switch', False)
    sandbox.require(type(technical) is bool, 'ISSUANCE_NATIVE_TECHNICAL_MODE')
    component = specification.get('tail_component', False)
    sandbox.require(type(component) is bool and (not component or technical), 'TAIL_COMPONENT_TECHNICAL_ONLY')
    report['native_phase'] = 'PAM_AND_INITIAL_OWNER'
    report['native_login_prepare'] = controller.request('login-native-prepare')
    report['native_login_open'] = controller.request('login-native-open', attempt=1)
    report['native_login_ready'] = wait_native_login(controller)
    report['native_initial_owner'] = controller.request('stage', generation='old')
    report['native_publishers'] = {role: guest.request('issuance-start-components') for role, guest in guests.items()}
    report['native_consumers_initial'] = {role: guests[role].request('issuance-native-initial-consumers', _timeout=50)
        for role in ('NL1', 'NL2', 'RU')}
    report['native_initial_routes'] = controller.request('issuance-native-initial-routes', _timeout=50)
    profile = {role: guest.request('issuance-native-runtime-binding') for role, guest in guests.items()}
    report['native_runtime_bindings'] = profile
    report['native_boundary_precheck'] = dict(scope='DISPOSABLE_BOUNDARY_ONLY_NOT_ADMISSION',
        physical_acceptance=False, production_authorization=False,
        configuration=native_boundary_configuration(root, guests, profile, 'initial', None))
    seed = controller.request('issuance-native-initial-seed', runtime_bindings=profile)
    report['native_initial_seed'] = seed
    expiries = {role: guest.request('issuance-native-initial-expiry', plan=seed['plan'], plan_sha256=seed['plan_sha256'])
        for role, guest in guests.items()}
    baseline = controller.request('issuance-native-initial-baseline',
        seed_filename=seed['seed_root'] + '/plan.json', expiry_observations=expiries)
    report['native_initial_baseline'] = baseline
    report['native_phase'] = 'GENUINE_INITIAL_SCHEDULE'
    directory = controller.request('issuance-native-initial-schedule', consumer='directory')
    report['native_initial_directory'] = wait_cycle(controller, 'directory', directory, status_action='issuance-native-status')
    initial = snapshots(guests)
    renewal = controller.request('issuance-native-initial-schedule', consumer='renewal')
    cycle = wait_cycle(controller, 'renewal', renewal, status_action='issuance-native-status')
    wait_cycle(controller, 'directory', directory, status_action='issuance-native-status',
        after_exit=int(cycle['units'][execution.RENEWAL]['ExecMainExitTimestampMonotonic']))
    operation = controller.request('issuance-snapshot')['transaction']['operation_id']
    current = snapshots(guests, operation)
    sandbox.save(Path(root) / 'native-initial-material-inputs.json', dict(before=initial, after=current, cycle=cycle))
    material = native_materials(guests, current, before=initial)
    report['native_initial_schedule'] = dict(directory=directory, renewal=renewal, cycle=cycle,
        before=initial, after=current, material=material)
    sandbox.save(Path(root) / 'native-initial-schedule.json', report['native_initial_schedule'])
    report['native_phase'] = 'NATURAL_DUE_WAIT_BEFORE_COLLECT'
    report['native_collect_not_before'] = material['next_due'] - NATIVE_PRECOLLECT_LEAD_SECONDS
    deadline = time.monotonic() + 10000
    while not technical and time.time() < report['native_collect_not_before']:
        sandbox.require(time.monotonic() < deadline, 'ISSUANCE_NATIVE_INITIAL_DUE_WAIT_EXHAUSTED')
        time.sleep(min(30, max(.1, report['native_collect_not_before'] - time.time())))
        sample = controller.request('issuance-native-status')
        sandbox.require(all(value['ActiveState'] != 'failed' for value in sample['units'].values()),
                        'ISSUANCE_NATIVE_INITIAL_SCHEDULE_FAILED')
    report['native_due_wait_finished_at'] = time.time()
    report['native_collect_boundary'] = wait_native_collect_boundary(root, controller)
    operation = 'recovery-' + time.strftime('%Y%m%d-%H%M%S', time.gmtime()) + '-' + uuid.uuid4().hex[:8]
    config = native_boundary_configuration(root, guests, profile, 'admission', operation)
    report['native_configuration'] = config
    value = dict(scope=config['scope'], production_effects=False, configuration=config,
        predecessor_root=baseline['root'], predecessor_manifest_sha256=baseline['manifest_sha256'],
        ledger_root='/home/fc-login/native/' + operation, tools='/opt/fc-native/tools',
        login_source='/opt/fc-native/login/fc_owner_autostart.py', test_signing_key='/home/fc-login/test-signing-key',
        ports=issuance.read(Path(root) / 'new.json')['ports'])
    if component:
        value['tail_component'] = True
        report['tail_initial_setup_elapsed_ns'] = time.monotonic_ns()-initial_started
        report['native_phase'] = 'EXACT_TEST_ONLY_TAIL_COMPONENT'
        prepared = controller.request('issuance-native-runner-prepare', value=value)
        report['native_runner_input'] = prepared
        report['tail_runner_identity'] = controller.request('issuance-native-runner-start', filename=prepared['path'], attempt=0)
        deadline = time.monotonic()+900
        while True:
            state = controller.request('issuance-native-runner-status', filename=prepared['path'], attempt=0)
            sandbox.save(Path(root)/('tail-observation-'+str(time.monotonic_ns())+'.json'), state)
            if not state['running']:
                break
            sandbox.require(time.monotonic()<deadline, 'TAIL_COMPONENT_RUNNING_UNKNOWN_NO_REPLAY')
            time.sleep(1)
        report['tail_component'] = state
        sandbox.save(Path(root)/'tail-component.json', state)
        sandbox.require(state['result'] and state['result']['status']=='EXACT_TAIL_COMPONENT_OBSERVED' and
            state['result']['full_r2_acceptance'] is False, 'TAIL_COMPONENT_NOT_ACCEPTED_NO_REPLAY')
        sandbox.require(state['os_exit']['outcome']=='OBSERVED' and state['os_exit']['worker_stopped'] is True and
            state['os_exit']['publication_error'] is None and state['os_exit']['result']['returncode']==0 and
            state['os_exit']['result']['reaped'] is True, 'TAIL_OUTER_OS_EXIT_UNCONFIRMED')
        report.update(status='TAIL_COMPONENT_ONLY_NOT_R2', physical_qualification=False,
            native_phase='COMPONENT_OBSERVED_FULL_R2_NOT_RUN')
        return report
    report['native_phase'] = 'EXISTING_STAGE_EXECUTOR'
    prepared = controller.request('issuance-native-runner-prepare', value=value)
    report['native_runner_input'] = prepared
    report['native_runner_identity'] = controller.request('issuance-native-runner-start', filename=prepared['path'])
    deadline = time.monotonic() + 600
    attempt = 0
    report['native_executor_attempts'] = []
    while True:
        sandbox.require(time.monotonic() < deadline, 'ISSUANCE_NATIVE_EXECUTOR_WAIT_EXHAUSTED_NO_REPLAY')
        state = controller.request('issuance-native-runner-status', filename=prepared['path'], attempt=attempt)
        if state['running'] and not report.get('native_concurrent_probe') and any(
                value['process_state'] == 'T' and value['record']['concurrency_pause'] for value in state.get('interruptions', [])):
            report['native_concurrent_probe'] = controller.request('issuance-native-concurrency-probe',
                filename=prepared['path'], attempt=attempt, _timeout=40)
        if not state['running']:
            report['native_executor_attempts'].append(state)
            sandbox.save(Path(root) / ('native-executor-attempt-' + str(attempt) + '.json'), state)
            if not technical and state['result'] is None and len(state.get('interruptions', [])) == attempt + 1 and attempt < 4:
                sandbox.require(all(value['process_exited'] for value in state['interruptions']),
                                'ISSUANCE_NATIVE_INTERRUPTED_PROCESS_STILL_RUNNING')
                attempt += 1
                controller.request('issuance-native-runner-start', filename=prepared['path'], attempt=attempt)
                continue
            break
        time.sleep(.5)
    report['native_executor_result'] = state
    if technical:
        sandbox.require(state['result'] and state['result']['status'] == 'NATIVE_TECHNICAL_COMPLETE_NOT_QUALIFIED',
                        'ISSUANCE_NATIVE_TECHNICAL_NOT_COMPLETED_NO_REPLAY')
        report['native_technical_login'] = wait_native_login_evidence(controller, prepared['path'], 1)
        report['native_final_close'] = controller.request('login-native-close', attempt=1)
        report['native_final_logout'] = wait_native_login_evidence(controller, prepared['path'], 1, closed=True)
        report.update(status='NATIVE_TECHNICAL_COMPLETE_NOT_QUALIFIED', physical_qualification=False,
            native_phase='TECHNICAL_ONLY_NO_NATURAL_RENEWAL_ACCEPTANCE')
        sandbox.save(Path(root) / 'native-technical.json', report)
        return report
    sandbox.require(state['result'] and state['result']['status'] == 'NATIVE_CHAIN_ACCEPTED',
                    'ISSUANCE_NATIVE_EXECUTOR_NOT_ACCEPTED_NO_REPLAY')
    report['native_phase'] = 'INDEPENDENT_ACCEPTED_GENERATION_READER'
    return complete_native_execution(root, guests, report, prepared['path'])


def assemble_observations(report, observed, closed):
    report['route_observation'] = observed['route']
    report['timer_observation'] = observed['timer']
    report['runtime_processes'] = observed['timer']['runtime_processes']
    report['process_journal'] = observed['timer']['process_journal']
    report['process_lifecycle'] = observed['timer']['process_lifecycle']
    report['route_observation']['receiver_windows'] = {role: value['window'] for role, value in closed.items()}
    report['receiver_records'] = {role: value['records'] for role, value in closed.items()}
    return report


def inside(root):
    os.umask(0o077)
    sandbox.require(not sandbox.run(['ip', 'route', 'show', 'default']).stdout.strip() and
        [entry['ifname'] for entry in json.loads(sandbox.run(['ip', '-j', 'link', 'show']).stdout)] == ['lo'],
        'ISSUANCE_NETWORKLESS_RUNNER')
    manifest = issuance.read(root / 'source/issuance-sources.json')
    runtime.verify_capsule(root / 'source', manifest)
    marker = issuance.read(root / 'issuance-mode.json')
    native_mode = (root / 'native-executor.json').exists()
    if native_mode:
        native_image_custody(root)
    launch = issuance.read(root / 'launch.intent.json')
    sandbox.require(marker['scope'] == 'FRESH_TEST_ONLY' and launch['operation'] == marker['operation'] and
        launch['source_capsule'] == manifest and not (root / 'root.json').exists(), 'ISSUANCE_LAUNCH_BINDING')
    durable_intent(root / 'run.intent.json', dict(operation=marker['operation'], replay='FORBIDDEN', at=time.time()))
    started = time.monotonic()
    guests = {}
    report = base_report(marker['operation'])
    report['physical_attempts'] = 0
    report.update(executed_sha=launch['source_sha'], source_capsule=manifest, preservation=issuance.read(root / 'preservation-physical.json'))
    stage = 'BOOT_GUESTS'
    try:
        report['resource_limit'] = sandbox.resources.container_limit_check(sandbox.resources.resource_profile())
        kernels, initrds = list((root / 'boot').glob('vmlinuz-*')), list((root / 'boot').glob('initrd.img-*'))
        sandbox.require(len(kernels) == len(initrds) == 1, 'ISSUANCE_BOOT_ASSETS')
        durable_intent(root / 'boot.intent.json', dict(operation=marker['operation'], at=time.time(), replay='FORBIDDEN'))
        report['physical_attempts'] = 1
        report['isolation'] = sandbox.boot_guests(root, kernels[0], initrds[0], guests)
        report['qemu_links'] = sandbox.qemu_link_readback(guests, root / 'backend-before-setup.json')
        stage = 'SETUP_GUESTS'
        report['setup'] = {role: guest.request('setup') for role, guest in guests.items()}
        report['guests'] = {role: guest.request('issuance-bindings') for role, guest in guests.items()}
        sandbox.require(all(value['bindings']['boot_bindings'] == 'VERIFIED' for value in report['guests'].values()),
                        'ISSUANCE_BOOT_BINDINGS')
        report['networks'] = {role: guest.request('network-readback') for role, guest in guests.items()}
        stage = 'ETHERNET_PCAP'
        report['ethernet'] = sandbox.qualify_ethernet(guests, root)
        report['packet_qualification'] = sandbox.capture_evidence(root, report['ethernet'], 'ethernet-packet-summary.json')
        if native_mode:
            stage = 'EXISTING_NATIVE_EXECUTOR'
            native_initial_execution(root, guests, report)
            return 0
        controller = guests['RU']
        stage = 'OLD_NEW_STRUCTURAL_SETUP'
        report['stages'] = {generation: controller.request('stage', generation=generation) for generation in ('old', 'new')}
        report['route_structure'] = controller.request('issuance-routes')
        report['predecessor_readback'] = controller.request('issuance-predecessor')
        stage = 'PUBLISHERS_AND_WINDOWS'
        report['components'] = {role: guest.request('issuance-start-components') for role, guest in guests.items()}
        report['receiver_windows_initial'] = {role: guests[role].request('issuance-window-open') for role in ('NL1', 'NL2')}
        report['observation_ready'] = controller.request('issuance-observe-start', _timeout=25)
        stage = 'AUTOMATIC_DIRECTORY_INITIAL'
        directory = controller.request('issuance-activate', consumer='directory')
        report['activations'].append(directory)
        report['activation_commands'].append(directory['command'])
        report['directory_initial_cycle'] = wait_cycle(controller, 'directory', directory)
        report['initial_snapshots'] = snapshots(guests)
        stage = 'FRESHNESS_AND_RENEWAL_TIMER'
        report['renewal_dispatch_attempted'] = True
        report['actual_scheduled_issuance'] = 'UNKNOWN'
        renewal = controller.request('issuance-activate', consumer='renewal', snapshots=report['initial_snapshots'])
        report['activations'].append(renewal)
        report['activation_commands'].append(renewal['command'])
        stage = 'AUTOMATIC_RENEWAL'
        renewed = wait_cycle(controller, 'renewal', renewal)
        report['renewal_cycle'] = renewed
        current = controller.request('issuance-snapshot')
        report['operation'] = current['transaction']['operation_id']
        report['observed_transaction'] = current['transaction']
        report['actual_scheduled_issuance'] = acceptance.execution_outcome(report)['transaction_observation']
        stage = 'AUTOMATIC_DIRECTORY_RESTORED'
        report['directory_final_cycle'] = wait_cycle(controller, 'directory', directory,
            after_exit=int(renewed['units'][execution.RENEWAL]['ExecMainExitTimestampMonotonic']))
        report['final_snapshots'] = snapshots(guests, report['operation'])
        stage = 'CLOSE_OBSERVATION'
        observed = controller.request('issuance-observe-stop', _timeout=40)
        closed = {role: guests[role].request('issuance-window-close') for role in ('NL1', 'NL2')}
        assemble_observations(report, observed, closed)
        report['unconfirmed_effects'] = []
        stage = 'INDEPENDENT_SUBSTANTIVE_VALIDATION'
        sandbox.save(root / 'substantive.json', report)
        expected = acceptance.report_digest(report)
        sandbox.save(root / 'substantive-ready.json', dict(report_sha256=expected))
        deadline = time.monotonic() + 15
        while not (root / 'substantive-validation.json').exists() and time.monotonic() < deadline:
            time.sleep(.05)
        verdict = issuance.read(root / 'substantive-validation.json')
        report['substantive_validation'] = verdict
        sandbox.require(verdict['status'] == 'PASS' and verdict['report_sha256'] == expected, 'ISSUANCE_SUBSTANTIVE_REJECTED')
        report['process_evidence'] = 'PASS'
        report['cleanup_stop'] = controller.request('issuance-cleanup-stop')
        report['journal_final_confirmation'] = {role: guests[role].request('issuance-window-confirm', operation=report['operation']) for role in ('NL1', 'NL2')}
        report['reference_release'] = controller.request('issuance-references-release',
            journal_sha256=issuance.core.digest(issuance.core.canonical(report['journal_final_confirmation'])))
        report.update(status='SUBSTANTIVE_PASS', actual_scheduled_issuance='PASS', native_consumers=dict(renewal='PASS', directory='PASS'))
    except Exception as error:
        report['first_failure'] = dict(stage=stage, type=type(error).__name__, reason=str(error)[:4096],
                                      elapsed=time.monotonic() - started)
        sandbox.save(root / 'first-failure.json', report['first_failure'])
    finally:
        for role, guest in guests.items():
            for action, suffix in (('issuance-evidence', 'issuance-evidence'), ('diagnostics', 'diagnostics')):
                try:
                    sandbox.save(root / (role + '-' + suffix + '.json'), guest.request(action, _timeout=10))
                except Exception as error:
                    report.setdefault('diagnostic_errors', []).append(dict(role=role, action=action, type=type(error).__name__))
        report['flush'] = {role: guest.flush_confirmed() for role, guest in guests.items()}
        report['shutdown'] = {}
        for role, guest in guests.items():
            try:
                report['shutdown'][role] = graceful_poweroff(guest)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                report['shutdown'][role] = 'BOUNDED_FORCED_STOP'
            finally:
                guest.stop()
        report['process_cleanup'] = all(guest.process.poll() is not None for guest in guests.values())
        try:
            report['packet_evidence'] = sandbox.capture_evidence(root, report.get('ethernet', {}), full_file=True)
        except Exception as error:
            report['packet_failure'] = str(error)
        report['duration_seconds'] = time.monotonic() - started
        report['execution_outcome'] = acceptance.execution_outcome(report)
        sandbox.save(root / 'result.json', report)
    return 0 if report['status'] == 'SUBSTANTIVE_PASS' and validator.flush_confirmed(report) else 1


def validation_command(image, root, package, dependencies, filename, *, substantive=False, pre_cleanup=False, native=False):
    return ['docker', 'run', '--rm', '--network', 'none', '--read-only', '--tmpfs', '/tmp',
        '-v', str(root) + ':/work:ro', '-v', str(root / 'source') + ':/opt/fc-source:ro',
        '-v', str(package / 'executable_sources' / runtime.native.RUNTIME.lstrip('/')) + ':' + runtime.native.RUNTIME + ':ro',
        '-v', str(dependencies) + ':' + runtime.native.PUBLIC + ':ro', '--entrypoint', '/usr/bin/python3.14', image,
        '-B', '/opt/fc-source/scripts/owner_week_issuance_launch.py', '--native-validate' if native else '--validate', '/work/' + filename,
        *(['--substantive'] if substantive else []), *(['--pre-cleanup'] if pre_cleanup else [])]


def validate_pre_cleanup(path):
    value = issuance.read(path)
    root = path.parent
    original = (root / 'result.json').read_bytes()
    report = value['report']
    sandbox.require(value['producer_sha256'] == issuance.core.digest(original) and json.loads(original) == report,
                    'ISSUANCE_PRE_CLEANUP_PRODUCER_CHANGED')
    sandbox.require(type(value['inside_exit_code']) is int and value['inside_exit_code'] == 0 and
        report['status'] == 'SUBSTANTIVE_PASS' and value['shutdown'] == dict(container_absent=True, runner_exited=True,
        errors=[]) and all(value['shutdown'][key] is True for key in ('container_absent', 'runner_exited')),
        'ISSUANCE_PRE_CLEANUP_SHUTDOWN')
    substantive = issuance.read(root / 'substantive.json')
    expected = acceptance.report_digest(substantive)
    verdict = issuance.read(root / 'substantive-validation.json')
    sandbox.require(issuance.read(root / 'substantive-ready.json') == dict(report_sha256=expected) and
        verdict == report['substantive_validation'] and verdict['status'] == 'PASS' and
        verdict['scope'] == 'SUBSTANTIVE_ONLY' and verdict['report_sha256'] == expected and
        verdict['gates'] == validator.validate_substantive(substantive), 'ISSUANCE_SUBSTANTIVE_UNBOUND')
    mutable = {'status', 'actual_scheduled_issuance', 'native_consumers', 'process_evidence'}
    sandbox.require(all(report.get(key) == item for key, item in substantive.items() if key not in mutable),
                    'ISSUANCE_POST_SUBSTANTIVE_DRIFT')
    checked = dict(report, preservation=value['preservation'])
    acceptance.validate_pre_cleanup_scope(checked)
    validator.validate_substantive(checked)
    validator.validate_final_window(checked)
    sandbox.require(value['operation'] == report['sandbox_operation'], 'ISSUANCE_PRE_CLEANUP_OPERATION')
    return dict(status='PASS', scope='PRE_CLEANUP_ONLY', operation=value['operation'],
        report_sha256=acceptance.report_digest(value), producer_sha256=value['producer_sha256'], replay='FORBIDDEN')


def verify_pre_cleanup_receipt(root, original):
    value = issuance.read(root / 'pre-cleanup-input.json')
    receipt = issuance.read(root / 'pre-cleanup-validation.json')
    sandbox.require(receipt == dict(status='PASS', scope='PRE_CLEANUP_ONLY', operation=value['operation'],
        report_sha256=acceptance.report_digest(value), producer_sha256=issuance.core.digest(original), replay='FORBIDDEN') and
        value['producer_sha256'] == issuance.core.digest(original) and value['report'] == json.loads(original),
        'ISSUANCE_PRE_CLEANUP_RECEIPT_UNBOUND')
    return value


def image_bindings(root):
    result = {}
    sandbox.require(root.resolve() == root and root.stat().st_uid == os.getuid(), 'ISSUANCE_CLEANUP_ROOT')
    sandbox.require({path.name for path in root.glob('*.img')} == {role + '.img' for role in issuance.ROLES},
                    'ISSUANCE_CLEANUP_UNKNOWN_IMAGE')
    for role in issuance.ROLES:
        path = root / (role + '.img')
        info = path.lstat()
        sandbox.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid() and
            not info.st_mode & 0o022, 'ISSUANCE_CLEANUP_FOREIGN_IMAGE')
        result[role] = dict(device=info.st_dev, inode=info.st_ino, size=info.st_size, uid=info.st_uid,
                            mode=info.st_mode, mtime_ns=info.st_mtime_ns, ctime_ns=info.st_ctime_ns)
    return result


def pre_cleanup_gate(root, inside_code, operation, preserved, shutdown, command):
    try:
        original = (root / 'result.json').read_bytes()
        report = json.loads(original)
        sandbox.require(issuance.read(root / 'issuance-mode.json')['operation'] == operation ==
            issuance.read(root / 'launch.intent.json')['operation'] == report['sandbox_operation'], 'ISSUANCE_CLEANUP_OWNERSHIP')
        value = dict(report=report, producer_sha256=issuance.core.digest(original), inside_exit_code=inside_code,
            preservation=preserved, operation=operation, shutdown=shutdown, images=image_bindings(root))
        initial = issuance.read(root / 'launch.intent.json')['image_identity']
        sandbox.require(set(initial) == set(issuance.ROLES) and all(all(value['images'][role][field] == initial[role][field]
            for field in ('device', 'inode', 'size', 'uid', 'mode')) for role in issuance.ROLES), 'ISSUANCE_CLEANUP_FOREIGN_IMAGE')
        sandbox.save(root / 'pre-cleanup-input.json', value)
        checked = sandbox.run(command, timeout=20, check=False)
        sandbox.save(root / 'pre-cleanup-execution.json', dict(returncode=checked.returncode,
            stdout=checked.stdout.decode(errors='replace')[-16384:], stderr=checked.stderr.decode(errors='replace')[-16384:]))
        sandbox.require(checked.returncode == 0, 'ISSUANCE_PRE_CLEANUP_VALIDATOR_FAILED')
        sandbox.save(root / 'pre-cleanup-validation.json', json.loads(checked.stdout))
        sandbox.require((root / 'result.json').read_bytes() == original and issuance.read(root / 'pre-cleanup-input.json') == value,
                        'ISSUANCE_PRE_CLEANUP_INPUT_CHANGED')
        verify_pre_cleanup_receipt(root, original)
        return True
    except Exception as error:
        sandbox.save(root / 'pre-cleanup-failure.json', dict(reason=str(error), replay='FORBIDDEN', authority_retirement='FORBIDDEN'))
        return False


def remove_authorized_images(root, operation):
    value = verify_pre_cleanup_receipt(root, (root / 'result.json').read_bytes())
    sandbox.require(value['operation'] == operation == issuance.read(root / 'issuance-mode.json')['operation'] ==
        issuance.read(root / 'launch.intent.json')['operation'] and value['images'] == image_bindings(root),
        'ISSUANCE_CLEANUP_RESOURCE_CHANGED')
    durable_intent(root / 'image-removal.intent.json', dict(operation=operation, images=value['images'], replay='FORBIDDEN'))
    for role in issuance.ROLES:
        (root / (role + '.img')).unlink()


def remove_own_sockets(root, operation):
    sandbox.require(issuance.read(root / 'launch.intent.json')['operation'] == operation ==
        issuance.read(root / 'issuance-mode.json')['operation'], 'ISSUANCE_SOCKET_SCOPE')
    for role in issuance.ROLES:
        for suffix in ('.serial.sock', '.qmp.sock'):
            path = root / (role + suffix)
            if not path.exists() and not path.is_symlink():
                continue
            info = path.lstat()
            sandbox.require(stat.S_ISSOCK(info.st_mode) and info.st_uid == os.getuid(), 'ISSUANCE_FOREIGN_SOCKET')
            path.unlink()


def validate_file(path, substantive=False, pre_cleanup=False):
    if pre_cleanup:
        return validate_pre_cleanup(path)
    report = issuance.read(path)
    gates = validator.validate_substantive(report) if substantive else validator.validate_physical(report)
    verdict = dict(status='PASS', report_sha256=acceptance.report_digest(report), gates=gates,
                   scope='SUBSTANTIVE_ONLY' if substantive else 'COMPLETE_THREE_VM')
    if not substantive:
        verify_pre_cleanup_receipt(path.parent, (path.parent / 'result.json').read_bytes())
        report['validator'] = dict(kind='independent-three-vm', complete=True, report_sha256=verdict['report_sha256'], gates=gates)
        verdict['inside_exit_code'] = report['inside_exit_code']
        verdict['classification'] = acceptance.classify(report['inside_exit_code'], report, report['cleanup'])
    return verdict


def validate_native_file(path):
    from scripts import owner_week_adapter as adapter
    from scripts import owner_week_production_contract as contract
    from scripts import owner_week_production_backend as backend
    from scripts import owner_week_transition_evidence as transition
    from scripts import owner_week_operator_approval as approval
    root = Path(path).parent
    envelope = issuance.read(path)
    raw = (root / 'result.json').read_bytes()
    report = json.loads(raw)
    sandbox.require(envelope['producer_sha256'] == issuance.core.digest(raw) and envelope['inside_exit_code'] == 0 and
        envelope['shutdown'] == dict(container_absent=True, runner_exited=True, errors=[]) and
        envelope['preservation']['unchanged'] is True and envelope['preservation']['pins'] == 42,
        'NATIVE_PHYSICAL_FINALIZATION_UNCONFIRMED')
    sandbox.require(not report.get('tail_component'), 'TAIL_COMPONENT_CANNOT_QUALIFY_R2')
    sandbox.require(report['status'] == 'NATIVE_EXECUTION_COMPLETE_UNVALIDATED' and report['native_scope'] == approval.DISPOSABLE_SCOPE and
        report['physical_attempts'] == 1 and report['production_connections'] == report['production_mutations'] == 0 and
        report['process_cleanup'] is True and validator.flush_confirmed(report) and
        report['shutdown'] == {role: 'GRACEFUL_POWEROFF' for role in issuance.ROLES} and
        not report.get('packet_failure') and report.get('packet_evidence'), 'NATIVE_PHYSICAL_PATH_INCOMPLETE')
    launch = issuance.read(root / 'launch.intent.json')
    capsule = issuance.read(root / 'source/issuance-sources.json')
    runtime.verify_capsule(root / 'source', capsule)
    contract.verify_sources()
    sandbox.require(report['sandbox_operation'] == launch['operation'] and launch['source_capsule'] == capsule and
        report['native_configuration']['source_capsule'] == capsule and
        report['native_configuration'].get('technical_pre_switch', False) is False, 'NATIVE_PHYSICAL_SOURCE_BINDING')
    readers = {}
    receipt_sha = None
    for label, field in (('accepted', 'native_generation_readback'), ('relogin', 'native_relogin_readback'),
                         ('next-week', 'native_next_week_readback')):
        summary = report[field]
        artifacts = {}
        for kind in ('reader', 'receipt'):
            record = summary['exports'][kind]
            sandbox.require(record['path'] == 'native-evidence/' + label + '/' + kind + '.json', 'NATIVE_PHYSICAL_EXPORT_PATH')
            artifact = root / record['path']
            sandbox.require(artifact.stat().st_size == record['bytes'] and sha(artifact) == record['sha256'] ==
                summary['artifacts'][kind]['sha256'], 'NATIVE_PHYSICAL_EXPORT_HASH')
            artifacts[kind] = issuance.read(artifact)
        reader, receipt = artifacts['reader'], artifacts['receipt']
        sandbox.require(reader['scope'] == receipt['scope'] == summary['scope'] == approval.DISPOSABLE_SCOPE and
            reader['operation'] == receipt['operation'] == summary['operation'] == report['native_configuration']['operation'] and
            reader['read_only'] is True and reader['production_authorization'] is False and
            reader['proof']['accepted_generation'] is summary['accepted_generation'] is True and
            reader['observation']['receipt'] == receipt and reader['proof']['receipt_sha256'] == summary['receipt_sha256'] ==
            issuance.core.digest(issuance.core.canonical(receipt)) and receipt['source_manifest'] == runtime.executor_source_manifest(capsule) and
            reader['reader']['source_sha256'] == capsule['scripts/owner_week_issuance_execution.py'] and
            reader['context']['authorization']['configuration'] == report['native_configuration'],
            'NATIVE_PHYSICAL_INDEPENDENT_READER_BINDING')
        if receipt_sha is None:
            receipt_sha = summary['receipt_sha256']
        sandbox.require(receipt_sha == summary['receipt_sha256'], 'NATIVE_PHYSICAL_RECEIPT_REWRITTEN')
        state = reader['stage_ledger']
        sandbox.require(not state['unknown'] and len(state['intents']) == len(adapter.STAGES), 'NATIVE_PHYSICAL_STAGE_UNKNOWN')
        transition.verify_journal(state['effective_terminals'], contract.FrozenDocument.freeze(reader['context']['candidate']),
            contract.FrozenDocument.freeze(reader['context']['admission']), int(time.time()), complete=True)
        commands = reader['command_ledgers']
        sandbox.require(set(commands) == set(adapter.STAGES[:-1]), 'NATIVE_PHYSICAL_COMMAND_STAGE_SET')
        for stage, chain in commands.items():
            sandbox.require(not chain['unknown'] and chain['intents'] and len(chain['intents']) == len(chain['results']) ==
                len(chain['effective']) and all(outcome == 'APPLIED' for outcome in chain['effective']) and
                [item['index'] for item in chain['intents']] == list(range(len(chain['intents']))),
                'NATIVE_PHYSICAL_COMMAND_UNKNOWN_OR_REPLAY')
            chains = {}
            for record in chain['resolutions']:
                prior = chains.setdefault(record['index'], [])
                sandbox.require(record['command']['stage'] == stage and record['result_sha256'] == contract.sha(chain['results'][record['index']]) and
                    record['intent_sha256'] == contract.sha(chain['intents'][record['index']]) and
                    record['previous_resolution_sha256'] == (contract.sha(prior[-1]) if prior else None) and
                    record['resolution_sequence'] == len(prior) and record['evidence_sha256'] == contract.sha(record['evidence']),
                    'NATIVE_PHYSICAL_RESOLUTION_CHAIN')
                prior.append(record)
            sandbox.require(set(chains) == set(range(len(chain['intents']))) and all(
                chain[-1]['evaluation']['outcome'] == 'APPLIED' for chain in chains.values()), 'NATIVE_PHYSICAL_RESOLUTION_MISSING')
        readers[label] = reader
    accepted = readers['accepted']
    switch = accepted['switch']
    clock = accepted['context']['inventory']['collector']['local_clock']
    collected_ns = clock['started_monotonic_ns']
    measured = switch['completed_monotonic_ns'] - collected_ns
    sandbox.require(clock['boot_id'] == accepted['reader']['boot_id'] and 0 < measured < 120 * 10**9 and
        switch['collected_monotonic_ns'] <= switch['completed_monotonic_ns'] < switch['expires_monotonic_ns'] and
        0 < switch['expires_monotonic_ns'] - switch['collected_monotonic_ns'] <= 120 * 10**9 and
        switch['collect_to_switch_ns'] == switch['completed_monotonic_ns'] - switch['collected_monotonic_ns'],
        'NATIVE_PHYSICAL_SWITCH_DEADLINE')
    attempts = report['native_executor_attempts']
    points = report['native_configuration']['interruptions']
    sandbox.require(len(attempts) == 5 and len(points) == 4 and all(attempt['running'] is False for attempt in attempts) and
        all(attempt['result'] is None for attempt in attempts[:-1]) and attempts[-1]['result']['status'] == 'NATIVE_CHAIN_ACCEPTED' and
        len({attempt['identity']['pid'] for attempt in attempts}) == len(attempts), 'NATIVE_PHYSICAL_RECOVERY_ATTEMPTS')
    for index, point in enumerate(points):
        stopped = attempts[index]['interruptions']
        sandbox.require(len(stopped) == index + 1 and any(item['record']['point'] == point and item['process_exited'] is True
            for item in stopped), 'NATIVE_PHYSICAL_INTERRUPTION_NOT_OBSERVED')
    for stage, index in (('PREPARE_NEW_GENERATION', 0), ('SWITCH_CONSUMERS', 0)):
        sandbox.require(accepted['command_ledgers'][stage]['results'][index]['outcome'] == 'UNKNOWN',
                        'NATIVE_PHYSICAL_HISTORICAL_UNKNOWN_REWRITTEN')
    probe = report['native_concurrent_probe']
    sandbox.require(probe['before'] == probe['after'] and probe['before'] and
        probe['contender']['result'] == 'CONTENDER_REFUSED_EXECUTION_LOCK' and probe['production_effects'] is False,
        'NATIVE_PHYSICAL_CONCURRENT_REPLAY')
    lifecycle = report['native_login_lifecycle']
    for before, after in ((lifecycle['before'], lifecycle['after']),):
        for label in ('old', 'new'):
            first, second = before['owners'][label], after['owners'][label]
            sandbox.require(all(first[name] == second[name] for name in ('operation', 'expires_at', 'ports', 'plan_sha256', 'boot_id',
                'command_sha256')) and first['matching_processes'] == [first['pid']] and second['matching_processes'] == [second['pid']] and
                (first['pid'], first['starttime']) != (second['pid'], second['starttime']) and
                first['unit']['InvocationID'] != second['unit']['InvocationID'], 'NATIVE_PHYSICAL_LOGIN_REPLAY_OR_DUPLICATE')
    for closed in (lifecycle['closed'], report['native_final_logout']):
        sandbox.require(closed['status'] == 'PAM_LOGOUT_AND_BOTH_OWNERS_EXITED' and closed['listeners_absent'] is True and
            closed['pidfd_exited'] == dict(old=True, new=True) and closed['pam']['linger'] is False,
            'NATIVE_PHYSICAL_LOGOUT_NOT_PROVEN')
    next_week = readers['next-week']['next_week']
    creation = accepted['proof']['current_material']['material']['operation_id']
    latest = readers['next-week']['proof']['current_material']['material']['operation_id']
    sandbox.require(next_week['effects_executed'] is False and next_week['production_authorization'] is False and
        next_week['creation_health_operation'] == creation and next_week['fresh_health_operation'] == latest != creation and
        next_week['inventory']['collector']['health']['operation_id'] == latest and
        next_week['predecessor_receipt_sha256'] == receipt_sha, 'NATIVE_PHYSICAL_FRESH_PREDECESSOR_NOT_PROVEN')
    issuance.verify_material_change(report['native_accepted_material']['material'], report['native_post_renewal_material']['material'])
    return dict(status='QUALIFIED_CANDIDATE', review='READY_FOR_OPERATOR_REVIEW', scope=approval.DISPOSABLE_SCOPE,
        production='NOT_APPLIED', production_authorization=False, source_commit=launch['source_sha'], source_capsule=capsule,
        runner_image=launch['runner'], operation=report['native_configuration']['operation'], accepted_generation_sha256=receipt_sha,
        collect_to_switch_ns=measured, worker_guard=switch, physical_attempts=1,
        report_sha256=issuance.core.digest(raw), preservation=envelope['preservation'], original_deadline_seconds=120)


def read_native_qualification(reference):
    from scripts import owner_week_production_contract as contract
    from scripts import owner_week_operator_approval as approval
    core = issuance.core
    required = {'native-host-input.json', 'result.json', 'acceptance.json', 'launch.intent.json',
                'source/issuance-sources.json'}
    core.require(type(reference) is dict and set(reference) == {'root', 'files'} and
        set(reference['files']) == required, 'QUALIFICATION_REFERENCE')
    root = Path(reference['root'])
    metadata = root.lstat()
    core.require(root.is_absolute() and root.resolve() == root and stat.S_ISDIR(metadata.st_mode) and
        metadata.st_uid == os.getuid() and stat.S_IMODE(metadata.st_mode) == 0o700, 'QUALIFICATION_ROOT_CUSTODY')
    for name, digest in reference['files'].items():
        binding = dict(sha256=contract.checksum(digest), uid=metadata.st_uid, gid=metadata.st_gid,
            mode=0o644 if name.startswith('source/') else 0o600)
        core.read_bound(root / name, binding, limit=32 << 20)
    verdict = validate_native_file(root / 'native-host-input.json')
    core.require(verdict == issuance.read(root / 'acceptance.json') and verdict['status'] == 'QUALIFIED_CANDIDATE' and
        verdict['scope'] == approval.DISPOSABLE_SCOPE and verdict['production_authorization'] is False and
        verdict['production'] == 'NOT_APPLIED', 'QUALIFICATION_INDEPENDENT_VERDICT')
    commit, runner = verdict['source_commit'], verdict['runner_image']
    core.require(type(commit) is str and len(commit) == 40 and all(character in '0123456789abcdef' for character in commit)
        and type(runner) is str and runner.startswith('sha256:'), 'QUALIFICATION_NOT_PHYSICAL')
    contract.checksum(runner.removeprefix('sha256:'))
    capsule = verdict['source_capsule']
    current = Path(__file__).resolve().parents[1]
    core.require(set(capsule) == set((*sandbox.FILES, *runtime.SOURCE_FILES)) and
        all(core.digest((current / name).read_bytes()) == digest for name, digest in capsule.items()),
        'QUALIFICATION_EXECUTABLE_SOURCE_CHANGED')
    return dict(status='PHYSICAL_QUALIFICATION_VERIFIED', scope=approval.DISPOSABLE_SCOPE,
        reference_sha256=contract.sha(reference), accepted_generation_sha256=verdict['accepted_generation_sha256'],
        source_capsule_sha256=contract.sha(capsule), runner_image=runner,
        collect_to_switch_ns=verdict['collect_to_switch_ns'], production_authorization=False)


def tail_host_verdict(root, inside_code, preserved, shutdown):
    from scripts import owner_week_tail_component as tail
    report = issuance.read(root/'result.json')
    result = report['tail_component']['result']
    sandbox.require(inside_code == 0, 'TAIL_HOST_EXECUTION_FAILED')
    sandbox.require(preserved['unchanged'] is True and
        shutdown['container_absent'] and shutdown['runner_exited'] and not shutdown['errors'] and
        report['process_cleanup'] and validator.flush_confirmed(report), 'TAIL_HOST_CLEANUP_UNCONFIRMED')
    sandbox.require(report['status'] == 'TAIL_COMPONENT_ONLY_NOT_R2' and
        result['scope'] == tail.SCOPE and result['status'] == 'EXACT_TAIL_COMPONENT_OBSERVED' and
        result['full_r2_acceptance'] is False and result['full_r2_admission_issued'] is False and
        result['production_effects'] is False, 'TAIL_HOST_RESULT_SCOPE')
    capsule = issuance.read(root/'source/issuance-sources.json')
    runtime.verify_capsule(root/'source', capsule)
    sandbox.require(capsule == report['native_configuration']['source_capsule'], 'TAIL_HOST_SOURCE_CHANGED')
    return dict(status='COMPONENT_MEASURED_NOT_R2', scope=tail.SCOPE, production='NOT_APPLIED',
        full_r2_acceptance=False, component_sha256=issuance.core.digest(issuance.core.canonical(result)),
        source_capsule_sha256=issuance.core.digest(issuance.core.canonical(capsule)))


def complete_native_host(root, inside_code, preserved, shutdown, command):
    if (root/'native-executor.json').exists() and issuance.read(root/'native-executor.json').get('tail_component') is True:
        try:
            verdict = tail_host_verdict(root, inside_code, preserved, shutdown)
        except Exception as error:
            verdict = dict(status='TAIL_COMPONENT_TECHNICAL_FAILURE', production='NOT_APPLIED',
                full_r2_acceptance=False, reason=type(error).__name__+':'+str(error)[:2000], replay='FORBIDDEN')
        sandbox.save(root/'component-host-verdict.json', verdict)
        sandbox.save(root/'acceptance.json', dict(status='NOT_FULL_R2_ACCEPTED', production='NOT_APPLIED',
            component_status=verdict['status']))
        sandbox.save(root/'retention.json', dict(reason='TEST_COMPONENT_EVIDENCE_NO_REPLAY',
            images={role:sha(root/(role+'.img')) for role in issuance.ROLES}, authority_retained=True,
            runtime_container_absent=shutdown['container_absent']))
        return 0 if verdict['status'] == 'COMPONENT_MEASURED_NOT_R2' else 1
    producer = root / 'result.json'
    sandbox.save(root / 'native-host-input.json', dict(producer_sha256=sha(producer) if producer.exists() else None,
        inside_exit_code=inside_code, preservation=preserved, shutdown=shutdown))
    checked = sandbox.run(command, timeout=90, check=False)
    sandbox.save(root / 'native-host-validation.json', dict(returncode=checked.returncode,
        stdout=checked.stdout.decode(errors='replace')[-32768:], stderr=checked.stderr.decode(errors='replace')[-16384:]))
    if checked.returncode == 0:
        verdict = json.loads(checked.stdout)
        sandbox.require(verdict['status'] == 'QUALIFIED_CANDIDATE' and verdict['production'] == 'NOT_APPLIED',
                        'NATIVE_HOST_VERDICT_SCOPE')
    else:
        verdict = dict(status='NO_GO', production='NOT_APPLIED', reason='NATIVE_FULL_PHYSICAL_VALIDATION_FAILED',
            replay='FORBIDDEN', validation_returncode=checked.returncode)
    sandbox.save(root / 'acceptance.json', verdict)
    sandbox.save(root / 'retention.json', dict(reason='QUALIFICATION_EVIDENCE' if checked.returncode == 0 else
        'UNKNOWN_OR_FAILED_PHYSICAL_ATTEMPT_NO_REPLAY', images={role: sha(root / (role + '.img')) for role in issuance.ROLES},
        authority_retained=True, runtime_container_absent=shutdown['container_absent']))
    return 0 if checked.returncode == 0 else 1


def complete_host(root, inside_code, operation, preserved, cleanup, command):
    classification = dict(launcher_exit_code=1, overall_acceptance='NOT_ACCEPTED', reason='FINALIZATION_INCOMPLETE')
    errors = []
    producer = root / 'result.json'
    original = producer.read_bytes() if producer.exists() else None
    outcome = base_report(operation)
    outcome['renewal_dispatch_unknown'] = True
    try:
        if original is None:
            outcome['first_failure'] = dict(stage='PRODUCER_RECEIPT_MISSING', outcome='UNKNOWN', replay='FORBIDDEN')
        else:
            outcome = json.loads(original)
        outcome.pop('validator', None)
        outcome.update(preservation=preserved, cleanup=cleanup, inside_exit_code=inside_code)
        if (inside_code == 0 and outcome['status'] == 'SUBSTANTIVE_PASS' and preserved['unchanged'] and
            all(cleanup.get(name) is True for name in ('container_absent', 'sockets_removed', 'disks_removed',
                                                     'authority_removed', 'runtime_removed')) and
            cleanup.get('unknown_images_retained') is False):
            outcome['status'] = 'PASS'
        path = root / 'validation-input.json'
        sandbox.save(path, outcome)
        payload = path.read_bytes()
        digest = acceptance.report_digest(outcome)
        checked = sandbox.run(command, timeout=20, check=False)
        sandbox.save(root / 'validation-execution.json', dict(returncode=checked.returncode,
            stdout=checked.stdout.decode(errors='replace')[-16384:], stderr=checked.stderr.decode(errors='replace')[-16384:]))
        sandbox.require(checked.returncode == 0, 'ISSUANCE_VALIDATOR_NONZERO:' + str(checked.returncode))
        verdict = json.loads(checked.stdout)
        sandbox.require(path.read_bytes() == payload and acceptance.report_digest(issuance.read(path)) == digest,
                        'ISSUANCE_VALIDATION_INPUT_CHANGED')
        sandbox.require(verdict['status'] == 'PASS' and verdict['scope'] == 'COMPLETE_THREE_VM' and
                        verdict['report_sha256'] == digest, 'ISSUANCE_VALIDATOR_DIGEST_OR_SCOPE')
        sandbox.save(root / 'independent-validation.json', verdict)
        outcome['validator'] = dict(kind='independent-three-vm', complete=True, report_sha256=digest, gates=verdict['gates'])
        sandbox.require(producer.read_bytes() == original, 'ISSUANCE_PRODUCER_CHANGED')
        sandbox.require(type(inside_code) is int and inside_code == 0 and verdict['inside_exit_code'] == inside_code and
            verdict['classification'] == dict(acceptance.execution_outcome(outcome), launcher_exit_code=0,
                overall_acceptance='PASS', reason='PASS', process_evidence='PASS'),
            'ISSUANCE_ACTUAL_EXIT_CLASSIFICATION')
        classification = verdict['classification']
    except Exception as error:
        errors.append(dict(type=type(error).__name__, reason=str(error)[:4096], replay='FORBIDDEN'))
    for filename, value in (('host-report.json', outcome), ('cleanup.json', cleanup)):
        try:
            sandbox.save(root / filename, value)
        except Exception as error:
            errors.append(dict(type=type(error).__name__, reason=str(error)[:4096], replay='FORBIDDEN'))
    if errors:
        classification = dict(acceptance.execution_outcome(outcome), launcher_exit_code=1,
                              overall_acceptance='NOT_ACCEPTED', reason='FINALIZATION_FAILED')
        try:
            sandbox.save(root / 'finalization-failure.json', dict(errors=errors, inside_exit_code=inside_code))
        except Exception:
            pass
    try:
        sandbox.save(root / 'acceptance.json', classification)
    except Exception:
        return 1
    return classification['launcher_exit_code']


def historical_pin_snapshot(trust):
    root = Path(trust['root'])
    metadata = root.lstat()
    sandbox.require(trust['schema'] == issuance.core.TRUST_SCHEMA and root.is_absolute() and root.resolve() == root and
        stat.S_ISDIR(metadata.st_mode) and metadata.st_uid == trust['uid'] and metadata.st_gid == trust['gid'] and
        stat.S_IMODE(metadata.st_mode) == 0o700 and len(trust['files']) == 42, 'ISSUANCE_HISTORICAL_PIN_ROOT')
    files = {}
    for name, binding in trust['files'].items():
        sandbox.require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'ISSUANCE_HISTORICAL_PIN_PATH')
        raw = issuance.core.read_bound(root / name, binding)
        files[name] = dict(binding, sha256=issuance.core.digest(raw))
    return dict(scope='HISTORICAL_PIN_PRESERVATION_ONLY', predecessor_admission=False, root=str(root), files=files)


def historical_image_entries(name, *, retained_sha256=None):
    original = audit.BASE / Path(name).relative_to('/e')
    if os.path.lexists(original):
        if retained_sha256 is not None:
            return [dict(path=name, category='retained', expected=dict(sha256=retained_sha256))]
        return [dict(path=name, category='historical')]
    pointer = original.with_name(original.stem + '.storage-cleanup-evening.cas.json')
    pointer_binding = issuance.core.binding(pointer)
    reference = json.loads(issuance.core.read_bound(pointer, pointer_binding))
    manifest_path = Path(reference['manifest'])
    store = audit.BASE / 'physical-successor-20261210/retained-image-chunks-v1'
    sandbox.require(manifest_path.is_relative_to(store.parent) and manifest_path.resolve() == manifest_path,
                    'ISSUANCE_HISTORICAL_CAS_LOCATION')
    manifest_binding = dict(issuance.core.binding(manifest_path), sha256=reference['manifest_sha256'])
    manifest = json.loads(issuance.core.read_bound(manifest_path, manifest_binding))
    sandbox.require(manifest['schema'] == 'fc-private-retained-disk-cas-v1' and
        manifest['store'] == str(store) and manifest['original_archive'] == str(original) and
        manifest['decoded_bytes'] == 2147483648 and len(manifest['chunks']) == 512,
        'ISSUANCE_HISTORICAL_CAS_SCOPE')
    issuance.core.require(len(manifest['decoded_sha256']) == 64 and
        all(character in '0123456789abcdef' for character in manifest['decoded_sha256']), 'ISSUANCE_HISTORICAL_CAS_DIGEST')
    sandbox.require(retained_sha256 is None or manifest['decoded_sha256'] == retained_sha256,
                    'ISSUANCE_RETAINED_CAS_DIGEST')
    entries = [dict(path='/e/' + str(path.relative_to(audit.BASE)), category='pin', expected=binding)
        for path, binding in ((pointer, pointer_binding), (manifest_path, manifest_binding))]
    if retained_sha256 is not None:
        entries.append(dict(path='/e/'+str(manifest_path.relative_to(audit.BASE)), category='retained_cas',
            cas_store='/e/'+str(store.relative_to(audit.BASE)),
            expected=dict(sha256=retained_sha256, decoded_bytes=manifest['decoded_bytes'])))
    for checksum in sorted(set(manifest['chunks'])):
        sandbox.require(type(checksum) is str and len(checksum) == 64 and
            all(character in '0123456789abcdef' for character in checksum), 'ISSUANCE_HISTORICAL_CAS_CHUNK')
        entries.append(dict(path='/e/' + str((store / (checksum + '.zst')).relative_to(audit.BASE)),
                            category='historical'))
    return entries


def preservation(arguments, image, phase='before'):
    started = time.monotonic()
    trust = issuance.read(arguments.trust)
    pinned = historical_pin_snapshot(trust) if (Path(arguments.host) / 'native-executor.json').exists() else \
        issuance.core.load_predecessor(trust['root'], arguments.tools, trust, int(time.time()))
    paths = []
    for listing in arguments.historical_list:
        for line in Path(listing).read_text().splitlines():
            name = line.split()[0]
            sandbox.require(name.startswith('/e/') and '..' not in Path(name).parts and name.endswith('.img'), 'ISSUANCE_HISTORICAL_PATH')
            paths.append(name)
    sandbox.require(len(paths) == len(set(paths)) == 19 and len(trust['files']) == 42, 'ISSUANCE_PRESERVATION_COUNTS')
    retained = []
    for listing in arguments.retained_list:
        for line in Path(listing).read_text().splitlines():
            name = line.split()[0]
            sandbox.require(name.startswith('/e/') and '..' not in Path(name).parts and name.endswith('.img'),
                            'ISSUANCE_RETAINED_PATH')
            retained.append(name)
    sandbox.require(len(retained) == len(set(retained)) == 3 and not set(retained).intersection(paths), 'ISSUANCE_R3_RETENTION_COUNTS')
    entries = [dict(path='/e/' + str((Path(trust['root']) / name).relative_to(audit.BASE)),
                    category='pin', expected=expected) for name, expected in trust['files'].items()]
    for name in paths:
        entries.extend(historical_image_entries(name))
    for name in retained:
        original = audit.BASE / Path(name).relative_to('/e')
        retention = issuance.read(original.parent / 'retention.json')
        sandbox.require(retention['authority_retained'] is True and len(retention['images']) == 3, 'ISSUANCE_RETENTION_CONTRACT')
        entries.extend(historical_image_entries(name, retained_sha256=retention['images'][original.stem]))
    result = audit.execute(Path(arguments.host), phase, image, entries,
                           budget=max(.01, audit.BUDGET_SECONDS - (time.monotonic() - started)))
    stable = {entry['path']: dict(identity=entry['after'], sha256=entry.get('sha256')) for entry in result['completed']}
    return dict(pins=42, historical_images=19, retained_failure_images=3,
                digest=issuance.core.digest(issuance.core.canonical(dict(pins=pinned, files=stable))))


def freshness(root):
    fresh = issuance.read(root / 'fresh-initial.json')
    remaining = min(min(value['leaf_expires_at'], value['crl_expires_at']) for value in fresh['nodes'].values()) - time.time()
    sandbox.require(remaining > 900, 'ISSUANCE_BUILD_MATERIAL_STALE')
    return dict(remaining_seconds=remaining, observed_at=time.time(), minimum_exclusive=900)


def post_preservation(arguments, image, before):
    root = Path(arguments.host)
    preserved = dict(pins=42, historical_images=19, retained_failure_images=3, before_sha256=before['digest'],
                     after_sha256=None, unchanged=False, stage='POST_SHUTDOWN', status='UNKNOWN')
    try:
        after = preservation(arguments, image, 'after')
        preserved.update(after_sha256=after['digest'], unchanged=before == after,
                         status='PASS' if before == after else 'FAIL')
    except Exception as error:
        preserved['failure'] = dict(reason=type(error).__name__ + ':' + str(error),
                                   replay='FORBIDDEN', preservation='UNKNOWN', authority_retirement='FORBIDDEN')
        try:
            sandbox.save(root / 'post-audit-failure.json', preserved['failure'])
        except Exception as publication_error:
            preserved['publication_failure'] = str(publication_error)
    return preserved


def host(arguments):
    root = Path(arguments.host).absolute()
    sandbox.require(root.is_dir() and root.resolve() == root and not any((root / name).exists() for name in
        ('admission.intent.json', 'host-admission.json', 'host-report.json', 'acceptance.json',
         'launch.intent.json', 'run.intent.json', 'boot.intent.json')),
        'ISSUANCE_NEW_LAUNCH_ONLY')
    started = time.monotonic()
    admission = dict(host_invocations=1, physical_attempts=0, operation=None, source_sha=None, source_capsule=None,
                     replay='FORBIDDEN', started_at=time.time(), audit_budget=audit.BUDGET_SECONDS)
    durable_intent(root / 'admission.intent.json', admission)
    admission['stage'] = 'SOURCE_IDENTITY'
    try:
        admission.update(operation=issuance.read(root / 'issuance-mode.json')['operation'],
                         source_capsule=issuance.read(root / 'source/issuance-sources.json'),
                         source_sha=sandbox.run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip())
        return admitted_host(arguments, admission, started)
    except Exception as error:
        if (root / 'launch.intent.json').exists():
            sandbox.save(root / 'host-finalization-error.json', dict(reason=str(error), replay='FORBIDDEN'))
            return 1
        details = issuance.read(root / 'audit-before.receipt.json') if (root / 'audit-before.receipt.json').exists() else {}
        cleanup_file = root / 'audit-before.cleanup.json'
        stopped = issuance.read(cleanup_file) if cleanup_file.exists() else dict(status='UNKNOWN' if
            (root / 'audit-before.intent.json').exists() else 'PASS', reason='HELPER_COMPLETION_OR_NOT_STARTED')
        sandbox.save(root / 'host-admission.json', dict(**admission, status='FAIL',
            reason=type(error).__name__ + ':' + str(error), elapsed=time.monotonic() - started,
            completed=details.get('completed', []), progress=details.get('progress'),
            cleanup=stopped,
            actual_scheduled_issuance='NOT_RUN', overall_acceptance='NOT_ACCEPTED', exit=1))
        return 1


def admitted_host(arguments, admission, started):
    root = Path(arguments.host).absolute()
    admission['stage'] = 'RESOURCE_SOURCE_IMAGE_ADMISSION'
    capacity = sandbox.resource_admission(root)
    image = sandbox.run(['docker', 'image', 'inspect', sandbox.BASE_IMAGE, '--format', '{{.Id}}']).stdout.decode().strip()
    runner = sandbox.run(['docker', 'image', 'inspect', sandbox.RUNNER_IMAGE, '--format', '{{.Id}}']).stdout.decode().strip()
    sandbox.save(root / 'physical-preflight.json', sandbox.image_preflight(image, runner))
    manifest = issuance.read(root / 'source/issuance-sources.json')
    runtime.verify_capsule(root / 'source', manifest)
    sandbox.require(manifest == {name: sha(sandbox.SOURCE / name) for name in manifest}, 'ISSUANCE_EXECUTED_SOURCE_DRIFT')
    source_sha = sandbox.run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip()
    sandbox.require(not sandbox.run(['git', 'status', '--porcelain']).stdout.strip(), 'ISSUANCE_UNCOMMITTED_SOURCE')
    prepared = issuance.read(root / 'final-images.json')
    sandbox.require(prepared['final_role_images'] == 'PASS' and prepared['physical_attempts'] == 0, 'ISSUANCE_IMAGES_NOT_READY')
    freshness(root)
    package, dependencies = Path(arguments.package).absolute(), Path(arguments.dependencies).absolute()
    admission['stage'] = 'PRESERVATION'
    before = preservation(arguments, image)
    sandbox.save(root / 'preservation-physical.json', dict(before_sha256=before['digest'], after_sha256=before['digest'],
        pins=42, historical_images=19, retained_failure_images=before.get('retained_failure_images', 0),
        unchanged=True, stage='PRELAUNCH_BASELINE'))
    admission['stage'] = 'FINAL_IMAGE_SEALS'
    disks = {role: sha(root / (role + '.img')) for role in issuance.ROLES}
    sandbox.require(not any(root.glob('*.sock')), 'ISSUANCE_PREEXISTING_SOCKET')
    sandbox.require(disks == issuance.read(root / 'image-seals.json'), 'ISSUANCE_OFFLINE_IMAGE_SEAL_CHANGED')
    boot_assets = issuance.read(root / 'boot-assets.json')
    sandbox.require(len(boot_assets) == 2 and all(sha(root / 'boot' / name) == digest for name, digest in boot_assets.items()),
                    'ISSUANCE_BOOT_ASSET_CHANGED')
    for name in ('clean-base', 'overlays', 'fresh-ssh', 'rootfs.tar'):
        sandbox.require(not (root / name).exists(), 'ISSUANCE_BUILD_SCRATCH_NOT_RETIRED:' + name)
    intent = dict(operation=issuance.read(root / 'issuance-mode.json')['operation'], source_sha=source_sha,
        source_capsule=manifest, images=disks, image_identity=image_bindings(root), boot_assets=boot_assets, capacity=capacity, runner=runner, image=image,
        at=time.time(), replay='FORBIDDEN')
    admission['stage'] = 'FINAL_FRESHNESS'
    intent['freshness'] = freshness(root)
    sandbox.save(root / 'admission-pass.json', dict(**admission, status='PASS', elapsed=time.monotonic() - started,
                 freshness=intent['freshness']))
    durable_intent(root / 'launch.intent.json', intent)
    name = 'fc-issuance-host-' + uuid.uuid4().hex[:12]
    sandbox.save(root / 'container.json', dict(name=name))
    inside_code, outcome, process = 1, None, None
    command = ['docker', 'run', '--rm', '--name', name, '--network', 'none', '--device', '/dev/kvm',
        *sandbox.resources.docker_resources(sandbox.resources.resource_profile()), '--read-only',
        '--tmpfs', '/tmp:exec,mode=1777', '--tmpfs', '/run:mode=755', '-v', str(root) + ':/work',
        '-v', str(root / 'source') + ':/src:ro', '--workdir', '/src', '--entrypoint', 'python3', runner,
        '-B', '/src/scripts/owner_week_issuance_launch.py', '--inside', '/work']
    try:
        with (root / 'runner.log').open('xb') as output:
            process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
            deadline = time.monotonic() + (runtime.NATIVE_EXECUTION_TIMEOUT if (root / 'native-executor.json').exists() else 420)
            while process.poll() is None:
                sandbox.require(time.monotonic() < deadline, 'ISSUANCE_RUNNER_DEADLINE')
                if (root / 'substantive-ready.json').exists() and not (root / 'substantive-validation.json').exists():
                    checked = sandbox.run(validation_command(image, root, package, dependencies, 'substantive.json', substantive=True),
                                          timeout=12, check=False)
                    sandbox.save(root / 'substantive-validation.json', json.loads(checked.stdout) if checked.returncode == 0 else
                        dict(status='FAIL', stderr=checked.stderr.decode()[-4096:], returncode=checked.returncode))
                time.sleep(.05)
            inside_code = process.returncode
    except Exception as error:
        sandbox.save(root / 'host-failure.json', dict(type=type(error).__name__, reason=str(error)[:4096], replay='FORBIDDEN'))
    finally:
        teardown_errors = []
        for cleanup_command in (['docker', 'rm', '-f', name],
            ['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
             '--entrypoint', 'chown', image, '-R', str(os.getuid()) + ':' + str(os.getgid()), '/work']):
            try:
                sandbox.run(cleanup_command, check=cleanup_command[1] != 'rm')
            except Exception as error:
                teardown_errors.append(str(error))
        if process is not None and process.poll() is None:
            process.kill()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                teardown_errors.append('RUNNER_CLIENT_NOT_STOPPED')
        preserved = post_preservation(arguments, image, before)
        sandbox.save(root / 'preservation-final.json', preserved)
        outcome = issuance.read(root / 'result.json') if (root / 'result.json').exists() else base_report(intent['operation'])
        if not (root / 'boot.intent.json').exists():
            outcome['physical_attempts'] = 0
        outcome['preservation'] = preserved
        try:
            container_absent = not sandbox.run(['docker', 'ps', '-aq', '--filter', 'name=^/' + name + '$']).stdout.strip()
        except Exception as error:
            container_absent = False
            teardown_errors.append(str(error))
        if container_absent:
            try:
                remove_own_sockets(root, intent['operation'])
                sandbox.require(not any(root.glob('*.sock')), 'ISSUANCE_UNKNOWN_SOCKET_RETAINED')
            except Exception as error:
                teardown_errors.append(str(error))
        if teardown_errors:
            sandbox.save(root / 'teardown-errors.json', dict(errors=teardown_errors, replay='FORBIDDEN'))
        if (root / 'native-executor.json').exists():
            exit_code = complete_native_host(root, inside_code, preserved,
                dict(container_absent=container_absent, runner_exited=process is not None and process.poll() is not None,
                    errors=teardown_errors), validation_command(image, root, package, dependencies,
                        'native-host-input.json', native=True))
        else:
            safe = pre_cleanup_gate(root, inside_code, intent['operation'], preserved,
                dict(container_absent=container_absent, runner_exited=process is not None and process.poll() is not None,
                     errors=teardown_errors), validation_command(image, root, package, dependencies,
                        'pre-cleanup-input.json', pre_cleanup=True))
            if safe:
                remove_authorized_images(root, intent['operation'])
            else:
                sandbox.save(root / 'retention.json', dict(reason='UNKNOWN_OR_FAILED_PHYSICAL_ATTEMPT_NO_REPLAY',
                    retirement='Only after separately authorized resolution of this exact outcome',
                    images={role: sha(root / (role + '.img')) for role in issuance.ROLES}, authority_retained=True))
            cleanup = dict(container_absent=container_absent, sockets_removed=not any(root.glob('*.sock')),
                disks_removed=not any(root.glob('*.img')), authority_removed=not any(root.glob('*.img')),
                runtime_removed=container_absent and not any(root.glob('*.img')), unknown_images_retained=any(root.glob('*.img')))
            exit_code = complete_host(root, inside_code, intent['operation'], preserved, cleanup,
                validation_command(image, root, package, dependencies, 'validation-input.json'))
    return exit_code


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--host')
    selection.add_argument('--inside', type=Path)
    selection.add_argument('--validate', type=Path)
    selection.add_argument('--native-validate', type=Path)
    parser.add_argument('--substantive', action='store_true')
    parser.add_argument('--pre-cleanup', action='store_true')
    for name in ('package', 'dependencies', 'trust', 'tools'):
        parser.add_argument('--' + name)
    parser.add_argument('--historical-list', action='append', default=[])
    parser.add_argument('--retained-list', action='append', default=[])
    arguments = parser.parse_args()
    if arguments.native_validate:
        print(json.dumps(validate_native_file(arguments.native_validate)))
    elif arguments.validate:
        print(json.dumps(validate_file(arguments.validate, arguments.substantive, arguments.pre_cleanup)))
    else:
        raise SystemExit(inside(arguments.inside) if arguments.inside else host(arguments))
