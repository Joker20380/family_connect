"""Exact runtime14 process/SQLite/filesystem tests; transport/barrier are source fixtures."""
import copy
import json
import multiprocessing
import os
from pathlib import Path

import pytest

from credential_renewal import atomic, canonical, digest, parse, read_private
from runtime_controller import LocalNode
from test_multi_gateway_renewal import make_fleet
from test_activated_maintenance import activate
from runtime14_preowner_recovery import (PURPOSE, SOURCES, close_preowner, read_terminal)
from runtime14_preowner_recovery import reconcile
from runtime14_preacquire_verifier import MODULES


def note(name, value):
    path = Path(os.environ['FC_PREACQUIRE_EVIDENCE']) / (name + '.json')
    with path.open('xb') as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())


@pytest.fixture
def fleet(tmp_path):
    cluster = make_fleet(tmp_path)
    policy = cluster.nodes['RU'].live / 'admission.json'
    atomic(policy, canonical(dict(version=2, eligibility='all_activated')))
    cluster.nodes['RU'].policy_paths = {'admission.json': policy}
    cluster.controller.nodes['RU'] = LocalNode(cluster.nodes['RU'], SOURCES['RU'])
    cluster.now += 12000
    receiver, sender = multiprocessing.get_context('fork').Pipe()
    def controller():
        def crash(stage):
            if stage == 'ACQUIRING':
                sender.send('ACQUIRING_DURABLE')
                assert sender.recv() == 'writer-done'
                os._exit(73)
        cluster.controller.fault = crash
        cluster.scheduled('preowner-crash')
        os._exit(99)
    child = multiprocessing.get_context('fork').Process(target=controller)
    child.start()
    sender.close()
    assert receiver.poll(15) and receiver.recv() == 'ACQUIRING_DURABLE'
    cluster.retained_registration = activate(cluster.service).reference
    receiver.send('writer-done')
    child.join(15)
    assert child.exitcode == 73
    receiver.close()
    return cluster


def observations(fleet, scope, roles=('RU', 'NL', 'NL2')):
    runtime = Path(__import__('production_controller').__file__).parent
    baseline = Path(os.environ['FC_PREACQUIRE_REMOTE'])
    values = {}
    for role in roles:
        node = fleet.nodes[role]
        sources = {name: digest(((runtime if role == 'RU' else baseline) / name).read_bytes()) for name in MODULES}
        completed = node.state / 'completed.json'
        values[role] = dict(operation=scope['operation'], nonce=scope['nonce'], role=role, source=SOURCES[role],
            observed_at=fleet.now, entries=sorted(path.name for path in node.state.iterdir()),
            completed=parse(read_private(completed)).get(scope['operation']) if completed.exists() else None,
            archived=(node.state / 'archive' / scope['operation']).exists(), inspect=node.inspect(),
            config_sha256='0' * 64, verification=dict(source_sha256=SOURCES[role], source_files=sources,
                config_sha256='0' * 64, result='SOURCE_SCOPE_VERIFIED_NOT_ADMISSION'))
    return values


def make_scope(fleet):
    marker = fleet.controller.root / 'transaction.json'
    record = parse(read_private(marker))
    scope = dict(schema=1, purpose=PURPOSE, operation=record['operation_id'], transaction_sha256=digest(read_private(marker)),
        created_at=fleet.now, expires_at=fleet.now + 30, nonce='1' * 32, sources=SOURCES,
        coordinator=str(fleet.controller.root), node_state=str(fleet.nodes['RU'].state), controller_config_sha256='0' * 64,
        controller_exit=dict(unit='family-connect-credential-renewal.service', invocation='fixture-process-exit73',
            pid=0, active='failed', observed_at=fleet.now),
        renewal_hold=dict(unit='family-connect-credential-renewal.timer', intent_path='/source-fixture-only',
            intent_sha256='1' * 64, active='inactive', observed_at=fleet.now), observer='SOURCE_FIXTURE_ONLY')
    scope['participants'] = observations(fleet, scope)
    return scope


