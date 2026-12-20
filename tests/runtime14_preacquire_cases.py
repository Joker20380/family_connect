"""Opt-in exact-closure qualification; invoke qualify_runtime14_preacquire.py."""
import json
import multiprocessing
import os
from pathlib import Path
import time
import base64
import subprocess
import sys
import select

import pytest

from credential_renewal import Rejected, atomic, canonical, digest, parse, read_private
from runtime_controller import LocalNode
from test_activated_maintenance import activate
from test_multi_gateway_renewal import make_fleet, profiles, assert_committed


@pytest.fixture
def fleet(tmp_path):
    cluster = make_fleet(tmp_path)
    cluster.controller.nodes['RU'] = LocalNode(cluster.nodes['RU'], 'disposable-source')
    cluster.now += 12000
    return cluster


def evidence(name, value):
    destination = Path(os.environ['FC_PREACQUIRE_EVIDENCE']) / (name + '.json')
    with destination.open('xb') as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())


def activation_writer(service, connection):
    try:
        connection.send(dict(ready=True, pid=os.getpid()))
        assert connection.recv() == 'write'
        started = time.monotonic_ns()
        device = activate(service)
        connection.send(dict(device=device.reference, started=started, ended=time.monotonic_ns(), pid=os.getpid()))
    finally:
        connection.close()


def concurrent_write_at_acquire(fleet):
    context = multiprocessing.get_context('fork')
    receiver, sender = context.Pipe()
    process = context.Process(target=activation_writer, args=(fleet.service, sender))
    process.start()
    sender.close()
    assert receiver.poll(10) and receiver.recv()['ready']
    original = fleet.nodes['RU'].acquire
    trace = {}
    def acquire(operation, expected, **kwargs):
        if 'operation' not in trace:
            trace.update(operation=operation, expected=expected['database_sha256'], boundary=time.monotonic_ns())
            receiver.send('write')
            assert receiver.poll(10)
            trace['writer'] = receiver.recv()
            process.join(10)
            assert process.exitcode == 0
            trace['observed'] = digest(canonical(fleet.nodes['RU'].database.snapshot()))
            assert trace['expected'] != trace['observed']
            trace['acquire_started'] = time.monotonic_ns()
        trace.setdefault('native_acquire_calls', []).append(dict(operation=operation, at=time.monotonic_ns()))
        return original(operation, expected, **kwargs)
    fleet.nodes['RU'].acquire = acquire
    return original, receiver, process, trace


def check_no_effects(fleet):
    for node in fleet.nodes.values():
        assert {path.name for path in node.state.iterdir()} <= {'operation.lock', 'archive', 'completed.json'}
        assert not node.barrier.stopped()


def test_baseline_real_write_blocks_following_schedule(fleet):
    original, receiver, process, trace = concurrent_write_at_acquire(fleet)
    try:
        before = profiles(fleet)
        started = time.monotonic_ns()
        result = fleet.scheduled('baseline-race')
        trace['elapsed_ns'] = time.monotonic_ns() - started
        assert result['result'] == 'RECOVERY_REQUIRED'
        record = parse(read_private(fleet.controller.root / 'transaction.json'))
        assert record['first_cause'] == 'STALE_NODE_STATE'
        assert record['acquired'] == record['quiesced'] == []
        check_no_effects(fleet)
        fleet.nodes['RU'].acquire = original
        assert fleet.scheduled('baseline-next')['result'] == 'RECOVERY_REQUIRED'
        assert read_private(fleet.controller.root / 'transaction.json') == canonical(record)
        assert profiles(fleet) == before
        trace['result'] = result
        evidence('baseline-counterexample', trace)
    finally:
        receiver.close()
        process.join(10)
        assert not process.is_alive()


