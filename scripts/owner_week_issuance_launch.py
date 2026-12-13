"""One-shot actual issuance entrypoints; consumes final role images without rebuilding them."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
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


def wait_cycle(controller, consumer, activation, *, after_exit=0, timeout=100):
    service = execution.DIRECTORY if consumer == 'directory' else execution.RENEWAL
    timer = service.replace('.service', '.timer')
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        sample = controller.request('issuance-status', _timeout=20)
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
        sandbox_operation=operation, production_connections=0, production_mutations=0, physical_attempts=1,
        native_consumers=dict(renewal='NOT_RUN', directory='NOT_RUN'), activation_commands=[], activations=[],
        runtime=dict(modules=14, source_sha256=runtime.native.SOURCE_SHA, launcher_sha256=issuance.LAUNCHER_SHA, ttl=14400),
        guests={}, unconfirmed_effects=['PHYSICAL_OUTCOME_NOT_YET_VALIDATED'], unknown_dispatches=[])


def assemble_observations(report, observed, closed):
    report['route_observation'] = observed['route']
    report['timer_observation'] = observed['timer']
    report['runtime_processes'] = observed['timer']['runtime_processes']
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
        renewal = controller.request('issuance-activate', consumer='renewal', snapshots=report['initial_snapshots'])
        report['activations'].append(renewal)
        report['activation_commands'].append(renewal['command'])
        stage = 'AUTOMATIC_RENEWAL'
        renewed = wait_cycle(controller, 'renewal', renewal)
        report['renewal_cycle'] = renewed
        current = controller.request('issuance-snapshot')
        report['operation'] = current['transaction']['operation_id']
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
        sandbox.require(verdict['status'] == 'PASS' and verdict['report_sha256'] == expected, 'ISSUANCE_SUBSTANTIVE_REJECTED')
        report['substantive_validation'] = verdict
        report['cleanup_stop'] = controller.request('issuance-cleanup-stop')
        report['journal_final_confirmation'] = {role: guests[role].request('issuance-window-confirm') for role in ('NL1', 'NL2')}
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
        sandbox.save(root / 'result.json', report)
    return 0 if report['status'] == 'SUBSTANTIVE_PASS' and all(value.get('acknowledged') for value in report['flush'].values()) else 1


def validation_command(image, root, package, dependencies, filename, *, substantive=False):
    return ['docker', 'run', '--rm', '--network', 'none', '--read-only', '--tmpfs', '/tmp',
        '-v', str(root) + ':/work:ro', '-v', str(root / 'source') + ':/opt/fc-source:ro',
        '-v', str(package / 'executable_sources' / runtime.native.RUNTIME.lstrip('/')) + ':' + runtime.native.RUNTIME + ':ro',
        '-v', str(dependencies) + ':' + runtime.native.PUBLIC + ':ro', '--entrypoint', '/usr/bin/python3.14', image,
        '-B', '/opt/fc-source/scripts/owner_week_issuance_launch.py', '--validate', '/work/' + filename,
        *(['--substantive'] if substantive else [])]


def validate_file(path, substantive=False):
    report = issuance.read(path)
    gates = validator.validate_substantive(report) if substantive else validator.validate_physical(report)
    verdict = dict(status='PASS', report_sha256=acceptance.report_digest(report), gates=gates,
                   scope='SUBSTANTIVE_ONLY' if substantive else 'COMPLETE_THREE_VM')
    if not substantive:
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
            verdict['classification'] == dict(launcher_exit_code=0, overall_acceptance='PASS', reason='PASS'),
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
        classification = dict(launcher_exit_code=1, overall_acceptance='NOT_ACCEPTED', reason='FINALIZATION_FAILED')
        try:
            sandbox.save(root / 'finalization-failure.json', dict(errors=errors, inside_exit_code=inside_code))
        except Exception:
            pass
    try:
        sandbox.save(root / 'acceptance.json', classification)
    except Exception:
        return 1
    return classification['launcher_exit_code']


def preservation(arguments, image):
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
    program = ('import os,json,sys,hashlib; '
        'result={p:{k:getattr(os.stat(p),k) for k in ("st_dev","st_ino","st_size","st_mtime_ns")} for p in sys.argv[1:]}; '
        '[(result[p].update(sha256=hashlib.file_digest(open(p,"rb"),"sha256").hexdigest())) for p in sys.argv[20:]]; '
        'print(json.dumps(result))')
    raw = sandbox.run(['docker', 'run', '--rm', '--network', 'none', '--read-only',
        '-v', '/mnt/data/family-connect-work:/e:ro', '--entrypoint', '/usr/bin/python3.14', image, '-B', '-c', program, *paths, *retained]).stdout
    return dict(pins=42, historical_images=19, retained_failure_images=3, digest=issuance.core.digest(issuance.core.canonical(
        dict(pins=pinned, historical=json.loads(raw)))))


def host(arguments):
    root = Path(arguments.host).absolute()
    sandbox.require(root.is_dir() and root.resolve() == root and not (root / 'launch.intent.json').exists(), 'ISSUANCE_NEW_LAUNCH_ONLY')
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
    fresh = issuance.read(root / 'fresh-initial.json')
    sandbox.require(min(min(value['leaf_expires_at'], value['crl_expires_at']) for value in fresh['nodes'].values()) -
        time.time() > 900, 'ISSUANCE_BUILD_MATERIAL_STALE')
    package, dependencies = Path(arguments.package).absolute(), Path(arguments.dependencies).absolute()
    before = preservation(arguments, image)
    sandbox.save(root / 'preservation-physical.json', dict(before_sha256=before['digest'], after_sha256=before['digest'],
        pins=42, historical_images=19, retained_failure_images=before.get('retained_failure_images', 0),
        unchanged=True, stage='PRELAUNCH_BASELINE'))
    disks = {role: sha(root / (role + '.img')) for role in issuance.ROLES}
    sandbox.require(disks == issuance.read(root / 'image-seals.json'), 'ISSUANCE_OFFLINE_IMAGE_SEAL_CHANGED')
    boot_assets = issuance.read(root / 'boot-assets.json')
    sandbox.require(len(boot_assets) == 2 and all(sha(root / 'boot' / name) == digest for name, digest in boot_assets.items()),
                    'ISSUANCE_BOOT_ASSET_CHANGED')
    for name in ('clean-base', 'overlays', 'fresh-ssh', 'rootfs.tar'):
        sandbox.require(not (root / name).exists(), 'ISSUANCE_BUILD_SCRATCH_NOT_RETIRED:' + name)
    intent = dict(operation=issuance.read(root / 'issuance-mode.json')['operation'], source_sha=source_sha,
        source_capsule=manifest, images=disks, boot_assets=boot_assets, capacity=capacity, runner=runner, image=image,
        at=time.time(), replay='FORBIDDEN')
    durable_intent(root / 'launch.intent.json', intent)
    name = 'fc-issuance-r4-' + uuid.uuid4().hex[:12]
    sandbox.save(root / 'container.json', dict(name=name))
    inside_code, outcome = 1, None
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
        sandbox.run(['docker', 'rm', '-f', name], check=False)
        sandbox.run(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
            '--entrypoint', 'chown', image, '-R', str(os.getuid()) + ':' + str(os.getgid()), '/work'])
        after = preservation(arguments, image)
        preserved = dict(pins=42, historical_images=19, before_sha256=before['digest'], after_sha256=after['digest'],
                         retained_failure_images=after.get('retained_failure_images', 0),
                         unchanged=before == after, stage='POST_SHUTDOWN')
        sandbox.save(root / 'preservation-final.json', preserved)
        outcome = issuance.read(root / 'result.json') if (root / 'result.json').exists() else base_report(intent['operation'])
        if not (root / 'boot.intent.json').exists():
            outcome['physical_attempts'] = 0
        outcome['preservation'] = preserved
        safe = (inside_code == 0 and outcome['status'] == 'SUBSTANTIVE_PASS' and outcome['process_cleanup'] and preserved['unchanged'] and
            set(outcome['flush']) == set(issuance.ROLES) and all(value.get('acknowledged') for value in outcome['flush'].values()))
        for path in root.glob('*.sock'):
            path.unlink()
        container_absent = not sandbox.run(['docker', 'ps', '-aq', '--filter', 'name=^/' + name + '$']).stdout.strip()
        if safe and container_absent:
            for role in issuance.ROLES:
                (root / (role + '.img')).unlink()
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
    for name in ('package', 'dependencies', 'trust', 'tools'):
        parser.add_argument('--' + name)
    parser.add_argument('--historical-list', action='append', default=[])
    parser.add_argument('--retained-list', action='append', default=[])
    arguments = parser.parse_args()
    if arguments.validate:
        print(json.dumps(validate_file(arguments.validate, arguments.substantive)))
    else:
        raise SystemExit(inside(arguments.inside) if arguments.inside else host(arguments))
