import ast
from concurrent.futures import ThreadPoolExecutor, wait
import copy
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from control import mesh_host_rpc as rpc
from scripts import mesh_closure_proof as closure
from scripts import mesh_closure_rpc as domain


def fixture_functions(path, names, namespace):
    tree = ast.parse(path.read_text())
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in functions} == set(names)
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), 'exec'), namespace)
    return SimpleNamespace(**namespace)


def steps(phase):
    result = [dict(kind='proof', action='prepare', role='RU')]
    for role, kind in [('NL2', 'receiver'), ('NL1', 'receiver'), ('RU', 'receiver'),
                       ('chat', 'mailbox'), ('http', 'http')]:
        result.append(dict(kind=('http' if role == 'http' else 'proof') if phase == 'attest' else kind,
                           action=phase, role=role))
    if phase == 'retire':
        result.extend(dict(kind='ssh', action=phase, role=role) for role in ('RU', 'NL2', 'NL1'))
    else:
        result.append(dict(kind='proof', action='attest', role='cohort'))
    for index, item in enumerate(result):
        item['step_sha256'] = rpc.digest(rpc.canonical(dict(item, original_index=index)))
        item['rpc'] = dict(peer=dict(path='/peer-'+domain.ROLES[item['role']]))
    return result


def scheduler(tmp_path, sequence, handler, **overrides):
    common = dict(expires_at=time.time()+60)
    namespace = dict(ROLE='NL1', ROOT=tmp_path, Path=Path, domain=domain, closure=closure,
        read=lambda name: common if name == 'controller-plan.json' else sequence,
        remote=SimpleNamespace(execute=handler), Event=threading.Event, Lock=threading.Lock,
        ThreadPoolExecutor=ThreadPoolExecutor, wait=wait)
    namespace.update(overrides)
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/closure_agent.py'
    return fixture_functions(source, ('phase_for', 'step_order', 'execution_waves', 'execute'), namespace)


@pytest.mark.parametrize('phase', ['witness', 'fence', 'retire', 'settle', 'attest'])
def test_mandatory_preflight_blocks_every_phase_before_dispatch(tmp_path, monkeypatch, phase):
    class Inputs:
        def __init__(self, path):
            assert path == '/opt/fc-native-input'

        def __truediv__(self, name):
            assert name == 'normal-api.pyz'
            return self

        def exists(self):
            return True

    def refuse(common):
        raise ValueError('CLOSURE_PREFLIGHT_REQUIRED')

    monkeypatch.setitem(sys.modules, 'normal_composition', SimpleNamespace(require_closure_preflight=refuse))
    fixture = scheduler(tmp_path, steps('retire'), lambda *args: pytest.fail('must not dispatch'),
        Path=Inputs, Event=lambda: pytest.fail('must not start workers'))
    with pytest.raises(ValueError, match='CLOSURE_PREFLIGHT_REQUIRED'):
        fixture.execute(phase)


@pytest.mark.parametrize('phase', ['retire', 'attest'])
def test_independent_hosts_overlap_without_local_overlap_or_binding_changes(tmp_path, phase):
    sequence = steps(phase)
    original = copy.deepcopy(sequence)
    first = threading.Barrier(3)
    lock = threading.Lock()
    active, completed, seen, budgets = set(), [], set(), []

    def effect(common, item, prefix, budget):
        participant = domain.ROLES[item['role']]
        index = sequence.index(item)
        with lock:
            assert participant not in active
            if item['role'] == 'cohort':
                assert not active and {sequence[selected]['role'] for selected in completed} == {
                    'RU', 'NL1', 'NL2', 'chat', 'http'}
            active.add(participant)
            initial = participant not in seen
            seen.add(participant)
            budgets.append(budget)
        if initial:
            first.wait(timeout=5)
        assert item is sequence[index]
        assert prefix == tmp_path/('remote-'+str(index))
        assert item == original[index]
        budget.remaining()
        with lock:
            active.remove(participant)
            completed.append(index)
        return dict(step_sha256=item['step_sha256'], original_index=index)

    fixture = scheduler(tmp_path, sequence, effect)
    result = fixture.execute(phase)
    expected = [index for index, item in enumerate(sequence) if fixture.phase_for(item) == phase]
    assert result == dict(result='ACTUAL_TYPED_CLOSURE_STEPS', answers=[
        dict(step_sha256=original[index]['step_sha256'], original_index=index) for index in expected])
    assert len({id(budget) for budget in budgets}) == 1
    assert sequence == original
    for participant in ('RU', 'NL1', 'NL2'):
        assert [index for index in completed if domain.ROLES[sequence[index]['role']] == participant] == [
            index for index in expected if domain.ROLES[sequence[index]['role']] == participant]