def test_candidate_real_write_then_new_scheduled_issuance(fleet):
    original, receiver, process, trace = concurrent_write_at_acquire(fleet)
    try:
        before = profiles(fleet)
        started = time.monotonic_ns()
        result = fleet.scheduled('candidate-race')
        trace['elapsed_ns'] = time.monotonic_ns() - started
        assert result == dict(result='NOT_STARTED', first_cause='STALE_NODE_STATE', automatic_restart=False)
        assert not (fleet.controller.root / 'transaction.json').exists()
        receipt = parse(read_private(fleet.controller.root / 'last-receipt.json'))
        assert receipt['state'] == 'NOT_STARTED' and receipt['first_cause'] == 'STALE_NODE_STATE'
        check_no_effects(fleet)
        assert profiles(fleet) == before
        snapshot = fleet.nodes['RU'].database.snapshot()
        fleet.nodes['RU'].acquire = original
        started = time.monotonic_ns()
        assert fleet.scheduled('candidate-next')['result'] == 'COMMITTED'
        trace['next_issuance_ns'] = time.monotonic_ns() - started
        assert_committed(fleet, before)
        after = profiles(fleet)
        assert all(after[slot]['minimum_crl'] > before[slot]['minimum_crl'] for slot in after)
        current = fleet.nodes['RU'].database.snapshot()
        for table in ('devices', 'invites'):
            assert current[table] == snapshot[table]
        operation = 'test-renewal-operation-candidate-next'
        for node in fleet.nodes.values():
            completed = parse(read_private(node.state / 'completed.json'))
            assert completed[operation]['result'] == 'CLEANED'
            assert (node.state / 'archive' / operation).is_dir()
            assert not (node.state / 'owner.json').exists()
        trace.update(result=result, next_operation=operation, cleaned=3, registry_preserved=True)
        evidence('candidate-race-and-issuance', trace)
    finally:
        receiver.close()
        process.join(10)
        assert not process.is_alive()


@pytest.mark.parametrize('point', ['ru_ack', 'ru_death', 'nl_ack', 'quiesce'])
def test_uncertain_effect_never_replayed(fleet, point):
    calls = []
    original = fleet.nodes['RU'].acquire
    def acquire(operation, expected, **kwargs):
        calls.append(('RU', 'acquire'))
        result = original(operation, expected, **kwargs)
        if point == 'ru_death':
            raise SystemExit('death after owner')
        if point == 'ru_ack':
            raise OSError('ACK lost')
        return result
    fleet.nodes['RU'].acquire = acquire
    remote = fleet.controller.nodes['NL'].call
    def call(action, operation, payload=None):
        calls.append(('NL', action))
        result = remote(action, operation, payload)
        if (point == 'nl_ack' and action == 'acquire') or (point == 'quiesce' and action == 'quiesce'):
            raise OSError('ACK lost')
        return result
    fleet.controller.nodes['NL'].call = call
    if point == 'ru_death':
        with pytest.raises(SystemExit):
            fleet.scheduled('uncertain')
    else:
        assert fleet.scheduled('uncertain')['result'] == 'RECOVERY_REQUIRED'
    assert (fleet.nodes['RU'].state / 'owner.json').exists()
    previous_calls = list(calls)
    with pytest.raises(Rejected, match='OPERATOR_RECOVERY_REQUIRED_NO_REPLAY'):
        fleet.scheduled('must-not-replay')
    assert calls == previous_calls


@pytest.mark.parametrize('change', ['owner', 'partial', 'transaction', 'completed'])
def test_preexisting_or_changed_state_is_not_safe_terminal(fleet, change):
    original = fleet.nodes['RU'].acquire
    foreign = dict(operation_id='foreign-operation-00000001', state='ACQUIRED')
    def acquire(operation, expected, **kwargs):
        if change == 'owner':
            atomic(fleet.nodes['RU'].state / 'owner.json', canonical(foreign))
        if change == 'partial':
            atomic(fleet.nodes['RU'].state / 'prepared.json', canonical(foreign))
        if change == 'transaction':
            atomic(fleet.controller.root / 'transaction.json', canonical(foreign))
        if change == 'completed':
            atomic(fleet.nodes['RU'].state / 'completed.json', canonical({operation: foreign}))
        return original(operation, expected, **kwargs)
    fleet.nodes['RU'].acquire = acquire
    with pytest.raises(Rejected):
        fleet.scheduled('foreign')
    assert not (fleet.controller.root / 'last-receipt.json').exists()
    if change == 'transaction':
        assert parse(read_private(fleet.controller.root / 'transaction.json')) == foreign