def execute(fleet, scope, fault=lambda point: None):
    return close_preowner(fleet.controller, fleet.nodes['RU'], scope,
        observe=lambda current: observations(fleet, current, ('NL', 'NL2')),
        environment=lambda current: None, fault=fault)


@pytest.mark.parametrize('point,action', [('intent', 'A'), ('terminal', 'B'), ('receipt', 'C')])
def test_explicit_reconciliation_native_writer_no_replay(fleet, point, action):
    scope = make_scope(fleet)
    def interrupt(event):
        if event == point:
            raise RuntimeError('response-lost')
    with pytest.raises(RuntimeError, match='response-lost'):
        execute(fleet, scope, interrupt)
    original_intent = read_private(fleet.controller.root / ('preowner-closure-' + scope['operation'] + '.json'))
    marker = fleet.controller.root / 'transaction.json'
    before_terminal = read_private(marker)
    fresh = make_scope(fleet)
    fresh['nonce'] = '2' * 32
    fresh['participants'] = observations(fleet, fresh)
    result = reconcile(fleet.controller, fleet.nodes['RU'], fresh, digest(original_intent), action,
        observe=lambda current: observations(fleet, current, ('NL', 'NL2')), environment=lambda current: None)
    assert result['credential_effects'] == 0
    assert result['terminal_rewritten'] == (action == 'A')
    if action != 'A':
        assert read_private(marker) == before_terminal
    assert read_terminal(fleet.controller, scope)['result'].startswith('HISTORICAL_CLOSURE')
    assert read_private(fleet.controller.root / ('preowner-closure-' + scope['operation'] + '.json')) == original_intent
    with pytest.raises(Exception):
        reconcile(fleet.controller, fleet.nodes['RU'], fresh, digest(original_intent), action,
            observe=lambda current: observations(fleet, current, ('NL', 'NL2')), environment=lambda current: None)
    assert fleet.scheduled('after-explicit-reconciliation')['result'] == 'COMMITTED'


@pytest.mark.parametrize('mutation', ['owner', 'transaction', 'source', 'expired', 'lost-response',
    'remote-owner', 'partial', 'completion', 'material', 'transaction-during', 'expired-during'])
def test_reconciliation_refuses_new_uncertainty(fleet, mutation):
    scope = make_scope(fleet)
    def interrupt(event):
        if event == 'intent':
            raise RuntimeError('interrupted')
    with pytest.raises(RuntimeError):
        execute(fleet, scope, interrupt)
    raw = read_private(fleet.controller.root / ('preowner-closure-' + scope['operation'] + '.json'))
    fresh = make_scope(fleet)
    fresh['nonce'] = '2' * 32
    fresh['participants'] = observations(fleet, fresh)
    marker = fleet.controller.root / 'transaction.json'
    if mutation == 'owner':
        atomic(fleet.nodes['RU'].state / 'owner.json', canonical(dict(operation_id=scope['operation'])))
    elif mutation == 'transaction':
        atomic(marker, canonical(dict(parse(read_private(marker)), first_cause='changed')))
    elif mutation == 'source':
        fresh['sources'] = dict(SOURCES, RU='0' * 64)
    elif mutation == 'expired':
        fleet.now += 31
    elif mutation == 'remote-owner':
        atomic(fleet.nodes['NL'].state / 'owner.json', canonical(dict(operation_id=scope['operation'])))
    elif mutation == 'partial':
        atomic(fleet.nodes['NL2'].state / 'preparation.json', canonical(dict(operation_id=scope['operation'])))
    elif mutation == 'completion':
        completed = fleet.nodes['NL'].state / 'completed.json'
        atomic(completed, canonical(dict(parse(read_private(completed)) if completed.exists() else {},
            **{scope['operation']: {'result': 'CLEANED'}})))
    elif mutation == 'material':
        fresh['participants']['NL']['inspect']['files']['foreign'] = '0' * 64
    def observe(current):
        if mutation == 'lost-response':
            raise RuntimeError('lost-response')
        if mutation == 'transaction-during':
            atomic(marker, canonical(dict(parse(read_private(marker)), first_cause='changed-during')))
        if mutation == 'expired-during':
            fleet.now += 31
        return observations(fleet, current, ('NL', 'NL2'))
    before = read_private(marker)
    with pytest.raises(Exception):
        reconcile(fleet.controller, fleet.nodes['RU'], fresh, digest(raw), 'A', observe=observe,
            environment=lambda current: None)
    if mutation == 'transaction-during':
        assert parse(read_private(marker))['first_cause'] == 'changed-during'
    else:
        assert read_private(marker) == before