@pytest.mark.parametrize('second_failure', [False, True])
def test_failure_drains_started_effects_preserves_unknown_and_blocks_dependents(tmp_path, second_failure):
    sequence = steps('attest')
    stopped = threading.Event()
    entered = threading.Barrier(3)
    calls = []

    def effect(common, item, prefix, budget):
        calls.append(item['role'])
        Path(str(prefix)+'-request.json').write_text(item['step_sha256'])
        entered.wait(timeout=5)
        if item['role'] == 'RU':
            Path(str(prefix)+'-unknown.json').write_text('UNKNOWN_NO_REPLAY')
            raise ConnectionError('lost response')
        assert stopped.wait(timeout=5)
        Path(str(prefix)+'-response.json').write_text('COMPLETED')
        if second_failure and item['role'] == 'NL2':
            raise ValueError('later independent failure')
        return dict(result='COMPLETED')

    fixture = scheduler(tmp_path, sequence, effect, Event=lambda: stopped)
    with pytest.raises(ConnectionError, match='lost response'):
        fixture.execute('attest')
    assert sorted(calls) == ['NL1', 'NL2', 'RU']
    assert (tmp_path/'remote-3-unknown.json').read_text() == 'UNKNOWN_NO_REPLAY'
    assert all((tmp_path/('remote-'+str(index)+'-response.json')).read_text() == 'COMPLETED' for index in (1, 2))
    assert len(list(tmp_path.glob('*-request.json'))) == 3


@pytest.mark.parametrize('phase', ['witness', 'fence', 'settle'])
def test_other_phases_keep_original_serial_barriers(tmp_path, phase):
    action = dict(witness='prepare', fence='fence', settle='settle')[phase]
    kind = dict(witness='proof', fence='receiver', settle='cohort')[phase]
    sequence = [dict(kind=kind, action=action, role=role) for role in ('RU', 'NL1', 'NL2')]
    calls = []
    caller = threading.get_ident()

    def effect(common, item, prefix, budget):
        assert threading.get_ident() == caller
        calls.append(item)
        return item

    fixture = scheduler(tmp_path, sequence, effect)
    assert fixture.execution_waves(phase, list(enumerate(sequence))) == [[list(enumerate(sequence))]]
    assert fixture.execute(phase)['answers'] == sequence == calls
    assert fixture.phase_for(dict(kind='static', action='close')) == 'settle'
    assert fixture.step_order(dict(kind='http', action='retire')) < fixture.step_order(dict(kind='static', action='close'))
    assert fixture.step_order(dict(kind='static', action='close')) < fixture.step_order(dict(kind='http', action='attest'))


@pytest.mark.parametrize('shape', ['unknown-retire', 'missing-downstream', 'early-cohort'])
def test_unproven_dependencies_fall_back_to_original_order(tmp_path, shape):
    sequence = steps('attest')[1:]
    phase = 'attest'
    if shape == 'unknown-retire':
        phase = 'retire'
        sequence = [dict(kind='sender', action='retire', role='cohort')]
    elif shape == 'missing-downstream':
        sequence = [item for item in sequence if item['role'] != 'chat']
    else:
        sequence.insert(0, sequence.pop())
    fixture = scheduler(tmp_path, sequence, lambda *args: None)
    selected = list(enumerate(sequence))
    assert fixture.execution_waves(phase, selected) == [[selected]]


@pytest.mark.parametrize('expired_before', [False, True])
def test_common_deadline_prevents_new_actions_and_cohort(tmp_path, expired_before):
    sequence = steps('attest')
    entered = threading.Barrier(3)
    expired = threading.Event()
    if expired_before:
        expired.set()
    budgets, calls = [], []

    class Budget:
        def __init__(self, expires_at):
            self.expires_at = expires_at
            budgets.append(self)

        def remaining(self):
            if expired.is_set():
                raise ValueError('RETIREMENT_DEADLINE_EXCEEDED')
            return 60

    def effect(common, item, prefix, budget):
        assert budget.expires_at == common['expires_at']
        calls.append(item['role'])
        entered.wait(timeout=5)
        expired.set()
        return dict(result='COMPLETED')

    fixture = scheduler(tmp_path, sequence, effect,
        closure=SimpleNamespace(REQUIRED=closure.REQUIRED, http=SimpleNamespace(Budget=Budget)))
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        fixture.execute('attest')
    assert len(budgets) == 1
    assert sorted(calls) == ([] if expired_before else ['NL1', 'NL2', 'RU'])


@pytest.mark.parametrize('fails', [False, True])
def test_safe_timing_keeps_failed_stage_and_does_not_change_request(fails):
    wall = iter((105, 121))
    monotonic = iter((300, 316))
    clock = SimpleNamespace(time=lambda: next(wall), monotonic=lambda: next(monotonic))
    source = Path(__file__).parents[1]/'scripts/test_mesh_closure_kernel.py'
    fixture = fixture_functions(source, ('timed_request',), dict(time=clock))
    result, calls = {}, []
    answer = dict(result='SIGNED_VALUE')

    def request(action, **options):
        calls.append((action, options))
        if fails:
            raise ConnectionError('private detail not retained in timing')
        return answer

    def invoke():
        return fixture.timed_request(result, 'admission', SimpleNamespace(request=request), 'canonical',
            decision=dict(observed_at=0, valid_until=120), phase='admit', _timeout=150)

    if fails:
        with pytest.raises(ConnectionError):
            invoke()
    else:
        assert invoke() is answer
    assert calls == [('canonical', dict(phase='admit', _timeout=150))]
    assert result['stage_timings'] == [dict(stage='admission', host_started_at=105, host_finished_at=121,
        completed=not fails, duration_seconds=16, decision_observed_at=0, valid_until=120,
        lease_clock='HOST_WALL_ESTIMATE_OF_SOURCE_DECISION', lease_remaining_start_seconds=15,
        lease_remaining_end_seconds=-1)]