@pytest.mark.parametrize('stage', ['ACQUIRING', 'RU_ACQUIRED', 'COMMITTED'])
def test_crash_after_durable_boundaries(fleet, stage):
    def fault(point):
        if point == stage:
            raise SystemExit('simulated process death')
    fleet.controller.fault = fault
    with pytest.raises(SystemExit):
        fleet.scheduled('crash-' + stage.lower().replace('_', '-'))
    record = parse(read_private(fleet.controller.root / 'transaction.json'))
    assert record['state'] == stage
    fleet.controller.fault = lambda point: None
    if stage != 'COMMITTED':
        with pytest.raises(Rejected, match='OPERATOR_RECOVERY_REQUIRED_NO_REPLAY'):
            fleet.scheduled('crash-next')
    else:
        assert fleet.scheduled('after-committed-crash')['result'] == 'NOOP'


def test_receipt_failure_is_not_not_started_success(fleet):
    original, receiver, process, trace = concurrent_write_at_acquire(fleet)
    fleet.controller.receipts = lambda record: False
    try:
        with pytest.raises(Rejected, match='REFUSAL_RECEIPT_UNKNOWN'):
            fleet.scheduled('receipt-loss')
        assert not (fleet.controller.root / 'transaction.json').exists()
        check_no_effects(fleet)
    finally:
        receiver.close()
        process.join(10)
        assert not process.is_alive()


@pytest.mark.parametrize('point', ['intent', 'refusal_receipt', 'terminal_receipt'])
def test_transaction_change_or_crash_after_receipt(fleet, point):
    original_receipts = fleet.controller.receipts
    if point == 'intent':
        foreign = dict(operation_id='foreign-operation-00000001', state='ACQUIRING')
        def fault(stage):
            if stage == 'ACQUIRING':
                atomic(fleet.controller.root / 'transaction.json', canonical(foreign))
        fleet.controller.fault = fault
        with pytest.raises(Rejected, match='TRANSACTION_CHANGED_READBACK_REQUIRED'):
            fleet.scheduled('changed-during-intent')
        assert parse(read_private(fleet.controller.root / 'transaction.json')) == foreign
        assert not (fleet.nodes['RU'].state / 'owner.json').exists()
        return
    def receipts(record):
        result = original_receipts(record)
        assert result
        raise SystemExit('death after receipt')
    fleet.controller.receipts = receipts
    if point == 'refusal_receipt':
        original, receiver, process, trace = concurrent_write_at_acquire(fleet)
        try:
            with pytest.raises(SystemExit):
                fleet.scheduled('crash-after-refusal')
            assert not (fleet.controller.root / 'transaction.json').exists()
            assert parse(read_private(fleet.controller.root / 'last-receipt.json'))['state'] == 'NOT_STARTED'
            check_no_effects(fleet)
        finally:
            fleet.nodes['RU'].acquire = original
            receiver.close()
            process.join(10)
            assert not process.is_alive()
    else:
        with pytest.raises(SystemExit):
            fleet.scheduled('crash-after-terminal')
        assert parse(read_private(fleet.controller.root / 'transaction.json'))['state'] == 'COMMITTED'
        assert parse(read_private(fleet.controller.root / 'last-receipt.json'))['state'] == 'COMMITTED'
    fleet.controller.receipts = original_receipts
    assert fleet.scheduled('fresh-after-receipt')['result'] == ('COMMITTED' if point == 'refusal_receipt' else 'NOOP')


