from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import time

import pytest

from scripts import mesh_whole_state as transfer
from scripts import mesh_state_projection as projection
from scripts import mesh_target_apply as target_apply


@pytest.mark.parametrize('invalid_schema', [False, True])
def test_database_readback_closes_connection_without_garbage_collection(tmp_path, monkeypatch, invalid_schema):
    path = tmp_path / 'readback.db'
    with closing(sqlite3.connect(path)) as database, database:
        database.execute('CREATE TABLE retained(value TEXT)')
    original_connect = sqlite3.connect
    connections = []

    def connect(*arguments, **keywords):
        database = original_connect(*arguments, **keywords)
        connections.append(database)
        return database

    monkeypatch.setattr(transfer.sqlite3, 'connect', connect)
    budget = transfer.Budget(time.time() + 30)
    if invalid_schema:
        with pytest.raises(ValueError, match='SQLITE_COMPLETE_SCHEMA'):
            transfer.database_readback(path, ['missing'], budget)
    else:
        for iteration in range(150):
            assert transfer.database_readback(path, ['retained'], budget)['logical_sha256']
    assert connections
    for database in connections:
        with pytest.raises(sqlite3.ProgrammingError, match='closed database'):
            database.execute('SELECT 1')


@pytest.mark.parametrize('backup_failure', [False, True])
def test_capture_closes_all_database_connections_on_success_or_failure(prepared, monkeypatch, backup_failure):
    plan, path, output = prepared
    pin = seal(plan, path)
    original_connect = sqlite3.connect
    connections = []

    class ObservedConnection(sqlite3.Connection):
        def backup(self, *arguments, **keywords):
            if backup_failure:
                raise RuntimeError('bounded backup failure')
            return super().backup(*arguments, **keywords)

    def connect(*arguments, **keywords):
        database = original_connect(*arguments, factory=ObservedConnection, **keywords)
        connections.append(database)
        return database

    monkeypatch.setattr(transfer.sqlite3, 'connect', connect)
    if backup_failure:
        with pytest.raises(RuntimeError, match='bounded backup failure'):
            transfer.capture(path, pin, output)
        assert (output / 'intent.json').exists()
        assert not (output / 'capture.json').exists()
    else:
        assert transfer.capture(path, pin, output)
    assert connections
    for database in connections:
        with pytest.raises(sqlite3.ProgrammingError, match='closed database'):
            database.execute('SELECT 1')


def test_same_size_payload_corruption_before_terminal_refuses(prepared, monkeypatch):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    original_inventory = transfer.state_inventory

    def corrupt_payload(plan, budget, destination=None):
        if destination is not None:
            target = destination / 'payload/restricted/issuer.key'
            raw = target.read_bytes()
            target.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        return original_inventory(plan, budget, destination)

    monkeypatch.setattr(transfer, 'state_inventory', corrupt_payload)
    with pytest.raises(ValueError, match='SOURCE_PAYLOAD_MISMATCH:restricted/issuer.key'):
        transfer.capture(path, pin, output)
    assert (output / 'intent.json').is_file()
    assert not (output / 'capture.json').exists()


@pytest.fixture(autouse=True)
def isolated_machine_id(tmp_path, monkeypatch):
    machine = tmp_path / 'machine-id'
    machine.write_text('a' * 32 + '\n')
    machine.chmod(0o600)
    monkeypatch.setattr(target_apply, 'MACHINE_ID', machine)


