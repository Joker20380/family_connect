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


def test_sample_load_initializes_secure_history_before_cycle(monkeypatch, tmp_path):
    module = runner()
    (tmp_path / 'records').mkdir(mode=0o700)
    config = dict(root=str(tmp_path))
    receipt = dict(effect_id='c' * 64)
    cycle = tmp_path / 'records/publications/load/load-sample-history-integration'
    calls = []
    monkeypatch.setattr(module, 'invocation', lambda: 'history-integration')

    def sample_cycle(actual_config, actual_receipt, actual_cycle):
        calls.append((actual_config, actual_receipt, actual_cycle))
        assert actual_config is config and actual_receipt is receipt
        assert actual_cycle == cycle and actual_cycle.is_dir()
        history.directory(actual_cycle)
        assert actual_cycle.stat().st_mode & 0o777 == 0o700
        folder = tmp_path / 'records/history/load'
        assert folder.stat().st_mode & 0o777 == 0o700
        assert json.loads((folder / 'identity.json').read_bytes()) == dict(
            schema='fc-mesh-runtime-history-v1', effect_id=receipt['effect_id'], stream='load')
        database = folder / 'archive.sqlite3'
        assert database.stat().st_uid == 0 and database.stat().st_mode & 0o777 == 0o600
        with sqlite3.connect(database) as connection:
            assert connection.execute('SELECT effect,stream FROM checkpoint WHERE id=1').fetchone() == (
                receipt['effect_id'], 'load')

    monkeypatch.setattr(module, 'sample_load_cycle', sample_cycle)
    module.sample_load(config, receipt)
    assert calls == [(config, receipt, cycle)]


@pytest.mark.parametrize('unsafe_parent', ['owner', 'mode'])
def test_sample_load_rejects_unsafe_history_parent_before_cycle(monkeypatch, tmp_path, unsafe_parent):
    module = runner()
    parent = tmp_path / 'parent'
    root = parent / 'runtime'
    (root / 'records').mkdir(mode=0o700, parents=True)
    history.directory(root)
    if unsafe_parent == 'owner':
        os.chown(parent, 1000, 1000)
    else:
        parent.chmod(0o777)
    calls = []
    monkeypatch.setattr(module, 'invocation', lambda: 'history-integration')
    monkeypatch.setattr(module, 'sample_load_cycle', lambda *arguments: calls.append(arguments))
    with pytest.raises(ValueError, match='^HISTORY_DIRECTORY_OWNER$'):
        module.sample_load(dict(root=str(root)), dict(effect_id='c' * 64))
    assert calls == []
    assert not (root / 'records/publications/load/load-sample-history-integration').exists()
    assert not (root / 'records/history/load/archive.sqlite3').exists()


def record(root, number, result='NOOP'):
    cycle = root / 'records/cycles' / ('scheduled-0000000000-' + str(number).zfill(16))
    cycle.mkdir(parents=True, mode=0o700)
    intent = dict(effect_id='effect', operation_id=cycle.name)
    target.save(cycle / 'intent.json', intent)
    value = dict(result=result, history_settlement=dict(schema='fc-mesh-cycle-settlement-v1',
                 operation_id=cycle.name, cleaned={}, rpc_files={}))
    target.save(cycle / 'result.json', dict(intent_sha256=target.digest(target.read(cycle / 'intent.json')), value=value))
    return dict(path=cycle, files=list(cycle.iterdir()), settlement=value)


def load_record(root, number, *, current=True, padding=0):
    cycle = root / 'records/publications/load' / ('load-sample-' + str(number).zfill(16))
    cycle.mkdir(parents=True, mode=0o700)
    target.save(cycle / 'intent.json', dict(effect_id='effect', sample_id=cycle.name,
                process=dict(pid=os.getpid()), runtime_identity=dict(uid=0), business_replay=False))
    (cycle / 'stdout').write_bytes(os.urandom(padding))
    (cycle / 'stderr').write_bytes(b'')
    terminal = dict(result='LOAD_SAMPLE_COMPLETED', effect_id='effect', exit_code=0,
        intent_sha256=target.digest(target.read(cycle / 'intent.json')),
        stdout_sha256=target.digest(target.read(cycle / 'stdout')),
        stderr_sha256=target.digest(target.read(cycle / 'stderr')),
        value=dict(result='CURRENT' if current else 'UNAVAILABLE', current=current))
    target.save(cycle / 'result.json', terminal)
    return dict(path=cycle, files=list(cycle.iterdir()), settlement=terminal)