def test_writer_after_intent_is_not_reclassified_as_pre_effect(fleet):
    context = multiprocessing.get_context('fork')
    receiver, sender = context.Pipe()
    process = context.Process(target=activation_writer, args=(fleet.service, sender))
    process.start()
    sender.close()
    assert receiver.poll(10) and receiver.recv()['ready']
    trace = {}
    def fault(stage):
        if stage == 'ACQUIRING':
            receiver.send('write')
            assert receiver.poll(10)
            trace.update(receiver.recv())
            process.join(10)
            assert process.exitcode == 0
    fleet.controller.fault = fault
    try:
        result = fleet.scheduled('writer-after-intent')
        assert result['result'] == 'RECOVERY_REQUIRED'
        record = parse(read_private(fleet.controller.root / 'transaction.json'))
        assert record['first_cause'] == 'STALE_NODE_STATE'
        assert record['acquired'] == ['RU', 'NL', 'NL2']
        snapshot = fleet.nodes['RU'].database.snapshot()
        assert any(row['device'] == trace['device'] for row in snapshot['devices'])
        with pytest.raises(Rejected, match='OPERATOR_RECOVERY_REQUIRED_NO_REPLAY'):
            fleet.scheduled('no-replay-after-late-writer')
        assert fleet.nodes['RU'].database.snapshot() == snapshot
        evidence('writer-after-intent', dict(result=result, writer=trace, acquired=record['acquired']))
    finally:
        receiver.close()
        process.join(10)
        assert not process.is_alive()


def test_local_owner_cannot_precede_durable_intent_and_lock(fleet):
    original = fleet.nodes['RU'].operation.acquire
    events = []
    def acquire(operation, expected):
        record = parse(read_private(fleet.controller.root / 'transaction.json'))
        assert record['operation_id'] == operation and record['state'] == 'ACQUIRING'
        assert record['before']['RU'] == expected
        with pytest.raises(Rejected, match='OPERATION_BUSY'):
            with fleet.nodes['RU'].operation.lock():
                pytest.fail('native RU lock not held')
        events.append(time.monotonic_ns())
        return original(operation, expected)
    fleet.nodes['RU'].operation.acquire = acquire
    assert fleet.scheduled('durable-order')['result'] == 'COMMITTED'
    assert len(events) == 1


def test_other_participant_owner_requires_recovery(fleet):
    foreign = 'foreign-operation-00000001'
    fleet.nodes['NL'].acquire(foreign, fleet.nodes['NL'].inspect())
    result = fleet.scheduled('foreign-participant')
    assert result['result'] == 'RECOVERY_REQUIRED'
    assert parse(read_private(fleet.nodes['NL'].state / 'owner.json'))['operation_id'] == foreign
    with pytest.raises(Rejected, match='OPERATOR_RECOVERY_REQUIRED_NO_REPLAY'):
        fleet.scheduled('foreign-participant-next')


def test_legacy_operator_entry_keeps_native_contract(fleet):
    from maintenance_policy import MaintenanceAuthorization
    operation = 'test-renewal-operation-operator'
    current = fleet.controller.read(operation)[2]
    authorization = MaintenanceAuthorization(operation, digest(canonical(current)), fleet.now, fleet.now + 900)
    result = fleet.controller.run(operation, approval=authorization)
    assert result['result'] == 'COMMITTED'
    assert 'acquire_protocol' not in parse(read_private(fleet.controller.root / 'transaction.json'))


