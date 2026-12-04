import json
import os
from pathlib import Path
import sqlite3
import time

import pytest

from scripts import mesh_whole_state as transfer


@pytest.fixture
def prepared(tmp_path):
    if os.geteuid() != 0:
        pytest.skip('root ownership boundary: run the bounded root container selection')
    roots = {name: str(tmp_path / name) for name in ('access', 'restricted', 'journals', 'exports')}
    for path in roots.values():
        Path(path).mkdir(mode=0o700)
    tables = json.loads(transfer.CONTRACT.read_bytes())['observed_production_table_names']
    databases = {'access/access.db': tables}
    databases.update({'access/' + name: ['retained'] for name in ('notices.sqlite', 'diagnostics.sqlite', 'technical-metadata.sqlite')})
    for name, members in databases.items():
        label, relative = name.split('/', 1)
        path = Path(roots[label]) / relative
        with sqlite3.connect(path) as database:
            for table in members:
                database.execute('CREATE TABLE "' + table + '" (identity TEXT, floor INTEGER, revoked INTEGER, payload BLOB)')
                database.execute('INSERT INTO "' + table + '" VALUES (?,?,?,?)', ('synthetic-preserved', 27501, 1, b'\x00unchanged\xff'))
        path.chmod(0o600)
    pending = Path(roots['journals']) / 'http/pending'
    pending.mkdir(parents=True, mode=0o700)
    for index in range(7):
        path = pending / ('historical-' + str(index))
        path.write_bytes(b'opaque outcome UNKNOWN\n')
        path.chmod(0o600)
    for name in ('issuer.key', 'anchor.pub', 'floors.json'):
        path = Path(roots['restricted']) / name
        path.write_bytes(b'synthetic-not-production-key-material')
        path.chmod(0o600)
    (Path(roots['exports']) / 'current.json').write_text('{"synthetic":true}')
    plan = dict(schema='fc-mesh-whole-state-plan-v1', operation='synthetic-transfer-operation',
                old_owner='RU', new_owner='NL1', expires_at=int(time.time()) + 120,
                source_sha256=transfer.digest(Path(transfer.__file__).read_bytes()),
                retirement_sha256=transfer.digest(Path(transfer.__file__).with_name('mesh_http_retirement.py').read_bytes()),
                contract_sha256=transfer.digest(transfer.CONTRACT.read_bytes()), manifest_sha256='1' * 64,
                roots=roots, databases=databases, registry_tables=tables, proofs={}, database_schemas={},
                http_pending_relative='journals/http/pending')
    for name, members in databases.items():
        label, relative = name.split('/', 1)
        plan['database_schemas'][name] = transfer.database_readback(Path(roots[label]) / relative, members,
                                                                   transfer.Budget(plan['expires_at']))['schema_sha256']
    for role in ('http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'):
        proof = dict(schema='fc-mesh-retirement-closure-v1', operation=plan['operation'],
                     manifest_sha256=plan['manifest_sha256'], source_sha256='2' * 64,
                     activation_permitted=False, result='CLOSED', outstanding_workloads=[],
                     admission_fenced=True, boot_fenced=True, manual_fenced=True, fence_id='synthetic-fence',
                     effective_bindings_sha256='3' * 64, legacy_admission_closed=True, late_effects_closed=True)
        proof.update(participant={'cohort': 'RU', 'chat': 'NL1', 'http': 'RU'}.get(role, role),
                     expires_at=plan['expires_at'], observed_at=time.time())
        if role == 'http':
            pending = Path(roots['journals']) / 'http/pending'
            history = {entry.name: transfer.digest(entry.read_bytes()) for entry in pending.iterdir()}
            proof.update(schema='fc-mesh-http-retirement-proof-v1', result='LOCAL_RETIRED', history='PRESERVED_NOT_SETTLED',
                         source_sha256=transfer.digest(Path(transfer.__file__).with_name('mesh_http_proof.py').read_bytes()),
                         retirement_sha256=plan['retirement_sha256'], retirement_plan_sha256='5' * 64,
                         terminal_sha256='6' * 64, pending_inventory_sha256=transfer.digest(transfer.canonical(history) + b'\n'),
                         pending_count=len(history), gate=str(pending.parent),
                         unit='synthetic-http.service', archive_sha256=transfer.ARCHIVE_SHA256,
                         expires_at=plan['expires_at'], observed_at=time.time(),
                         whole_writer_cohort='NOT_ATTESTED', downstream_effects='NOT_ATTESTED')
        if role in transfer.RECEIVERS:
            proof.update(receiver_sha256=transfer.RECEIVERS[role][0], paid_archive_sha256=transfer.RECEIVERS[role][1],
                         actions=['register', 'prepare', 'reconcile'], paid_watch_preserved=True)
        if role == 'chat':
            proof['actions'] = ['chat-sync']
        path = tmp_path / (role + '-synthetic-proof.json')
        transfer.save(path, proof)
        plan['proofs'][role] = dict(path=str(path), sha256=transfer.digest(path.read_bytes()),
                                    source_sha256=proof['source_sha256'], schema=proof['schema'],
                                    fence_id=proof['fence_id'], effective_bindings_sha256=proof['effective_bindings_sha256'])
        if role == 'http':
            plan['proofs'][role].update(retirement_plan_sha256=proof['retirement_plan_sha256'], unit=proof['unit'])
    return plan, tmp_path / 'plan.json', tmp_path / 'captured'


