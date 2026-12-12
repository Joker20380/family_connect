import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_combined_runtime as runtime
from scripts import owner_week_combined_sandbox as combined
from scripts import owner_week_service_sandbox as sandbox
from tests.test_owner_week_combined_sandbox import receipts


@pytest.fixture
def guest(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, 'TEST', tmp_path)
    monkeypatch.setattr(runtime, 'STATE', dict(stage='INITIAL', events=[], attempts=[], bindings={}, completed=[]))
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    sandbox.save(tmp_path / 'combined.json', dict(mode='combined-runtime', operation='fresh'))
    return tmp_path


@pytest.mark.parametrize('consumer', combined.CONSUMERS)
@pytest.mark.parametrize('generation,stage', [('new', 'INITIAL'), ('new', 'OLD_ACTIVE'), ('new', 'SWITCHING'),
    ('new', 'NEW_BOUND'), ('old', 'OLD_QUIESCING'), ('old', 'OLD_DRAINED'), ('old', 'NEW_ACTIVE')])
def test_every_native_dispatch_obeys_barrier(guest, monkeypatch, consumer, generation, stage):
    runtime.STATE['stage'] = stage
    dispatched = []
    monkeypatch.setattr(runtime.life, 'guest_action', lambda *args: dispatched.append(args))
    monkeypatch.setattr(runtime, 'observe', lambda *args: dispatched.append(args))
    with pytest.raises(ValueError, match='ADMISSION_CLOSED'):
        runtime.guest_action('combined-dispatch', dict(generation=generation, consumer=consumer, node='nl1'))
    assert dispatched == []
    assert list(guest.glob('combined-rpc-*.intent.json'))


@pytest.mark.parametrize('index', range(8))
@pytest.mark.parametrize('defect', ['FAIL', 'UNKNOWN', 'missing', 'duplicate', 'receiver', 'generation'])
def test_old_matrix_is_same_strict_gate(guest, index, defect):
    records = [record for record in receipts() if record['generation'] == 'old']
    record = records[index]
    if defect == 'missing':
        records.pop(index)
    elif defect == 'duplicate':
        records.append(copy.deepcopy(record))
    elif defect == 'receiver':
        record['proof']['receiver'] = 'UNKNOWN'
    elif defect == 'generation':
        record['generation'] = 'new'
    else:
        record['status'] = defect
    runtime.STATE['stage'] = 'OLD_DRAINED'
    with pytest.raises(ValueError, match='OLD_MATRIX'):
        runtime.guest_action('combined-switch', dict(matrix=records))
    assert runtime.STATE['stage'] == 'OLD_DRAINED'


@pytest.mark.parametrize('consumer', combined.CONSUMERS)
def test_partial_bindings_never_open(guest, monkeypatch, consumer):
    runtime.STATE.update(stage='NEW_BOUND', bindings={'new': {name: {} for name in combined.CONSUMERS if name != consumer}})
    with pytest.raises(ValueError, match='BINDINGS_REQUIRED'):
        runtime.guest_action('combined-open', {})
    assert runtime.STATE['stage'] == 'NEW_BOUND'


