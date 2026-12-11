import copy
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import pytest

from scripts import mesh_transfer_operation as operation
from scripts import mesh_whole_state as transfer
from test_mesh_whole_state import prepared, projected, seal_projected, isolated_machine_id


ACTOR = '''import argparse, hashlib, json, os, shutil
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument('--plan', required=True)
parser.add_argument('--plan-sha256', required=True)
parser.add_argument('action')
args = parser.parse_args()
raw = Path(args.plan).read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.plan_sha256
plan = json.loads(raw)
receipt = Path(plan['receipt'])
if args.action == plan.get('fail_action', 'run') and 'diagnostic_exit' in plan:
    os.write(1, bytes.fromhex(plan.get('diagnostic_stdout', '')) * plan.get('diagnostic_repeat', 1))
    os.write(2, bytes.fromhex(plan.get('diagnostic_stderr', '')) * plan.get('diagnostic_repeat', 1))
    os._exit(plan['diagnostic_exit'])
if args.action == 'run':
    assert not receipt.exists()
    if plan['role'] == 'delivery':
        shutil.copytree(plan['output'], plan['delivered'])
    with receipt.open('x') as stream:
        json.dump(plan['response'], stream)
        stream.flush()
        os.fsync(stream.fileno())
    receipt.chmod(0o600)
    if plan.get('lose_response'):
        os._exit(9)
if receipt.exists():
    print(receipt.read_text())
else:
    value = dict(plan['response'], result='NOT_STARTED')
    print(json.dumps(value))
'''


def write_json(path, value):
    path.write_bytes(transfer.canonical(value) + b'\n')
    path.chmod(0o600)
    return operation.digest(path.read_bytes())


def step_fixture(root, shared, role, source, **extra):
    config = dict(operation=shared['operation'], manifest_sha256=shared['manifest_sha256'],
                  expires_at=shared['expires_at'], source_sha256=operation.digest(source.read_bytes()),
                  role=role, receipt=str(root / (role + '-actor.json')), **extra)
    response = dict(operation=config['operation'], manifest_sha256=config['manifest_sha256'],
                    expires_at=config['expires_at'], source_sha256=config['source_sha256'],
                    result=role.upper() + '_COMPLETE')
    if role == 'closure':
        response['capture_plan_sha256'] = extra['capture_plan_sha256']
    config['response'] = response
    path = root / (role + '-plan.json')
    pin = write_json(path, config)
    executable = str(Path(sys.executable).resolve())
    arguments = [executable, str(source), '--plan', str(path), '--plan-sha256', pin]
    return dict(plan=dict(path=str(path), sha256=pin),
                files={executable: operation.digest(Path(executable).read_bytes()),
                       str(source): operation.digest(source.read_bytes())},
                run=arguments + ['run'], status=arguments + ['status'],
                source_sha256=config['source_sha256'], success_result=response['result'])


@pytest.fixture
def composed(prepared, tmp_path):
    capture, capture_path, output = projected(prepared)
    capture_pin = seal_projected(capture, capture_path)
    template = copy.deepcopy(capture)
    for proof in template['proofs'].values():
        proof['sha256'] = None
    template_path = tmp_path / 'capture-template.json'
    template_pin = write_json(template_path, template)
    actor = tmp_path / 'actor.py'
    actor.write_text(ACTOR)
    actor.chmod(0o600)
    delivered = tmp_path / 'delivered'
    root = tmp_path / 'operation'
    plan = dict(schema=operation.SCHEMA, operation=capture['operation'], manifest_sha256=capture['manifest_sha256'],
                expires_at=capture['expires_at'], state_root=str(root),
                source_sha256=operation.digest(Path(operation.__file__).read_bytes()),
                sources={name: operation.digest(Path(operation.__file__).with_name(name).read_bytes())
                         for name in operation.SOURCES},
                participants={role: dict(machine_id='a' * 32) for role in operation.PARTICIPANTS},
                capture=dict(template=dict(path=str(template_path), sha256=template_pin),
                             plan_path=str(capture_path), output=str(output), delivered=str(delivered)))
    plan['steps'] = dict(closure=step_fixture(tmp_path, plan, 'closure', actor, capture_plan_sha256=capture_pin),
                         delivery=step_fixture(tmp_path, plan, 'delivery', actor, output=str(output), delivered=str(delivered)))
    path = tmp_path / 'operation-plan.json'
    return plan, path, write_json(path, plan)