def projected(prepared):
    plan, path, output = prepared
    access = Path(plan['roots']['access'])
    (access / 'venv/bin').mkdir(parents=True)
    (access / 'venv/bin/python').symlink_to('/usr/bin/python3')
    (access / 'closed-original.pyz').write_bytes(b'retained original, never successor executable')
    (Path(plan['roots']['exports']) / 'notices').mkdir(mode=0o700)
    identity = dict(name='root', uid=0, gid=0)
    mapping = dict(schema=projection.SCHEMA, source_sha256=transfer.digest(Path(projection.__file__).read_bytes()),
                   physical_target='NL1', logical_authority='RU', roots={}, entries={},
                   target=dict(root=str(output.parent / 'inactive'), machine_id=target_apply.MACHINE_ID.read_text().strip(),
                               api=dict(root='state/access', notices_export='state/exports/notices',
                                        physical_gateway='185.10.158.212')))
    for label, root in plan['roots'].items():
        root = Path(root)
        def meta(item):
            info = item.lstat()
            return dict(kind='directory' if item.is_dir() else 'file', uid=info.st_uid, gid=info.st_gid, mode=info.st_mode & 0o777)
        mapping['roots'][label] = dict(source=str(root), metadata=meta(root))
        for child in root.iterdir():
            name = label + '/' + child.name
            entry = dict(role='isolated-contract-test', source=str(child), producer='test-writer', barrier='test-closure',
                         source_identity=identity, target_identity=identity, required=True, metadata=meta(child),
                         target_metadata=meta(child), **{'class': 'authoritative'}, destination='state/' + name,
                         content=dict(kind='sqlite' if name in plan['databases'] else 'opaque'),
                         completeness='recursive-final-inventory', descendant_modes=dict(directory=[0o700, 0o755], file=[0o600, 0o644]))
            if child.name in ('venv', 'closed-original.pyz'):
                entry.update({'class': 'runtime' if child.name == 'venv' else 'fence-evidence'}, destination=None,
                             disposition='verified-runtime-package' if child.name == 'venv' else 'retain-source',
                             runtime_input_sha256='e' * 64, runtime_delivery='SEPARATE_VERIFIED_PACKAGE_REQUIRED')
            mapping['entries'][name] = entry
    plan.update(schema='fc-mesh-whole-state-plan-v2', projection=mapping)
    return plan, path, output


def seal_projected(plan, path):
    plan['projection_sha256'] = transfer.digest(transfer.canonical(plan['projection']))
    return seal(plan, path)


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
        with closing(sqlite3.connect(path)) as database, database:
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
        with closing(sqlite3.connect(output / 'payload/access/access.db')) as database, database:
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
    with closing(sqlite3.connect(database_path)) as database, database:
        assert database.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
        database.execute('INSERT INTO devices VALUES (?,?,?,?)', ('synthetic-wal-row', 27502, 0, b'preserved expiry'))
        database.commit()
        for suffix in ('-wal', '-shm'):
            database_path.with_name(database_path.name + suffix).chmod(0o600)
        pin = seal(plan, path)
        capture = transfer.capture(path, pin, output)
        assert transfer.verify(path, pin, output, capture)['activation_permitted'] is False
        with closing(sqlite3.connect(output / 'payload/access/access.db')) as copied:
            assert copied.execute('SELECT floor,payload FROM devices WHERE identity=?', ('synthetic-wal-row',)).fetchone() == (27502, b'preserved expiry')


def test_unclassified_sqlite_store_cannot_be_silently_copied(prepared):
    plan, path, output = prepared
    with closing(sqlite3.connect(Path(plan['roots']['access']) / 'unclassified.db')) as database, database:
        database.execute('CREATE TABLE extra(value TEXT)')
    pin = seal(plan, path)
    with pytest.raises(ValueError, match='DATABASE_MAPPING'):
        transfer.capture(path, pin, output)
    assert not output.exists()


def test_changed_schema_with_same_table_names_refuses(prepared):
    plan, path, output = prepared
    with closing(sqlite3.connect(Path(plan['roots']['access']) / 'access.db')) as database, database:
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