def test_candidate_ru_with_unchanged_remote_processes(fleet, tmp_path):
    workers = []
    baseline = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
    def receive(process):
        assert select.select([process.stdout], [], [], 10)[0], 'bounded worker response timeout'
        raw = process.stdout.readline()
        assert raw, 'worker response lost'
        return json.loads(raw)
    class ProcessRpc:
        def __init__(self, process):
            self.process = process
            self.calls = 0

        def call(self, action, operation_id, payload=None):
            request = dict(schema=1, role='NL', action=action, operation_id=operation_id,
                expected_source_sha256=baseline, payload=payload)
            self.process.stdin.write(canonical(request) + b'\n')
            self.process.stdin.flush()
            response = receive(self.process)
            assert all(response[key] == request[key] for key in ('schema', 'role', 'action', 'operation_id'))
            assert response['source_sha256'] == baseline
            self.calls += 1
            if response['result'] == 'REJECTED':
                raise Rejected(response['payload']['cause'])
            assert response['result'] == 'PASS'
            return response['payload']
    try:
        for slot in ('NL', 'NL2'):
            node = fleet.nodes[slot]
            configuration = dict(runtime=os.environ['FC_PREACQUIRE_REMOTE'], api=os.environ['FC_PREACQUIRE_API'],
                live=str(node.live), state=str(node.state), now=fleet.now, family=fleet.family,
                gateway=fleet.identities[slot], gateway_ids=fleet.identities, slot=slot,
                anchor=base64.b64encode(fleet.validator.anchor).decode())
            path = tmp_path / (slot + '-worker.json')
            atomic(path, canonical(configuration))
            stderr = (tmp_path / (slot + '-worker.stderr')).open('wb')
            process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('runtime14_node_worker.py')), str(path)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
            workers.append((process, stderr))
            ready = receive(process)
            assert ready['ready'] and ready['source'] == baseline
            fleet.controller.nodes[slot] = ProcessRpc(process)
        before = profiles(fleet)
        original, receiver, writer, trace = concurrent_write_at_acquire(fleet)
        try:
            assert fleet.scheduled('mixed-race')['result'] == 'NOT_STARTED'
            fleet.nodes['RU'].acquire = original
            assert fleet.scheduled('mixed-fresh')['result'] == 'COMMITTED'
        finally:
            receiver.close()
            writer.join(10)
            assert not writer.is_alive()
        assert_committed(fleet, before)
        for slot in ('RU', 'NL', 'NL2'):
            assert parse(read_private(fleet.nodes[slot].state / 'completed.json'))[
                'test-renewal-operation-mixed-fresh']['result'] == 'CLEANED'
        evidence('mixed-runtime-processes', dict(result='COMMITTED', cleaned=3,
            remote_source=baseline, remote_calls={slot: fleet.controller.nodes[slot].calls for slot in ('NL', 'NL2')},
            transport='stdio fixture, not SSH', systemd='Barrier double'))
    finally:
        for process, stderr in workers:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
                pytest.fail('worker did not exit on EOF')
            stderr.close()
            assert process.returncode == 0
        evidence('mixed-worker-exits', dict(exits=[process.returncode for process, stderr in workers],
            shutdown='stdin EOF, waitpid confirmed'))


@pytest.mark.parametrize('point', ['intent', 'owner', 'terminal', 'refusal_receipt', 'terminal_receipt'])
def test_real_process_crash_and_reconstruction(fleet, point):
    def run():
        def fault(stage):
            if stage == {'intent': 'ACQUIRING', 'owner': 'RU_ACQUIRED', 'terminal': 'COMMITTED'}.get(point):
                os._exit(73)
        fleet.controller.fault = fault
        if point.endswith('receipt'):
            original_receipts = fleet.controller.receipts
            def receipts(record):
                assert original_receipts(record)
                os._exit(73)
            fleet.controller.receipts = receipts
        if point == 'refusal_receipt':
            original = fleet.nodes['RU'].acquire
            def acquire(operation, expected, **kwargs):
                activate(fleet.service)
                return original(operation, expected, **kwargs)
            fleet.nodes['RU'].acquire = acquire
        fleet.scheduled('os-exit-' + point.replace('_', '-'))
        os._exit(99)
    child = multiprocessing.get_context('fork').Process(target=run)
    child.start()
    child.join(10)
    assert not child.is_alive() and child.exitcode == 73
    from production_controller import ProductionController
    restored = ProductionController(fleet.controller.root, fleet.controller.nodes, fleet.validator, clock=fleet.clock)
    if point in ('intent', 'owner'):
        with pytest.raises(Rejected, match='OPERATOR_RECOVERY_REQUIRED_NO_REPLAY'):
            restored.run('fresh-operation-after-os-exit', scheduled=True, approved_leaf_crl_schedule=True)
    else:
        result = restored.run('fresh-operation-after-os-exit', scheduled=True, approved_leaf_crl_schedule=True)
        assert result['result'] == ('COMMITTED' if point == 'refusal_receipt' else 'NOOP')
    evidence('os-exit-' + point, dict(exit=child.exitcode, point=point,
        reconstruction='blocked-no-replay' if point in ('intent', 'owner') else result['result']))


