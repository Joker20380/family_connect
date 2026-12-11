"""Pinned, finite transfer composition; admission is a separate executable gate."""
import argparse
from contextlib import contextmanager, ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time

if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control.capture_receiver import identity as pinned_identity, pinned
from scripts import mesh_http_retirement as retirement
from scripts import mesh_state_projection as projection
from scripts import mesh_target_apply as target_apply
from scripts import mesh_whole_state as transfer
from scripts.mesh_http_retirement import Budget, digest, read, require, save, sync_directory

SCHEMA = 'fc-mesh-transfer-operation-v1'
PARTICIPANTS = {'OWNER', 'RU', 'NL1', 'NL2'}
PHYSICAL_PARTICIPANTS = {'RU', 'NL1', 'NL2'}
MACHINE = Path('/etc/machine-id')
STAGES = ('closure', 'capture', 'delivery', 'verify', 'apply')
SOURCES = ('mesh_transfer_operation.py', 'mesh_successor_admission.py', 'mesh_whole_state.py',
           'mesh_state_projection.py', 'mesh_target_apply.py', 'mesh_http_retirement.py')
EMPTY_SHA256 = digest(b'')
COMPONENT_OUTPUT_LIMIT = 2 * 1024 * 1024


def sha256(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None


def absolute(value):
    path = Path(value)
    require(path.is_absolute() and '..' not in path.parts and path.resolve() == path and
            not any(item.is_symlink() for item in (path, *path.parents)), 'OPERATION_UNSAFE_PATH')
    return path


def private_directory(path):
    path = absolute(path)
    require(path.is_dir() and all(item.stat().st_uid == 0 and not item.stat().st_mode & 0o022
                                 for item in (path, *path.parents)), 'OPERATION_DIRECTORY_OWNER')
    require(stat.S_IMODE(path.stat().st_mode) == 0o700, 'OPERATION_DIRECTORY_MODE')
    return path


def bound_json(binding):
    raw = read(absolute(binding['path']))
    require(sha256(binding['sha256']) and digest(raw) == binding['sha256'], 'OPERATION_INPUT_PIN')
    return json.loads(raw)


def shared_binding(value, plan):
    require(all(value.get(key) == plan[key] for key in ('operation', 'manifest_sha256', 'expires_at')),
            'OPERATION_SHARED_BINDING')


def load_plan(path, pin, *, history=False):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    plan = bound_json(dict(path=str(path), sha256=pin))
    require(not any(key.startswith('_') for key in plan), 'OPERATION_RESERVED_FIELDS')
    require(plan['schema'] == SCHEMA and re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and
            sha256(plan['manifest_sha256']), 'OPERATION_SCOPE')
    require(type(plan['expires_at']) is int and plan['expires_at'] > 0 and
            (history or 0 < plan['expires_at'] - time.time() <= 600), 'OPERATION_ORIGINAL_DEADLINE')
    expected_participants = PHYSICAL_PARTICIPANTS if 'controller' in plan else PARTICIPANTS
    require(set(plan['participants']) == expected_participants and all(
        re.fullmatch('[a-f0-9]{32}', value['machine_id']) for value in plan['participants'].values()),
        'OPERATION_EXACT_PARTICIPANTS')
    if 'controller' in plan:
        require(plan['controller'] == 'NL1' and len({value['machine_id'] for value in plan['participants'].values()}) == 3 and
                MACHINE.read_text().strip() == plan['participants']['NL1']['machine_id'] and 'capture' in plan['steps'],
                'OPERATION_PHYSICAL_CONTROLLER')
    require(plan['source_sha256'] == digest(read(Path(__file__))) and set(plan['sources']) == set(SOURCES),
            'OPERATION_SOURCE_SET')
    for name in SOURCES:
        require(digest(read(Path(__file__).with_name(name))) == plan['sources'][name], 'OPERATION_SOURCE_PIN')
    root = absolute(plan['state_root'])
    if root.exists():
        private_directory(root)
    else:
        private_directory(root.parent)
    require(set(plan['steps']) in ({'closure', 'delivery'}, {'closure', 'capture', 'delivery'}), 'OPERATION_STEPS')
    for step in plan['steps'].values():
        validate_step(step, plan)
    capture = bound_json(plan['capture']['template'])
    shared_binding(capture, plan)
    require(capture['schema'] == 'fc-mesh-whole-state-plan-v2', 'OPERATION_ACCEPTED_CAPTURE_REQUIRED')
    require(all(binding['sha256'] is None for binding in capture['proofs'].values()),
            'OPERATION_CAPTURE_TEMPLATE_HASH_SLOTS')
    transfer.plan_read(Path(plan['capture']['template']['path']), plan['capture']['template']['sha256'], history=history)
    for field in ('plan_path', 'output', 'delivered'):
        absolute(plan['capture'][field])
    require(capture['projection']['target']['machine_id'] == plan['participants']['NL1']['machine_id'],
            'OPERATION_TARGET_IDENTITY')
    if 'capture' in plan['steps']:
        from scripts import mesh_capture_rpc
        step = plan['steps']['capture']
        remote = bound_json(step['plan'])
        require(step['success_result'] == 'WHOLE_STATE_VERIFIED_INACTIVE' and
                remote['schema'] == mesh_capture_rpc.SCHEMA and remote['mode'] == 'client' and
                remote['source_sha256'] == digest(read(Path(mesh_capture_rpc.__file__))) and
                remote['capture']['template'] == plan['capture']['template'] and
                remote['capture']['plan_path'] == plan['capture']['plan_path'] and
                remote['source'] == dict(role='RU', **plan['participants']['RU']) and
                remote['target'] == dict(role='NL1', machine_id=plan['participants']['NL1']['machine_id']) and
                plan['participants']['RU']['machine_id'] != plan['participants']['NL1']['machine_id'],
                'OPERATION_PHYSICAL_CAPTURE_BINDING')
        arguments = [remote['python']['path'], str(Path(mesh_capture_rpc.__file__).resolve()),
                     '--plan', step['plan']['path'], '--plan-sha256', step['plan']['sha256']]
        require(step['run'] == arguments + ['run'] and step['status'] == arguments + ['status'],
                'OPERATION_PHYSICAL_CAPTURE_EXECUTABLE')
        for binding in [remote['python'], *remote['dependencies']]:
            require(step['files'].get(binding['path']) == binding['sha256'], 'OPERATION_PHYSICAL_CAPTURE_DEPENDENCY')
    plan['_plan_sha256'] = pin
    return plan


def validate_step(step, plan):
    config = bound_json(step['plan'])
    shared_binding(config, plan)
    require(config.get('source_sha256') == step['source_sha256'] and sha256(step['source_sha256']) and
            step['source_sha256'] != EMPTY_SHA256 and
            isinstance(step['success_result'], str) and step['success_result'] not in ('CLOSED', 'UNKNOWN'),
            'OPERATION_COMPONENT_SOURCE_RESULT')
    require(isinstance(step['files'], dict) and step['files'], 'OPERATION_COMPONENT_FILES')
    for action in ('run', 'status'):
        arguments = step[action]
        require(isinstance(arguments, list) and 2 <= len(arguments) <= 64 and
                all(isinstance(item, str) and '\x00' not in item and len(item) <= 4096 for item in arguments),
                'OPERATION_EXECUTABLE_ARGV')
        executable = absolute(arguments[0])
        require(str(executable) in step['files'] and step['files'][str(executable)] != EMPTY_SHA256 and executable.name not in
                ('sh', 'bash', 'dash', 'zsh', 'env', 'echo', 'printf', 'true') and
                not any(item in ('-c', '--command', '-m') for item in arguments), 'OPERATION_NO_SHELL')
        require('--plan' in arguments and '--plan-sha256' in arguments and
                arguments[arguments.index('--plan') + 1] == step['plan']['path'] and
                arguments[arguments.index('--plan-sha256') + 1] == step['plan']['sha256'],
                'OPERATION_PINNED_NATIVE_ARGUMENTS')
    require(step['run'] != step['status'], 'OPERATION_STATUS_SEPARATE')
    require(step['source_sha256'] in step['files'].values(), 'OPERATION_EXECUTABLE_SOURCE_PIN')


def operational_file(stack, spelling, checksum):
    path = absolute(spelling)
    require(sha256(checksum), 'OPERATION_FILE_PIN')
    if checksum != EMPTY_SHA256:
        return pinned(stack, str(path), checksum, 64 * 1024 * 1024)
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    stack.callback(os.close, descriptor)
    before = os.fstat(descriptor)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == 0 and
            not before.st_mode & 0o7022 and before.st_size == 0, 'OPERATION_EMPTY_FILE_BINDING')
    require(os.read(descriptor, 1) == b'' and
            pinned_identity(os.fstat(descriptor)) == pinned_identity(before) and
            pinned_identity(path.stat(follow_symlinks=False)) == pinned_identity(before),
            'OPERATION_EMPTY_FILE_CHANGED')
    snapshot = os.memfd_create('fc-operation-empty-input', os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    stack.callback(os.close, snapshot)
    fcntl.fcntl(snapshot, fcntl.F_ADD_SEALS,
                fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
    return snapshot, b''


def preflight_files(plan, budget):
    steps = list(plan['steps'].values())
    if 'admission' in plan:
        steps.extend(plan['admission'][name] for name in ('runtime', 'activate', 'live_fences'))
    files = {}
    for step in steps:
        budget.remaining()
        validate_step(step, plan)
        for path, checksum in step['files'].items():
            require(path not in files or files[path] == checksum, 'OPERATION_CONFLICTING_FILE_PINS')
            files[path] = checksum
    for path, checksum in files.items():
        budget.remaining()
        with ExitStack() as stack:
            operational_file(stack, path, checksum)
        budget.remaining()
    if 'capture' in plan['steps'] and not (Path(plan['state_root'])/'closure-intent.json').exists():
        from scripts import mesh_capture_rpc
        binding = plan['steps']['capture']['plan']
        mesh_capture_rpc.preflight(Path(binding['path']), binding['sha256'])
        budget.remaining()


def failure_stream(source, destination, budget):
    budget.remaining()
    observed_size = os.fstat(source.fileno()).st_size
    raw = os.pread(source.fileno(), min(observed_size, COMPONENT_OUTPUT_LIMIT), 0)
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(destination.parent)
    budget.remaining()
    return dict(path=str(destination), sha256=digest(raw), retained_bytes=len(raw),
                observed_bytes=observed_size, truncated=observed_size > len(raw))


def component_failure(step, arguments, plan, budget, process, output, errors, failure):
    budget.remaining()
    candidates = [(name, item) for name, item in plan['steps'].items()]
    if 'admission' in plan:
        candidates.extend((name, plan['admission'][name]) for name in ('runtime', 'activate'))
    names = [name for name, candidate in candidates if candidate is step]
    require(len(names) == 1, 'OPERATION_FAILURE_STEP_BINDING')
    name = names[0]
    root = private_directory(plan['state_root'])
    intent = root / (('admission' if name == 'activate' else name) + '-intent.json')
    intent_raw = read(intent)
    intent_value = json.loads(intent_raw)
    shared_binding(intent_value, plan)
    require(intent_value.get('plan_sha256') == plan['_plan_sha256'], 'OPERATION_FAILURE_INTENT_PIN')
    if name in plan['steps']:
        require(intent_value.get('schema') == 'fc-mesh-transfer-stage-v1' and
                intent_value.get('stage') == name and intent_value.get('result') == 'INTENT',
                'OPERATION_FAILURE_INTENT')
    else:
        require(intent_value.get('schema') == 'fc-mesh-successor-admission-v1' and
                intent_value.get('result') == ('ADMISSION_INTENT' if name == 'activate' else 'RUNTIME_INTENT'),
                'OPERATION_FAILURE_INTENT')
    parent = root / 'component-failures'
    if not parent.exists():
        budget.remaining()
        parent.mkdir(mode=0o700)
        sync_directory(root)
    private_directory(parent)
    destination = parent / name
    budget.remaining()
    destination.mkdir(mode=0o700)
    sync_directory(parent)
    private_directory(destination)
    streams = {label: failure_stream(stream, destination / (label + '.bin'), budget)
               for label, stream in (('stdout', output), ('stderr', errors))}
    receipt = destination / 'failure.json'
    budget.remaining()
    save(receipt, dict(schema='fc-mesh-component-failure-v1', result='DIAGNOSTIC_ONLY',
        operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
        expires_at=plan['expires_at'], plan_sha256=plan['_plan_sha256'], step=name, action='run',
        source_sha256=plan['source_sha256'], component_source_sha256=step['source_sha256'],
        component_plan=step['plan'], files=step['files'], argv=arguments,
        intent=dict(path=str(intent), sha256=digest(intent_raw)), pid=process.pid, returncode=process.returncode,
        observed_at=time.time(), error_type=type(failure).__name__, error=str(failure)[:512],
        streams=streams, replay_permitted=False, activation_permitted=False,
        authoritative_effect_absence_proven=False))
    budget.remaining()
    return receipt


def component(step, action, plan, budget, *, admission=None):
    validate_step(step, plan)
    budget.remaining()
    with ExitStack() as stack:
        for path, checksum in step['files'].items():
            operational_file(stack, path, checksum)
            budget.remaining()
        arguments = list(step[action])
        if admission is not None:
            require(action == 'run' and 'activate' in arguments and '--admission' not in arguments and
                    '--admission-sha256' not in arguments, 'OPERATION_ADMISSION_ARGUMENTS')
            arguments += ['--admission', str(admission), '--admission-sha256', digest(read(admission))]
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(arguments, shell=False, stdin=subprocess.DEVNULL, stdout=output,
                                       stderr=errors, close_fds=True, start_new_session=True,
                                       env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'})
            try:
                try:
                    process.wait(timeout=budget.remaining())
                except BaseException:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                    raise
                budget.remaining()
                if process.returncode != 0:
                    reason = ''
                    if output.tell() <= 8192:
                        output.seek(0)
                        try:
                            refused = json.load(output)
                        except (ValueError, UnicodeError):
                            refused = None
                        if isinstance(refused, dict) and isinstance(refused.get('reason'), str) and re.fullmatch(
                                '[A-Z][A-Z0-9_]{1,95}', refused['reason']):
                            reason = ':' + refused['reason']
                    if not reason:
                        size = os.fstat(errors.fileno()).st_size
                        tail = os.pread(errors.fileno(), min(size, 8192), max(0, size - 8192))
                        lines = tail.decode('utf-8', errors='replace').splitlines()
                        match = re.fullmatch(r'(?:(?:ValueError|RuntimeError|AssertionError): |HOST_RPC_REFUSED:)'
                                             r'([A-Z][A-Z0-9_]{1,95})', lines[-1] if lines else '')
                        if match:
                            reason = ':' + match.group(1)
                    raise ValueError('OPERATION_COMPONENT_REFUSED' + reason)
                require(output.tell() <= COMPONENT_OUTPUT_LIMIT, 'OPERATION_COMPONENT_OUTPUT_LIMIT')
                output.seek(0)
                value = json.load(output)
                shared_binding(value, plan)
                require(value.get('source_sha256') == step['source_sha256'] and
                        isinstance(value.get('result'), str), 'OPERATION_COMPONENT_RECEIPT')
            except BaseException as failure:
                if action == 'run':
                    try:
                        receipt = component_failure(step, arguments, plan, budget, process, output, errors, failure)
                    except Exception as diagnostic_failure:
                        failure.add_note('OPERATION_FAILURE_EVIDENCE_INCOMPLETE: ' + str(diagnostic_failure))
                    else:
                        failure.add_note('OPERATION_FAILURE_EVIDENCE: ' + str(receipt))
                raise
    return value


@contextmanager
def locked_root(plan, budget, *, create=False):
    root = absolute(plan['state_root'])
    if not root.exists():
        require(create, 'OPERATION_NOT_STARTED')
        budget.remaining()
        root.mkdir(mode=0o700)
        sync_directory(root.parent)
    private_directory(root)
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('OPERATION_BUSY') from None
        budget.remaining()
        yield root
    finally:
        os.close(descriptor)


@contextmanager
def readonly_window(budget):
    def expired(signum, frame):
        raise TimeoutError('OPERATION_READ_ONLY_DEADLINE')
    previous = signal.getsignal(signal.SIGALRM)
    previous_timer = signal.getitimer(signal.ITIMER_REAL)
    require(previous_timer == (0.0, 0.0), 'OPERATION_EXISTING_TIMER')
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, budget.remaining())
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def journal_read(path, plan, pin, stage):
    value = json.loads(read(path))
    require(value.get('schema') == 'fc-mesh-transfer-stage-v1' and value.get('plan_sha256') == pin and
            value.get('stage') == stage, 'OPERATION_JOURNAL_BINDING')
    shared_binding(value, plan)
    return value


def journal_value(plan, pin, stage, **fields):
    return dict(schema='fc-mesh-transfer-stage-v1', operation=plan['operation'],
                manifest_sha256=plan['manifest_sha256'], expires_at=plan['expires_at'],
                plan_sha256=pin, stage=stage, **fields)


def capture_arguments(plan):
    terminal_path = Path(plan['state_root']) / 'closure-terminal.json'
    receipt = journal_read(terminal_path, plan, plan['_plan_sha256'], 'closure')['receipt'] if terminal_path.exists() else plan['_closure_receipt']
    pin = receipt['capture_plan_sha256']
    path = Path(plan['capture']['plan_path'])
    actual = bound_json(dict(path=str(path), sha256=pin))
    template = bound_json(plan['capture']['template'])
    require(set(actual['proofs']) == set(template['proofs']), 'OPERATION_CAPTURE_PROOF_SET')
    for role, binding in actual['proofs'].items():
        require(sha256(binding['sha256']), 'OPERATION_CAPTURE_PROOF_PIN')
        template['proofs'][role]['sha256'] = binding['sha256']
    require(actual == template, 'OPERATION_CAPTURE_TEMPLATE_CHANGED')
    return path, pin


def capture_plan(plan):
    path, pin = capture_arguments(plan)
    return bound_json(dict(path=str(path), sha256=pin))


def captured_pin(plan):
    terminal = journal_read(Path(plan['state_root']) / 'capture-terminal.json', plan,
                            plan['_plan_sha256'], 'capture')
    pin = terminal['receipt']['capture_sha256']
    require(sha256(pin), 'OPERATION_RETAINED_CAPTURE_PIN')
    source = Path(plan['capture']['output']) / 'capture.json'
    if source.exists():
        require(digest(transfer.read_receipt(source)) == pin, 'OPERATION_CAPTURE_CHANGED')
    return pin


def observe_stage(stage, plan, budget, *, history=False):
    if stage in plan['steps']:
        return component(plan['steps'][stage], 'status', plan, budget)
    path, pin = capture_arguments(plan)
    delivered = Path(plan['capture']['delivered'])
    if stage == 'capture':
        if not Path(plan['capture']['output']).exists() and (Path(plan['state_root']) / 'capture-terminal.json').exists():
            return transfer.verify(path, pin, delivered, captured_pin(plan), history=history)
        return transfer.reconcile(path, pin, Path(plan['capture']['output']), history=history)
    capture_pin = captured_pin(plan)
    if stage == 'verify':
        return transfer.verify(path, pin, delivered, capture_pin, history=history)
    require(stage == 'apply', 'OPERATION_STAGE')
    target = Path(capture_plan(plan)['projection']['target']['root'])
    if not (target / 'applied.json').exists():
        return dict(result='PARTIAL_TARGET_RETAINED' if target.exists() else 'TARGET_NOT_STARTED')
    return target_apply.apply(path, pin, delivered, capture_pin, history=True)


def stage_success(stage, value, plan):
    expected = plan['steps'][stage]['success_result'] if stage in plan['steps'] else {
        'capture': 'WHOLE_STATE_VERIFIED_INACTIVE', 'verify': 'WHOLE_STATE_VERIFIED_INACTIVE',
        'apply': 'TARGET_APPLIED_INACTIVE'}[stage]
    return value.get('result') == expected


def perform_stage(stage, plan, budget):
    if stage in plan['steps']:
        return component(plan['steps'][stage], 'run', plan, budget)
    path, pin = capture_arguments(plan)
    if stage == 'capture':
        return transfer.continue_capture(path, pin, Path(plan['capture']['output']))
    if stage == 'verify':
        return observe_stage(stage, plan, budget)
    return target_apply.apply(path, pin, Path(plan['capture']['delivered']), captured_pin(plan))


def run(plan_path, pin, action='continue', *, history=False):
    require(action in ('capture', 'continue', 'status', 'reconcile'), 'OPERATION_ACTION')
    readonly = action in ('status', 'reconcile')
    require(not history or readonly, 'HISTORY_CANNOT_AUTHORIZE_EFFECTS')
    plan = load_plan(plan_path, pin, history=history)
    if (Path(plan['state_root']) / 'admission-intent.json').exists():
        require(readonly, 'OPERATION_ADMISSION_STARTED_USE_SUCCESSOR_STATUS')
        from scripts import mesh_successor_admission
        return mesh_successor_admission.run(plan_path, pin, action, history=history)
    budget = Budget(time.time() + 120 if history else plan['expires_at'])
    if not readonly:
        preflight_files(plan, budget)
    common = dict(schema='fc-mesh-transfer-operation-status-v1', operation=plan['operation'],
                  manifest_sha256=plan['manifest_sha256'], plan_sha256=pin, expires_at=plan['expires_at'],
                  activation_permitted=False, admission='SEPARATE_EXECUTABLE_REQUIRED',
                  mode='HISTORICAL_READ_ONLY' if history else 'READ_ONLY' if readonly else 'ORIGINAL_WINDOW')
    if readonly and not Path(plan['state_root']).exists():
        return dict(common, result='NOT_STARTED', stages={})
    with ExitStack() as stack:
        if readonly:
            stack.enter_context(readonly_window(budget))
        root = stack.enter_context(locked_root(plan, budget, create=not readonly))
        results = {}
        for stage in STAGES[:2] if action == 'capture' else STAGES:
            budget.remaining()
            intent, terminal = root / (stage + '-intent.json'), root / (stage + '-terminal.json')
            require(not terminal.exists() or intent.exists(), 'OPERATION_TERMINAL_WITHOUT_INTENT')
            if intent.exists():
                journal_read(intent, plan, pin, stage)
                if terminal.exists():
                    saved = journal_read(terminal, plan, pin, stage)
                    require(stage_success(stage, saved['receipt'], plan), 'OPERATION_TERMINAL_RESULT')
                value = observe_stage(stage, plan, budget, history=history)
            elif readonly:
                results[stage] = 'NOT_STARTED'
                break
            else:
                budget.remaining()
                save(intent, journal_value(plan, pin, stage, result='INTENT'))
                value = perform_stage(stage, plan, budget)
            budget.remaining()
            results[stage] = value['result']
            if not stage_success(stage, value, plan):
                return dict(common, result='UNKNOWN_RETAINED_NO_REPLAY', stages=results)
            if stage == 'closure':
                plan['_closure_receipt'] = value
                capture_arguments(plan)
            if not readonly and not terminal.exists():
                save(terminal, journal_value(plan, pin, stage, receipt=value))
        budget.remaining()
        complete = set(results) == set(STAGES) and all(stage_success(stage, dict(result=value), plan)
                                                       for stage, value in results.items())
        return dict(common, result='TARGET_VERIFIED_INACTIVE' if complete else 'CAPTURED_INACTIVE' if
                    action == 'capture' else 'INCOMPLETE', stages=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('capture', 'continue', 'status', 'reconcile'))
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--history', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.plan, args.plan_sha256, args.action, history=args.history)))


if __name__ == '__main__':
    main()