def seal(plan, path):
    transfer.save(path, plan)
    return transfer.digest(path.read_bytes())


@pytest.mark.parametrize('fault', ['expired', 'future', 'foreign-participant', 'missing-deadline'])
def test_full_closure_must_share_deadline_and_participant(prepared, fault):
    plan, path, output = prepared
    binding = plan['proofs']['chat']
    proof_path = Path(binding['path'])
    proof = json.loads(proof_path.read_bytes())
    if fault == 'expired':
        proof['expires_at'] = int(time.time()) - 1
    elif fault == 'future':
        proof['observed_at'] = plan['expires_at'] + 1
    elif fault == 'foreign-participant':
        proof['participant'] = 'RU'
    else:
        del proof['expires_at']
    proof_path.write_bytes(transfer.canonical(proof))
    binding['sha256'] = transfer.digest(proof_path.read_bytes())
    with pytest.raises(ValueError, match='CLOSURE_LIFETIME_PARTICIPANT'):
        transfer.capture(path, seal(plan, path), output)
    assert not output.exists()


def test_complete_registry_related_stores_unknown_and_modes_preserved(prepared):
    plan, path, output = prepared
    pin = seal(plan, path)
    capture = transfer.capture(path, pin, output)
    result = transfer.verify(path, pin, output, capture)
    assert result['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE' and result['activation_permitted'] is False
    receipt = json.loads((output / 'capture.json').read_bytes())
    assert len(receipt['databases']) == 4
    assert len(plan['registry_tables']) == 27
    for name, record in receipt['payload'].items():
        source = output / 'payload' / name
        assert source.stat().st_uid == record['uid'] and source.stat().st_mode & 0o777 == record['mode']
        if name.startswith('journals/http/pending/historical-'):
            assert source.read_bytes() == b'opaque outcome UNKNOWN\n'
    assert len(list((output / 'payload/journals/http/pending').iterdir())) == 7
    with pytest.raises(ValueError, match='CREATE_ONLY_CAPTURE'):
        transfer.capture(path, pin, output)


@pytest.mark.parametrize('change', ['operation', 'source', 'schema', 'late-register', 'pending-work',
                                   'manual', 'boot', 'paid-watch', 'wrong-ru-source', 'chat', 'local-only'])
def test_missing_or_wrong_closure_cannot_start_snapshot(prepared, change):
    plan, path, output = prepared
    role = 'chat' if change == 'chat' else 'RU'
    record = plan['proofs'][role]
    proof_path = Path(record['path'])
    proof = json.loads(proof_path.read_bytes())
    if change == 'operation': proof['operation'] = 'another-operation'
    elif change == 'source': proof['source_sha256'] = '4' * 64
    elif change == 'schema': proof['schema'] = 'unrecognized-proof-v1'
    elif change == 'late-register': proof['late_effects_closed'] = False
    elif change == 'pending-work': proof['outstanding_workloads'] = ['accepted-register-waiting-stdin']
    elif change == 'manual': proof['manual_fenced'] = False
    elif change == 'boot': proof['boot_fenced'] = False
    elif change == 'paid-watch': proof['paid_watch_preserved'] = False
    elif change == 'wrong-ru-source': proof['receiver_sha256'] = transfer.RECEIVERS['NL1'][0]
    elif change == 'chat': proof['actions'] = []
    elif change == 'local-only': plan['proofs'] = {'http': plan['proofs']['http']}
    proof_path.write_bytes(transfer.canonical(proof))
    record['sha256'] = transfer.digest(proof_path.read_bytes())
    pin = seal(plan, path)
    with pytest.raises(ValueError):
        transfer.capture(path, pin, output)
    assert not output.exists()


@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2', 'chat', 'cohort'])
@pytest.mark.parametrize('schema,result,source', [
    ('fc-mesh-legacy-local-retirement-v1', 'RETIRING', 'scripts/mesh_receiver_retirement.py'),
    ('fc-mesh-systemd-jobs-v1', 'OBSERVED_JOBS_DRAINED', 'scripts/mesh_receiver_jobs.py'),
    ('fc-mesh-ssh-local-retirement-v1', 'SESSIONS_QUIESCENT', 'scripts/mesh_ssh_retirement.py'),
    ('fc-mesh-receiver-admission-v1', 'ADMISSION_CLOSED', 'control/capture_receiver.py'),
    ('fc-mesh-mailbox-ssh-local-retirement-v1', 'SESSIONS_QUIESCENT', 'scripts/mesh_ssh_retirement.py'),
    ('fc-mesh-static-close-v1', 'STATIC_ADMISSION_CLOSED', 'scripts/mesh_static_close.py'),
])
def test_partial_runtime_receipts_never_authorize_whole_capture(prepared, role, schema, result, source):
    plan, path, output = prepared
    pending = Path(plan['roots']['journals']) / 'http/pending'
    history = {member.name: member.read_bytes() for member in pending.iterdir()}
    record = plan['proofs'][role]
    proof_path = Path(record['path'])
    source_path = Path(__file__).parents[1] / source
    proof = dict(schema=schema, result=result, operation=plan['operation'],
                 manifest_sha256=plan['manifest_sha256'], source_sha256=transfer.digest(source_path.read_bytes()),
                 activation_permitted=False, local_workloads='QUIESCENT', historical_outcomes='PRESERVED_UNKNOWN')
    proof_path.write_bytes(transfer.canonical(proof))
    record.update(sha256=transfer.digest(proof_path.read_bytes()), source_sha256=proof['source_sha256'], schema=schema)
    with pytest.raises(ValueError, match='RETIREMENT_CLOSURE_REQUIRED'):
        transfer.capture(path, seal(plan, path), output)
    assert not output.exists()
    assert {member.name: member.read_bytes() for member in pending.iterdir()} == history


def test_capture_response_loss_reconciles_without_copy_or_effect_replay(prepared, monkeypatch):
    plan,path,output=prepared
    pin=seal(plan,path)
    original=transfer.capture
    calls=[]
    def lose_response(*args):
        calls.append(args)
        original(*args)
        raise RuntimeError('lost capture response')
    monkeypatch.setattr(transfer,'capture',lose_response)
    with pytest.raises(RuntimeError,match='lost capture response'):
        transfer.continue_capture(path,pin,output)
    before={member:member.read_bytes() for member in output.rglob('*') if member.is_file()}
    result=transfer.continue_capture(path,pin,output)
    assert len(calls)==1 and result['result']=='WHOLE_STATE_VERIFIED_INACTIVE'
    assert result['activation_permitted'] is False and result['repeated_capture'] is False
    assert result['current_old_owner_fence']=='LIVE_READBACK_REQUIRED_BEFORE_ADMISSION'
    assert before=={member:member.read_bytes() for member in output.rglob('*') if member.is_file()}


@pytest.mark.parametrize('intent', [False, True])
def test_partial_capture_never_restarts_copy_or_discards_history(prepared,monkeypatch,intent):
    plan,path,output=prepared
    pin=seal(plan,path)
    output.mkdir()
    (output/'partial-evidence').write_bytes(b'unknown partial copy')
    if intent:
        transfer.save(output/'intent.json',dict(schema='fc-mesh-whole-state-intent-v1',operation=plan['operation'],
            plan_sha256=pin,source_inventory={},proofs=transfer.proofs_read(plan,transfer.Budget(plan['expires_at']))))
    before={member:member.read_bytes() for member in output.iterdir()}
    monkeypatch.setattr(transfer,'capture',lambda *args:pytest.fail('must not restart copying'))
    result=transfer.reconcile(path,pin,output)
    assert result['result']==('PARTIAL_CAPTURE_RETAINED' if intent else 'PARTIAL_UNBOUND_CAPTURE_RETAINED')
    with pytest.raises(ValueError,match=result['result']):transfer.continue_capture(path,pin,output)
    assert before=={member:member.read_bytes() for member in output.iterdir()}


def test_reconcile_late_result_is_not_terminal_acceptance(prepared,monkeypatch):
    plan,path,output=prepared
    pin=seal(plan,path)
    transfer.capture(path,pin,output)
    original=transfer.verify
    def late(*args):
        result=original(*args)
        monkeypatch.setattr(transfer.time,'time',lambda:plan['expires_at']+1)
        return result
    monkeypatch.setattr(transfer,'verify',late)
    with pytest.raises(ValueError,match='RETIREMENT_DEADLINE_EXCEEDED'):
        transfer.reconcile(path,pin,output)


@pytest.mark.parametrize('change', ['payload', 'database', 'mode', 'unknown', 'proof', 'extra-payload', 'extra-proof'])
def test_independent_verification_refuses_changed_delivery(prepared, change):
    plan, path, output = prepared
    pin = seal(plan, path)
    capture = transfer.capture(path, pin, output)
    if change == 'payload': (output / 'payload/restricted/issuer.key').write_bytes(b'changed')
    elif change == 'database':
        with sqlite3.connect(output / 'payload/access/access.db') as database:
            database.execute('UPDATE devices SET floor=1')
    elif change == 'mode': (output / 'payload/restricted/issuer.key').chmod(0o644)
    elif change == 'unknown': (output / 'payload/journals/http/pending/historical-0').unlink()
    elif change == 'proof': (output / 'proofs/RU.json').write_bytes(b'{}')
    elif change == 'extra-payload': (output / 'payload/unbound').write_bytes(b'unbound')
    elif change == 'extra-proof': (output / 'proofs/unbound.json').write_bytes(b'{}')
    with pytest.raises(ValueError):
        transfer.verify(path, pin, output, capture)


def test_late_receiver_write_during_snapshot_refuses_without_activation(prepared, monkeypatch):
    plan, path, output = prepared
    pin = seal(plan, path)
    original = transfer.database_readback
    def readback(database, tables, budget):
        result = original(database, tables, budget)
        if output in database.parents:
            (Path(plan['roots']['journals']) / 'late-remote-effect').write_bytes(b'unknown')
        return result
    monkeypatch.setattr(transfer, 'database_readback', readback)
    with pytest.raises(ValueError, match='STATE_CHANGED_DURING_CAPTURE'):
        transfer.capture(path, pin, output)
    assert (output / 'intent.json').exists() and not (output / 'capture.json').exists()


def test_controller_loss_retains_partial_capture_without_acceptance(prepared, monkeypatch):
    plan, path, output = prepared
    pin = seal(plan, path)
    original = transfer.save
    def save(target, value):
        if target.name == 'capture.json':
            raise RuntimeError('controller lost before capture commit')
        original(target, value)
    monkeypatch.setattr(transfer, 'save', save)
    with pytest.raises(RuntimeError):
        transfer.capture(path, pin, output)
    assert (output / 'intent.json').exists() and not (output / 'capture.json').exists()
    assert len(list((output / 'payload/journals/http/pending').iterdir())) == 7


def test_registry_projection_is_not_complete_state(prepared):
    plan, path, output = prepared
    plan['registry_tables'] = plan['registry_tables'][:5]
    plan['databases']['access/access.db'] = plan['registry_tables']
    pin = seal(plan, path)
    with pytest.raises(ValueError, match='FULL_27_TABLE_REGISTRY_REQUIRED'):
        transfer.capture(path, pin, output)
    assert not output.exists()


def test_committed_wal_rows_are_included_in_complete_database(prepared):
    plan, path, output = prepared
    database_path = Path(plan['roots']['access']) / 'access.db'
    with sqlite3.connect(database_path) as database:
        assert database.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
        database.execute('INSERT INTO devices VALUES (?,?,?,?)', ('synthetic-wal-row', 27502, 0, b'preserved expiry'))
        database.commit()
        for suffix in ('-wal', '-shm'):
            database_path.with_name(database_path.name + suffix).chmod(0o600)
        pin = seal(plan, path)
        capture = transfer.capture(path, pin, output)
        assert transfer.verify(path, pin, output, capture)['activation_permitted'] is False
        with sqlite3.connect(output / 'payload/access/access.db') as copied:
            assert copied.execute('SELECT floor,payload FROM devices WHERE identity=?', ('synthetic-wal-row',)).fetchone() == (27502, b'preserved expiry')


def test_unclassified_sqlite_store_cannot_be_silently_copied(prepared):
    plan, path, output = prepared
    with sqlite3.connect(Path(plan['roots']['access']) / 'unclassified.db') as database:
        database.execute('CREATE TABLE extra(value TEXT)')
    pin = seal(plan, path)
    with pytest.raises(ValueError, match='DATABASE_MAPPING'):
        transfer.capture(path, pin, output)
    assert not output.exists()


def test_changed_schema_with_same_table_names_refuses(prepared):
    plan, path, output = prepared
    with sqlite3.connect(Path(plan['roots']['access']) / 'access.db') as database:
        database.execute('ALTER TABLE devices ADD COLUMN changed TEXT')
    pin = seal(plan, path)
    with pytest.raises(ValueError, match='SOURCE_DATABASE_SCHEMA_CHANGED'):
        transfer.capture(path, pin, output)
    assert not (output / 'capture.json').exists()


def test_changed_retirement_dependency_refuses_before_capture(prepared):
    plan, path, output = prepared
    plan['retirement_sha256'] = '0' * 64
    pin = seal(plan, path)
    with pytest.raises(ValueError, match='TRANSFER_SOURCE_CONTRACT_PIN'):
        transfer.capture(path, pin, output)
    assert not output.exists()


@pytest.mark.parametrize('field,value', [('source_sha256', '0' * 64), ('retirement_sha256', '0' * 64),
                                      ('retirement_plan_sha256', '0' * 64), ('unit', 'foreign.service'),
                                      ('archive_sha256', '0' * 64), ('expires_at', 1),
                                      ('whole_writer_cohort', 'CLOSED')])
def test_http_proof_requires_bound_readback_not_declarative_result(prepared, field, value):
    plan, path, output = prepared
    binding = plan['proofs']['http']
    proof_path = Path(binding['path'])
    proof = json.loads(proof_path.read_bytes())
    proof[field] = value
    proof_path.write_bytes(transfer.canonical(proof))
    binding['sha256'] = transfer.digest(proof_path.read_bytes())
    pin = seal(plan, path)
    with pytest.raises(ValueError):
        transfer.capture(path, pin, output)
    assert not output.exists()


@pytest.mark.parametrize('change', ['missing', 'changed', 'added', 'wrong-root'])
def test_snapshot_must_preserve_exact_retired_http_history(prepared, change):
    plan, path, output = prepared
    pending = Path(plan['roots']['journals']) / 'http/pending'
    if change == 'missing':
        (pending / 'historical-0').unlink()
    elif change == 'changed':
        (pending / 'historical-0').write_bytes(b'different unknown')
    elif change == 'added':
        (pending / 'late-unbound').write_bytes(b'unknown')
    else:
        plan['http_pending_relative'] = 'journals/another/pending'
    pin = seal(plan, path)
    with pytest.raises(ValueError, match='HTTP_HISTORY|HTTP_PENDING'):
        transfer.capture(path, pin, output)
    assert not output.exists()
