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
