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

from control.capture_receiver import pinned
from scripts import mesh_http_retirement as retirement
from scripts import mesh_state_projection as projection
from scripts import mesh_target_apply as target_apply
from scripts import mesh_whole_state as transfer
from scripts.mesh_http_retirement import Budget, digest, read, require, save, sync_directory

SCHEMA = 'fc-mesh-transfer-operation-v1'
PARTICIPANTS = {'OWNER', 'RU', 'NL1', 'NL2'}
STAGES = ('closure', 'capture', 'delivery', 'verify', 'apply')
SOURCES = ('mesh_transfer_operation.py', 'mesh_successor_admission.py', 'mesh_whole_state.py',
           'mesh_state_projection.py', 'mesh_target_apply.py', 'mesh_http_retirement.py')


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
    require(set(plan['participants']) == PARTICIPANTS and all(
        re.fullmatch('[a-f0-9]{32}', value['machine_id']) for value in plan['participants'].values()),
        'OPERATION_EXACT_PARTICIPANTS')
    require(plan['source_sha256'] == digest(read(Path(__file__))) and set(plan['sources']) == set(SOURCES),
            'OPERATION_SOURCE_SET')
    for name in SOURCES:
        require(digest(read(Path(__file__).with_name(name))) == plan['sources'][name], 'OPERATION_SOURCE_PIN')
    root = absolute(plan['state_root'])
    if root.exists():
        private_directory(root)
    else:
        private_directory(root.parent)
    require(set(plan['steps']) == {'closure', 'delivery'}, 'OPERATION_STEPS')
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
    plan['_plan_sha256'] = pin
    return plan


def validate_step(step, plan):
    config = bound_json(step['plan'])
    shared_binding(config, plan)
    require(config.get('source_sha256') == step['source_sha256'] and sha256(step['source_sha256']) and
            isinstance(step['success_result'], str) and step['success_result'] not in ('CLOSED', 'UNKNOWN'),
            'OPERATION_COMPONENT_SOURCE_RESULT')
    require(isinstance(step['files'], dict) and step['files'], 'OPERATION_COMPONENT_FILES')
    for action in ('run', 'status'):
        arguments = step[action]
        require(isinstance(arguments, list) and 2 <= len(arguments) <= 64 and
                all(isinstance(item, str) and '\x00' not in item and len(item) <= 4096 for item in arguments),
                'OPERATION_EXECUTABLE_ARGV')
        executable = absolute(arguments[0])
        require(str(executable) in step['files'] and executable.name not in
                ('sh', 'bash', 'dash', 'zsh', 'env', 'echo', 'printf', 'true') and
                not any(item in ('-c', '--command', '-m') for item in arguments), 'OPERATION_NO_SHELL')
        require('--plan' in arguments and '--plan-sha256' in arguments and
                arguments[arguments.index('--plan') + 1] == step['plan']['path'] and
                arguments[arguments.index('--plan-sha256') + 1] == step['plan']['sha256'],
                'OPERATION_PINNED_NATIVE_ARGUMENTS')
    require(step['run'] != step['status'], 'OPERATION_STATUS_SEPARATE')
    require(step['source_sha256'] in step['files'].values(), 'OPERATION_EXECUTABLE_SOURCE_PIN')


def component(step, action, plan, budget, *, admission=None):
    validate_step(step, plan)
    budget.remaining()
    with ExitStack() as stack:
        for path, checksum in step['files'].items():
            pinned(stack, str(absolute(path)), checksum, 64 * 1024 * 1024)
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
                process.wait(timeout=budget.remaining())
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise
            budget.remaining()
            require(process.returncode == 0, 'OPERATION_COMPONENT_REFUSED')
            require(output.tell() <= 2 * 1024 * 1024, 'OPERATION_COMPONENT_OUTPUT_LIMIT')
            output.seek(0)
            value = json.load(output)
    shared_binding(value, plan)
    require(value.get('source_sha256') == step['source_sha256'] and
            isinstance(value.get('result'), str), 'OPERATION_COMPONENT_RECEIPT')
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
