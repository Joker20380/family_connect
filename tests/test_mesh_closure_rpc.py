import base64
import copy
import json
import os
from pathlib import Path
import time
import threading
from types import SimpleNamespace

import pytest

from control import mesh_host_rpc as rpc
from control.capture_gate import GateError
from scripts import mesh_closure_rpc as domain
from scripts import mesh_closure_proof as closure
from scripts import mesh_cohort_retirement as cohort
from scripts import mesh_whole_state as whole
from test_mesh_closure_proof import chat_producer, machine, mailbox, operation, synthetic_finalizer, write
from test_mesh_whole_state import prepared

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='host-local domain closure proof fixture')


def test_batch_reads_independent_hosts_concurrently_but_serializes_each_host(monkeypatch, tmp_path):
    bindings = {role: dict(rpc={}, path=str(tmp_path / (role + '.json'))) for role in domain.ROLES}
    rendezvous = threading.Barrier(3)
    lock = threading.Lock()
    active, calls = set(), []
    first = set()

    def fetch(plan, role, binding, budget):
        participant = domain.ROLES[role]
        with lock:
            assert participant not in active
            active.add(participant)
            initial = participant not in first
            first.add(participant)
            calls.append(role)
        if initial:
            rendezvous.wait(timeout=5)
        with lock:
            active.remove(participant)
        return role.encode(), dict(role=role)

    monkeypatch.setattr(domain, 'fetch', fetch)
    observed = domain.batch({}, bindings, domain.Budget(time.time() + 10))
    assert list(observed) == list(bindings) and set(calls) == set(bindings)
    assert first == {'RU', 'NL1', 'NL2'} and not active
    for participant in first:
        assert [role for role in calls if domain.ROLES[role] == participant] == [
            role for role in bindings if domain.ROLES[role] == participant]
    assert observed == {role: (role.encode(), dict(role=role)) for role in bindings}


@pytest.mark.parametrize('bad', ['foreign', 'alias', 'expired', 'changed-proof'])
def test_batch_preserves_scope_deadline_and_failure_refusals(monkeypatch, tmp_path, bad):
    bindings = {role: dict(rpc={}, path=str(tmp_path / (role + '.json'))) for role in ('RU', 'NL1')}
    if bad == 'foreign':
        bindings['NL1']['namespace'] = '/proc/1/ns/mnt'
    if bad == 'alias':
        bindings['NL1']['path'] = bindings['RU']['path']
    calls = []

    def deliver(plan, role, binding, budget):
        calls.append(role)
        if role == 'NL1':
            raise ValueError('INDEPENDENT_EFFECT_READBACK_MISMATCH')
        return 'a' * 64, dict(result='CLOSED')

    monkeypatch.setattr(domain, 'deliver', deliver)
    with pytest.raises(ValueError):
        domain.batch({}, bindings, domain.Budget(time.time() + (-1 if bad == 'expired' else 10)), delivery=True)
    assert set(calls) == ({'RU', 'NL1'} if bad == 'changed-proof' else set())


@pytest.fixture
def observer(chat_producer, monkeypatch):
    root, child, gate, config, plan, pin = chat_producer
    closure.prepare(root, pin)
    write(child/'sessions-quiescent.json', dict(result='SESSIONS_QUIESCENT'))
    proof = closure.attest(root, pin)
    binding = dict(path=str(root/'proof.json'), sha256=rpc.digest((root/'proof.json').read_bytes()),
        source_sha256=config['source_sha256'], schema=proof['schema'], fence_id=config['fence_id'],
        effective_bindings_sha256=config['effective_bindings_sha256'])
    value = dict(schema=domain.SCHEMA, role='chat', plan=plan,
                 producer=dict(root=str(root), plan_sha256=pin), proof=binding)
    monkeypatch.setattr(rpc, 'MACHINE', cohort.MACHINE)
    return value, gate


