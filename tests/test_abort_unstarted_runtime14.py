import pytest

from test_multi_gateway_renewal import fleet
from test_activated_maintenance import activate
from credential_renewal import Rejected, atomic, canonical, digest, parse, read_private
from scripts.abort_unstarted_runtime14 import RUNTIME14, abort_unstarted


def setup_refusal(fleet):
    fleet.now += 12000
    original = fleet.nodes['RU'].acquire
    changed = False

    def acquire(operation, expected):
        nonlocal changed
        if not changed:
            changed = True
            activate(fleet.service)
        return original(operation, expected)

    fleet.nodes['RU'].acquire = acquire
    result = fleet.scheduled('unstarted-stale')
    assert result['result'] == 'RECOVERY_REQUIRED'
    marker = fleet.controller.root / 'transaction.json'
    raw = read_private(marker)
    record = parse(raw)
    assert record['acquired'] == record['quiesced'] == []
    assert record['first_cause'] == 'STALE_NODE_STATE'
    fleet.nodes['RU'].acquire = original
    return record['operation_id'], digest(raw)


def observe(fleet, operation):
    return {role: dict(operation=operation, source=RUNTIME14, role=role,
                nonce='1' * 32, observed_at=fleet.now,
                state_entries={path.name for path in node.state.iterdir()},
                completed=parse(read_private(node.state / 'completed.json')).get(operation)
                    if (node.state / 'completed.json').exists() else None,
                archive_exists=(node.state / 'archive' / operation).exists(), inspect=node.inspect())
            for role, node in fleet.nodes.items()}


@pytest.mark.parametrize('after_expiry', [False, True])
def test_abort_exact_runtime_preserves_database_then_issues(fleet, after_expiry):
    operation, checksum = setup_refusal(fleet)
    if after_expiry: fleet.now += 8000
    database = fleet.nodes['RU'].database.snapshot()
    call = lambda apply: abort_unstarted(fleet.controller, fleet.nodes['RU'], operation, checksum,
                                        lambda selected: observe(fleet, selected), observation_nonce='1' * 32, apply=apply)
    assert call(False)['result'] == 'UNSTARTED_ABORTABLE'
    assert call(True)['result'] == 'UNSTARTED_ABORTED'
    assert fleet.nodes['RU'].database.snapshot() == database
    assert parse(read_private(fleet.controller.root / 'transaction.json'))['first_cause'] == 'STALE_NODE_STATE'
    with pytest.raises(Rejected, match='NO_REPLAY'):
        call(True)
    assert fleet.scheduled('after-unstarted-abort')['result'] == 'COMMITTED'


@pytest.mark.parametrize('change', ['operation', 'owner', 'remote_owner', 'partial', 'transaction', 'source', 'missing', 'material', 'stale', 'nonce'])
def test_abort_refuses_changed_preconditions(fleet, change):
    operation, checksum = setup_refusal(fleet)
    marker = fleet.controller.root / 'transaction.json'
    if change == 'operation': operation = 'foreign-operation-00000001'
    if change == 'owner': atomic(fleet.nodes['RU'].state / 'owner.json', canonical({}))
    if change == 'remote_owner': atomic(fleet.nodes['NL'].state / 'owner.json', canonical({}))
    if change == 'partial': atomic(fleet.nodes['NL2'].state / 'prepared.json', canonical({}))
    if change == 'transaction':
        record = parse(read_private(marker)); record['commit_decided'] = True; atomic(marker, canonical(record))
    before = read_private(marker)
    def reader(selected):
        value = observe(fleet, selected)
        if change == 'source': value['NL']['source'] = '0' * 64
        if change == 'missing': value.pop('NL2')
        if change == 'material': value['NL']['inspect']['files']['gateway.json'] = '0' * 64
        if change == 'stale': value['NL']['observed_at'] -= 31
        if change == 'nonce': value['NL']['nonce'] = '2' * 32
        return value
    with pytest.raises(Rejected):
        abort_unstarted(fleet.controller, fleet.nodes['RU'], operation, checksum, reader,
                        observation_nonce='1' * 32, apply=True)
    assert read_private(marker) == before
    assert not list(fleet.controller.root.glob('unstarted-stale-abort-*'))


@pytest.mark.parametrize('point', ['intent', 'terminal', 'receipt'])
def test_interrupted_metadata_or_lost_ack_never_replays(fleet, point):
    operation, checksum = setup_refusal(fleet)
    database = fleet.nodes['RU'].database.snapshot()
    def fault(event):
        if event == point: raise OSError('lost acknowledgement')
    with pytest.raises(OSError):
        abort_unstarted(fleet.controller, fleet.nodes['RU'], operation, checksum,
                        lambda selected: observe(fleet, selected), observation_nonce='1' * 32, apply=True, fault=fault)
    record = parse(read_private(fleet.controller.root / 'transaction.json'))
    assert record['state'] == ('RECOVERY_REQUIRED' if point == 'intent' else 'ABORTED')
    assert fleet.nodes['RU'].database.snapshot() == database
    with pytest.raises(Rejected, match='NO_REPLAY'):
        abort_unstarted(fleet.controller, fleet.nodes['RU'], operation, checksum,
                        lambda selected: observe(fleet, selected), observation_nonce='1' * 32, apply=True)


@pytest.mark.parametrize('change', ['owner', 'transaction'])
def test_change_after_durable_intent_blocks_terminal(fleet, change):
    operation, checksum = setup_refusal(fleet)
    marker = fleet.controller.root / 'transaction.json'
    def fault(event):
        if event != 'intent':
            return
        if change == 'owner':
            atomic(fleet.nodes['RU'].state / 'owner.json', canonical({}))
        else:
            record = parse(read_private(marker))
            record['commit_decided'] = True
            atomic(marker, canonical(record))
    with pytest.raises(Rejected):
        abort_unstarted(fleet.controller, fleet.nodes['RU'], operation, checksum,
                        lambda selected: observe(fleet, selected), observation_nonce='1' * 32,
                        apply=True, fault=fault)
    assert parse(read_private(marker))['state'] == 'RECOVERY_REQUIRED'
    assert len(list(fleet.controller.root.glob('unstarted-stale-abort-*'))) == 1


def test_failed_terminal_receipt_does_not_report_success(fleet):
    operation, checksum = setup_refusal(fleet)
    fleet.controller.receipts = lambda record: False
    with pytest.raises(Rejected, match='TERMINAL_RECEIPT_UNKNOWN'):
        abort_unstarted(fleet.controller, fleet.nodes['RU'], operation, checksum,
                        lambda selected: observe(fleet, selected), observation_nonce='1' * 32, apply=True)
    assert parse(read_private(fleet.controller.root / 'transaction.json'))['state'] == 'ABORTED'
    with pytest.raises(Rejected, match='NO_REPLAY'):
        abort_unstarted(fleet.controller, fleet.nodes['RU'], operation, checksum,
                        lambda selected: observe(fleet, selected), observation_nonce='1' * 32, apply=True)