@pytest.mark.parametrize('point', ['reconciliation-intent', 'reconciliation-proof', 'terminal', 'receipt'])
def test_reconciliation_crash_preserves_durable_chain(fleet, point):
    scope = make_scope(fleet)
    def interrupt(event):
        if event == 'intent':
            raise RuntimeError('original-interrupted')
    with pytest.raises(RuntimeError):
        execute(fleet, scope, interrupt)
    original = read_private(fleet.controller.root / ('preowner-closure-' + scope['operation'] + '.json'))
    fresh = make_scope(fleet)
    fresh['nonce'] = '3' * 32
    fresh['participants'] = observations(fleet, fresh)
    def child():
        def crash(event):
            if event == point:
                os._exit(79)
        reconcile(fleet.controller, fleet.nodes['RU'], fresh, digest(original), 'A',
            observe=lambda current: observations(fleet, current, ('NL', 'NL2')),
            environment=lambda current: None, fault=crash)
        os._exit(99)
    process = multiprocessing.get_context('fork').Process(target=child)
    process.start()
    process.join(15)
    assert process.exitcode == 79
    assert read_private(fleet.controller.root / ('preowner-closure-' + scope['operation'] + '.json')) == original
    record = parse(read_private(fleet.controller.root / 'transaction.json'))
    assert record['state'] == ('ACQUIRING' if point in ('reconciliation-intent', 'reconciliation-proof') else 'ABORTED')
    if point == 'receipt':
        assert read_terminal(fleet.controller, scope)['result'].startswith('HISTORICAL_CLOSURE')
    else:
        with pytest.raises(Exception):
            read_terminal(fleet.controller, scope)


@pytest.mark.parametrize('mutation', ['none', 'nonce', 'sequence', 'target', 'transaction', 'scope',
    'interval', 'expired', 'partial', 'config', 'role', 'path'])
def test_delivery_phase_and_authenticated_interval(fleet, mutation):
    from runtime14_preowner_delivery import binding, validate_response
    scope = make_scope(fleet)
    scope['observer'] = dict(targets={'NL': 'root@test-nl', 'NL2': 'root@test-nl2'},
        reader_hashes={'reader': 'a' * 64})
    for role in ('NL', 'NL2'):
        scope['participants'][role].update(runtime='/fixture/runtime/' + role, config_path='/fixture/config/' + role,
            state='/fixture/state/' + role)
    request = dict(binding(scope, 'post-intent', 'f' * 32, 1), requested_at=fleet.now)
    response = dict(request=request, participants={})
    for role in ('NL', 'NL2'):
        response['participants'][role] = dict(binding=dict(request, role=role,
            target=scope['observer']['targets'][role], reader_hashes=scope['observer']['reader_hashes'],
            config_sha256=scope['participants'][role]['config_sha256']),
            reading=dict(scope['participants'][role], nonce=request['challenge']),
            remote_interval=[fleet.now, fleet.now], authenticated_interval=[fleet.now, fleet.now])
    reading = response['participants']['NL']
    if mutation == 'nonce':
        reading['reading']['nonce'] = '0' * 32
    elif mutation == 'sequence':
        reading['binding']['sequence'] = 0
    elif mutation == 'target':
        reading['binding']['target'] = 'root@other'
    elif mutation == 'transaction':
        reading['binding']['transaction_sha256'] = '0' * 64
    elif mutation == 'scope':
        reading['binding']['scope_sha256'] = '0' * 64
    elif mutation == 'interval':
        reading['remote_interval'][0] = fleet.now - 1
    elif mutation == 'expired':
        fleet.now += 31
    elif mutation == 'partial':
        del response['participants']['NL2']
    elif mutation == 'config':
        reading['reading']['config_sha256'] = 'b' * 64
    elif mutation == 'role':
        reading['reading']['role'] = 'RU'
    elif mutation == 'path':
        reading['reading']['runtime'] = '/foreign'
    if mutation == 'none':
        accepted = validate_response(scope, request, response, fleet.now)
        assert accepted['NL']['nonce'] == request['challenge'] != scope['nonce']
    else:
        with pytest.raises(Exception):
            validate_response(scope, request, response, fleet.now)


