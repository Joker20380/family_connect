import copy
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
