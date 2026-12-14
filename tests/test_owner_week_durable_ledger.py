import copy
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_durable_ledger as ledger
from scripts import owner_week_production_contract as contract


@pytest.fixture(autouse=True)
def no_network_or_system(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('External effect attempted')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)


@pytest.fixture
def fixture(tmp_path):
    tmp_path.chmod(0o700)
    store = ledger.DurableLedger(tmp_path)
    reservation = store.reserve_operation_id('offline-ledger', '1' * 64, '2' * 64)
    intent = dict(operation=reservation['operation'], plan_sha256=reservation['plan_sha256'],
                  admission_sha256=reservation['admission_sha256'], stage=adapter.STAGES[0], sequence=1)
    return store, intent, tmp_path


def terminal(intent, outcome='APPLIED'):
    return dict(operation=intent['operation'], plan_sha256=intent['plan_sha256'], admission_sha256=intent['admission_sha256'],
                stage=intent['stage'], intent_sha256=contract.sha(intent), outcome=outcome, independent_readback=True)


def test_stage_resolution_preserves_primary_unknown_and_links_evidence(fixture):
    store, intent, root = fixture
    store.persist_intent(intent)
    original = terminal(intent, 'UNKNOWN')
    store.persist_terminal(original)
    raw = (root / 'offline-ledger.00.terminal.json').read_bytes()
    resolved = terminal(intent)
    evidence = dict(scope='SYNTHETIC_OFFLINE_STORAGE_TEST', command_chain_sha256='a' * 64)
    record = store.persist_resolution(resolved, evidence)
    assert record['original_terminal_sha256'] == contract.sha(original)
    state = store.inspect_operation(intent['operation'])
    assert state['terminals'] == [original]
    assert state['effective_terminals'] == [resolved]
    assert (root / 'offline-ledger.00.terminal.json').read_bytes() == raw
    assert store.load_pending(intent['operation']) == []
    assert not state['unknown']
    later = terminal(intent, 'UNKNOWN')
    store.persist_resolution(later, dict(scope='SYNTHETIC_CONTRADICTION'))
    assert store.inspect_operation(intent['operation'])['effective_terminals'] == [later]
    assert store.load_pending(intent['operation']) == [intent]
    with pytest.raises(contract.Rejected, match='UNKNOWN_NO_REPLAY'):
        store.persist_intent(dict(intent, stage=adapter.STAGES[1]))


@pytest.mark.parametrize('field', ['original_terminal_sha256', 'previous_resolution_sha256',
                                 'evidence_sha256', 'terminal_sha256', 'sequence', 'index'])
def test_changed_stage_resolution_chain_stays_unknown(fixture, field):
    store, intent, root = fixture
    store.persist_intent(intent)
    store.persist_terminal(terminal(intent, 'UNKNOWN'))
    record = store.persist_resolution(terminal(intent), dict(scope='SYNTHETIC_OFFLINE_STORAGE_TEST'))
    record[field] = 9 if field in ('sequence', 'index') else 'f' * 64
    (root / 'offline-ledger.00.resolution-000.json').write_bytes(contract.core.canonical(record))
    assert store.inspect_operation(intent['operation'])['unknown']
    assert store.classify_recovery(intent['operation'])['state'] == 'RECONCILIATION_REQUIRED'


@pytest.mark.parametrize('kind', ['intent', 'terminal', 'reservation'])
@pytest.mark.parametrize('rename', [True, False])
def test_alias_or_foreign_stage_record_filename_is_unknown(fixture, kind, rename):
    store, intent, root = fixture
    store.persist_intent(intent)
    store.persist_terminal(terminal(intent))
    name = 'offline-ledger.' + ('' if kind == 'reservation' else '00.') + kind + '.json'
    source = root / name
    alias = root / ('offline-ledger.99.' + kind + '.json')
    if rename:
        source.rename(alias)
    else:
        alias.write_bytes(source.read_bytes())
        alias.chmod(0o600)
    assert store.inspect_operation(intent['operation'])['unknown']
    assert store.classify_recovery(intent['operation'])['state'] == 'RECONCILIATION_REQUIRED'
    with pytest.raises(contract.Rejected):
        store.persist_intent(dict(intent, stage=adapter.STAGES[1]))


def test_real_durability_and_immutable_receipts(fixture, monkeypatch):
    store, intent, root = fixture
    original = os.fsync
    modes = []
    def observe(descriptor):
        modes.append(os.fstat(descriptor).st_mode)
        return original(descriptor)
    monkeypatch.setattr(os, 'fsync', observe)
    store.persist_intent(intent)
    assert store.load_pending(intent['operation']) == [intent]
    assert store.classify_recovery(intent['operation'])['state'] == 'RECONCILIATION_REQUIRED'
    receipt = terminal(intent)
    store.persist_terminal(receipt)
    original_bytes = {path.name: path.read_bytes() for path in root.glob('*.json')}
    assert ledger.DurableLedger(root).inspect_operation(intent['operation'])['terminals'] == [receipt]
    assert store.classify_recovery(intent['operation']) == dict(state='READBACK_ONLY', automatic_replay=False, destructive_cleanup=False)
    for action in (lambda: store.persist_intent(intent), lambda: store.persist_terminal(receipt),
                   lambda: store.reserve_operation_id(intent['operation'], '1' * 64, '2' * 64)):
        with pytest.raises((contract.Rejected, FileExistsError)):
            action()
    assert original_bytes == {path.name: path.read_bytes() for path in root.glob('*.json')}
    assert any(stat.S_ISDIR(mode) for mode in modes) and any(stat.S_ISREG(mode) for mode in modes)