def test_load_rollovers_preserve_unknown_legacy_and_availability(tmp_path):
    ledger = history.History(tmp_path, 'load', 'effect')
    module = runner()
    folder = tmp_path / 'records/publications/load'
    unknown = folder / 'load-sample-unknown'
    unknown.mkdir(mode=0o700, parents=True)
    orphan = folder / 'load-sample-empty'
    orphan.mkdir(mode=0o700)
    target.save(unknown / 'intent.json', dict(effect_id='effect', sample_id=unknown.name))
    legacy = tmp_path / 'records/load-sample-historical.intent.json'
    target.save(legacy, dict(result='HISTORICAL_UNKNOWN'))
    protected = {path: path.read_bytes() for path in (unknown / 'intent.json', legacy)}
    observed = set()
    with ledger.database() as connection:
        for number in range(12):
            load_record(tmp_path, number, current=number % 2 == 0)
            records = [module.load_record(ledger, cycle) for cycle in sorted(folder.iterdir())]
            module.rotate_history(ledger, connection, folder, 5, records)
            assert len(list(folder.iterdir())) < 5
        assert ledger.checkpoint(connection)[0] >= 2
        for row in connection.execute('SELECT * FROM batches ORDER BY generation'):
            observed.update(record['settlement']['value']['result'] for record in ledger.unpack(row)['records'])
    assert observed == {'CURRENT', 'UNAVAILABLE'}
    assert all(path.read_bytes() == raw for path, raw in protected.items())
    assert orphan.is_dir() and not list(orphan.iterdir())


@pytest.mark.parametrize('change', ['effect', 'sample', 'intent_hash', 'stdout', 'stderr', 'exit', 'availability', 'extra'])
def test_load_archive_requires_complete_bound_child_result(tmp_path, change):
    ledger = history.History(tmp_path, 'load', 'effect')
    pending = load_record(tmp_path, 1)
    cycle = pending['path']
    terminal = json.loads(target.read(cycle / 'result.json'))
    if change == 'effect':
        terminal['effect_id'] = 'another-effect'
    elif change == 'intent_hash':
        terminal['intent_sha256'] = 'a' * 64
    elif change in ('stdout', 'stderr'):
        (cycle / change).write_bytes(b'changed-output')
    elif change == 'exit':
        terminal['exit_code'] = 1
    elif change == 'availability':
        terminal['value']['current'] = False
    elif change == 'extra':
        target.save(cycle / 'unresolved.json', dict(result='UNKNOWN'))
    else:
        intent = json.loads(target.read(cycle / 'intent.json'))
        intent['sample_id'] = 'another-sample'
        (cycle / 'intent.json').write_bytes(target.canonical(intent))
        terminal['intent_sha256'] = target.digest(target.read(cycle / 'intent.json'))
    (cycle / 'result.json').write_bytes(target.canonical(terminal))
    pending.update(files=list(cycle.iterdir()), settlement=terminal)
    before = {path: path.read_bytes() for path in pending['files']}
    with ledger.database() as connection:
        with pytest.raises(ValueError, match='HISTORY_LOAD'):
            ledger.archive(connection, [pending])
        assert ledger.checkpoint(connection)[0] == 0
    assert all(path.read_bytes() == raw for path, raw in before.items())


def test_load_sqlite_full_preserves_all_source_evidence(tmp_path):
    ledger = history.History(tmp_path, 'load', 'effect')
    pending = load_record(tmp_path, 1, padding=1024 * 1024)
    with ledger.database() as connection:
        pages = connection.execute('PRAGMA page_count').fetchone()[0]
        connection.execute('PRAGMA max_page_count=' + str(pages + 1))
        with pytest.raises(sqlite3.OperationalError, match='full'):
            ledger.archive(connection, [pending])
        assert ledger.checkpoint(connection)[0] == 0
    assert all(path.exists() for path in pending['files'])


def test_history_rotation_respects_byte_budget_not_just_record_count(tmp_path):
    ledger = history.History(tmp_path, 'load', 'effect')
    module = runner()
    records = [load_record(tmp_path, number, padding=1024 * 1024) for number in range(20)]
    folder = tmp_path / 'records/publications/load'
    with ledger.database() as connection:
        module.rotate_history(ledger, connection, folder, 20, records)
        assert ledger.checkpoint(connection)[0] == 1
        archived = ledger.unpack(connection.execute('SELECT * FROM batches').fetchone())['records']
        assert 1 < len(archived) < 19
        assert len(list(folder.iterdir())) == 20 - len(archived)
    assert ledger.verify()['result'] == 'ARCHIVES_VERIFIED'