def test_projected_mixed_runtime_capture_independent_apply_and_repeat(prepared, monkeypatch):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    assert transfer.preflight(path, pin)['closure'] == 'NOT_ATTESTED'
    assert not output.exists()
    capture_pin = transfer.capture(path, pin, output)
    assert not (output / 'payload/access/venv').exists()
    assert not (output / 'payload/access/closed-original.pyz').exists()
    assert (Path(plan['roots']['access']) / 'venv/bin/python').is_symlink()
    result = target_apply.apply(path, pin, output, capture_pin)
    assert result['result'] == 'TARGET_APPLIED_INACTIVE'
    assert result['activation_permitted'] is False
    target = Path(plan['projection']['target']['root'])
    assert len(list((target / 'state/journals/http/pending').iterdir())) == 7
    assert len(json.loads((output / 'capture.json').read_bytes())['databases']) == 4
    monkeypatch.setattr(transfer, 'capture', lambda *args: pytest.fail('must not recopy'))
    assert transfer.continue_capture(path, pin, output)['repeated_capture'] is False
    assert target_apply.apply(path, pin, output, capture_pin) == result


@pytest.mark.parametrize('fault', ['new-file', 'missing', 'symlink', 'metadata', 'destination', 'overlap', 'source', 'api'])
def test_projection_refuses_unclassified_or_changed_layout_before_copy(prepared, fault):
    plan, path, output = projected(prepared)
    access = Path(plan['roots']['access'])
    entry = plan['projection']['entries']['access/access.db']
    if fault == 'new-file': (access / 'unclassified-writer-state').write_bytes(b'unknown')
    elif fault == 'missing': (access / 'access.db').unlink()
    elif fault == 'symlink':
        (access / 'access.db').rename(access / 'moved')
        (access / 'access.db').symlink_to(access / 'moved')
    elif fault == 'metadata': (access / 'access.db').chmod(0o666)
    elif fault == 'destination': entry['destination'] = 'runtime/access.db'
    elif fault == 'overlap': entry['destination'] = 'state/access/notices.sqlite'
    elif fault == 'source': entry['source'] += '-different'
    elif fault == 'api': plan['projection']['target']['api']['root'] = 'state/incorrect'
    with pytest.raises(ValueError, match='PROJECTION_'):
        transfer.capture(path, seal_projected(plan, path), output)
    assert not output.exists()


def test_projection_enumerates_future_journal_records_not_frozen_filenames(prepared):
    plan, path, output = projected(prepared)
    journal = Path(plan['roots']['restricted']) / 'transactions'
    journal.mkdir(mode=0o700)
    entry = dict(plan['projection']['entries']['journals/http'])
    entry.update(source=str(journal), destination='state/restricted/transactions',
                 metadata=dict(kind='directory', uid=0, gid=0, mode=0o700))
    plan['projection']['entries']['restricted/transactions'] = entry
    (journal / 'new-renewal-not-known-at-planning').write_bytes(b'UNKNOWN must remain')
    pin = seal_projected(plan, path)
    transfer.capture(path, pin, output)
    assert (output / 'payload/restricted/transactions/new-renewal-not-known-at-planning').read_bytes() == b'UNKNOWN must remain'


def test_projected_committed_wal_and_partial_preservation(prepared, monkeypatch):
    plan, path, output = projected(prepared)
    database_path = Path(plan['roots']['access']) / 'access.db'
    database = sqlite3.connect(database_path)
    try:
        database.execute('PRAGMA journal_mode=WAL')
        database.execute("INSERT INTO chat_sequence VALUES ('wal-only', 27509, 1, X'ff')")
        database.commit()
        pin = seal_projected(plan, path)
        capture_pin = transfer.capture(path, pin, output)
        assert transfer.verify(path, pin, output, capture_pin)['activation_permitted'] is False
        with closing(sqlite3.connect(output / 'payload/access/access.db')) as copied:
            assert copied.execute("SELECT floor FROM chat_sequence WHERE identity='wal-only'").fetchone() == (27509,)
        assert not (output / 'payload/access/access.db-wal').exists()
    finally:
        database.close()


