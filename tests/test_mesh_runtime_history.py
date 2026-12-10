import importlib.util
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import zlib

import pytest

from scripts import mesh_runtime_history as history
from scripts import mesh_normal_target as target


pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='actual root-owned runtime state required')
ROOT = Path(__file__).resolve().parents[1]


def runner():
    specification = importlib.util.spec_from_file_location('history_runner', ROOT / 'deploy/friends/mesh-successor/runner.py')
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def record(root, number, result='NOOP'):
    cycle = root / 'records/cycles' / ('scheduled-0000000000-' + str(number).zfill(16))
    cycle.mkdir(parents=True, mode=0o700)
    intent = dict(effect_id='effect', operation_id=cycle.name)
    target.save(cycle / 'intent.json', intent)
    value = dict(result=result, history_settlement=dict(schema='fc-mesh-cycle-settlement-v1',
                 operation_id=cycle.name, cleaned={}, rpc_files={}))
    target.save(cycle / 'result.json', dict(intent_sha256=target.digest(target.read(cycle / 'intent.json')), value=value))
    return dict(path=cycle, files=list(cycle.iterdir()), settlement=value)


def test_existing_history_gains_partial_recovery_index_without_reset(tmp_path):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = record(tmp_path, 1)
    with ledger.database() as connection:
        ledger.archive(connection, [pending])
        before = connection.execute('SELECT * FROM batches').fetchall()
        checkpoint = connection.execute('SELECT * FROM checkpoint').fetchall()
        retired = connection.execute('SELECT * FROM retired').fetchall()
        connection.execute('DROP INDEX batches_pending')
    with ledger.database() as connection:
        plan = connection.execute('EXPLAIN QUERY PLAN SELECT * FROM batches INDEXED BY batches_pending '
                                  'WHERE cleaned=0 ORDER BY generation').fetchall()
        assert all('USING INDEX batches_pending' in row[3] for row in plan)
        assert connection.execute('SELECT * FROM batches').fetchall() == before
        assert connection.execute('SELECT * FROM checkpoint').fetchall() == checkpoint
        assert connection.execute('SELECT * FROM retired').fetchall() == retired
        with pytest.raises(ValueError, match='RETIRED_REPLAY'):
            ledger.assert_active(connection, [pending['path']])


def test_two_rollovers_keep_active_bounded_and_reject_retired_replay(tmp_path):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    module = runner()
    folder = tmp_path / 'records/cycles'
    with ledger.database() as connection:
        for number in range(13):
            record(tmp_path, number)
            entries = sorted(folder.iterdir())
            records = [module.cycle_record(tmp_path, cycle, 'effect') for cycle in entries]
            module.rotate_history(ledger, connection, folder, 4, records)
            assert len(list(folder.iterdir())) < 4
        assert ledger.checkpoint(connection)[0] >= 2
        replay = record(tmp_path, 0)
        with pytest.raises(ValueError, match='RETIRED_REPLAY'):
            ledger.assert_active(connection, [replay['path']])
    assert ledger.verify()['result'] == 'ARCHIVES_VERIFIED'


@pytest.mark.parametrize('result', ['UNKNOWN', 'ABORTED', 'CLEANUP_REQUIRED', 'COMMITTED'])
def test_unsettled_or_unproven_commit_never_archived(tmp_path, result):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = record(tmp_path, 1, result)
    before = {path.name: path.read_bytes() for path in pending['files']}
    with ledger.database() as connection:
        with pytest.raises(ValueError, match='UNSETTLED'):
            ledger.archive(connection, [pending])
    assert {path.name: path.read_bytes() for path in pending['files']} == before
    assert ledger.verify()['generation'] == 0


def test_unknown_cycle_blocks_rotation_and_is_unchanged(tmp_path):
    module = runner()
    pending = record(tmp_path, 1)
    (pending['path'] / 'result.json').unlink()
    before = (pending['path'] / 'intent.json').read_bytes()
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        module.cycle_record(tmp_path, pending['path'], 'effect')
    assert (pending['path'] / 'intent.json').read_bytes() == before


@pytest.mark.parametrize('boundary', ['transaction', 'committed', 'unlink', 'cleaned'])
def test_sigkill_archive_restart_does_not_repeat_business(tmp_path, boundary):
    pending = record(tmp_path, 1)
    script = r'''
import os,signal,sys
from pathlib import Path
from scripts import mesh_runtime_history as history
root=Path(sys.argv[1]);boundary=sys.argv[2]
ledger=history.History(root,'coordinator','effect')
cycle=next((root/'records/cycles').iterdir())
import json
record=dict(path=cycle,files=list(cycle.iterdir()),settlement=json.loads((cycle/'result.json').read_bytes())['value'])
def die(): os.kill(os.getpid(),signal.SIGKILL)
original=ledger.cleanup
def cleanup(connection,row):
    if boundary=='committed': die()
    if boundary=='unlink':
        path=cycle/'intent.json';path.unlink();history.sync_directory(cycle);die()
    original(connection,row)
    if boundary=='cleaned': die()
ledger.cleanup=cleanup
with ledger.database() as connection:
    if boundary=='transaction':
        connection.set_trace_callback(lambda statement: die() if statement.startswith('UPDATE checkpoint SET generation') else None)
    ledger.archive(connection,[record])
'''
    process = subprocess.run([sys.executable, '-c', script, str(tmp_path), boundary], cwd=ROOT, timeout=30)
    assert process.returncode == -signal.SIGKILL
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    with ledger.database() as connection:
        generation, unused = ledger.recover(connection)
        if boundary == 'transaction':
            assert generation == 0
            assert all(path.exists() for path in pending['files'])
            ledger.archive(connection, [pending])
        else:
            assert generation == 1
    assert not pending['path'].exists()
    assert ledger.verify()['generation'] == 1