def test_load_corrupt_archive_never_removes_active_evidence(tmp_path, monkeypatch):
    ledger = history.History(tmp_path, 'load', 'effect')
    pending = load_record(tmp_path, 1)
    with ledger.database() as connection:
        original = ledger.cleanup
        monkeypatch.setattr(ledger, 'cleanup', lambda *args: None)
        ledger.archive(connection, [pending])
        connection.execute("UPDATE batches SET payload=x'000102'")
        monkeypatch.setattr(ledger, 'cleanup', original)
        with pytest.raises(ValueError, match='ARCHIVE_INTEGRITY'):
            ledger.recover(connection)
    assert all(path.exists() for path in pending['files'])


def test_load_partial_terminal_is_retained_and_never_archived(tmp_path):
    ledger = history.History(tmp_path, 'load', 'effect')
    pending = load_record(tmp_path, 1)
    terminal = pending['path'] / 'result.json'
    terminal.write_bytes(b'{"result":')
    with pytest.raises(ValueError):
        runner().load_record(ledger, pending['path'])
    assert terminal.read_bytes() == b'{"result":'
    assert all(path.exists() for path in pending['files'])
    assert ledger.verify()['generation'] == 0


def test_load_accelerated_seven_days_and_beyond_original_limit(tmp_path):
    ledger = history.History(tmp_path, 'load', 'effect')
    module = runner()
    folder = tmp_path / 'records/publications/load'
    with ledger.database() as connection:
        for number in range(20161):
            load_record(tmp_path, number, current=number % 2 == 0)
            if number % 16 == 15:
                ledger.recover(connection)
                records = [module.load_record(ledger, cycle) for cycle in sorted(folder.iterdir())]
                module.rotate_history(ledger, connection, folder, 16, records)
                assert len(list(folder.iterdir())) < 16
        assert ledger.checkpoint(connection)[0] > 1200
    assert ledger.verify()['result'] == 'ARCHIVES_VERIFIED'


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


def test_periodic_process_provenance_rolls_over_with_its_settled_cycle(tmp_path, monkeypatch):
    module = runner()
    config = dict(root=str(tmp_path), max_cycles=3)
    receipt = dict(effect_id='effect', operation='transfer-test')
    (tmp_path / 'records').mkdir(mode=0o700)
    target.save(tmp_path / 'activation.json', dict(admission_sha256='a' * 64))
    historical = tmp_path / 'records/coordinator-start-historical.json'
    target.save(historical, dict(result='HISTORICAL_UNRESOLVED_NOT_ERASED'))
    historical_raw = target.read(historical)
    identity = dict(uid=0, gid=0, kind='unit-test-identity')
    monkeypatch.setattr(target, 'runtime_identity', lambda config: identity)
    monkeypatch.setattr(module, 'coordinate_cycle', lambda config, receipt, operation:
        dict(result='NOOP', history_settlement=dict(schema='fc-mesh-cycle-settlement-v1',
            operation_id=operation, cleaned={}, rpc_files={})))
    for unused in range(8):
        module.coordinate(config, receipt)
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    with ledger.database() as connection:
        assert ledger.checkpoint(connection)[0] >= 2
        for row in connection.execute('SELECT * FROM batches ORDER BY generation'):
            for record in ledger.unpack(row)['records']:
                intent = json.loads(history.base64.b64decode(record['files'][record['name'] + '/intent.json']['data']))
                assert intent['runtime_identity'] == identity and intent['business_replay'] is False
                assert intent['process']['pid'] == os.getpid()
    assert len(list((tmp_path / 'records/cycles').iterdir())) <= 3
    assert target.read(historical) == historical_raw
    assert list((tmp_path / 'records').glob('coordinator-start-*.json')) == [historical]


def committed_record(root, number):
    pending = record(root, number, 'COMMITTED')
    cycle = pending['path']
    request = dict(action='acquire', operation_id=cycle.name)
    request_pin = target.digest(target.canonical(request))
    intent = root / 'records' / ('rpc-' + request_pin + '-intent.json')
    terminal = root / 'records' / ('rpc-' + request_pin + '-result.json')
    target.save(intent, dict(request=request, request_sha256=request_pin, effect_id='effect'))
    target.save(terminal, dict(intent_sha256=target.digest(target.read(intent)), value=dict(result='ACQUIRED')))
    proof = pending['settlement']['history_settlement']
    proof['cleaned'] = {role: dict(result='CLEANED', operation_id=cycle.name) for role in ('RU', 'NL', 'NL2')}
    proof['rpc_files'] = {str(path): target.digest(target.read(path)) for path in (intent, terminal)}
    (cycle / 'result.json').write_bytes(target.canonical(dict(
        intent_sha256=target.digest(target.read(cycle / 'intent.json')), value=pending['settlement'])))
    return runner().cycle_record(root, cycle, 'effect')