@pytest.mark.parametrize('boundary', ['terminal-save', 'terminal-fsync', 'terminal-read', 'completed-read', 'apply-save', 'apply-repeat'])
def test_last_io_crossing_deadline_retains_durable_terminal(prepared, monkeypatch, boundary):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    if boundary not in ('terminal-save', 'terminal-fsync', 'terminal-read'):
        capture_pin = transfer.capture(path, pin, output)
    if boundary == 'apply-repeat':
        target_apply.apply(path, pin, output, capture_pin)
    expired = False
    original_remaining = transfer.Budget.remaining
    def remaining(budget):
        if expired:
            raise ValueError('RETIREMENT_DEADLINE_EXCEEDED')
        return original_remaining(budget)
    monkeypatch.setattr(transfer.Budget, 'remaining', remaining)
    if boundary == 'terminal-fsync':
        original_fsync = os.fsync
        def fsync_late(descriptor):
            nonlocal expired
            original_fsync(descriptor)
            if os.readlink('/proc/self/fd/' + str(descriptor)).endswith('/capture.json'):
                expired = True
        monkeypatch.setattr(os, 'fsync', fsync_late)
    elif boundary in ('terminal-save', 'apply-save'):
        module = target_apply if boundary == 'apply-save' else transfer
        original_save = module.save
        def save_late(destination, value):
            nonlocal expired
            original_save(destination, value)
            if destination.name in ('capture.json', 'applied.json'):
                expired = True
        monkeypatch.setattr(module, 'save', save_late)
    else:
        module = transfer
        original_read = module.read_receipt
        def read_late(destination):
            nonlocal expired
            raw = original_read(destination)
            if Path(destination).name in ('capture.json', 'applied.json'):
                expired = True
            return raw
        monkeypatch.setattr(module, 'read_receipt', read_late)
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        if boundary.startswith('apply'):
            target_apply.apply(path, pin, output, capture_pin)
        elif boundary == 'completed-read':
            transfer.continue_capture(path, pin, output)
        else:
            transfer.capture(path, pin, output)
    assert (output / 'capture.json').exists()
    expired = False
    monkeypatch.undo()
    assert transfer.continue_capture(path, pin, output)['repeated_capture'] is False


@pytest.mark.parametrize('boundary', ['capture', 'apply'])
def test_replacement_after_expiry_verifies_durable_history_without_authority(prepared, monkeypatch, boundary):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output)
    if boundary == 'apply':
        target_apply.apply(path, pin, output, capture_pin)
    original_plan = path.read_bytes()
    original_capture = (output / 'capture.json').read_bytes()
    monkeypatch.setattr(transfer.time, 'time', lambda: plan['expires_at'] + 10)
    monkeypatch.setattr(transfer, 'capture', lambda *args: pytest.fail('must not recopy'))
    monkeypatch.setattr(transfer, 'save', lambda *args: pytest.fail('must not write history'))
    monkeypatch.setattr(target_apply, 'save', lambda *args: pytest.fail('must not apply history'))
    assert transfer.verify(path, pin, output, capture_pin, history=True)['activation_permitted'] is False
    result = transfer.reconcile(path, pin, output, history=True)
    assert result['repeated_capture'] is result['replayed_effects'] is False
    if boundary == 'apply':
        assert target_apply.apply(path, pin, output, capture_pin, history=True)['result'] == 'TARGET_APPLIED_INACTIVE'
    else:
        with pytest.raises(ValueError, match='HISTORY_CANNOT_AUTHORIZE_TARGET_APPLY'):
            target_apply.apply(path, pin, output, capture_pin, history=True)
    with pytest.raises(ValueError, match='TRANSFER_ABSOLUTE_DEADLINE'):
        transfer.continue_capture(path, pin, output)
    with pytest.raises(ValueError, match='TRANSFER_ABSOLUTE_DEADLINE'):
        target_apply.apply(path, pin, output, capture_pin)
    assert path.read_bytes() == original_plan
    assert (output / 'capture.json').read_bytes() == original_capture


def test_verifier_rejects_rehashed_corrupted_payload_receipt(prepared):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    transfer.capture(path, pin, output)
    target = output / 'payload/restricted/issuer.key'
    raw = target.read_bytes()
    target.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    terminal = output / 'capture.json'
    receipt = json.loads(terminal.read_bytes())
    receipt['payload']['restricted/issuer.key']['sha256'] = transfer.digest(target.read_bytes())
    terminal.write_bytes(transfer.canonical(receipt) + b'\n')
    with pytest.raises(ValueError, match='SOURCE_PAYLOAD_MISMATCH:restricted/issuer.key'):
        transfer.verify(path, pin, output, transfer.digest(terminal.read_bytes()))