def test_actual_capture_delivery_apply_and_completed_repeat(composed):
    plan, path, pin = composed
    result = operation.run(path, pin)
    assert result['result'] == 'TARGET_VERIFIED_INACTIVE'
    assert result['activation_permitted'] is False
    assert operation.run(path, pin)['result'] == result['result']
    assert operation.run(path, pin, 'status')['result'] == result['result']
    for role in ('closure', 'delivery'):
        assert Path(plan['steps'][role]['plan']['path']).with_name(role + '-actor.json').is_file()
    assert not (Path(plan['state_root']) / 'admission-intent.json').exists()


@pytest.mark.parametrize('stage', ['closure', 'delivery'])
def test_lost_response_reconciles_without_second_dispatch(composed, stage):
    plan, path, pin = composed
    step = plan['steps'][stage]
    child_path = Path(step['plan']['path'])
    child = json.loads(child_path.read_bytes())
    child['lose_response'] = True
    child_pin = write_json(child_path, child)
    previous = step['plan']['sha256']
    step['plan']['sha256'] = child_pin
    for action in ('run', 'status'):
        step[action] = [child_pin if value == previous else value for value in step[action]]
    pin = write_json(path, plan)
    with pytest.raises(ValueError, match='COMPONENT_REFUSED'):
        operation.run(path, pin)
    assert (Path(plan['state_root']) / (stage + '-intent.json')).exists()
    assert not (Path(plan['state_root']) / (stage + '-terminal.json')).exists()
    assert operation.run(path, pin)['result'] == 'TARGET_VERIFIED_INACTIVE'


def test_intent_without_effect_is_unknown_not_replayed(composed):
    plan, path, pin = composed
    root = Path(plan['state_root'])
    root.mkdir(mode=0o700)
    operation.save(root / 'closure-intent.json', operation.journal_value(plan, pin, 'closure', result='INTENT'))
    assert operation.run(path, pin)['result'] == 'UNKNOWN_RETAINED_NO_REPLAY'
    assert not Path(json.loads(Path(plan['steps']['closure']['plan']['path']).read_bytes())['receipt']).exists()


@pytest.mark.parametrize('field', ['expires_at', 'database_schemas', 'projection', 'manifest_sha256'])
def test_producer_may_fill_only_proof_hash_slots(composed, field):
    plan, path, pin = composed
    child_path = Path(plan['capture']['plan_path'])
    actual = json.loads(child_path.read_bytes())
    if field == 'expires_at':
        actual[field] += 1
    elif field == 'manifest_sha256':
        actual[field] = 'f' * 64
    elif field == 'database_schemas':
        actual[field]['access/access.db'] = 'f' * 64
    else:
        actual[field]['target']['root'] += '-changed'
    changed = write_json(child_path, actual)
    closure = plan['steps']['closure']
    config = json.loads(Path(closure['plan']['path']).read_bytes())
    config['response']['capture_plan_sha256'] = changed
    old = closure['plan']['sha256']
    closure['plan']['sha256'] = write_json(Path(closure['plan']['path']), config)
    for action in ('run', 'status'):
        closure[action] = [closure['plan']['sha256'] if value == old else value for value in closure[action]]
    pin = write_json(path, plan)
    with pytest.raises(ValueError, match='CAPTURE_TEMPLATE_CHANGED'):
        operation.run(path, pin)
    assert not Path(plan['capture']['output']).exists()


