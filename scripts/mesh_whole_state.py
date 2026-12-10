"""Private whole-state capture after exact retirement proofs; never activates a writer."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

from scripts.mesh_http_retirement import Budget, digest, read, require, save, sync_directory
from scripts.mesh_http_retirement import ARCHIVE_SHA256
from scripts import mesh_state_projection as projection

CONTRACT = Path(__file__).resolve().parents[1] / 'deploy/friends/restricted/nl-control-state-contract.json'
INVENTORY_RECEIPT_LIMIT = 32 * 1024 * 1024
INVENTORY_ENTRY_LIMIT = 100000
RECEIPT_SCHEMAS = {
    'intent.json': {'fc-mesh-whole-state-intent-v1', 'fc-mesh-whole-state-intent-v2'},
    'capture.json': {'fc-mesh-whole-state-capture-v2'},
    'applied.json': {'fc-mesh-inactive-target-v1'},
}
RECEIVERS = {
    'RU': ('9023d2c3f7c3a5127d67c509a16eb2d974810ff54d5b76cc225cd9b93e0b4234',
           '125c796a30c3fba1772c47b96963517350087ad04aad675b6f33a31a5383276c'),
    'NL1': ('69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf',
            'f7571bd42bbd583017fc590b20c7c7097059d7f202fef8323558c4fa8f47885d'),
    'NL2': ('69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf',
            'f7571bd42bbd583017fc590b20c7c7097059d7f202fef8323558c4fa8f47885d'),
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def receipt_shape(path, value):
    require(value.get('schema') in RECEIPT_SCHEMAS.get(Path(path).name, set()), 'INVENTORY_RECEIPT_SCHEMA')
    for field in ('source_inventory', 'payload', 'inventory'):
        if field in value:
            records = value[field]
            require(isinstance(records, dict) and len(records) <= INVENTORY_ENTRY_LIMIT and
                    all(isinstance(name, str) and len(name.encode()) <= 4096 for name in records),
                    'INVENTORY_RECEIPT_ENTRIES')


def read_receipt(path):
    path = Path(path)
    require(path.name in RECEIPT_SCHEMAS and path.is_absolute() and
            not any(item.is_symlink() for item in (path, *path.parents)), 'UNSAFE_RECEIPT_PATH')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_uid == 0 and not before.st_mode & 0o022 and
                before.st_nlink == 1 and before.st_size <= INVENTORY_RECEIPT_LIMIT, 'INVENTORY_RECEIPT_BINDING')
        raw = stream.read(INVENTORY_RECEIPT_LIMIT + 1)
        after = os.fstat(stream.fileno())
        def stable(info):
            return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
                    info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        require(len(raw) == before.st_size and stable(before) == stable(after) == stable(path.stat()),
                'INVENTORY_RECEIPT_CHANGED')
    receipt_shape(path, json.loads(raw))
    return raw


def save_receipt(path, value):
    receipt_shape(path, value)
    require(len(canonical(value)) + 1 <= INVENTORY_RECEIPT_LIMIT, 'INVENTORY_RECEIPT_SIZE')
    save(path, value)


def plan_read(path, pin, *, history=False):
    raw = read(path)
    require(digest(raw) == pin, 'TRANSFER_PLAN_PIN')
    plan = json.loads(raw)
    require(plan['schema'] in ('fc-mesh-whole-state-plan-v1', 'fc-mesh-whole-state-plan-v2') and
            re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and
            plan['old_owner'] == 'RU' and plan['new_owner'] == 'NL1', 'TRANSFER_SCOPE')
    require(plan['source_sha256'] == digest(Path(__file__).read_bytes()) and
            plan['retirement_sha256'] == digest(Path(__file__).with_name('mesh_http_retirement.py').read_bytes()) and
            plan['contract_sha256'] == digest(CONTRACT.read_bytes()), 'TRANSFER_SOURCE_CONTRACT_PIN')
    require(type(plan['expires_at']) is int and plan['expires_at'] > 0 and
            (history or 0 < plan['expires_at'] - time.time() <= 600),
            'TRANSFER_ABSOLUTE_DEADLINE')
    require(set(plan['proofs']) == {'http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'}, 'PROOF_SET')
    roots = plan['roots']
    if plan['schema'] == 'fc-mesh-whole-state-plan-v1':
        require(set(roots) == {'access', 'restricted', 'journals', 'exports'}, 'WHOLE_STATE_ROOTS')
    else:
        require(set(roots) >= {'access', 'restricted', 'journals'} and
                all(re.fullmatch('[a-z][a-z0-9-]*', label) for label in roots), 'WHOLE_STATE_ROOTS')
        require(digest(canonical(plan['projection'])) == plan['projection_sha256'], 'PROJECTION_PIN')
        projection.validate(plan['projection'], roots, plan['databases'])
    paths = [Path(value) for value in roots.values()]
    require(all(path.is_absolute() and '..' not in path.parts for path in paths),
            'STATE_ROOT_BINDING')
    require(all(left != right and left not in right.parents for left in paths for right in paths if left is not right),
            'OVERLAPPING_STATE_ROOTS')
    require(plan['databases']['access/access.db'] == plan['registry_tables'] and
            sorted(plan['registry_tables']) == sorted(json.loads(CONTRACT.read_bytes())['observed_production_table_names']) and
            len(plan['registry_tables']) == len(set(plan['registry_tables'])) == 27,
            'FULL_27_TABLE_REGISTRY_REQUIRED')
    require(set(plan['databases']) >= {'access/access.db', 'access/notices.sqlite',
                                     'access/diagnostics.sqlite', 'access/technical-metadata.sqlite'},
            'RELATED_SQLITE_STORES_REQUIRED')
    require(set(plan['database_schemas']) == set(plan['databases']) and
            all(re.fullmatch('[a-f0-9]{64}', value) for value in plan['database_schemas'].values()),
            'EXPLICIT_DATABASE_SCHEMA_PINS')
    pending = Path(plan['http_pending_relative'])
    require(not pending.is_absolute() and '..' not in pending.parts and
            len(pending.parts) >= 2 and pending.parts[0] == 'journals' and pending.name == 'pending',
            'HTTP_PENDING_ROOT_BINDING')
    return plan


def proofs_read(plan, budget, directory=None, *, history=False, delivered=None):
    require(delivered is None or directory is None and type(delivered) is dict and
            set(delivered) == set(plan['proofs']), 'DELIVERED_PROOF_SET')
    result = {}
    for role, binding in plan['proofs'].items():
        budget.remaining()
        raw = (read(Path(directory) / (role + '.json') if directory is not None else binding['path'])
               if delivered is None else delivered[role])
        require(type(raw) is bytes and len(raw) <= 2 * 1024 * 1024, 'DELIVERED_PROOF_BYTES')
        require(digest(raw) == binding['sha256'], 'PROOF_BYTES_CHANGED')
        proof = json.loads(raw)
        require(proof['operation'] == plan['operation'] and proof['manifest_sha256'] == plan['manifest_sha256']
                and proof['source_sha256'] == binding['source_sha256'] and
                proof['schema'] == binding['schema'] and proof['activation_permitted'] is False,
                'PROOF_OPERATION_SOURCE_SCHEMA')
        if role == 'http':
            require(proof['schema'] == 'fc-mesh-http-retirement-proof-v1' and
                    proof['result'] == 'LOCAL_RETIRED' and proof['history'] == 'PRESERVED_NOT_SETTLED',
                    'HTTP_RETIREMENT_PROOF')
            require(proof['source_sha256'] == digest(Path(__file__).with_name('mesh_http_proof.py').read_bytes()) and
                    proof['retirement_sha256'] == plan['retirement_sha256'] and
                    proof['retirement_plan_sha256'] == binding['retirement_plan_sha256'] and
                    proof['unit'] == binding['unit'] and proof['archive_sha256'] == ARCHIVE_SHA256 and
                    proof['expires_at'] == plan['expires_at'] and proof['observed_at'] <= time.time() and
                    plan['expires_at'] - 600 <= proof['observed_at'] < plan['expires_at'] and
                    proof['whole_writer_cohort'] == proof['downstream_effects'] == 'NOT_ATTESTED' and
                    all(re.fullmatch('[a-f0-9]{64}', proof[key]) for key in
                        ('terminal_sha256', 'pending_inventory_sha256')) and
                    type(proof['pending_count']) is int and proof['pending_count'] >= 0,
                    'EXECUTABLE_HTTP_READBACK_REQUIRED')
        else:
            require(proof['schema'] == 'fc-mesh-retirement-closure-v1' and
                    proof['result'] == 'CLOSED' and proof['outstanding_workloads'] == [] and
                    proof['admission_fenced'] is True and proof['boot_fenced'] is True and
                    proof['manual_fenced'] is True and proof['fence_id'] == binding['fence_id'],
                    'RETIREMENT_CLOSURE_REQUIRED')
            participant = {'cohort': 'RU', 'chat': 'NL1'}.get(role, role)
            require(proof.get('participant') == participant and
                    type(proof.get('expires_at')) is int and proof['expires_at'] == plan['expires_at'] and
                    type(proof.get('observed_at')) in (int, float) and
                    plan['expires_at'] - 600 <= proof['observed_at'] < plan['expires_at'] and
                    proof['observed_at'] <= time.time() and (history or time.time() < plan['expires_at']),
                    'CLOSURE_LIFETIME_PARTICIPANT')
            require(proof['effective_bindings_sha256'] == binding['effective_bindings_sha256'] and
                    proof['legacy_admission_closed'] is True and proof['late_effects_closed'] is True,
                    'LEGACY_AND_DOWNSTREAM_CLOSURE_REQUIRED')
            if role in RECEIVERS:
                require((proof['receiver_sha256'], proof['paid_archive_sha256']) == RECEIVERS[role] and
                        proof['actions'] == ['register', 'prepare', 'reconcile'] and
                        proof['paid_watch_preserved'] is True, 'ACTUAL_RECEIVER_BINDINGS')
            if role == 'chat':
                require(proof['actions'] == ['chat-sync'], 'CHAT_LEASE_CLOSURE')
        result[role] = digest(raw)
    budget.remaining()
    return result


def history_binding(plan, records, proof_directory=None):
    binding = plan['proofs']['http']
    raw = read(Path(proof_directory) / 'http.json' if proof_directory is not None else binding['path'])
    require(digest(raw) == binding['sha256'], 'HTTP_PROOF_CHANGED')
    proof = json.loads(raw)
    relative = Path(plan['http_pending_relative'])
    require(Path(plan['roots']['journals']).joinpath(*relative.parts[1:]) == Path(proof['gate']) / 'pending',
            'HTTP_PENDING_SOURCE_PATH')
    prefix = relative.as_posix() + '/'
    entries = {name[len(prefix):]: record for name, record in records.items() if name.startswith(prefix)}
    require(all('/' not in name and record['kind'] == 'file' for name, record in entries.items()),
            'HTTP_PENDING_ENTRY_KIND')
    history = {name: record['sha256'] for name, record in entries.items()}
    require(len(history) == proof['pending_count'] and
            digest(canonical(history) + b'\n') == proof['pending_inventory_sha256'],
            'HTTP_HISTORY_DIFFERS_FROM_RETIREMENT')


def inventory(roots, budget, databases=()):
    records = {}
    for label, root in roots.items():
        root = Path(root)
        require(root.is_dir() and root.resolve() == root, 'STATE_ROOT_MISSING')
        for path in [root, *sorted(root.rglob('*'))]:
            budget.remaining()
            info = path.lstat()
            require(not path.is_symlink() and info.st_uid == 0 and not info.st_mode & 0o022,
                    'UNSAFE_STATE_ENTRY')
            if path.is_dir():
                records[label + '/' + path.relative_to(root).as_posix()] = dict(
                    kind='directory', uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode))
                continue
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'NONREGULAR_STATE_ENTRY')
            name = label + '/' + path.relative_to(root).as_posix()
            if name.endswith('-shm') and name[:-4] in databases:
                require(path.with_name(path.name[:-4]).is_file(), 'ORPHAN_SQLITE_SHM')
                continue
            checksum = hashlib.sha256()
            with path.open('rb') as stream:
                is_sqlite = stream.read(16) == b'SQLite format 3\0'
                stream.seek(0)
                while chunk := stream.read(1024 * 1024):
                    budget.remaining()
                    checksum.update(chunk)
            records[name] = dict(
                kind='file', sqlite=is_sqlite, sha256=checksum.hexdigest(), size=info.st_size, uid=info.st_uid, gid=info.st_gid,
                mode=stat.S_IMODE(info.st_mode))
    return records


def database_readback(path, tables, budget):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=min(5, budget.remaining()))) as database:
        database.set_progress_handler(lambda: int(time.time() >= budget.expires_at), 1000)
        require(database.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'SQLITE_INTEGRITY')
        schema = database.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
        require([row[0] for row in schema] == sorted(tables), 'SQLITE_COMPLETE_SCHEMA')
        checksum = hashlib.sha256()
        for statement in database.iterdump():
            budget.remaining()
            checksum.update(statement.encode() + b'\n')
        return dict(logical_sha256=checksum.hexdigest(), schema_sha256=digest(canonical(schema)))


def state_inventory(plan, budget, output=None):
    roots = plan['roots'] if output is None else {name: output / 'payload' / name for name in plan['roots']}
    if plan['schema'] == 'fc-mesh-whole-state-plan-v2':
        return projection.inventory(plan['projection'], roots, budget, plan['databases'], delivered=output is not None)
    return inventory(roots, budget, plan['databases'])


def source_payload_match(plan, source, payload):
    expected = {name: record for name, record in source.items()
                if not (name.endswith('-wal') and name[:-4] in plan['databases'])}
    require(set(expected) == set(payload), 'SOURCE_PAYLOAD_ENTRY_SET')
    for name, original in expected.items():
        copied = payload[name]
        fields = ('kind', 'uid', 'gid', 'mode', 'sqlite') if name in plan['databases'] else original.keys()
        require(set(original) == set(copied) and all(original[field] == copied[field] for field in fields),
                'SOURCE_PAYLOAD_MISMATCH:' + name)


def source_databases(plan, budget):
    result = {}
    for name, tables in plan['databases'].items():
        label, relative = name.split('/', 1)
        result[name] = database_readback(Path(plan['roots'][label]) / relative, tables, budget)
        require(result[name]['schema_sha256'] == plan['database_schemas'][name], 'SOURCE_DATABASE_SCHEMA_CHANGED')
    return result


def receipt_capacity(plan, records):
    payload = {name: record for name, record in records.items()
               if not (name.endswith('-wal') and name[:-4] in plan['databases'])}
    applied = {}
    if plan['schema'] == 'fc-mesh-whole-state-plan-v2':
        for name, record in payload.items():
            if name.endswith('/.'):
                continue
            key, entry = projection.entry_for(plan['projection'], name)
            if entry['class'] == 'partition':
                continue
            mapped = dict(record, **entry['target_metadata'])
            if name != key:
                mapped['mode'] = record['mode']
            applied[str(projection.target_relative(plan['projection'], name))] = mapped
    result = {}
    for filename, entries in [('intent.json', records), ('capture.json', payload), ('applied.json', applied)]:
        inventory_bytes = len(canonical(entries))
        upper = 2 * inventory_bytes + 4 * 1024 * 1024
        require(2 * len(entries) <= INVENTORY_ENTRY_LIMIT and upper <= INVENTORY_RECEIPT_LIMIT,
                'INVENTORY_RECEIPT_CAPACITY:' + filename)
        result[filename] = dict(inventory_entries=len(entries), inventory_bytes=inventory_bytes,
                                doubled_inventory_plus_envelope_bytes=upper, limit=INVENTORY_RECEIPT_LIMIT)
    return result


def preflight(plan_path, pin):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    plan = plan_read(plan_path, pin)
    budget = Budget(plan['expires_at'])
    records = state_inventory(plan, budget)
    capacity = receipt_capacity(plan, records)
    require(set(plan['databases']) == {name for name, record in records.items() if record.get('sqlite')},
            'DATABASE_MAPPING')
    for name, tables in plan['databases'].items():
        label, relative = name.split('/', 1)
        observed = database_readback(Path(plan['roots'][label]) / relative, tables, budget)
        require(observed['schema_sha256'] == plan['database_schemas'][name], 'SOURCE_DATABASE_SCHEMA_CHANGED')
    budget.remaining()
    return dict(result='STATE_PROJECTION_PREFLIGHT_ONLY', operation=plan['operation'], plan_sha256=pin,
                inventory_sha256=digest(canonical(records)), inventory_entries=len(records),
                database_count=len(plan['databases']), activation_permitted=False,
                receipt_capacity=capacity,
                closure='NOT_ATTESTED', capture='NOT_PERFORMED', target_admission='NOT_PERFORMED')


def capture(plan_path, pin, output):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    plan = plan_read(plan_path, pin)
    budget = Budget(plan['expires_at'])
    proofs = proofs_read(plan, budget)
    require(output.is_absolute() and output.resolve() == output and not output.exists(), 'CREATE_ONLY_CAPTURE')
    require(all(Path(value) not in output.parents for value in plan['roots'].values()), 'CAPTURE_INSIDE_SOURCE')
    before = state_inventory(plan, budget)
    receipt_capacity(plan, before)
    history_binding(plan, before)
    require(set(plan['databases']) == {name for name, record in before.items() if record.get('sqlite')},
            'DATABASE_MAPPING')
    output.mkdir(mode=0o700)
    sync_directory(output.parent)
    (output / 'proofs').mkdir(mode=0o700)
    for role, binding in plan['proofs'].items():
        raw = read(binding['path'])
        require(digest(raw) == proofs[role], 'CLOSURE_CHANGED_BEFORE_COPY')
        with (output / 'proofs' / (role + '.json')).open('xb') as copied:
            os.fchmod(copied.fileno(), 0o600)
            copied.write(raw)
            copied.flush()
            os.fsync(copied.fileno())
    sync_directory(output / 'proofs')
    databases = source_databases(plan, budget)
    save_receipt(output / 'intent.json', dict(schema='fc-mesh-whole-state-intent-v2', operation=plan['operation'],
                 plan_sha256=pin, manifest_sha256=plan['manifest_sha256'], source_inventory=before,
                 source_databases=databases, proofs=proofs, expires_at=plan['expires_at'],
                 sqlite_normalization='COMMITTED_LOGICAL_SCHEMA; WAL_MERGED; SHM_EXCLUDED'))
    source_manifest_pin = digest(read_receipt(output / 'intent.json'))
    for name, record in before.items():
        budget.remaining()
        label, relative = name.split('/', 1)
        source = Path(plan['roots'][label]) / relative
        if name.endswith('-wal') and name[:-4] in plan['databases']:
            continue
        target = output / 'payload' / name
        target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        if record['kind'] == 'directory':
            target.mkdir(mode=record['mode'], exist_ok=True)
            os.chmod(target, record['mode'])
            os.chown(target, record['uid'], record['gid'])
            if plan['schema'] == 'fc-mesh-whole-state-plan-v2':
                sync_directory(target)
                sync_directory(target.parent)
            continue
        if name in plan['databases']:
            original = databases[name]
            with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=min(5, budget.remaining()))) as database:
                with closing(sqlite3.connect(target)) as copy, copy:
                    database.backup(copy, pages=64, progress=lambda status, remaining, total: budget.remaining(), sleep=.01)
            with closing(sqlite3.connect(target)) as copy, copy:
                require(copy.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',),
                        'CAPTURE_DATABASE_STANDALONE')
            require(database_readback(target, plan['databases'][name], budget) == original, 'DATABASE_COPY_MISMATCH')
        else:
            with source.open('rb') as incoming, target.open('xb') as outgoing:
                while chunk := incoming.read(1024 * 1024):
                    budget.remaining()
                    outgoing.write(chunk)
                outgoing.flush()
                os.fsync(outgoing.fileno())
        os.chmod(target, record['mode'])
        os.chown(target, record['uid'], record['gid'])
        if plan['schema'] == 'fc-mesh-whole-state-plan-v2':
            with target.open('rb') as copied:
                os.fsync(copied.fileno())
            sync_directory(target.parent)
    require(state_inventory(plan, budget) == before, 'STATE_CHANGED_DURING_CAPTURE')
    require(source_databases(plan, budget) == databases, 'SOURCE_DATABASE_CHANGED_DURING_CAPTURE')
    require(proofs_read(plan, budget) == proofs, 'CLOSURE_CHANGED_DURING_CAPTURE')
    payload = state_inventory(plan, budget, output)
    source_payload_match(plan, before, payload)
    for name, tables in plan['databases'].items():
        require(database_readback(output / 'payload' / name, tables, budget) == databases[name], 'DATABASE_COPY_MISMATCH')
    result = dict(schema='fc-mesh-whole-state-capture-v2', operation=plan['operation'], plan_sha256=pin,
                  source_manifest_sha256=source_manifest_pin,
                  source_sha256=plan['source_sha256'], manifest_sha256=plan['manifest_sha256'],
                  proofs=proofs, databases=databases, payload=payload, activation_permitted=False,
                  historical_unknown='RETAINED_NOT_REPLAYED', expires_at=plan['expires_at'])
    if plan['schema'] == 'fc-mesh-whole-state-plan-v2':
        result['projection_sha256'] = plan['projection_sha256']
        result['derived_history'] = projection.derived_history(plan['projection'], output / 'derived-history', budget)
    budget.remaining()
    save_receipt(output / 'capture.json', result)
    capture_pin = digest(read_receipt(output / 'capture.json'))
    budget.remaining()
    return capture_pin


def verify(plan_path, pin, output, capture_pin, *, history=False):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    plan = plan_read(plan_path, pin, history=history)
    budget = Budget(time.time() + 120 if history else plan['expires_at'])
    raw = read_receipt(output / 'capture.json')
    require(digest(raw) == capture_pin, 'CAPTURE_PIN')
    receipt = json.loads(raw)
    require(receipt['schema'] == 'fc-mesh-whole-state-capture-v2' and receipt['operation'] == plan['operation']
            and receipt['plan_sha256'] == pin and receipt['activation_permitted'] is False and
            receipt['source_sha256'] == plan['source_sha256'] and
            receipt['manifest_sha256'] == plan['manifest_sha256'] and receipt['expires_at'] == plan['expires_at'],
            'CAPTURE_BINDING')
    original = read_receipt(output / 'intent.json')
    require(digest(original) == receipt['source_manifest_sha256'], 'SOURCE_MANIFEST_PIN')
    intent = json.loads(original)
    require(intent['schema'] == 'fc-mesh-whole-state-intent-v2' and intent['operation'] == plan['operation'] and
            intent['plan_sha256'] == pin and intent['manifest_sha256'] == plan['manifest_sha256'] and
            intent['expires_at'] == plan['expires_at'] and intent['proofs'] == receipt['proofs'] and
            intent['source_databases'] == receipt['databases'] and
            intent['sqlite_normalization'] == 'COMMITTED_LOGICAL_SCHEMA; WAL_MERGED; SHM_EXCLUDED',
            'SOURCE_MANIFEST_BINDING')
    source_payload_match(plan, intent['source_inventory'], receipt['payload'])
    if plan['schema'] == 'fc-mesh-whole-state-plan-v2':
        require(receipt['projection_sha256'] == plan['projection_sha256'], 'CAPTURE_PROJECTION_CHANGED')
        projection.verify_derived(plan['projection'], receipt['derived_history'], output / 'derived-history', budget)
    require({path.name for path in (output / 'payload').iterdir()} == set(plan['roots']) and
            {path.name for path in (output / 'proofs').iterdir()} == {role + '.json' for role in plan['proofs']},
            'UNEXPECTED_DELIVERED_ENTRY')
    require(proofs_read(plan, budget, output / 'proofs', history=history) == receipt['proofs'], 'CLOSURE_CHANGED')
    history_binding(plan, receipt['payload'], output / 'proofs')
    require(state_inventory(plan, budget, output) == receipt['payload'],
            'DELIVERED_BYTES_MODES_CHANGED')
    for name, tables in plan['databases'].items():
        require(database_readback(output / 'payload' / name, tables, budget) == receipt['databases'][name],
                'DELIVERED_DATABASE_CHANGED')
    budget.remaining()
    return dict(result='WHOLE_STATE_VERIFIED_INACTIVE', operation=plan['operation'], capture_sha256=capture_pin,
                verification_mode='HISTORICAL_READ_ONLY' if history else 'ORIGINAL_WINDOW_READ_ONLY',
                activation_permitted=False, successor_admission='SEPARATE_EXECUTABLE_FENCE_GATE_REQUIRED',
                current_old_owner_fence='LIVE_READBACK_REQUIRED_BEFORE_ADMISSION')


def reconcile(plan_path, pin, output, *, history=False):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    plan = plan_read(plan_path, pin, history=history)
    budget = Budget(time.time() + 120 if history else plan['expires_at'])
    require(output.is_absolute() and output.resolve() == output and
            not any(path.is_symlink() for path in (output, *output.parents)), 'RECONCILE_OUTPUT_PATH')
    common = dict(operation=plan['operation'], plan_sha256=pin, activation_permitted=False,
                  verification_mode='HISTORICAL_READ_ONLY' if history else 'ORIGINAL_WINDOW_READ_ONLY',
                  successor_admission='SEPARATE_EXECUTABLE_FENCE_GATE_REQUIRED',
                  current_old_owner_fence='LIVE_READBACK_REQUIRED_BEFORE_ADMISSION')
    if not output.exists():
        budget.remaining()
        return dict(common, result='CAPTURE_NOT_STARTED')
    require(output.is_dir(), 'CAPTURE_OUTPUT_NOT_DIRECTORY')
    intent = output/'intent.json'
    if not intent.exists():
        require(not (output/'capture.json').exists(), 'CAPTURE_WITHOUT_INTENT')
        budget.remaining()
        return dict(common, result='PARTIAL_UNBOUND_CAPTURE_RETAINED')
    value = json.loads(read_receipt(intent))
    require(value['schema'] in ('fc-mesh-whole-state-intent-v1', 'fc-mesh-whole-state-intent-v2') and
            value['operation'] == plan['operation'] and value['plan_sha256'] == pin,
            'CAPTURE_INTENT_OWNER')
    terminal = output/'capture.json'
    delivered = output / 'proofs' if terminal.exists() or value['schema'] == 'fc-mesh-whole-state-intent-v2' else None
    require(value['proofs'] == proofs_read(plan, budget, delivered,
                                         history=history), 'CAPTURE_INTENT_PROOFS_CHANGED')
    if not terminal.exists():
        budget.remaining()
        return dict(common, result='PARTIAL_CAPTURE_RETAINED',
                    recovery='NEW_CAPTURE_ONLY_AFTER_LIVE_FENCE_READBACK; ORIGINAL_REMAINS_UNCHANGED')
    capture_pin = digest(read_receipt(terminal))
    result = verify(plan_path, pin, output, capture_pin, **({'history': True} if history else {}))
    budget.remaining()
    return dict(common, result=result['result'], capture_sha256=capture_pin,
                replayed_effects=False, repeated_capture=False)


def continue_capture(plan_path, pin, output):
    status = reconcile(plan_path, pin, output)
    if status['result'] == 'CAPTURE_NOT_STARTED':
        capture(plan_path, pin, output)
        return reconcile(plan_path, pin, output)
    require(status['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE', status['result'])
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('preflight', 'capture', 'verify', 'continue', 'reconcile'))
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--capture-sha256')
    parser.add_argument('--history', action='store_true', help='Read-only 120s verification; never extends original authority')
    args = parser.parse_args()
    require(not args.history or args.action in ('verify', 'reconcile'), 'HISTORY_CANNOT_AUTHORIZE_EFFECTS')
    if args.action == 'preflight':
        require(args.output is None and args.capture_sha256 is None, 'PREFLIGHT_HAS_NO_OUTPUT_CAPTURE')
        print(json.dumps(preflight(args.plan, args.plan_sha256)))
    elif args.action == 'capture':
        require(args.output is not None, 'CAPTURE_OUTPUT_REQUIRED')
        print(json.dumps(dict(capture_sha256=capture(args.plan, args.plan_sha256, args.output))))
    elif args.action in ('continue', 'reconcile'):
        require(args.output is not None, 'CAPTURE_OUTPUT_REQUIRED')
        require(args.capture_sha256 is None, 'RECONCILE_DERIVES_RETAINED_CAPTURE_PIN')
        action = continue_capture if args.action == 'continue' else reconcile
        print(json.dumps(action(args.plan, args.plan_sha256, args.output, **({'history': True} if args.history else {}))))
    else:
        require(args.output is not None, 'CAPTURE_OUTPUT_REQUIRED')
        print(json.dumps(verify(args.plan, args.plan_sha256, args.output, args.capture_sha256, history=args.history)))


if __name__ == '__main__':
    main()