@pytest.mark.parametrize('tamper', ['entry', 'metadata', 'manifest', 'database'])
def test_source_manifest_and_full_entry_set_are_verified(prepared, tamper):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    transfer.capture(path, pin, output)
    terminal = output / 'capture.json'
    receipt = json.loads(terminal.read_bytes())
    if tamper == 'entry':
        del receipt['payload']['restricted/anchor.pub']
    elif tamper == 'metadata':
        receipt['payload']['restricted/issuer.key']['mode'] = 0o400
    elif tamper == 'manifest':
        receipt['source_manifest_sha256'] = 'f' * 64
    else:
        receipt['databases']['access/access.db']['logical_sha256'] = 'f' * 64
    terminal.write_bytes(transfer.canonical(receipt) + b'\n')
    with pytest.raises(ValueError, match='SOURCE_(MANIFEST|PAYLOAD)'):
        transfer.verify(path, pin, output, transfer.digest(terminal.read_bytes()))


@pytest.mark.parametrize('unsafe', ['limit', 'mode', 'symlink', 'schema'])
def test_inventory_reader_has_own_bounded_guard(prepared, unsafe):
    plan, path, output = prepared
    terminal = path.parent / 'capture.json'
    terminal.write_bytes(transfer.canonical(dict(schema='fc-mesh-whole-state-capture-v2', payload={})))
    terminal.chmod(0o600)
    if unsafe == 'limit':
        with terminal.open('r+b') as stream:
            stream.truncate(transfer.INVENTORY_RECEIPT_LIMIT + 1)
    elif unsafe == 'mode':
        terminal.chmod(0o664)
    elif unsafe == 'symlink':
        actual = terminal.with_name('actual.json')
        terminal.rename(actual)
        terminal.symlink_to(actual)
    else:
        terminal.write_text('{"schema":"unrelated"}')
    with pytest.raises(ValueError, match='RECEIPT'):
        transfer.read_receipt(terminal)


def test_production_scale_receipts_round_trip(prepared):
    plan, path, output = prepared
    journal = Path(plan['roots']['journals']) / 'coordinator-history'
    journal.mkdir(mode=0o700)
    for group in range(500):
        directory = journal / ('scheduled-1796462822-' + str(group).zfill(16))
        directory.mkdir(mode=0o700)
        for index in range(60):
            record = directory / ('retained-terminal-' + str(index).zfill(48) + '.json')
            record.write_text('{"outcome":"UNKNOWN","replay":false}')
            record.chmod(0o600)
    plan['expires_at'] = int(time.time()) + 600
    for binding in plan['proofs'].values():
        proof_path = Path(binding['path'])
        proof = json.loads(proof_path.read_bytes())
        proof['expires_at'] = plan['expires_at']
        proof['observed_at'] = time.time()
        proof_path.write_bytes(transfer.canonical(proof) + b'\n')
        binding['sha256'] = transfer.digest(proof_path.read_bytes())
    plan, path, output = projected((plan, path, output))
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output)
    assert transfer.verify(path, pin, output, capture_pin)['activation_permitted'] is False
    assert transfer.continue_capture(path, pin, output)['repeated_capture'] is False
    target_apply.apply(path, pin, output, capture_pin)
    target_apply.apply(path, pin, output, capture_pin)
    target = Path(plan['projection']['target']['root'])
    for terminal in (output / 'intent.json', output / 'capture.json', target / 'applied.json'):
        assert 2 * 1024 * 1024 < terminal.stat().st_size < transfer.INVENTORY_RECEIPT_LIMIT
        assert transfer.read_receipt(terminal) == terminal.read_bytes()
        with pytest.raises(ValueError, match='INPUT_BINDING'):
            transfer.read(terminal)
        print(terminal.name, terminal.stat().st_size)