def test_observer_uses_actual_domain_gate_and_preserves_every_original_file(observer):
    config, gate = observer
    root = Path(config['producer']['root'])
    before = {path.name: path.read_bytes() for path in root.iterdir()}
    answer = domain.observe(config, None)
    assert answer['result'] == 'LIVE_CLOSURE_OBSERVED' and answer['role'] == 'chat'
    assert base64.b64decode(answer['sealed']) == before['proof.json']
    assert answer['current']['observed_at'] >= json.loads(before['proof.json'])['observed_at']
    assert {path.name: path.read_bytes() for path in root.iterdir()} == before
    assert (gate.directory/'receiver-closed.json').is_file()


@pytest.mark.parametrize('bad', ['boot', 'machine', 'role', 'payload', 'pending', 'proof', 'expired', 'producer'])
def test_local_domain_readback_refuses_incomplete_or_changed_fences(observer, bad):
    original, gate = observer
    config = copy.deepcopy(original)
    payload = None
    if bad == 'boot': config['plan']['participants']['NL1']['boot_id'] = 'f'*36
    elif bad == 'machine': config['plan']['participants']['NL1']['machine_id'] = 'b'*32
    elif bad == 'role': config['role'] = 'NL1'
    elif bad == 'payload': payload = {'close': True}
    elif bad == 'pending': write(gate.directory/'pending'/('a'*32), b'uncertain-effect')
    elif bad == 'proof': config['proof']['sha256'] = 'a'*64
    elif bad == 'expired': config['plan']['expires_at'] = 1
    elif bad == 'producer': config['producer']['plan_sha256'] = 'a'*64
    with pytest.raises((ValueError, GateError)):
        domain.observe(config, payload)
    if bad == 'pending': assert (gate.directory/'pending'/('a'*32)).read_bytes() == b'uncertain-effect'


@pytest.fixture
def route(observer, monkeypatch, tmp_path):
    config, gate = observer
    proof = dict(config['proof'], path=str(tmp_path/'delivered.json'), sha256=None,
                 rpc=dict(peer=dict(path='/not-a-remote-filesystem', sha256='d'*64), observation='chat-closure'))
    calls = []

    class Peer:
        def __init__(self, value):
            self.config = value

        def call(self, action, payload, boot):
            calls.append((action, payload, boot))
            answer = domain.observe(config, None)
            return dict(body=dict(result=answer, identity=dict(machine_id=answer['machine_id'],
                boot_id=answer['boot_id'], role='NL1')))

    monkeypatch.setattr(domain, 'load', lambda *args: dict(target=config['plan']['participants']['NL1']['machine_id'], role='NL1'))
    monkeypatch.setattr(domain, 'Peer', Peer)
    return config, proof, calls


def test_remote_delivery_uses_fresh_business_observation_not_remote_proc_or_shared_files(route):
    config, binding, calls = route
    checksum, current = domain.deliver(config['plan'], 'chat', binding, whole.Budget(config['plan']['expires_at']))
    assert checksum == config['proof']['sha256']
    assert Path(binding['path']).read_bytes() == Path(config['proof']['path']).read_bytes()
    assert current['result'] == 'CLOSED'
    assert calls == [('observe', {'name': 'chat-closure', 'value': None}, config['plan']['participants']['NL1']['boot_id'])]
    domain.deliver(config['plan'], 'chat', binding, whole.Budget(config['plan']['expires_at']))
    assert len(calls) == 2


@pytest.mark.parametrize('offset', [-.05, .05])
def test_remote_delivery_accepts_bounded_independent_clock_without_rewriting_proof(route, monkeypatch, offset):
    config, binding, calls = route
    original = domain.Peer.call
    sealed = []
    def shifted(peer, *arguments):
        answer = original(peer, *arguments)
        value = answer['body']['result']
        saved = domain.sealed_proof(base64.b64decode(value['sealed']))
        saved['observed_at'] = time.time()+offset
        value['current']['observed_at'] = saved['observed_at']
        sealed.append(rpc.canonical(saved)+b'\n')
        value['sealed'] = base64.b64encode(sealed[-1]).decode()
        return answer
    monkeypatch.setattr(domain.Peer, 'call', shifted)
    checksum, current = domain.deliver(config['plan'], 'chat', binding, whole.Budget(config['plan']['expires_at']))
    assert current['observed_at'] <= time.time()
    assert Path(binding['path']).read_bytes() == sealed[0]
    assert checksum == rpc.digest(sealed[0]) and len(calls) == 1


