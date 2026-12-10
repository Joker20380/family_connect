import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys

import pytest

MAINTENANCE = Path(__file__).resolve().parents[1] / 'deploy/friends/restricted/maintenance'
sys.path.insert(0, str(MAINTENANCE))
import completed_history as history
from credential_renewal import Rejected, atomic, canonical, digest


def completion(state, number, result='CLEANED'):
    operation = 'completed-fixture-' + str(number).zfill(16)
    archive = state/'archive'/operation
    archive.mkdir(parents=True, mode=0o700)
    manifest = {'plan.json': digest(canonical(dict(operation_id=operation)))}
    atomic(archive/'plan.json', canonical(dict(operation_id=operation)))
    atomic(archive/'archive-manifest.json', canonical(manifest))
    value = dict(result=result, timestamp=number, manifest_sha256=digest(canonical(manifest)))
    path = state/'completed.json'
    hot = json.loads(path.read_bytes()) if path.exists() else {}
    hot[operation] = value
    atomic(path, canonical(hot))
    return operation, value


def test_native_index_passes_old_4096_limit_with_bounded_hot_records(tmp_path):
    first = None
    for number in range(4100):
        current = completion(tmp_path, number)
        if first is None:
            first = current
        hot = history.compact(tmp_path)
        assert len(hot) <= history.HOT_LIMIT
    assert history.lookup(tmp_path, first[0]) == first[1]
    assert history.verify(tmp_path)['operations'] == 4100 - history.HOT_LIMIT
    assert (tmp_path/'archive'/first[0]/'plan.json').exists()


def test_unknown_fenced_rollback_and_live_owner_never_compacted(tmp_path, monkeypatch):
    monkeypatch.setattr(history, 'HOT_LIMIT', 1)
    protected = [completion(tmp_path, 1, 'UNKNOWN'), completion(tmp_path, 2, 'CLEANED_FENCED_ROLLBACK'),
                 completion(tmp_path, 3)]
    atomic(tmp_path/'owner.json', canonical(dict(operation_id=protected[-1][0], state='CLEANING')))
    completion(tmp_path, 4)
    hot = history.compact(tmp_path)
    assert set(hot) == {item[0] for item in protected}
    for operation, value in protected:
        assert history.lookup(tmp_path, operation) == value


@pytest.mark.parametrize('point', ['transaction', 'checkpoint'])
def test_sigkill_curation_restores_exact_anti_replay_index(tmp_path, point):
    entries = [completion(tmp_path, number) for number in range(3)]
    script = r'''
import os,signal,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import completed_history as history
root=Path(sys.argv[2]); point=sys.argv[3]; history.HOT_LIMIT=1
def die(): os.kill(os.getpid(),signal.SIGKILL)
original=history.atomic
def atomic(path,raw):
    if point=='checkpoint' and path.name=='completed.json': die()
    return original(path,raw)
history.atomic=atomic
if point=='transaction':
    original_digest=history.digest
    def digest(raw):
        if b'"previous"' in raw: die()
        return original_digest(raw)
    history.digest=digest
history.compact(root)
'''
    result = subprocess.run([sys.executable, '-c', script, str(MAINTENANCE), str(tmp_path), point], timeout=30)
    assert result.returncode == -signal.SIGKILL
    assert len(json.loads((tmp_path/'completed.json').read_bytes())) == 3
    for operation, expected in entries:
        assert history.lookup(tmp_path, operation) == expected
    history.compact(tmp_path)
    for operation, expected in entries:
        assert history.lookup(tmp_path, operation) == expected
    history.verify(tmp_path)


def test_corrupt_archive_never_removed_from_hot_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(history, 'HOT_LIMIT', 1)
    operation, expected = completion(tmp_path, 1)
    completion(tmp_path, 2)
    atomic(tmp_path/'archive'/operation/'plan.json', b'corrupt')
    before = (tmp_path/'completed.json').read_bytes()
    with pytest.raises(Rejected, match='ARCHIVE_HASH_MISMATCH'):
        history.compact(tmp_path)
    assert (tmp_path/'completed.json').read_bytes() == before
    assert history.lookup(tmp_path, operation) == expected


@pytest.mark.parametrize('missing', [False, True])
def test_lost_database_is_not_an_empty_anti_replay_ledger(tmp_path, monkeypatch, missing):
    monkeypatch.setattr(history, 'HOT_LIMIT', 1)
    operation, unused = completion(tmp_path, 1)
    completion(tmp_path, 2)
    history.compact(tmp_path)
    path = tmp_path/'completion-history/completed.sqlite3'
    if missing:
        path.unlink()
    else:
        path.write_bytes(b'')
    with pytest.raises(Rejected, match='COMPLETION_HISTORY_MISSING'):
        history.lookup(tmp_path, operation)


def test_actual_native_renewals_keep_archived_replay_fence(tmp_path, monkeypatch):
    from test_multi_gateway_renewal import make_fleet
    monkeypatch.setattr(history, 'HOT_LIMIT', 1)
    fleet = make_fleet(tmp_path)
    operations = []
    for index in range(4):
        fleet.now += 12000
        operation = 'real-native-history-' + str(index).zfill(8)
        result = fleet.controller.run(operation, scheduled=True, approved_leaf_crl_schedule=True)
        assert result['result'] == 'COMMITTED'
        operations.append(operation)
    for node in fleet.nodes.values():
        assert history.verify(node.state)['operations'] >= 2
        for operation in operations:
            assert history.lookup(node.state, operation)['result'] == 'CLEANED'
            with pytest.raises(Rejected, match='OPERATION_REPLAY'):
                node.acquire(operation, node.inspect())
        assert not (node.state/'owner.json').exists()


def test_real_sqlite_full_leaves_hot_receipts_untouched(tmp_path, monkeypatch):
    monkeypatch.setattr(history, 'HOT_LIMIT', 0)
    for number in range(50):
        completion(tmp_path, number)
    with history.database(tmp_path, create=True):
        pass
    original = sqlite3.connect
    def limited(*args, **kwargs):
        connection = original(*args, **kwargs)
        pages = connection.execute('PRAGMA page_count').fetchone()[0]
        connection.execute('PRAGMA max_page_count=' + str(pages))
        return connection
    monkeypatch.setattr(history.sqlite3, 'connect', limited)
    before = (tmp_path/'completed.json').read_bytes()
    with pytest.raises(sqlite3.OperationalError, match='full'):
        history.compact(tmp_path)
    assert (tmp_path/'completed.json').read_bytes() == before
    assert history.verify(tmp_path)['operations'] == 0


def test_capture_guard_checks_native_archive_index_without_writing(tmp_path, monkeypatch):
    from control.capture_renewal import completion_index
    from control.capture_gate import GateError
    monkeypatch.setattr(history, 'HOT_LIMIT', 1)
    completion(tmp_path, 1)
    completion(tmp_path, 2)
    history.compact(tmp_path)
    root = tmp_path/'completion-history'
    before = {path.name: path.read_bytes() for path in root.iterdir()}
    assert completion_index(root)[1] == 1
    assert {path.name: path.read_bytes() for path in root.iterdir()} == before
    with history.database(tmp_path) as connection:
        connection.execute("UPDATE operations SET sha256='broken'")
    with pytest.raises(GateError, match='RENEWAL_COMPLETION_HISTORY_INTEGRITY'):
        completion_index(root)