@pytest.mark.parametrize('failed_consumer', combined.CONSUMERS)
def test_real_bind_loop_preserves_partial_observations(guest, monkeypatch, failed_consumer):
    runtime.STATE['stage'] = 'SWITCHING'
    monkeypatch.setattr(runtime, 'spec_for', lambda consumer, generation: dict(identity=dict(uid=994 if consumer == 'load' else 0,
        gid=982 if consumer == 'load' else 0)))
    monkeypatch.setattr(runtime, 'unit_definition', lambda *args: ('[Service]\n', b'[Service]\n'))
    mutations = []
    monkeypatch.setattr(sandbox, 'put', lambda *args: mutations.append(('write', args[0])))
    monkeypatch.setattr(sandbox, 'run', lambda args: mutations.append(('run', args)))
    def ready(path):
        consumer = next(name for name in ('renewal', 'directory', 'load') if '-' + name + '-' in path.name)
        return dict(pid=4, starttime='start', client=combined.CLIENTS[consumer], wrapper='wrapper',
            client_sha256=runtime.load.MONITOR_SHA if consumer == 'load' else runtime.root_native.CLIENTS[consumer][1],
            uid=994 if consumer == 'load' else 0, gid=982 if consumer == 'load' else 0)
    monkeypatch.setattr(runtime, 'wait_file', ready)
    def observe(consumer, generation):
        if consumer == failed_consumer:
            raise ValueError('partial effective binding')
        return dict(pid=4, starttime='start', wrapper='wrapper')
    monkeypatch.setattr(runtime, 'observe', observe)
    monkeypatch.setattr(runtime.life, 'guest_action', lambda *args: observe('http', 'new'))
    with pytest.raises(ValueError, match='partial effective binding'):
        runtime.guest_action('combined-bind', dict(generation='new'))
    assert runtime.STATE['stage'] == 'SWITCHING'
    assert failed_consumer not in runtime.STATE['bindings']['new']
    assert len([item for item in mutations if item[0] == 'write']) == 6
    previous = copy.deepcopy(mutations)
    with pytest.raises(ValueError, match='NO_REPLAY'):
        runtime.guest_action('combined-bind', dict(generation='new'))
    assert mutations == previous


@pytest.mark.parametrize('consumer', combined.CONSUMERS)
def test_effective_mismatch_keeps_admission_closed(guest, monkeypatch, consumer):
    runtime.STATE.update(stage='NEW_BOUND', bindings={'new': dict.fromkeys(combined.CONSUMERS, {})})
    def observe(name, generation):
        if name == consumer:
            raise ValueError('effective mismatch')
        return {}
    monkeypatch.setattr(runtime, 'observe', observe)
    monkeypatch.setattr(runtime, 'http_current', lambda generation: observe('http', generation))
    with pytest.raises(ValueError, match='effective mismatch'):
        runtime.guest_action('combined-open', {})
    assert runtime.STATE['stage'] == 'NEW_BOUND'


@pytest.mark.parametrize('action', ['combined-dispatch', 'combined-quiesce', 'combined-drained',
    'combined-bind', 'combined-open', 'combined-finish', 'life-release'])
@pytest.mark.parametrize('readback_fails', [False, True])
def test_lost_ack_after_dispatch_never_replays(tmp_path, action, readback_fails):
    calls = []
    def request(name, **arguments):
        calls.append(name)
        if name == action or readback_fails:
            raise TimeoutError('response lost after dispatch')
        return dict(state='changed')
    rpc = runtime.Rpc(tmp_path)
    endpoint = SimpleNamespace(request=request)
    with pytest.raises(RuntimeError, match='ACK_UNKNOWN_NO_REPLAY'):
        rpc.call(endpoint, action)
    with pytest.raises(ValueError, match='NO_REPLAY'):
        rpc.call(endpoint, action)
    assert calls.count(action) == 1
    assert len(calls) == 2
    receipt = next(iter(rpc.attempts.values()))
    assert receipt['dispatched'] and not receipt['acknowledged'] and receipt['outcome'] == 'UNKNOWN'
    assert list(tmp_path.glob('*.intent.json')) and list(tmp_path.glob('*.result.json'))


def accepted():
    return dict(selected_native_consumer='combined', operation='fresh', matrix=receipts(),
        status='TRANSPORT_QUALIFIED_COMBINED_PASS', process_cleanup=True, diagnostic_roles=list(sandbox.ROLES),
        packet_evidence=dict(status='PASS', captures=sorted(sandbox.CAPTURES), frames_per_capture=6),
        flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES},
        combined=dict(status='PASS', events=list(runtime.STAGES[1:]), http_drain='PASS', identity='PASS',
            independent_readbacks='PASS', predecessor='PASS', pending_final={}, unknown_attempts=[]))


@pytest.mark.parametrize('index', range(len(runtime.STAGES) - 1))
def test_causal_order_not_implied_by_matrix(index):
    result = accepted()
    result['combined']['events'].pop(index)
    assert combined.evaluate_matrix(result['matrix'], 'fresh')['status'] == 'PASS'
    assert runtime.functional_acceptance(result) == 'NOT_ACCEPTED'