@pytest.mark.parametrize('kind', ['root_mode', 'symlink_root', 'symlink_receipt', 'receipt_mode', 'hardlink',
    'foreign_plan', 'foreign_admission', 'foreign_operation', 'foreign_stage', 'corrupt', 'pending', 'false_readback'])
def test_ledger_fail_closed(fixture, kind, tmp_path):
    store, intent, root = fixture
    if kind == 'root_mode':
        root.chmod(0o755)
        with pytest.raises(contract.Rejected): store.persist_intent(intent)
        return
    if kind == 'symlink_root':
        linked = root / 'link'
        linked.symlink_to(root, target_is_directory=True)
        with pytest.raises(OSError): ledger.DurableLedger(linked).inspect_operation(intent['operation'])
        return
    if kind in ('foreign_plan', 'foreign_admission', 'foreign_operation', 'foreign_stage'):
        field = dict(foreign_plan='plan_sha256', foreign_admission='admission_sha256',
                     foreign_operation='operation', foreign_stage='stage')[kind]
        intent[field] = 'foreign'
        with pytest.raises(contract.Rejected): store.persist_intent(intent)
        return
    store.persist_intent(intent)
    path = root / (intent['operation'] + '.00.intent.json')
    if kind == 'symlink_receipt':
        other = root / 'original'
        path.rename(other)
        path.symlink_to(other)
    elif kind == 'receipt_mode': path.chmod(0o644)
    elif kind == 'hardlink': os.link(path, root / 'hardlink')
    elif kind == 'corrupt': path.write_bytes(b'{')
    elif kind == 'pending': (root / (intent['operation'] + '.00.terminal.json.pending')).write_bytes(b'')
    elif kind == 'false_readback':
        receipt = terminal(intent)
        receipt['independent_readback'] = False
        with pytest.raises(contract.Rejected): store.persist_terminal(receipt)
    assert store.classify_recovery(intent['operation'])['state'] == 'RECONCILIATION_REQUIRED'
    with pytest.raises(contract.Rejected): store.persist_intent(intent)


@pytest.mark.parametrize('outcome', ['UNKNOWN', 'PARTIAL', 'NOT_APPLIED'])
def test_unknown_no_replay(fixture, outcome):
    store, intent, root = fixture
    store.persist_intent(intent)
    store.persist_terminal(terminal(intent, outcome))
    next_intent = dict(intent, stage=adapter.STAGES[1])
    with pytest.raises(contract.Rejected): store.persist_intent(next_intent)
    assert not store.classify_recovery(intent['operation'])['automatic_replay']


def test_fsync_failure_remains_unknown(fixture, monkeypatch):
    store, intent, root = fixture
    def fail(descriptor):
        raise OSError('injected fsync interruption')
    monkeypatch.setattr(os, 'fsync', fail)
    with pytest.raises(ledger.LedgerUncertain): store.persist_intent(intent)
    assert store.classify_recovery(intent['operation'])['state'] == 'RECONCILIATION_REQUIRED'


def test_process_exit_and_independent_writers(tmp_path):
    tmp_path.chmod(0o700)
    code = '''import os, socket, sys
from scripts.owner_week_durable_ledger import DurableLedger
def forbidden(*args, **kwargs): raise AssertionError('external effect')
socket.socket = socket.create_connection = os.system = forbidden
store = DurableLedger(sys.argv[1])
store.reserve_operation_id('process-test', '1'*64, '2'*64)
store.persist_intent(dict(operation='process-test', plan_sha256='1'*64, admission_sha256='2'*64,
                         stage='VALIDATE_PREDECESSOR', sequence=1))
os._exit(37)
'''
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    environment.pop('SSH_AUTH_SOCK', None)
    command = [sys.executable, '-c', code, str(tmp_path)]
    processes = [subprocess.Popen(command, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                 for _ in range(2)]
    codes = sorted(process.wait(timeout=15) for process in processes)
    assert codes == [1, 37]
    store = ledger.DurableLedger(tmp_path)
    assert len(store.load_pending('process-test')) == 1
    assert store.classify_recovery('process-test')['state'] == 'RECONCILIATION_REQUIRED'


def test_all_stages_persist_in_order(fixture):
    store, prototype, root = fixture
    for index, stage in enumerate(adapter.STAGES):
        intent = dict(prototype, stage=stage, sequence=index + 1)
        store.persist_intent(intent)
        store.persist_terminal(terminal(intent))
    assert len(store.inspect_operation(prototype['operation'])['terminals']) == 14
    assert store.load_pending(prototype['operation']) == []