@pytest.mark.parametrize('processing_seconds', [6, 20])
def test_slow_closure_validation_keeps_the_five_second_observation_freshness(route, monkeypatch, processing_seconds):
    config, binding, calls = route
    original = domain.Peer.call
    clock = dict(wall=0, mono=0)
    def completed(peer, *arguments):
        answer = original(peer, *arguments)
        clock['wall'] += processing_seconds
        clock['mono'] += processing_seconds
        answer['body']['result']['current']['observed_at'] = time.time()+clock['wall']
        return answer
    monkeypatch.setattr(domain, 'time', SimpleNamespace(time=lambda: time.time()+clock['wall'],
        monotonic=lambda: time.monotonic()+clock['mono']))
    monkeypatch.setattr(domain.Peer, 'call', completed)
    checksum, current = domain.deliver(config['plan'], 'chat', binding, whole.Budget(config['plan']['expires_at']))
    assert checksum == config['proof']['sha256'] and 0 <= domain.time.time()-current['observed_at'] < 1
    assert len(calls) == 1


@pytest.mark.parametrize('bad', ['roundtrip', 'stale', 'rollback', 'skew'])
def test_processing_allowance_does_not_extend_freshness_or_clock_guards(route, monkeypatch, bad):
    config, binding, calls = route
    original = domain.Peer.call
    clock = dict(wall=0, mono=0)
    def completed(peer, *arguments):
        answer = original(peer, *arguments)
        seconds = 90.01 if bad == 'roundtrip' else 20
        clock['wall'] += -1 if bad == 'rollback' else seconds
        clock['mono'] += seconds
        answer['body']['result']['current']['observed_at'] = time.time()+clock['wall'] + (
            -6 if bad == 'stale' else 6 if bad == 'skew' else 0)
        return answer
    monkeypatch.setattr(domain, 'time', SimpleNamespace(time=lambda: time.time()+clock['wall'],
        monotonic=lambda: time.monotonic()+clock['mono']))
    monkeypatch.setattr(domain.Peer, 'call', completed)
    with pytest.raises(ValueError, match='CLOCK|STALE|FRESH_READBACK'):
        domain.deliver(config['plan'], 'chat', binding, whole.Budget(config['plan']['expires_at']))
    assert len(calls) == 1 and not Path(binding['path']).exists()


@pytest.mark.parametrize('observed', [float('nan'), float('inf'), True, '100', 106])
def test_clock_wait_rejects_invalid_or_unbounded_time(monkeypatch, observed):
    monkeypatch.setattr(domain, 'time', SimpleNamespace(time=lambda: 100, monotonic=lambda: 50))
    with pytest.raises(ValueError, match='CLOCK'):
        domain.await_observation(observed, SimpleNamespace(remaining=lambda: 100))


@pytest.mark.parametrize('failure', ['rollback', 'frozen', 'budget', 'roundtrip'])
def test_clock_wait_is_bounded_by_monotonic_window_and_original_budget(monkeypatch, failure):
    state = dict(wall=100, mono=50)
    def sleep(seconds):
        state['mono'] += seconds
        state['wall'] += -1 if failure == 'rollback' else 0
    def remaining():
        available = (50.01 if failure == 'budget' else 200)-state['mono']
        if available <= 0:
            raise ValueError('RETIREMENT_DEADLINE_EXCEEDED')
        return available
    monkeypatch.setattr(domain, 'time', SimpleNamespace(time=lambda: state['wall'],
        monotonic=lambda: state['mono'], sleep=sleep))
    with pytest.raises(ValueError, match='CLOCK_WINDOW|DEADLINE_EXCEEDED'):
        domain.await_observation(100.1, SimpleNamespace(remaining=remaining),
                                 49 if failure == 'roundtrip' else None)
    assert state['mono'] <= 55