@pytest.mark.parametrize('field,value', [('pending_final', {'unknown': {}}), ('unknown_attempts', ['lost']),
    ('identity', 'UNKNOWN'), ('http_drain', 'NOT_RUN'), ('independent_readbacks', 'UNKNOWN'), ('predecessor', 'FAIL')])
def test_unknown_evidence_never_deleted(field, value):
    result = accepted()
    result['combined'][field] = value
    assert runtime.functional_acceptance(result) == 'NOT_ACCEPTED'
    assert sandbox.preserve_unknown_images(result)


def test_functional_acceptance_separate_from_cleanup():
    result = accepted()
    assert runtime.functional_acceptance(result) == 'PASS'
    assert not sandbox.preserve_unknown_images(result)
    cleanup = dict(container_absent=True, sockets_removed=True, authority_removed=False)
    assert sandbox.host_exit_code(0, result, cleanup) == 1
    assert sandbox.acceptance(result)['native_functional_acceptance'] == 'PASS'
    cleanup['authority_removed'] = True
    assert sandbox.host_exit_code(0, result, cleanup) == 0
    assert sandbox.acceptance(result)['overall_2b1_acceptance'] == 'NOT_ACCEPTED'


def test_event_journal_is_exclusive_before_transition(guest):
    runtime.event('OLD_ACTIVE')
    assert json.loads((guest / 'combined-event-OLD_ACTIVE.json').read_text())['previous'] == 'INITIAL'
    with pytest.raises(ValueError, match='EVENT_ORDER'):
        runtime.event('NEW_ACTIVE')
    assert runtime.STATE['stage'] == 'OLD_ACTIVE'


def test_finish_closure_blocks_all_additional_calls(guest):
    runtime.STATE.update(stage='NEW_ACTIVE', closed=True)
    for consumer in combined.CONSUMERS:
        with pytest.raises(ValueError, match='ADMISSION_CLOSED'):
            runtime.admission('new', consumer, 'nl1')
    with pytest.raises(ValueError, match='FINISH_REQUIRED'):
        runtime.guest_action('combined-verify', {})


def test_recovery_refuses_after_ambiguous_binding(guest, monkeypatch):
    calls = []
    def bind(generation):
        calls.append(generation)
        raise TimeoutError('changed before response')
    monkeypatch.setattr(runtime, 'bind', bind)
    with pytest.raises(TimeoutError):
        runtime.guest_action('combined-bind', dict(generation='old'))
    with pytest.raises(ValueError, match='NO_REPLAY'):
        runtime.guest_action('combined-bind', dict(generation='old'))
    assert calls == ['old']