def test_archive_corruption_fails_closed_before_source_cleanup(tmp_path, monkeypatch):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = record(tmp_path, 1)
    with ledger.database() as connection:
        original = ledger.cleanup
        monkeypatch.setattr(ledger, 'cleanup', lambda *args: None)
        ledger.archive(connection, [pending])
        connection.execute("UPDATE batches SET payload=x'000102'")
        monkeypatch.setattr(ledger, 'cleanup', original)
        with pytest.raises(ValueError, match='ARCHIVE_INTEGRITY'):
            ledger.recover(connection)
    assert all(path.exists() for path in pending['files'])


def test_disk_full_transaction_preserves_source_and_checkpoint(tmp_path):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = record(tmp_path, 1)
    large = pending['path'] / 'output'
    large.write_bytes(os.urandom(1024 * 1024))
    pending['files'].append(large)
    with ledger.database() as connection:
        pages = connection.execute('PRAGMA page_count').fetchone()[0]
        connection.execute('PRAGMA max_page_count=' + str(pages + 1))
        with pytest.raises(sqlite3.OperationalError, match='full'):
            ledger.archive(connection, [pending])
        assert ledger.checkpoint(connection)[0] == 0
    assert all(path.exists() for path in pending['files'])
    assert ledger.verify()['generation'] == 0


@pytest.mark.parametrize('bad_name', ('/absolute', '../escape', 'records/./bad',
                                    'records//bad', 'records/cycles/../bad', 'records/history/rpc/other'))
def test_archived_file_names_cannot_escape_their_record(tmp_path, monkeypatch, bad_name):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = record(tmp_path, 1)
    monkeypatch.setattr(ledger, 'cleanup', lambda *args: None)
    with ledger.database() as connection:
        ledger.archive(connection, [pending])
        row = list(connection.execute('SELECT * FROM batches').fetchone())
        value = json.loads(zlib.decompress(row[4]))
        files = value['records'][0]['files']
        files[bad_name] = files.pop(next(iter(files)))
        row[4] = zlib.compress(history.canonical(value))
        row[2] = history.digest(row[4])
        row[3] = history.digest(history.canonical(dict(generation=row[0], previous=row[1],
            checksum=row[2], effect_id='effect', stream='coordinator')))
        with pytest.raises(ValueError, match='HISTORY_ARCHIVE_PATH'):
            ledger.unpack(row)
    assert all(path.exists() for path in pending['files'])


def test_archive_recovery_never_follows_a_replaced_record_symlink(tmp_path, monkeypatch):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = record(tmp_path, 1)
    original = ledger.cleanup
    monkeypatch.setattr(ledger, 'cleanup', lambda *args: None)
    with ledger.database() as connection:
        ledger.archive(connection, [pending])
        destination = tmp_path/'preserved'
        pending['path'].rename(destination)
        before = {path.name: path.read_bytes() for path in destination.iterdir()}
        pending['path'].symlink_to(destination, target_is_directory=True)
        monkeypatch.setattr(ledger, 'cleanup', original)
        with pytest.raises(ValueError, match='HISTORY_PATH'):
            ledger.recover(connection)
        assert connection.execute('SELECT cleaned FROM batches').fetchone() == (0,)
    assert {path.name: path.read_bytes() for path in destination.iterdir()} == before


def test_source_changed_after_checkpoint_never_deleted(tmp_path, monkeypatch):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = record(tmp_path, 1)
    original = ledger.cleanup
    with ledger.database() as connection:
        monkeypatch.setattr(ledger, 'cleanup', lambda *args: None)
        ledger.archive(connection, [pending])
        changed = pending['path'] / 'intent.json'
        changed.write_bytes(b'changed')
        monkeypatch.setattr(ledger, 'cleanup', original)
        with pytest.raises(ValueError, match='SOURCE_CHANGED'):
            ledger.recover(connection)
    assert changed.read_bytes() == b'changed'


def test_admission_cannot_be_substituted(tmp_path):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    with ledger.database():
        pass
    changed = history.History(tmp_path, 'coordinator', 'other')
    with pytest.raises(ValueError, match='ADMISSION_CHANGED'):
        with changed.database():
            pass


@pytest.mark.parametrize('missing', [False, True])
def test_missing_or_truncated_archive_database_cannot_reinitialize(tmp_path, missing):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    with ledger.database() as connection:
        ledger.archive(connection, [record(tmp_path, 1)])
    if missing:
        ledger.path.unlink()
    else:
        ledger.path.write_bytes(b'')
    with pytest.raises(ValueError, match='DATABASE_MISSING'):
        with ledger.database():
            pass


def test_accelerated_seven_days_and_beyond_original_limit(tmp_path):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    module = runner()
    folder = tmp_path / 'records/cycles'
    with ledger.database() as connection:
        for number in range(10081):
            record(tmp_path, number)
            if number % 16 == 15:
                ledger.recover(connection)
                entries = sorted(folder.iterdir())
                records = [module.cycle_record(tmp_path, cycle, 'effect') for cycle in entries]
                module.rotate_history(ledger, connection, folder, 16, records)
                assert len(list(folder.iterdir())) < 16
        assert ledger.checkpoint(connection)[0] > 600
    assert ledger.verify()['result'] == 'ARCHIVES_VERIFIED'
