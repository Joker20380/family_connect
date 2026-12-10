"""One disposable native chain with real process loss after durable boundaries."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from scripts import mesh_transfer_operation as composer
from scripts import mesh_successor_admission as admission
from scripts import mesh_whole_state as transfer
from scripts import mesh_target_apply as target_apply
from scripts import mesh_normal_target as normal_target
from scripts.mesh_http_retirement import read, save, require

ROOT = Path('/var/lib/fc-mesh-chain')
EVIDENCE = ROOT / 'evidence/fault-harness'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parsed(path):
    return json.loads(read(path))


def inputs():
    require(os.geteuid() == 0 and Path('/.dockerenv').exists() and REPO == Path('/candidate'), 'DISPOSABLE_ONLY')
    built = parsed(ROOT / 'built.json')
    binding = built['operation_plan']
    plan = composer.load_plan(Path(binding['path']), binding['sha256'])
    return built, binding, plan


def observe_first_effect(binding, plan, fault):
    observations = []
    deadline = min(plan['expires_at'], time.time() + 90)
    try:
        while True:
            require(time.time() < deadline, 'NATIVE_FIRST_WRITE_OBSERVATION_TIMEOUT')
            try:
                result = admission.run(Path(binding['path']), binding['sha256'], 'first-effect')
            except ValueError as error:
                if str(error) != 'FIRST_EFFECT_NATIVE_OPERATION_BUSY':
                    raise
                observations.append(dict(at=time.time(), refused=str(error), action='READ_ONLY'))
            else:
                observations.append(dict(at=time.time(), result=result, action='READ_ONLY'))
                require(time.time() < deadline, 'NATIVE_FIRST_WRITE_OBSERVATION_TIMEOUT')
                if result['result'] == 'FIRST_AUTHORITATIVE_WRITE':
                    return result
            time.sleep(min(.5, max(0, deadline - time.time())))
    finally:
        save(EVIDENCE / (fault + '-observations.json'), observations)


def child(fault):
    built, binding, plan = inputs()
    if fault == 'capture':
        original = transfer.save_receipt
        def capture_save(path, value):
            original(path, value)
            if Path(path) == ROOT / 'captured/capture.json':
                os.kill(os.getpid(), signal.SIGKILL)
        transfer.save_receipt = capture_save
    elif fault == 'apply':
        original = target_apply.save
        def apply_save(path, value):
            original(path, value)
            if Path(path) == ROOT / 'target/applied.json':
                os.kill(os.getpid(), signal.SIGKILL)
        target_apply.save = apply_save
    elif fault == 'admission':
        original = admission.save
        def admission_save(path, value):
            original(path, value)
            if Path(path) == Path(plan['state_root']) / 'admission-terminal.json':
                os.kill(os.getpid(), signal.SIGKILL)
        admission.save = admission_save
    if fault == 'admission':
        result = admission.run(Path(binding['path']), binding['sha256'], 'admit')
    elif fault in ('first-response', 'first-read'):
        result = observe_first_effect(binding, plan, fault)
    else:
        result = composer.run(Path(binding['path']), binding['sha256'],
                              'capture' if fault == 'capture' else 'continue')
    if fault == 'first-response':
        require(result['result'] == 'FIRST_AUTHORITATIVE_WRITE', 'ACTUAL_NATIVE_FIRST_WRITE_REQUIRED')
        save(EVIDENCE / 'lost-first-response.json', result)
        os.kill(os.getpid(), signal.SIGKILL)
    print(json.dumps(result, sort_keys=True), flush=True)


def process(fault):
    output = (EVIDENCE / (fault + '.stdout')).open('xb')
    errors = (EVIDENCE / (fault + '.stderr')).open('xb')
    try:
        return subprocess.Popen(['/usr/bin/python3.14', '-I', '-B', str(Path(__file__).resolve()),
                                 'child', '--fault', fault], stdout=output, stderr=errors)
    finally:
        output.close()
        errors.close()


def wait_child(fault, expected, deadline):
    current = process(fault)
    code = current.wait(timeout=max(.01, deadline - time.time()))
    save(EVIDENCE / (fault + '-exit.json'), dict(pid=current.pid, returncode=code,
        stdout_sha256=sha(EVIDENCE / (fault + '.stdout')), stderr_sha256=sha(EVIDENCE / (fault + '.stderr'))))
    require(code == expected, 'NATIVE_FAULT_STAGE_REFUSED:' + fault)


def install_units(plan):
    runtime_plan = composer.bound_json(plan['admission']['runtime']['plan'])
    configuration = runtime_plan['pinnedconfigs']['normal_target']
    config = composer.bound_json(configuration)
    staged = parsed(Path(config['root']) / 'staged.json')
    require(staged['pins']['config'] == configuration['sha256'] and
            staged == parsed(ROOT / 'runtime-staged.json'), 'TARGET_STAGING_RECEIPT_BINDING')
    budget = transfer.Budget(plan['expires_at'])
    normal_target.verify_files(Path(config['root']), staged, budget)
    units = Path(config['root']) / 'units'
    contents = {}
    for source in sorted(units.iterdir()):
        require(source.name.startswith(config['unit_prefix'] + '-') and source.suffix in ('.service', '.timer', '.path'),
                'SCOPED_NEW_UNIT_ONLY')
        destination = Path('/etc/systemd/system') / source.name
        require(not destination.exists(), 'UNIT_ALREADY_EXISTS')
        contents[str(destination)] = read(source)
    save(EVIDENCE / 'unit-install-intent.json', dict(files={name: hashlib.sha256(raw).hexdigest()
                                                        for name, raw in contents.items()}))
    for spelling, raw in contents.items():
        descriptor = os.open(spelling, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o644)
        with os.fdopen(descriptor, 'wb') as stream:
            os.fchmod(stream.fileno(), 0o644)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    subprocess.run(['/usr/bin/systemctl', 'daemon-reload'], timeout=20, check=True)
    for spelling in contents:
        observed = subprocess.check_output(['/usr/bin/systemctl', 'show', Path(spelling).name,
            '-p', 'ActiveState', '-p', 'MainPID'], timeout=5).decode()
        properties = dict(line.split('=', 1) for line in observed.splitlines())
        require(properties['ActiveState'] == 'inactive' and
                (properties.get('MainPID') == '0' if spelling.endswith('.service')
                 else 'MainPID' not in properties), 'TARGET_NOT_INACTIVE')
    effective = normal_target.units(config, budget, inactive=True)
    save(EVIDENCE / 'units-installed-inactive.json', dict(files={name: sha(name) for name in contents},
         staged_sha256=sha(Path(config['root']) / 'staged.json'), effective=effective))
    installed_probe(plan, config, staged, budget, 'namespace')
    if config.get('load_publisher') is not None:
        installed_probe(plan, config, staged, budget, 'load')


def installed_probe(plan, config, staged, budget, role):
    require(role in ('namespace', 'load'), 'PREFLIGHT_PROBE_ROLE')
    prefix = role + '-probe'
    probe_unit = config['unit_prefix'] + '-' + prefix + '.service'
    checker_path = REPO / 'tests/fixtures/mesh_transfer_successor_check.py'
    checker_pin = sha(checker_path)
    specification = importlib.util.spec_from_file_location('successor_namespace_checker', checker_path)
    checker = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(checker)
    manager_path = Path('/proc/1/exe').resolve(strict=True)
    require(manager_path == Path('/usr/lib/systemd/systemd'), 'NAMESPACE_PID1_IDENTITY')
    manager = dict(pid=1, executable=str(manager_path), sha256=sha(manager_path),
                   boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    intent = dict(unit=probe_unit, unit_sha256=sha(Path('/etc/systemd/system') / probe_unit), at=time.time(),
        operation=plan['operation'], plan_sha256=plan['admission']['runtime']['plan']['sha256'],
        effect_id=staged['effect_id'], source_sha256=staged['source_sha256'], runtime_sha256=staged['runtime_sha256'],
        manager=manager, checker=dict(path=str(checker_path), sha256=checker_pin))
    save(EVIDENCE / (prefix + '-intent.json'), intent)
    completed = subprocess.run(['/usr/bin/systemctl', 'start', probe_unit], capture_output=True,
                               timeout=min(35, budget.remaining()))
    observation = subprocess.check_output(['/usr/bin/systemctl', 'show', probe_unit,
        '-p', 'InvocationID,Result,ExecMainPID,ExecMainStatus,MainPID,ActiveState'], timeout=5).decode()
    properties = dict(line.split('=', 1) for line in observation.splitlines())
    observed_at = time.time()
    journal = subprocess.check_output(['/usr/bin/journalctl', '--no-pager', '-o', 'json', '-n', '129',
        '--since=@' + str(intent['at']), '--until=@' + str(observed_at), '-u', probe_unit,
        '_BOOT_ID=' + manager['boot_id'].replace('-', '')], timeout=min(5, budget.remaining()))
    with (EVIDENCE / (prefix + '-journal.private.log')).open('xb') as stream:
        stream.write(journal)
        stream.flush()
        os.fsync(stream.fileno())
    observation = dict(command_returncode=completed.returncode,
        properties=properties, journal_sha256=hashlib.sha256(journal).hexdigest(), at=observed_at)
    save(EVIDENCE / (prefix + '-raw-observation.json'), observation)
    require(completed.returncode == 0 and properties['Result'] == 'success' and
            properties['ExecMainStatus'] == '0' and properties['MainPID'] == '0' and
            properties['ActiveState'] == 'inactive', 'NAMESPACE_PROBE_FAILED_RETAIN_EVIDENCE')
    response, terminal = checker.namespace_terminal(journal, intent, observation,
                                                    config['runtime_namespace']['executable'])
    require(response['result'] == ('RUNTIME_NAMESPACE_OBSERVED' if role == 'namespace' else 'LOAD_SANDBOX_OBSERVED') and
            response['operation'] == plan['operation'] and
            response['plan_sha256'] == plan['admission']['runtime']['plan']['sha256'] and
            response['effect_id'] == staged['effect_id'] and response['business_effect'] is False,
            'NAMESPACE_PROBE_BINDING')
    if role == 'load':
        checker.load_probe_response(config, response, probe_unit)
    require(Path('/proc/1/exe').resolve(strict=True) == manager_path and sha(manager_path) == manager['sha256'] and
            Path('/proc/sys/kernel/random/boot_id').read_text().strip() == manager['boot_id'] and
            sha(checker_path) == checker_pin, 'NAMESPACE_PROBE_OBSERVER_BINDING')
    save(EVIDENCE / (prefix + '-observation.json'), dict(observation, terminal_provenance=terminal))
    require(not (Path(config['root']) / 'activation-intent.json').exists(), 'PREFLIGHT_ACTIVATED_RUNTIME')
    budget.remaining()


def run():
    built, binding, plan = inputs()
    require(not EVIDENCE.exists(), 'FAULT_RUN_CREATE_ONLY_RETAIN_PARTIAL')
    EVIDENCE.mkdir(parents=True, mode=0o700)
    save(EVIDENCE / 'intent.json', dict(operation_plan=binding, source_sha256=sha(__file__),
        fault_scope='SIGKILL_CONTROLLER_ONLY_AFTER_REAL_IO_NO_BUSINESS_STUBS'))
    install_units(plan)
    release_path = ROOT / 'retirement/release.json'
    release = parsed(release_path)
    require(release['operation'] == plan['operation'] and release['manifest_sha256'] == plan['manifest_sha256'],
            'RELEASE_OPERATION')
    deadline = min(plan['expires_at'], built['late_payload_expires_at'])
    controller = process('closure')
    closure_outputs = {}
    while True:
        require(controller.poll() is None, 'CONTROLLER_EXITED_BEFORE_HELD_EFFECTS')
        require(time.time() < deadline, 'ACTUAL_LATE_INPUT_EXPIRED')
        if not closure_outputs:
            for entry in Path('/proc').iterdir():
                if not entry.name.isdigit():
                    continue
                try:
                    arguments = entry.joinpath('cmdline').read_bytes().split(b'\0')[:-1]
                    if arguments == [item.encode() for item in plan['steps']['closure']['run']]:
                        parent = int(entry.joinpath('stat').read_text().rsplit(')', 1)[1].split()[1])
                        require(parent == controller.pid, 'CLOSURE_CHILD_OWNER')
                        closure_outputs = {name: os.open(entry / 'fd' / descriptor, os.O_RDONLY)
                                           for name, descriptor in (('stdout', '1'), ('stderr', '2'))}
                except FileNotFoundError:
                    continue
        if all(Path(path).exists() for path in release['prepared']):
            break
        time.sleep(.025)
    require(len(release['prepared']) == 7 and closure_outputs, 'ACTUAL_PREPARED_COHORT')
    for spelling in release['prepared']:
        path = Path(spelling)
        receipt, child_plan = parsed(path), parsed(path.parent / 'plan.json')
        require(receipt['plan_sha256'] == sha(path.parent / 'plan.json') and all(
            child_plan[name] == release[name] for name in ('operation', 'manifest_sha256', 'expires_at')) and
            receipt.get('activation_permitted') is False, 'ACTUAL_PREPARED_BINDING')
    require(not (ROOT / 'retirement/holder-refused.json').exists(), 'HELD_NATIVE_WORK_FAILED')
    descriptor = os.pidfd_open(controller.pid)
    try:
        signal.pidfd_send_signal(descriptor, signal.SIGKILL)
    finally:
        os.close(descriptor)
    require(controller.wait(timeout=5) == -signal.SIGKILL, 'CONTROLLER_DEATH_REQUIRED')
    save(EVIDENCE / 'controller-killed.json', dict(pid=controller.pid, operation=plan['operation'],
        prepared={path: sha(path) for path in release['prepared']}, at=time.time()))
    save(ROOT / 'retirement/release-authorized.json', dict(operation=release['operation'],
        manifest_sha256=release['manifest_sha256'], release_sha256=sha(release_path)))
    finalized = ROOT / 'retirement/finalizer/finalized.json'
    try:
        while not finalized.exists():
            require(time.time() < deadline, 'LATE_NATIVE_CLOSURE_NOT_FINALIZED')
            time.sleep(.025)
    finally:
        for name, descriptor in closure_outputs.items():
            with (EVIDENCE / ('orphan-closure.' + name)).open('xb') as stream:
                stream.write(os.pread(descriptor, 1024 * 1024, 0))
            os.close(descriptor)
    save(EVIDENCE / 'actual-closure.json', dict(finalized_sha256=sha(finalized), observed_at=time.time()))
    for fault in ('capture', 'apply'):
        wait_child(fault, -signal.SIGKILL, plan['expires_at'])
    wait_child('complete', 0, plan['expires_at'])
    wait_child('admission', -signal.SIGKILL, plan['expires_at'])
    wait_child('first-read', 0, plan['expires_at'])
    observed = parsed(EVIDENCE / 'first-read.stdout')
    require(observed['result'] == 'FIRST_AUTHORITATIVE_WRITE', 'NATIVE_FIRST_WRITE_NOT_OBSERVED')
    wait_child('first-response', -signal.SIGKILL, plan['expires_at'])
    print(json.dumps(dict(result='FAULT_BOUNDARIES_OBSERVED_NOT_AUTONOMY', operation=plan['operation'],
        evidence=str(EVIDENCE)), sort_keys=True))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'child'))
    parser.add_argument('--fault', choices=('closure', 'capture', 'apply', 'complete', 'admission', 'first-read', 'first-response'))
    arguments = parser.parse_args()
    if arguments.action == 'child':
        child(arguments.fault)
    else:
        run()