def rehearsal_fixture(tmp_path, monkeypatch, failure=None):
    calls = []
    operation = 'fresh'
    for generation in combined.GENERATIONS:
        sandbox.save(tmp_path / (generation + '.json'), dict(operation=operation + '-' + generation))
        sandbox.save(tmp_path / ('http-' + generation + '-bindings.json'), dict(catalog='catalog'))
    sandbox.save(tmp_path / 'combined.json', dict(operation=operation))
    gateway = {consumer: {node: [] for node in combined.NODES} for consumer in ('root', 'load', 'http')}
    bindings = {consumer: dict(chains={}) for consumer in combined.CONSUMERS}
    final = dict(api_devices=[['device', 'public', 'wg', 'tcp', 0]], identity=dict(device='device', public_identity='public', public_key='wg'),
                 pending_final={}, dispatches={generation + '-' + node: {} for generation in combined.GENERATIONS for node in combined.NODES})
    def dispatched(consumer, generation, node):
        family = consumer if consumer in ('load', 'http') else 'root'
        record = dict(node=node, returncode=0, connection='connection')
        if consumer == 'load':
            record.update(role=node.upper(), snapshot_sha256=runtime.core.digest(runtime.core.canonical({'sample': node})),
                command='load', executable='/usr/bin/cat', executable_sha256='a' * 64,
                argv=['/usr/bin/cat', runtime.load.BASE + '/snapshot/snapshot.json'])
        elif consumer == 'http':
            record['request'] = dict(tcp_id='tcp')
        elif consumer in ('renewal', 'directory'):
            record.update(receiver_sha256=runtime.root_native.RECEIVER_SHA,
                request=dict(operation='CREDENTIAL_RENEWAL_RPC' if consumer == 'renewal' else 'READ_ONLY_SECURITY_SNAPSHOT'),
                response=dict(schema=1, role='NL', operation_id=operation + '-' + generation, action='inspect',
                    source_sha256=runtime.root_native.SOURCE_SHA, result='PASS', payload={'sample': node}))
        gateway[family][node].append(record)
    def http_response(node):
        return dict(status=200, body=dict(device='device', country='nl', address='10.91.' + node[-1] + '.2/32',
            tcp_id='tcp', gateway_id='nl-amsterdam-' + node[-1], catalog='catalog'))
    class Endpoint:
        def __init__(self, node=None):
            self.node = node
        def request(self, action, **arguments):
            calls.append((action, copy.deepcopy(arguments)))
            consumer, generation, node = (arguments.get(name) for name in ('consumer', 'generation', 'node'))
            if action.endswith('-records'):
                return copy.deepcopy(gateway[action.split('-')[0]][self.node])
            if action == 'http-readback':
                return dict(records=copy.deepcopy(gateway['http'][self.node]))
            if action == 'root-readback':
                return dict(inspect={'sample': self.node}, snapshot={'sample': self.node})
            if action == 'load-snapshot':
                return {'sample': self.node}
            if action == 'combined-readback':
                return dict(http=dict(state=final), state=dict(events=list(runtime.STAGES[1:])))
            if action == 'combined-bind':
                return bindings
            if action == 'combined-dispatch':
                if failure == (generation, consumer, node):
                    raise ValueError('native refused')
                dispatched(consumer, generation, node)
                return http_response(node) if consumer == 'http' else dict(result=dict(status='PASS', value={'sample': node},
                    generation=generation, node=node, operation=operation, client=combined.CLIENTS[consumer],
                    client_sha256=runtime.load.MONITOR_SHA if consumer == 'load' else runtime.root_native.CLIENTS[consumer][1]),
                    dispatch={}, binding=bindings[consumer])
            if action == 'combined-flight':
                dispatched('http', 'old', 'nl1')
            if action == 'life-barrier':
                return dict(token='held')
            if action == 'life-child-exit':
                return dict(exited=True)
            if action == 'combined-drained':
                return dict(response=http_response('nl1'))
            if action == 'combined-finish':
                return final
            return {}
    monkeypatch.setattr(runtime.life, 'verify_dispatch', lambda *args: None)
    monkeypatch.setattr(runtime.life, 'verify_gateway', lambda *args: None)
    result = {}
    runtime.rehearse(Endpoint(), {node.upper(): Endpoint(node) for node in combined.NODES}, tmp_path, result)
    return result, calls


def test_executable_host_sequence_has_exactly_eight_old_and_eight_new(tmp_path, monkeypatch):
    result, calls = rehearsal_fixture(tmp_path, monkeypatch)
    assert runtime.functional_acceptance(result) == 'PASS'
    assert len(result['matrix']) == 16
    actions = [action for action, args in calls]
    assert actions.index('combined-flight') < actions.index('combined-quiesce') < actions.index('life-release')
    assert actions.index('life-release') < actions.index('combined-drained') < actions.index('combined-switch')
    assert actions.index('combined-switch') < actions.index('combined-open')
    http = [args for action, args in calls if action == 'combined-dispatch' and args['consumer'] == 'http']
    assert [(args['generation'], args['node']) for args in http] == [('old', 'nl2'), ('new', 'nl1'), ('new', 'nl2')]
    assert actions.count('combined-flight') == 1 and actions.count('life-release') == 1
    assert actions.count('combined-finish') == 1


@pytest.mark.parametrize('consumer,node', [('renewal', 'nl1'), ('renewal', 'nl2'), ('directory', 'nl1'),
    ('directory', 'nl2'), ('load', 'nl1'), ('load', 'nl2'), ('http', 'nl2')])
def test_old_native_refusal_prevents_any_switch(tmp_path, monkeypatch, consumer, node):
    result, calls = rehearsal_fixture(tmp_path, monkeypatch, ('old', consumer, node))
    assert result['combined']['status'] != 'PASS'
    assert 'combined-switch' not in [action for action, args in calls]
    assert not any(args.get('generation') == 'new' for action, args in calls)