def test_historical_read_only_preserves_every_byte(composed, monkeypatch):
    plan, path, pin = composed
    operation.run(path, pin)
    before = {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 10)
    with pytest.raises(ValueError, match='ORIGINAL_DEADLINE'):
        operation.run(path, pin)
    assert operation.run(path, pin, 'reconcile', history=True)['result'] == 'TARGET_VERIFIED_INACTIVE'
    after = {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    assert before == after
    with pytest.raises(ValueError, match='HISTORY_CANNOT_AUTHORIZE_EFFECTS'):
        operation.run(path, pin, history=True)


@pytest.mark.parametrize('defect', ['missing', 'changed'])
@pytest.mark.parametrize('history', [False, True])
def test_retained_capture_status_ignores_undispatched_operational_inputs(composed, monkeypatch, defect, history):
    plan, path, _ = composed
    future = path.parent / 'delivery-only-input'
    future.write_bytes(b'pinned future delivery input')
    future.chmod(0o600)
    plan['steps']['delivery']['files'][str(future)] = operation.digest(future.read_bytes())
    checksum = write_json(path, plan)
    assert operation.run(path, checksum, 'capture')['result'] == 'CAPTURED_INACTIVE'
    if defect == 'missing':
        future.unlink()
    else:
        future.write_bytes(b'changed after capture')
    before = {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}
    if history:
        monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 10)
    monkeypatch.setattr(operation, 'preflight_files', lambda *args: pytest.fail('readonly whole-plan preflight'))
    result = operation.run(path, checksum, 'status', history=history)
    assert result['result'] == 'INCOMPLETE'
    assert result['stages']['capture'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    assert result['stages']['delivery'] == 'NOT_STARTED'
    assert result['activation_permitted'] is False
    assert not (Path(plan['state_root']) / 'admission-intent.json').exists()
    assert before == {str(item): item.read_bytes() for item in path.parent.rglob('*') if item.is_file()}


def test_partial_capture_never_promoted_or_recopied(composed, monkeypatch):
    plan, path, pin = composed
    original = transfer.save_receipt
    def die_before_capture_terminal(destination, value):
        if destination.name == 'capture.json':
            raise RuntimeError('durable-death')
        original(destination, value)
    monkeypatch.setattr(transfer, 'save_receipt', die_before_capture_terminal)
    with pytest.raises(RuntimeError, match='durable-death'):
        operation.run(path, pin)
    monkeypatch.setattr(transfer, 'save_receipt', original)
    result = operation.run(path, pin)
    assert result['result'] == 'UNKNOWN_RETAINED_NO_REPLAY'
    assert result['stages']['capture'] == 'PARTIAL_CAPTURE_RETAINED'
    assert not (Path(plan['capture']['output']) / 'capture.json').exists()


def test_real_process_death_after_effect_before_terminal(composed):
    plan, path, pin = composed
    process = os.fork()
    if process == 0:
        original = operation.save
        def terminate(destination, value):
            if destination.name == 'capture-terminal.json':
                os.kill(os.getpid(), signal.SIGKILL)
            original(destination, value)
        operation.save = terminate
        operation.run(path, pin)
        os._exit(1)
    _, status = os.waitpid(process, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    assert (Path(plan['capture']['output']) / 'capture.json').exists()
    assert not (Path(plan['state_root']) / 'capture-terminal.json').exists()
    assert operation.run(path, pin)['result'] == 'TARGET_VERIFIED_INACTIVE'


def test_plan_hash_and_terminal_owner_guard_recovery(composed):
    plan, path, pin = composed
    operation.run(path, pin)
    with pytest.raises(ValueError, match='INPUT_PIN'):
        operation.run(path, 'f' * 64, 'status')
    terminal = Path(plan['state_root']) / 'capture-terminal.json'
    value = json.loads(terminal.read_bytes())
    value['plan_sha256'] = 'f' * 64
    write_json(terminal, value)
    with pytest.raises(ValueError, match='JOURNAL_BINDING'):
        operation.run(path, pin, 'status')


def test_closed_receipt_shell_and_missing_participant_refused(composed):
    plan, path, pin = composed
    plan['steps']['closure']['success_result'] = 'CLOSED'
    with pytest.raises(ValueError, match='COMPONENT_SOURCE_RESULT'):
        operation.run(path, write_json(path, plan))
    plan['steps']['closure']['success_result'] = 'CLOSURE_COMPLETE'
    plan['steps']['closure']['run'][0] = '/bin/sh'
    with pytest.raises(ValueError):
        operation.run(path, write_json(path, plan))
    del plan['participants']['OWNER']
    with pytest.raises(ValueError, match='EXACT_PARTICIPANTS'):
        operation.run(path, write_json(path, plan))


def test_empty_operational_modules_complete_without_relaxing_capture_guard(composed):
    plan, path, pin = composed
    for relative in ('cryptography/py.typed', 'compression/__init__.py', 'compression/_common/__init__.py'):
        empty = path.parent / relative
        empty.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        empty.touch(mode=0o644)
        for step in plan['steps'].values():
            step['files'][str(empty)] = operation.EMPTY_SHA256
        with ExitStack() as stack:
            descriptor, raw = operation.operational_file(stack, str(empty), operation.EMPTY_SHA256)
            assert raw == b'' and os.read(descriptor, 1) == b''
            assert fcntl.fcntl(descriptor, fcntl.F_GET_SEALS) & fcntl.F_SEAL_WRITE
        with ExitStack() as stack, pytest.raises(ValueError, match='CAPTURE_BINDING_REFUSED'):
            operation.pinned(stack, str(empty), operation.EMPTY_SHA256, 64 * 1024 * 1024)
    pin = write_json(path, plan)
    assert operation.run(path, pin)['result'] == 'TARGET_VERIFIED_INACTIVE'
    assert operation.run(path, pin)['result'] == 'TARGET_VERIFIED_INACTIVE'


@pytest.mark.parametrize('kind', ['executable', 'source'])
def test_empty_operational_exception_never_accepts_executable_source(composed, kind):
    plan, path, pin = composed
    step = plan['steps']['closure']
    if kind == 'executable':
        step['files'][step['run'][0]] = operation.EMPTY_SHA256
    else:
        config_path = Path(step['plan']['path'])
        config = json.loads(config_path.read_bytes())
        config['source_sha256'] = operation.EMPTY_SHA256
        old = step['plan']['sha256']
        step['plan']['sha256'] = write_json(config_path, config)
        step['source_sha256'] = operation.EMPTY_SHA256
        for action in ('run', 'status'):
            step[action] = [step['plan']['sha256'] if value == old else value for value in step[action]]
    with pytest.raises(ValueError, match='OPERATION_NO_SHELL|OPERATION_COMPONENT_SOURCE_RESULT'):
        operation.run(path, write_json(path, plan))
    assert not Path(plan['state_root']).exists()


@pytest.mark.parametrize('defect', ['missing', 'wrong-hash', 'nonempty', 'symlink', 'hardlink',
                                  'writable', 'foreign-owner', 'fifo', 'special-mode'])
def test_bad_later_operational_input_refuses_before_any_intent(composed, defect):
    plan, path, pin = composed
    empty = path.parent / 'operational-empty'
    empty.touch(mode=0o644)
    checksum = operation.EMPTY_SHA256
    if defect == 'missing':
        empty.unlink()
    elif defect == 'wrong-hash':
        checksum = 'f' * 64
    elif defect == 'nonempty':
        empty.write_bytes(b'changed')
    elif defect == 'symlink':
        actual = empty.with_name('actual-empty')
        empty.rename(actual)
        empty.symlink_to(actual)
    elif defect == 'hardlink':
        os.link(empty, empty.with_name('another-link'))
    elif defect == 'writable':
        empty.chmod(0o666)
    elif defect == 'foreign-owner':
        os.chown(empty, 1, 1)
    elif defect == 'fifo':
        empty.unlink()
        os.mkfifo(empty, 0o600)
    else:
        empty.chmod(0o4644)
    plan['steps']['delivery']['files'][str(empty)] = checksum
    with pytest.raises((ValueError, FileNotFoundError)):
        operation.run(path, write_json(path, plan))
    assert not Path(plan['state_root']).exists()
    assert not (path.parent / 'closure-actor.json').exists()
    assert not Path(plan['capture']['output']).exists()


@pytest.mark.parametrize('mutation', ['growth', 'replacement'])
def test_empty_operational_pin_detects_read_time_change(composed, monkeypatch, mutation):
    _, path, _ = composed
    empty = path.parent / 'empty-changing'
    empty.touch(mode=0o644)
    original = os.read
    def changed(descriptor, size):
        value = original(descriptor, size)
        if mutation == 'growth':
            empty.write_bytes(b'x')
        else:
            replacement = empty.with_name('replacement')
            replacement.touch(mode=0o644)
            replacement.replace(empty)
        return value
    monkeypatch.setattr(os, 'read', changed)
    with ExitStack() as stack, pytest.raises(ValueError, match='OPERATION_EMPTY_FILE_CHANGED'):
        operation.operational_file(stack, str(empty), operation.EMPTY_SHA256)


def test_preflight_deduplicates_and_conflicting_pins_refuse_before_open(tmp_path, monkeypatch):
    from types import SimpleNamespace
    opened = []
    validations = []
    monkeypatch.setattr(operation, 'validate_step', lambda step, plan: validations.append(step))
    monkeypatch.setattr(operation, 'operational_file', lambda stack, path, checksum: opened.append((path, checksum)))
    shared = dict(files={str(tmp_path / 'empty'): operation.EMPTY_SHA256})
    plan = dict(steps=dict(closure=shared, delivery=shared),
                admission=dict(runtime=shared, activate=shared, live_fences=shared))
    budget = SimpleNamespace(remaining=lambda: 1)
    operation.preflight_files(plan, budget)
    assert len(validations) == 5 and opened == list(shared['files'].items())
    opened.clear()
    plan['admission']['activate'] = dict(files={str(tmp_path / 'empty'): 'f' * 64})
    with pytest.raises(ValueError, match='OPERATION_CONFLICTING_FILE_PINS'):
        operation.preflight_files(plan, budget)
    assert opened == []


def test_preflight_lateness_does_not_create_operation_root(composed, monkeypatch):
    plan, path, pin = composed
    original = operation.operational_file
    def late(*args):
        result = original(*args)
        monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 1)
        return result
    monkeypatch.setattr(operation, 'operational_file', late)
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        operation.run(path, pin)
    assert not Path(plan['state_root']).exists()
    assert not (path.parent / 'closure-actor.json').exists()


def test_changed_after_preflight_retains_unknown_intent_without_dispatch_retry(composed, monkeypatch):
    plan, path, pin = composed
    empty = path.parent / 'empty-before-dispatch'
    empty.touch(mode=0o644)
    plan['steps']['closure']['files'][str(empty)] = operation.EMPTY_SHA256
    pin = write_json(path, plan)
    original = operation.save
    def changed(destination, value):
        original(destination, value)
        if destination.name == 'closure-intent.json':
            empty.write_bytes(b'changed after preflight')
    monkeypatch.setattr(operation, 'save', changed)
    with pytest.raises(ValueError, match='OPERATION_EMPTY_FILE_BINDING'):
        operation.run(path, pin)
    intent = Path(plan['state_root']) / 'closure-intent.json'
    retained = intent.read_bytes()
    assert not (path.parent / 'closure-actor.json').exists()
    monkeypatch.setattr(operation, 'save', original)
    empty.write_bytes(b'')
    assert operation.run(path, pin)['result'] == 'UNKNOWN_RETAINED_NO_REPLAY'
    assert intent.read_bytes() == retained
    assert not (path.parent / 'closure-actor.json').exists()
    assert not (Path(plan['state_root']) / 'closure-terminal.json').exists()


def failure_actor(composed, **settings):
    plan, path, _ = composed
    step = plan['steps']['closure']
    child_path = Path(step['plan']['path'])
    child = json.loads(child_path.read_bytes())
    child.update(settings)
    previous = step['plan']['sha256']
    checksum = write_json(child_path, child)
    step['plan']['sha256'] = checksum
    for action in ('run', 'status'):
        step[action] = [checksum if value == previous else value for value in step[action]]
    return plan, path, write_json(path, plan)


def test_readonly_component_refusal_reports_safe_code_without_writing_evidence(composed):
    plan, path, checksum = failure_actor(composed, diagnostic_exit=23, fail_action='status',
        diagnostic_stdout=b'{"reason":"TARGET_UNIT_BINDING"}'.hex(), diagnostic_stderr=b'private stderr'.hex())
    loaded = operation.load_plan(path, checksum)
    before = set(Path(loaded['state_root']).rglob('*'))
    with pytest.raises(ValueError, match='OPERATION_COMPONENT_REFUSED:TARGET_UNIT_BINDING'):
        operation.component(loaded['steps']['closure'], 'status', loaded, operation.Budget(loaded['expires_at']))
    assert set(Path(loaded['state_root']).rglob('*')) == before


@pytest.mark.parametrize('stderr,code', [
    (b'private traceback\nHOST_RPC_REFUSED:INDEPENDENT_EFFECT_READBACK_MISMATCH\n',
     ':INDEPENDENT_EFFECT_READBACK_MISMATCH'),
    (b'x' * 10000 + b'\nValueError: LIVE_FENCE_DIFFERS_FROM_CAPTURE_PROOF\n',
     ':LIVE_FENCE_DIFFERS_FROM_CAPTURE_PROOF'),
    (b'ValueError: private value /secret/path\n', ''),
    (b'HOST_RPC_REFUSED:ALLOWED\nprivate trailing data', ''),
], ids=('nested-rpc', 'bounded-traceback-tail', 'private-value', 'untrusted-trailer'))
def test_readonly_component_stderr_code_is_bounded_and_never_mutates(composed, stderr, code):
    plan, path, checksum = failure_actor(composed, diagnostic_exit=23, fail_action='status',
        diagnostic_stdout=b'not JSON'.hex(), diagnostic_stderr=stderr.hex())
    loaded = operation.load_plan(path, checksum)
    before = set(Path(loaded['state_root']).rglob('*'))
    with pytest.raises(ValueError) as error:
        operation.component(loaded['steps']['closure'], 'status', loaded, operation.Budget(loaded['expires_at']))
    assert str(error.value) == 'OPERATION_COMPONENT_REFUSED' + code
    assert set(Path(loaded['state_root']).rglob('*')) == before


def test_child_failure_preserves_raw_private_pinned_evidence_without_replay(composed):
    stdout, stderr = b'partial\x00\xffresult\n', b'Traceback\nMAILBOX_OPERATION_BINDING\n'
    plan, path, checksum = failure_actor(composed, diagnostic_exit=23,
        diagnostic_stdout=stdout.hex(), diagnostic_stderr=stderr.hex())
    with pytest.raises(ValueError, match='OPERATION_COMPONENT_REFUSED') as error:
        operation.run(path, checksum)
    root = Path(plan['state_root'])
    evidence = root / 'component-failures/closure'
    receipt = json.loads((evidence / 'failure.json').read_bytes())
    assert str(evidence / 'failure.json') in error.value.__notes__[0]
    assert receipt['result'] == 'DIAGNOSTIC_ONLY'
    assert receipt['returncode'] == 23 and receipt['pid'] > 0
    assert receipt['expires_at'] == plan['expires_at'] and receipt['plan_sha256'] == checksum
    assert receipt['component_plan'] == plan['steps']['closure']['plan']
    assert receipt['files'] == plan['steps']['closure']['files']
    assert receipt['source_sha256'] == plan['source_sha256']
    assert receipt['component_source_sha256'] == plan['steps']['closure']['source_sha256']
    assert receipt['argv'] == plan['steps']['closure']['run']
    assert receipt['intent'] == dict(path=str(root / 'closure-intent.json'),
                                   sha256=operation.digest((root / 'closure-intent.json').read_bytes()))
    assert receipt['replay_permitted'] is receipt['activation_permitted'] is False
    assert receipt['authoritative_effect_absence_proven'] is False
    for label, raw in (('stdout', stdout), ('stderr', stderr)):
        destination = evidence / (label + '.bin')
        assert destination.read_bytes() == raw
        assert destination.stat().st_uid == 0 and destination.stat().st_mode & 0o777 == 0o600
        assert receipt['streams'][label] == dict(path=str(destination), sha256=operation.digest(raw),
            observed_bytes=len(raw), retained_bytes=len(raw), truncated=False)
    assert evidence.stat().st_mode & 0o777 == 0o700
    assert not (root / 'closure-terminal.json').exists()
    assert not (path.parent / 'closure-actor.json').exists()
    before = {str(entry): entry.read_bytes() for entry in root.rglob('*') if entry.is_file()}
    assert operation.run(path, checksum)['result'] == 'UNKNOWN_RETAINED_NO_REPLAY'
    assert before == {str(entry): entry.read_bytes() for entry in root.rglob('*') if entry.is_file()}


def test_child_failure_evidence_is_bounded_and_declares_truncation(composed, monkeypatch):
    monkeypatch.setattr(operation, 'COMPONENT_OUTPUT_LIMIT', 64)
    plan, path, checksum = failure_actor(composed, diagnostic_exit=7,
        diagnostic_stdout='61', diagnostic_stderr='ff', diagnostic_repeat=1024)
    with pytest.raises(ValueError, match='OPERATION_COMPONENT_REFUSED'):
        operation.run(path, checksum)
    evidence = Path(plan['state_root']) / 'component-failures/closure'
    receipt = json.loads((evidence / 'failure.json').read_bytes())
    for label, pattern in (('stdout', b'a'), ('stderr', b'\xff')):
        assert (evidence / (label + '.bin')).read_bytes() == pattern * 64
        assert receipt['streams'][label]['observed_bytes'] == 1024
        assert receipt['streams'][label]['retained_bytes'] == 64
        assert receipt['streams'][label]['truncated'] is True


def test_invalid_child_json_also_retains_failure_evidence(composed):
    plan, path, checksum = failure_actor(composed, diagnostic_exit=0,
        diagnostic_stdout=b'not JSON\n'.hex(), diagnostic_stderr=b'actual diagnostic\n'.hex())
    with pytest.raises(json.JSONDecodeError):
        operation.run(path, checksum)
    evidence = Path(plan['state_root']) / 'component-failures/closure'
    receipt = json.loads((evidence / 'failure.json').read_bytes())
    assert receipt['returncode'] == 0 and receipt['error_type'] == 'JSONDecodeError'
    assert (evidence / 'stderr.bin').read_bytes() == b'actual diagnostic\n'
    assert not (Path(plan['state_root']) / 'closure-terminal.json').exists()


def test_readonly_child_failure_never_creates_diagnostics(composed):
    plan, path, checksum = failure_actor(composed, diagnostic_exit=4, fail_action='status')
    root = Path(plan['state_root'])
    root.mkdir(mode=0o700)
    operation.save(root / 'closure-intent.json', operation.journal_value(plan, checksum, 'closure', result='INTENT'))
    before = {entry.name: entry.read_bytes() for entry in root.iterdir()}
    with pytest.raises(ValueError, match='OPERATION_COMPONENT_REFUSED'):
        operation.run(path, checksum, 'status', history=True)
    assert before == {entry.name: entry.read_bytes() for entry in root.iterdir()}


def test_late_diagnostic_fsync_retains_partial_without_terminal_or_new_budget(composed, monkeypatch):
    plan, path, checksum = failure_actor(composed, diagnostic_exit=8, diagnostic_stdout='ff')
    original = operation.sync_directory
    def late(destination):
        original(destination)
        if destination.name == 'closure':
            monkeypatch.setattr(time, 'time', lambda: plan['expires_at'] + 1)
    monkeypatch.setattr(operation, 'sync_directory', late)
    with pytest.raises(ValueError, match='OPERATION_COMPONENT_REFUSED') as error:
        operation.run(path, checksum)
    root = Path(plan['state_root'])
    evidence = root / 'component-failures/closure'
    assert (evidence / 'stdout.bin').read_bytes() == b'\xff'
    assert not (evidence / 'failure.json').exists()
    assert not (root / 'closure-terminal.json').exists()
    assert 'EVIDENCE_INCOMPLETE' in error.value.__notes__[0]
    assert 'DEADLINE_EXCEEDED' in error.value.__notes__[0]


def test_existing_failure_evidence_is_never_overwritten(composed):
    plan, path, checksum = failure_actor(composed, diagnostic_exit=9)
    root = Path(plan['state_root'])
    evidence = root / 'component-failures/closure'
    evidence.mkdir(parents=True, mode=0o700)
    root.chmod(0o700)
    evidence.parent.chmod(0o700)
    retained = evidence / 'retained'
    retained.write_bytes(b'prior partial diagnosis')
    retained.chmod(0o600)
    with pytest.raises(ValueError, match='OPERATION_COMPONENT_REFUSED') as error:
        operation.run(path, checksum)
    assert list(evidence.iterdir()) == [retained] and retained.read_bytes() == b'prior partial diagnosis'
    assert 'EVIDENCE_INCOMPLETE' in error.value.__notes__[0]
    assert not (root / 'closure-terminal.json').exists()