def test_target_read_access_uses_real_service_identity(prepared):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output)
    import pwd
    account = pwd.getpwnam('nobody')
    with pytest.raises(ValueError, match='TARGET_SERVICE_READ_DENIED'):
        target_apply.readable(output / 'payload/access/access.db', dict(uid=account.pw_uid, gid=account.pw_gid))
    plan['projection']['target']['machine_id'] = 'f' * 32
    path = path.with_name('wrong-target-plan.json')
    with pytest.raises(ValueError, match='TARGET_MACHINE_BINDING'):
        target_apply.apply(path, seal_projected(plan, path), output, capture_pin)


def derived_plan(prepared):
    plan, path, output = projected(prepared)
    load = output.parent / 'actual-writable-bind-source'
    load.mkdir(mode=0o755)
    os.chown(load, 994, 982)
    snapshot = load / 'snapshot.json'
    snapshot.write_text('{"generated_at":"2000-01-01T00:00:00Z","nodes":[]}')
    snapshot.chmod(0o644)
    os.chown(snapshot, 994, 982)
    os.utime(snapshot, ns=(123000000000, 123000000000))
    plan['roots']['load'] = str(load)
    plan['projection']['roots']['load'] = dict(source=str(load), metadata=dict(kind='directory', uid=994, gid=982, mode=0o755))
    proc = Path('/proc') / str(os.getpid())
    import pwd
    account = pwd.getpwnam('nobody')
    entry = dict(role='derived-load-snapshot', source=str(snapshot), producer='source-load', barrier='not-authoritative',
                 required=True, metadata=dict(kind='file', uid=994, gid=982, mode=0o644),
                 source_identity=dict(name='source-load', uid=994, gid=982),
                 target_identity=dict(name=account.pw_name, uid=account.pw_uid, gid=account.pw_gid),
                 destination=None, disposition='regenerate-after-admission',
                 freshness='unavailable-until-new-valid-sample', new_producer='target-load',
                 target_public_destination='derived/load/public/snapshot.json',
                 binding=dict(source=str(snapshot), destination=str(snapshot), pid=os.getpid(),
                              start_ticks=(proc / 'stat').read_text().rsplit(')', 1)[1].split()[19],
                              boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                              cgroup=(proc / 'cgroup').read_text(), mountinfo_sha256=transfer.digest((proc / 'mountinfo').read_bytes())),
                 **{'class': 'derived'})
    plan['projection']['entries']['load/snapshot.json'] = entry
    return plan, path, output


def test_service_owned_derived_snapshot_is_history_not_authority(prepared):
    plan, path, output = derived_plan(prepared)
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output)
    assert not (output / 'payload/load/snapshot.json').exists()
    snapshot = output / 'derived-history/load--snapshot.json'
    assert snapshot.stat().st_mtime_ns == 123000000000
    assert snapshot.stat().st_uid == 0
    Path(plan['projection']['entries']['load/snapshot.json']['source']).write_text('{"new_sample":true}')
    assert transfer.verify(path, pin, output, capture_pin)['activation_permitted'] is False
    target_apply.apply(path, pin, output, capture_pin)
    target = Path(plan['projection']['target']['root'])
    assert not (target / 'derived/load/public/snapshot.json').exists()
    config = json.loads((target / 'config/normal-api.json').read_bytes())
    assert config['derived_exports']['load/snapshot.json']['imported_current_sample'] is False


@pytest.mark.parametrize('fault', ['empty-host-destination', 'wrong-source', 'mount', 'uid', 'pid', 'orphan', 'nonroot-authority'])
def test_exact_export_contract_not_generic_nonroot_exception(prepared, fault):
    plan, path, output = derived_plan(prepared)
    entry = plan['projection']['entries']['load/snapshot.json']
    if fault == 'empty-host-destination':
        empty = output.parent / 'empty-mountpoint'
        empty.mkdir()
        entry['binding']['destination'] = str(empty)
    elif fault == 'wrong-source': entry['binding']['source'] = str(output)
    elif fault == 'mount': entry['binding']['mountinfo_sha256'] = '0' * 64
    elif fault == 'uid': os.chown(entry['source'], 993, 980)
    elif fault == 'pid': entry['binding']['start_ticks'] = '0'
    elif fault == 'orphan': (Path(plan['roots']['access']) / 'invented.db-wal').write_bytes(b'unknown')
    elif fault == 'nonroot-authority':
        plan['projection']['entries']['access/access.db']['metadata']['uid'] = 994
    with pytest.raises(ValueError, match='PROJECTION_'):
        transfer.capture(path, seal_projected(plan, path), output)
    assert not output.exists()