def test_review_package_and_provenance_guards(tmp_path):
    import shutil
    from scripts.runtime14_preacquire_candidate import derive
    from scripts.runtime14_preacquire_review import prepare, BASELINE
    import production_controller
    candidate = Path(production_controller.__file__).parent
    observations = Path(os.environ['FC_PREACQUIRE_OBSERVATIONS'])
    review = prepare(candidate, observations, tmp_path / 'review')
    assert review['remote_changes'] == [] and review['remote_runtime'] == BASELINE
    assert review['operation_permit'] is None
    old = json.loads(json.loads((observations / 'bindings-RU.private.json').read_bytes())['files']['node-fleet.json']['text'])
    new = json.loads((tmp_path / 'review/node-fleet.json').read_bytes())
    assert {key for key in old if old[key] != new[key]} == {'source_files', 'source_sha256'}
    altered = tmp_path / 'altered'
    shutil.copytree(candidate, altered)
    with (altered / 'production_node.py').open('ab') as stream:
        stream.write(b'\n')
    with pytest.raises(ValueError, match='CANDIDATE_SOURCE_MISMATCH'):
        prepare(altered, observations, tmp_path / 'bad-review')
    with pytest.raises(ValueError, match='EXACT_RUNTIME14_REQUIRED'):
        derive(altered, tmp_path / 'not-a-baseline')
    changed = tmp_path / 'observations'
    changed.mkdir(mode=0o700)
    for role in ('RU', 'NL1', 'NL2'):
        data = json.loads((observations / ('bindings-' + role + '.private.json')).read_bytes())
        if role == 'RU':
            data['files']['node-fleet.json']['text'] += '\n'
        atomic(changed / ('bindings-' + role + '.private.json'), canonical(data))
    with pytest.raises(ValueError, match='INSTALLED_CONFIG_PREIMAGE_CHANGED'):
        prepare(candidate, changed, tmp_path / 'foreign-review')
    assert not (tmp_path / 'foreign-review').exists()


def test_stale_before_acquire_preserves_committed_predecessor(fleet):
    assert fleet.scheduled('committed-predecessor')['result'] == 'COMMITTED'
    marker = fleet.controller.root / 'transaction.json'
    previous = read_private(marker)
    fleet.now += 12000
    original, receiver, process, trace = concurrent_write_at_acquire(fleet)
    try:
        assert fleet.scheduled('race-after-committed')['result'] == 'NOT_STARTED'
        assert read_private(marker) == previous
        check_no_effects(fleet)
        registry = fleet.nodes['RU'].database.snapshot()['devices']
        fleet.nodes['RU'].acquire = original
        assert fleet.scheduled('fresh-after-committed')['result'] == 'COMMITTED'
        assert fleet.nodes['RU'].database.snapshot()['devices'] == registry
    finally:
        receiver.close()
        process.join(10)
        assert not process.is_alive()


def test_late_terminal_ack_error_does_not_rewrite_committed(fleet):
    original = fleet.controller.receipts
    def receipts(record):
        assert original(record)
        raise OSError('terminal acknowledgement lost')
    fleet.controller.receipts = receipts
    with pytest.raises(Rejected, match='TERMINAL_RESULT_READBACK_REQUIRED'):
        fleet.scheduled('late-terminal-ack')
    marker = fleet.controller.root / 'transaction.json'
    terminal = read_private(marker)
    assert parse(terminal)['state'] == 'COMMITTED'
    assert parse(terminal)['first_cause'] is None
    assert parse(read_private(fleet.controller.root / 'last-receipt.json'))['state'] == 'COMMITTED'
    fleet.controller.receipts = original
    assert fleet.scheduled('after-late-terminal-ack')['result'] == 'NOOP'
    assert read_private(marker) == terminal