@pytest.mark.parametrize('after_recover', [False, True])
def test_real_crash_registration_closure_then_native_issuance(fleet, after_recover):
    marker = fleet.controller.root / 'transaction.json'
    if after_recover:
        with fleet.controller.operation.lock():
            result = fleet.controller.recover(parse(read_private(marker)))
        assert result['result'] == 'RECOVERY_REQUIRED'
    scope = make_scope(fleet)
    original = read_private(marker)
    database = fleet.nodes['RU'].database.snapshot()
    result = execute(fleet, scope)
    assert result['participant_cleanup'] == 'NOT_APPLICABLE_NO_OWNERSHIP'
    assert fleet.nodes['RU'].database.snapshot() == database
    closed = parse(read_private(marker))
    assert closed['before'] == parse(original)['before'] and closed['first_cause'] == parse(original)['first_cause']
    assert read_terminal(fleet.controller, scope)['result'].startswith('HISTORICAL_CLOSURE')
    with pytest.raises(Exception, match='NO_REPLAY'):
        execute(fleet, scope)
    assert fleet.scheduled('post-closure-new-issuance')['result'] == 'COMMITTED'
    record = parse(read_private(marker))
    for node in fleet.nodes.values():
        assert parse(read_private(node.state / 'completed.json'))[record['operation_id']]['result'] == 'CLEANED'
        assert not (node.state / 'owner.json').exists()
    with fleet.service.access.db() as connection:
        assert connection.execute('SELECT 1 FROM devices WHERE device=?', (fleet.retained_registration,)).fetchone()
    note('source-positive-' + str(after_recover), dict(original=parse(original), closure=closed, final=record,
        boundaries='real process exit/SQLite/fsync; Rpc and Barrier doubles; not physical admission'))


def mutate(fleet, scope, variant):
    marker = fleet.controller.root / 'transaction.json'
    operation = scope['operation']
    if variant in ('owner', 'remote-owner'):
        node = fleet.nodes['RU' if variant == 'owner' else 'NL2']
        node.operation.acquire(operation, node.inspect())
    elif variant == 'partial':
        atomic(fleet.nodes['NL'].state / 'prepared.json', canonical(dict(operation_id=operation)))
    elif variant == 'completion':
        atomic(fleet.nodes['NL2'].state / 'completed.json', canonical({operation: dict(result='CLEANED')}))
    elif variant in ('transaction', 'protocol', 'operation', 'stage'):
        record = parse(read_private(marker))
        if variant == 'transaction': record['gate']['unexpected'] = True
        if variant == 'protocol': record['acquire_protocol'] = 'foreign'
        if variant == 'operation': record['operation_id'] = 'foreign-operation-00001'
        if variant == 'stage': record['state'] = 'PREPARED'
        atomic(marker, canonical(record))
        if variant != 'transaction': scope['transaction_sha256'] = digest(read_private(marker))
    elif variant in ('material', 'policy', 'gateway'):
        record = parse(read_private(marker))
        role = 'RU' if variant == 'policy' else 'NL'
        if variant == 'material': record['before'][role]['files']['gateway.json'] = '0' * 64
        if variant == 'policy':
            atomic(fleet.nodes['RU'].policy_paths['admission.json'], canonical(dict(version=2, eligibility='changed')))
            return
        if variant == 'gateway': record['before'][role]['gateway_slot'] = 'foreign'
        record['before_sha256'] = digest(canonical(record['before']))
        atomic(marker, canonical(record))
        scope['transaction_sha256'] = digest(read_private(marker))
    elif variant == 'source': scope['sources'] = dict(SOURCES, NL='0' * 64)
    elif variant == 'nonce': scope['participants']['NL']['nonce'] = '2' * 32
    elif variant == 'stale': fleet.now += 31
    elif variant == 'running': scope['controller_exit']['pid'] = 999
    elif variant == 'lost-response': raise TimeoutError('independent response lost')