def test_target_partial_is_retained_and_never_activated(prepared, monkeypatch):
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output)
    original = target_apply.save
    def die_after_intent(destination, value):
        original(destination, value)
        if destination.name == 'intent.json':
            raise RuntimeError('controller lost')
    monkeypatch.setattr(target_apply, 'save', die_after_intent)
    with pytest.raises(RuntimeError, match='controller lost'):
        target_apply.apply(path, pin, output, capture_pin)
    monkeypatch.setattr(target_apply, 'save', original)
    with pytest.raises(ValueError, match='PARTIAL_TARGET_RETAINED'):
        target_apply.apply(path, pin, output, capture_pin)
    assert (Path(plan['projection']['target']['root']) / 'intent.json').exists()


def test_nested_mixed_runtime_configuration_requires_explicit_partition(prepared):
    plan, path, output = projected(prepared)
    mixed = Path(plan['roots']['restricted']) / 'renewal'
    mixed.mkdir(mode=0o700)
    (mixed / 'launcher.py').write_bytes(b'installed launcher not state')
    (mixed / 'identity.json').write_bytes(b'{"authority":"preserved"}')
    parent = dict(plan['projection']['entries']['journals/http'])
    parent.update(source=str(mixed), destination=None, disposition='partition',
                  metadata=dict(kind='directory', uid=0, gid=0, mode=0o700), **{'class': 'partition'})
    plan['projection']['entries']['restricted/renewal'] = parent
    code = dict(plan['projection']['entries']['access/closed-original.pyz'])
    code.update(source=str(mixed / 'launcher.py'))
    plan['projection']['entries']['restricted/renewal/launcher.py'] = code
    identity = dict(plan['projection']['entries']['exports/current.json'])
    identity.update(source=str(mixed / 'identity.json'), destination='state/restricted/renewal/identity.json')
    plan['projection']['entries']['restricted/renewal/identity.json'] = identity
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output)
    target_apply.apply(path, pin, output, capture_pin)
    assert not (output / 'payload/restricted/renewal/launcher.py').exists()
    assert (Path(plan['projection']['target']['root']) / 'state/restricted/renewal/identity.json').is_file()
    (mixed / 'unclassified-config').write_bytes(b'new')
    with pytest.raises(ValueError, match='PROJECTION_UNCLASSIFIED:restricted/renewal:unclassified-config'):
        transfer.state_inventory(plan, transfer.Budget(plan['expires_at']))


