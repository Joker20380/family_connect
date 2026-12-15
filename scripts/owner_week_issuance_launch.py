"""One-shot actual issuance entrypoints; consumes final role images without rebuilding them."""

import argparse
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
    runner_sha = capsule['scripts/owner_week_issuance_execution.py']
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
            source_capsule_sha256=issuance.core.digest(issuance.core.canonical(backend.source_manifest())),
            runner_sha256=runner_sha, foreign_credentials=[], private_key_files=image['custody']['private_key_files'],
            network=custody['network'], mounts=custody['mounts'],
            full_source_capsule_sha256=issuance.core.digest(issuance.core.canonical(capsule)),
            offline_image_sha256=issuance.read(root / 'launch.intent.json')['images'][role])
    return dict(scope=approval.DISPOSABLE_SCOPE, operation=operation,
        fixture_operation=issuance.read(root / 'issuance-mode.json')['operation'],
        network_mode='QEMU_DIRECT_LINKS_NO_DEFAULT_ROUTE', production_credentials=[],
        authority_sha256=authority_sha, source_capsule=capsule, runtime_bindings=runtime_bindings,
        runner=dict(path='/opt/fc-source/scripts/owner_week_issuance_execution.py', sha256=runner_sha),
        targets=targets, image_preboot=images, approved_mounts=custody['approved_mounts'],
        concurrency_probe=dict(stage='PREPARE_NEW_GENERATION', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK'),
        interruptions=[dict(stage='PREPARE_NEW_GENERATION', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK'),
            dict(stage='PREPARE_NEW_GENERATION', index=1, boundary='COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL'),
            dict(stage='STAGE_NEW_ROUTE', index=0, boundary='COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL'),
            dict(stage='SWITCH_CONSUMERS', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK')],
        credential_public_keys=[observations['RU']['operator_public_key']])


def native_initial_execution(root, guests, report):
    controller = guests['RU']
    report['native_scope'] = 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY'
    report['native_phase'] = 'PAM_AND_INITIAL_OWNER'
    report['native_login_prepare'] = controller.request('login-native-prepare')
    report['native_login_open'] = controller.request('login-native-open', attempt='initial')
    report['native_initial_owner'] = controller.request('stage', generation='old')
    report['native_publishers'] = {role: guest.request('issuance-start-components') for role, guest in guests.items()}
    report['native_consumers_initial'] = {role: guests[role].request('issuance-native-initial-consumers', _timeout=50)
        for role in ('NL1', 'NL2', 'RU')}
    profile = {role: guest.request('issuance-native-runtime-binding') for role, guest in guests.items()}
    report['native_runtime_bindings'] = profile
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
    material = controller.request('issuance-native-materials', reports=current, before=initial)
    report['native_initial_schedule'] = dict(directory=directory, renewal=renewal, cycle=cycle,
        before=initial, after=current, material=material)
    sandbox.save(Path(root) / 'native-initial-schedule.json', report['native_initial_schedule'])
    report['native_phase'] = 'NATURAL_DUE_WAIT_BEFORE_COLLECT'
    deadline = time.monotonic() + 10000
    while time.time() < material['next_due'] - 60:
        sandbox.require(time.monotonic() < deadline, 'ISSUANCE_NATIVE_INITIAL_DUE_WAIT_EXHAUSTED')
        time.sleep(min(30, max(.1, material['next_due'] - 60 - time.time())))
        sample = controller.request('issuance-native-status')
        sandbox.require(all(value['ActiveState'] != 'failed' for value in sample['units'].values()),
                        'ISSUANCE_NATIVE_INITIAL_SCHEDULE_FAILED')
    report['native_due_wait_finished_at'] = time.time()
    observations = {role: guest.request('issuance-native-boundary') for role, guest in guests.items()}
    operation = 'recovery-' + time.strftime('%Y%m%d-%H%M%S', time.gmtime()) + '-' + uuid.uuid4().hex[:8]
    config = native_configuration(root, observations, profile, operation)
    value = dict(scope=config['scope'], production_effects=False, configuration=config,
        predecessor_root=baseline['root'], predecessor_manifest_sha256=baseline['manifest_sha256'],
        ledger_root='/home/fc-login/native/' + operation, tools='/opt/fc-native/tools',
        login_source='/opt/fc-native/login/fc_owner_autostart.py', test_signing_key='/home/fc-login/test-signing-key',
        ports=issuance.read(Path(root) / 'new.json')['ports'])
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
            if state['result'] is None and len(state.get('interruptions', [])) == attempt + 1 and attempt < 4:
                sandbox.require(all(value['process_exited'] for value in state['interruptions']),
                                'ISSUANCE_NATIVE_INTERRUPTED_PROCESS_STILL_RUNNING')
                attempt += 1
                controller.request('issuance-native-runner-start', filename=prepared['path'], attempt=attempt)
                continue
            break
        time.sleep(.5)
    report['native_executor_result'] = state
    sandbox.require(state['result'] and state['result']['status'] == 'NATIVE_CHAIN_ACCEPTED',
                    'ISSUANCE_NATIVE_EXECUTOR_NOT_ACCEPTED_NO_REPLAY')
    report['native_phase'] = 'INDEPENDENT_ACCEPTED_GENERATION_READER'
    report['native_generation_readback'] = controller.request('issuance-native-generation-read',
        filename=prepared['path'], _timeout=130)
    report['native_phase'] = 'NATIVE_CHAIN_COMPLETE_RECOVERY_QUALIFICATION_REQUIRED'
    report['status'] = 'NATIVE_CHAIN_ACCEPTED_NOT_FULL_QUALIFICATION'
    sandbox.save(Path(root) / 'native-execution.json', report)
    return report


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
            return 1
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
                guest.monitor('system_powerdown')
                guest.process.wait(timeout=15)
                report['shutdown'][role] = 'GRACEFUL_POWEROFF'
            except (OSError, subprocess.TimeoutExpired):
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


def validation_command(image, root, package, dependencies, filename, *, substantive=False, pre_cleanup=False):
    return ['docker', 'run', '--rm', '--network', 'none', '--read-only', '--tmpfs', '/tmp',
        '-v', str(root) + ':/work:ro', '-v', str(root / 'source') + ':/opt/fc-source:ro',
        '-v', str(package / 'executable_sources' / runtime.native.RUNTIME.lstrip('/')) + ':' + runtime.native.RUNTIME + ':ro',
        '-v', str(dependencies) + ':' + runtime.native.PUBLIC + ':ro', '--entrypoint', '/usr/bin/python3.14', image,
        '-B', '/opt/fc-source/scripts/owner_week_issuance_launch.py', '--validate', '/work/' + filename,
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


def preservation(arguments, image, phase='before'):
    started = time.monotonic()
    trust = issuance.read(arguments.trust)
    pinned = issuance.core.load_predecessor(trust['root'], arguments.tools, trust, int(time.time()))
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
    entries.extend(dict(path=name, category='historical') for name in paths)
    for name in retained:
        original = audit.BASE / Path(name).relative_to('/e')
        retention = issuance.read(original.parent / 'retention.json')
        sandbox.require(retention['authority_retained'] is True and len(retention['images']) == 3, 'ISSUANCE_RETENTION_CONTRACT')
        entries.append(dict(path=name, category='retained', expected=dict(sha256=retention['images'][original.stem])))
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
            deadline = time.monotonic() + 420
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
    parser.add_argument('--substantive', action='store_true')
    parser.add_argument('--pre-cleanup', action='store_true')
    for name in ('package', 'dependencies', 'trust', 'tools'):
        parser.add_argument('--' + name)
    parser.add_argument('--historical-list', action='append', default=[])
    parser.add_argument('--retained-list', action='append', default=[])
    arguments = parser.parse_args()
    if arguments.validate:
        print(json.dumps(validate_file(arguments.validate, arguments.substantive, arguments.pre_cleanup)))
    else:
        raise SystemExit(inside(arguments.inside) if arguments.inside else host(arguments))