@pytest.mark.parametrize('bad', ['boot', 'machine', 'role', 'stale', 'effect', 'sealed', 'source', 'manifest', 'time_budget'])
def test_remote_closure_refuses_stale_or_substituted_evidence(route, monkeypatch, bad):
    config, binding, calls = route
    original = domain.Peer.call

    def altered(peer, action, payload, boot):
        answer = original(peer, action, payload, boot)
        result = answer['body']['result']
        if bad == 'boot': result['boot_id'] = 'f'*36
        elif bad == 'machine': result['machine_id'] = 'f'*32
        elif bad == 'role': result['role'] = 'RU'
        elif bad == 'stale': result['current']['observed_at'] -= 6
        elif bad == 'effect': result['current']['fence_id'] = 'substituted-fence'
        elif bad == 'sealed': result['sealed'] = base64.b64encode(b'{}\n').decode()
        elif bad in ('source', 'manifest'):
            field = 'source_sha256' if bad == 'source' else 'manifest_sha256'
            result['current'][field] = 'f'*64
            saved = dict(result['current'], observed_at=time.time()-1)
            result['sealed'] = base64.b64encode(rpc.canonical(saved)+b'\n').decode()
        elif bad == 'time_budget': time.sleep(.02)
        return answer

    monkeypatch.setattr(domain.Peer, 'call', altered)
    budget = whole.Budget(time.time()+.01 if bad == 'time_budget' else config['plan']['expires_at'])
    with pytest.raises((ValueError, KeyError)):
        domain.deliver(config['plan'], 'chat', binding, budget)
    assert not Path(binding['path']).exists()


def test_lost_delivery_or_conflicting_existing_file_is_not_overwritten(route):
    config, binding, calls = route
    write(Path(binding['path']), b'partial-write-preserved')
    with pytest.raises(ValueError, match='DELIVERY_CONFLICT'):
        domain.deliver(config['plan'], 'chat', binding, whole.Budget(config['plan']['expires_at']))
    assert Path(binding['path']).read_bytes() == b'partial-write-preserved'


@pytest.mark.parametrize('foreign', ['producer', 'namespace'])
def test_remote_binding_cannot_fall_back_to_foreign_process_or_namespace(route, foreign):
    config, binding, calls = route
    binding[foreign] = {'pid': 123}
    with pytest.raises(ValueError, match='NO_FOREIGN_RUNTIME'):
        domain.fetch(config['plan'], 'chat', binding, whole.Budget(config['plan']['expires_at']))
    assert calls == []


def test_whole_state_accepts_delivered_bytes_with_unchanged_full_validation(prepared):
    plan, path, output = prepared
    delivered = {role: Path(binding['path']).read_bytes() for role, binding in plan['proofs'].items()}
    budget = whole.Budget(plan['expires_at'])
    assert whole.proofs_read(plan, budget, delivered=delivered) == whole.proofs_read(plan, budget)
    with pytest.raises(ValueError, match='DELIVERED_PROOF_SET'):
        whole.proofs_read(plan, budget, delivered={})
    delivered['chat'] += b' '
    with pytest.raises(ValueError, match='PROOF_BYTES_CHANGED'):
        whole.proofs_read(plan, budget, delivered=delivered)


@pytest.fixture
def distributed_finalizer(synthetic_finalizer, monkeypatch):
    root, pin, config, plan, capture = synthetic_finalizer
    original = {role: Path(binding['path']).read_bytes() for role, binding in capture['proofs'].items()}
    calls = []
    for role, binding in capture['proofs'].items():
        binding['rpc'] = dict(peer=dict(path='/local/peer-'+role+'.json', sha256='d'*64),
                              observation='closure-'+role.lower())
        Path(binding['path']).unlink()
    config['template']['sha256'] = write(Path(config['template']['path']), capture)
    config['participant'] = 'NL1'
    config['live'] = {role: dict(rpc=binding['rpc']) for role, binding in capture['proofs'].items()}
    plan['participants']['OWNER']['machine_id'] = 'b'*32
    pin = write(root/'plan.json', plan)

    def fetch(plan, role, binding, budget):
        assert plan['participants']['NL1']['machine_id'] == cohort.MACHINE.read_text().strip()
        assert plan['retirement_sha256'] == capture['retirement_sha256']
        assert binding['rpc'] == capture['proofs'][role]['rpc']
        calls.append(role)
        return original[role], dict(json.loads(original[role]), observed_at=time.time())

    monkeypatch.setattr(domain, 'fetch', fetch)
    monkeypatch.setattr(closure, 'entered', lambda *args: pytest.fail('foreign namespace access'))
    return root, pin, config, plan, capture, original, calls