def test_committed_rollovers_preserve_bound_rpc_bytes_and_fence_replay(tmp_path, monkeypatch):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    module = runner()
    calls = []
    monkeypatch.setattr(module, 'gated_dispatch', lambda *args: calls.append(args))
    with ledger.database() as connection:
        for number in range(3):
            pending = committed_record(tmp_path, number)
            before = {str(path.relative_to(tmp_path)): target.read(path) for path in pending['files']}
            ledger.archive(connection, [pending])
            stored = ledger.unpack(connection.execute('SELECT * FROM batches WHERE generation=?', (number + 1,)).fetchone())
            assert {name: history.base64.b64decode(item['data']) for name, item in stored['records'][0]['files'].items()} == before
            assert all(not path.exists() for path in pending['files'])
            with pytest.raises(ValueError, match='RETIRED_REPLAY'):
                module.execute_rpc(None, dict(action='acquire', operation_id=pending['path'].name), None,
                                   tmp_path, dict(effect_id='effect'))
    assert calls == []
    assert ledger.verify()['generation'] == 3


@pytest.mark.parametrize('change', ['operation', 'effect', 'hash', 'missing', 'unrelated'])
def test_rpc_archive_binding_refuses_without_removing_source(tmp_path, change):
    ledger = history.History(tmp_path, 'coordinator', 'effect')
    pending = committed_record(tmp_path, 1)
    proof = pending['settlement']['history_settlement']
    intent = next(path for path in pending['files'] if path.name.startswith('rpc-') and path.name.endswith('-intent.json'))
    if change in ('operation', 'effect'):
        value = json.loads(target.read(intent))
        if change == 'operation':
            value['request']['operation_id'] = 'another-operation'
        else:
            value['effect_id'] = 'another-effect'
        intent.write_bytes(target.canonical(value))
        proof['rpc_files'][str(intent)] = target.digest(target.read(intent))
    elif change == 'hash':
        proof['rpc_files'][str(intent)] = '0' * 64
    elif change == 'missing':
        pending['files'].remove(intent)
    else:
        unrelated = tmp_path / 'records/private-key'
        target.save(unrelated, dict(private=True))
        pending['files'].append(unrelated)
        proof['rpc_files'][str(unrelated)] = target.digest(target.read(unrelated))
    before = {path: target.read(path) for path in pending['files']}
    with ledger.database() as connection:
        with pytest.raises(ValueError, match='HISTORY_(RPC_BINDING|ARCHIVE_PATH)'):
            ledger.archive(connection, [pending])
        assert ledger.checkpoint(connection)[0] == 0
    assert {path: target.read(path) for path in pending['files']} == before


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
@pytest.mark.parametrize('with_rpc', [False, True, 'load'])
def test_sigkill_archive_restart_does_not_repeat_business(tmp_path, boundary, with_rpc):
    stream = 'load' if with_rpc == 'load' else 'coordinator'
    pending = load_record(tmp_path, 1) if stream == 'load' else committed_record(tmp_path, 1) if with_rpc else record(tmp_path, 1)
    script = r'''
import os,signal,sys
from pathlib import Path
from scripts import mesh_runtime_history as history
root=Path(sys.argv[1]);boundary=sys.argv[2];stream=sys.argv[3]
ledger=history.History(root,stream,'effect')
folder='records/publications/load' if stream=='load' else 'records/cycles'
cycle=next((root/folder).iterdir())
import importlib.util
spec=importlib.util.spec_from_file_location('history_runner','deploy/friends/mesh-successor/runner.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
record=runner.load_record(ledger,cycle) if stream=='load' else runner.cycle_record(root,cycle,'effect')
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
    process = subprocess.run([sys.executable, '-c', script, str(tmp_path), boundary, stream], cwd=ROOT, timeout=30)
    assert process.returncode == -signal.SIGKILL
    ledger = history.History(tmp_path, stream, 'effect')
    with ledger.database() as connection:
        generation, unused = ledger.recover(connection)
        if boundary == 'transaction':
            assert generation == 0
            assert all(path.exists() for path in pending['files'])
            ledger.archive(connection, [pending])
        else:
            assert generation == 1
    assert not pending['path'].exists()
    assert all(not path.exists() for path in pending['files'])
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