@pytest.mark.parametrize('point', ['capture-partial', 'capture-terminal', 'target-terminal'])
@pytest.mark.parametrize('expired', [False, True])
def test_sigkill_replacement_preserves_partial_or_reconciles_terminal(prepared, monkeypatch, point, expired):
    import signal
    plan, path, output = projected(prepared)
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output) if point == 'target-terminal' else None
    process = os.fork()
    if process == 0:
        module = target_apply if point == 'target-terminal' else transfer
        original_save = module.save
        selected = {'capture-partial': 'intent.json', 'capture-terminal': 'capture.json', 'target-terminal': 'applied.json'}[point]
        def terminate(destination, value):
            original_save(destination, value)
            if destination.name == selected:
                os.kill(os.getpid(), signal.SIGKILL)
        module.save = terminate
        try:
            if point == 'target-terminal':
                target_apply.apply(path, pin, output, capture_pin)
            else:
                transfer.capture(path, pin, output)
        except BaseException:
            os._exit(98)
        os._exit(99)
    _, status = os.waitpid(process, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    if expired:
        monkeypatch.setattr(transfer.time, 'time', lambda: plan['expires_at'] + 10)
        if point == 'capture-partial':
            assert transfer.reconcile(path, pin, output, history=True)['result'] == 'PARTIAL_CAPTURE_RETAINED'
        elif point == 'capture-terminal':
            assert transfer.reconcile(path, pin, output, history=True)['repeated_capture'] is False
        else:
            assert target_apply.apply(path, pin, output, capture_pin, history=True)['activation_permitted'] is False
        return
    if point == 'capture-partial':
        with pytest.raises(ValueError, match='PARTIAL_CAPTURE_RETAINED'):
            transfer.continue_capture(path, pin, output)
        assert (output / 'intent.json').exists()
    elif point == 'capture-terminal':
        assert transfer.continue_capture(path, pin, output)['repeated_capture'] is False
    else:
        assert target_apply.apply(path, pin, output, capture_pin)['activation_permitted'] is False


def test_observed_production_template_requires_live_bindings_and_separates_runtime():
    path = Path(transfer.__file__).resolve().parents[1] / 'deploy/friends/restricted/ru-state-projection-v1.json'
    mapping = json.loads(path.read_bytes())
    assert len(mapping['entries']) == 247
    assert mapping['entries']['load/snapshot.json']['source_identity']['uid'] == 994
    assert mapping['entries']['load/snapshot.json']['target_identity']['uid'] == 993
    assert mapping['entries']['access/venv']['class'] == 'runtime'
    assert mapping['entries']['access/chat-sync.py']['class'] == 'fence-evidence'
    assert mapping['entries']['restricted/renewal-state']['completeness'] == 'recursive-final-inventory'
    roots = {name: entry['source'] for name, entry in mapping['roots'].items()}
    databases = {name: [] for name, entry in mapping['entries'].items() if entry.get('content', {}).get('kind') == 'sqlite'}
    with pytest.raises(ValueError, match='PROJECTION_TARGET_HOST'):
        projection.validate(mapping, roots, databases)
    mapping['target']['machine_id'] = 'a' * 32
    projection.validate(mapping, roots, databases)


@pytest.mark.parametrize('name', [
    'fc-renewal-incident-20261208-101953-f2a9e381',
    'fc-renewal-recovery-20261206-092340-dd53405c',
    'fc-renewal-recovery-20261207-103908-5d661859',
])
def test_december_recovery_history_preserves_original_unknown_and_forward_result(prepared, name):
    plan, path, output = projected(prepared)
    template = Path(transfer.__file__).resolve().parents[1] / 'deploy/friends/restricted/ru-state-projection-v1.json'
    entry = json.loads(template.read_bytes())['entries']['restricted/' + name]
    assert entry['class'] == 'history' and entry['required'] is True
    assert entry['completeness'] == 'recursive-final-inventory'
    assert entry['descendant_modes'] == dict(directory=[0o700], file=[0o600])
    assert entry['destination'] == 'history/restricted/december-recovery/' + name
    journal = Path(plan['roots']['restricted']) / name
    journal.mkdir(mode=0o700)
    original = {
        'operator-result.json': b'{"state":"RECOVERY_REQUIRED","commit_decided":true}',
        'forward-result.json': b'{"result":"COMMITTED"}',
    }
    for filename, raw in original.items():
        target = journal / filename
        target.write_bytes(raw)
        target.chmod(0o600)
    entry['source'] = str(journal)
    plan['projection']['entries']['restricted/' + name] = entry
    pin = seal_projected(plan, path)
    capture_pin = transfer.capture(path, pin, output)
    assert transfer.verify(path, pin, output, capture_pin)['activation_permitted'] is False
    assert target_apply.apply(path, pin, output, capture_pin)['activation_permitted'] is False
    for filename, raw in original.items():
        assert (journal / filename).read_bytes() == raw
        assert (output / 'payload/restricted' / name / filename).read_bytes() == raw
        assert (Path(plan['projection']['target']['root']) / entry['destination'] / filename).read_bytes() == raw