def test_full_six_role_delivery_and_live_fences_run_on_nl1_without_owner_namespace(distributed_finalizer):
    root, pin, config, plan, capture, original, calls = distributed_finalizer
    result = closure.finalize(root, pin)
    assert result['result'] == 'CAPTURE_PLAN_FINALIZED'
    assert set(calls) == set(original) and len(calls) == 6
    calls.clear()
    current = closure.live_status(root, pin)
    assert current['result'] == 'LIVE_FENCES_OBSERVED'
    assert set(current['proofs']) == set(original) and len(calls) == 6
    for role, binding in capture['proofs'].items():
        assert Path(binding['path']).read_bytes() == original[role]


def test_remote_live_fence_binding_cannot_change_after_capture(distributed_finalizer):
    root, pin, config, plan, capture, original, calls = distributed_finalizer
    closure.finalize(root, pin)
    config['live']['NL2'] = dict(rpc=dict(peer=dict(path='/another-peer', sha256='e'*64), observation='closure-nl2'))
    pin = write(root/'plan.json', plan)
    with pytest.raises(ValueError, match='LIVE_RPC_CAPTURE_BINDING'):
        closure.live_status(root, pin)


def test_remote_closure_failure_never_finishes_capture(distributed_finalizer, monkeypatch):
    root, pin, config, plan, capture, original, calls = distributed_finalizer
    previous = domain.fetch

    def refused(plan, role, binding, budget):
        if role == 'NL2': raise ConnectionError('participant unavailable')
        return previous(plan, role, binding, budget)

    monkeypatch.setattr(domain, 'fetch', refused)
    with pytest.raises(ConnectionError):
        closure.finalize(root, pin)
    assert not (root/'finalized.json').exists()


@pytest.mark.parametrize('missing', [False, True])
def test_read_only_downstream_never_creates_a_missing_delivered_proof(prepared, monkeypatch, missing):
    plan, path, output = prepared
    bindings = {role: dict(plan['proofs'][role], rpc=dict(peer={}, observation='closure'))
                for role in ('RU', 'NL1', 'NL2', 'chat')}
    original = {role: Path(binding['path']).read_bytes() for role, binding in bindings.items()}
    monkeypatch.setattr(domain, 'fetch', lambda plan, role, binding, budget:
                        (original[role], dict(json.loads(original[role]), observed_at=time.time())))
    config = dict(role='cohort', downstream=bindings)
    if missing:
        Path(bindings['NL2']['path']).unlink()
        with pytest.raises(FileNotFoundError):
            closure.downstream(plan, config, whole.Budget(plan['expires_at']), read_only=True)
        assert not Path(bindings['NL2']['path']).exists()
    else:
        observed = closure.downstream(plan, config, whole.Budget(plan['expires_at']), read_only=True)
        assert observed == {role: rpc.digest(raw) for role, raw in original.items()}
        assert all(Path(bindings[role]['path']).read_bytes() == raw for role, raw in original.items())


def test_http_observation_delegates_to_actual_local_retirement_validator(prepared, monkeypatch):
    plan, path, output = prepared
    monkeypatch.setattr(rpc, 'MACHINE', cohort.MACHINE)
    plan['participants'] = {'RU': dict(machine_id=rpc.MACHINE.read_text().strip(), boot_id=rpc.BOOT.read_text().strip())}
    config = dict(schema=domain.SCHEMA, role='http', plan=plan, proof=plan['proofs']['http'],
                  producer=dict(root='/pinned/local/http-retirement', plan_sha256='e'*64))
    calls = []

    def attest(intent, binding):
        calls.append((intent, binding))
        return dict(json.loads(Path(config['proof']['path']).read_bytes()), observed_at=time.time())

    monkeypatch.setattr(closure, 'http_observe', attest)
    assert domain.observe(config, None)['current']['result'] == 'LOCAL_RETIRED'
    assert calls == [(plan, config['producer'])]