@pytest.mark.parametrize('variant', ['owner', 'remote-owner', 'partial', 'completion', 'transaction', 'protocol',
    'operation', 'stage', 'material', 'policy', 'gateway', 'source', 'nonce', 'stale', 'running'])
def test_negative_before_intent_persists_no_success(fleet, variant):
    scope = make_scope(fleet)
    mutate(fleet, scope, variant)
    scope['participants'] = observations(fleet, scope) if variant in ('owner', 'remote-owner', 'partial', 'completion') else scope['participants']
    marker = fleet.controller.root / 'transaction.json'
    before = read_private(marker)
    with pytest.raises(Exception):
        execute(fleet, scope)
    assert read_private(marker) == before
    assert not list(fleet.controller.root.glob('preowner-closure-*'))
    note('negative-before-' + variant, dict(record=parse(before), owners={role:(node.state / 'owner.json').exists()
        for role, node in fleet.nodes.items()}, next_step='HOLD_AND_READBACK_NO_CLOSURE'))


@pytest.mark.parametrize('variant', ['owner', 'remote-owner', 'partial', 'completion', 'transaction', 'stale', 'lost-response'])
def test_changed_after_durable_closure_intent_never_closes(fleet, variant):
    scope = make_scope(fleet)
    marker = fleet.controller.root / 'transaction.json'
    def fault(point):
        if point == 'intent': mutate(fleet, scope, variant)
    with pytest.raises(Exception):
        execute(fleet, scope, fault)
    assert parse(read_private(marker))['state'] == 'ACQUIRING'
    assert len(list(fleet.controller.root.glob('preowner-closure-*'))) == 1
    with pytest.raises(Exception, match='NO_REPLAY|SCOPE_EXPIRED'):
        execute(fleet, scope)
    with pytest.raises(Exception, match='OPERATOR_RECOVERY_REQUIRED_NO_REPLAY'):
        fleet.scheduled('after-uncertain-closure')
    note('negative-after-intent-' + variant, dict(record=parse(read_private(marker)), next_step='HOLD_AND_EXPLICIT_RECONCILIATION'))


@pytest.mark.parametrize('point', ['intent', 'terminal', 'receipt'])
def test_actual_closure_process_death_and_readback(fleet, point):
    scope = make_scope(fleet)
    def child():
        execute(fleet, scope, lambda event: os._exit(77) if event == point else None)
    process = multiprocessing.get_context('fork').Process(target=child)
    process.start()
    process.join(20)
    assert process.exitcode == 77
    marker = fleet.controller.root / 'transaction.json'
    record = parse(read_private(marker))
    assert record['state'] == ('ACQUIRING' if point == 'intent' else 'ABORTED')
    if point == 'receipt':
        assert read_terminal(fleet.controller, scope)['result'].startswith('HISTORICAL_CLOSURE')
    else:
        with pytest.raises(Exception, match='TERMINAL_UNCONFIRMED|TERMINAL_RECEIPT_UNKNOWN|No such file'):
            read_terminal(fleet.controller, scope)
    with pytest.raises(Exception, match='NO_REPLAY'):
        execute(fleet, scope)
    note('crash-' + point, dict(exit=77, record=record, next_step='INDEPENDENT_READBACK_RENEWAL_HOLD_RETAINED'))
