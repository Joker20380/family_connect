"""Durable, lossless archival of explicitly settled successor runtime records."""
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import zlib

from scripts.mesh_http_retirement import read, require, save, sync_directory

MAX_BATCH_BYTES = 32 * 1024 * 1024
MAX_BATCH_RECORDS = 32
RESERVE_BYTES = 128 * 1024 * 1024
ZERO = '0' * 64


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def directory(path):
    require(path.is_absolute() and path == path.resolve(), 'HISTORY_PATH')
    for parent in (path, *path.parents):
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
                'HISTORY_DIRECTORY_OWNER')


def relative(root, path):
    name = str(path.relative_to(root))
    require(path == path.resolve() and path != root and not path.is_symlink(), 'HISTORY_PATH')
    return name


def archive_name(name):
    require(type(name) is str and name and '\x00' not in name and
            all(part not in ('', '.', '..') for part in name.split('/')), 'HISTORY_ARCHIVE_PATH')
    return name


class History:
    def __init__(self, root, stream, effect_id):
        self.root = Path(root)
        require(stream in ('coordinator', 'paid', 'chat', 'directory', 'load', 'rpc'), 'HISTORY_STREAM')
        self.folder = self.root / 'records/history' / stream
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory(self.folder)
        sync_directory(self.folder.parent)
        sync_directory(self.root / 'records')
        self.effect_id = effect_id
        self.stream = stream
        self.path = self.folder / 'archive.sqlite3'

    @contextmanager
    def database(self):
        marker = self.folder / 'identity.json'
        identity = dict(schema='fc-mesh-runtime-history-v1', effect_id=self.effect_id, stream=self.stream)
        established = marker.exists()
        if established:
            require(json.loads(read(marker)) == identity, 'HISTORY_ADMISSION_CHANGED')
            require(self.path.exists() and self.path.stat().st_size >= 4096, 'HISTORY_DATABASE_MISSING')
        for path in (self.path, Path(str(self.path) + '-journal')):
            if path.exists() or path.is_symlink():
                info = path.lstat()
                require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and
                        not info.st_mode & 0o077 and info.st_nlink == 1, 'HISTORY_DATABASE_OWNER')
        descriptor = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(descriptor)
        connection = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            connection.execute('PRAGMA synchronous=FULL')
            connection.execute('PRAGMA journal_mode=DELETE')
            connection.execute('PRAGMA cache_size=-2048')
            connection.execute('PRAGMA temp_store=FILE')
            if established:
                require(connection.execute('SELECT effect,stream FROM checkpoint WHERE id=1').fetchone() ==
                        (self.effect_id, self.stream), 'HISTORY_ADMISSION_CHANGED')
                connection.execute('CREATE INDEX IF NOT EXISTS batches_pending ON batches(generation) WHERE cleaned=0')
                yield connection
                return
            connection.execute('BEGIN IMMEDIATE')
            connection.execute('CREATE TABLE IF NOT EXISTS checkpoint '
                               '(id INTEGER PRIMARY KEY CHECK(id=1), effect TEXT NOT NULL, stream TEXT NOT NULL, '
                               'generation INTEGER NOT NULL, chain TEXT NOT NULL, scrub INTEGER NOT NULL)')
            connection.execute('CREATE TABLE IF NOT EXISTS batches '
                               '(generation INTEGER PRIMARY KEY, previous TEXT NOT NULL, checksum TEXT NOT NULL, '
                               'chain TEXT NOT NULL, payload BLOB NOT NULL, cleaned INTEGER NOT NULL)')
            connection.execute('CREATE TABLE IF NOT EXISTS retired '
                               '(name TEXT PRIMARY KEY, generation INTEGER NOT NULL) WITHOUT ROWID')
            connection.execute('CREATE INDEX IF NOT EXISTS batches_pending ON batches(generation) WHERE cleaned=0')
            connection.execute('INSERT OR IGNORE INTO checkpoint VALUES (1,?,?,0,?,0)',
                               (self.effect_id, self.stream, ZERO))
            current = connection.execute('SELECT effect,stream FROM checkpoint WHERE id=1').fetchone()
            require(current == (self.effect_id, self.stream), 'HISTORY_ADMISSION_CHANGED')
            connection.commit()
            sync_directory(self.folder)
            save(marker, identity)
            yield connection
        finally:
            connection.close()

    def archive_header(self, row):
        generation, previous, checksum, chain, payload, cleaned = row
        require(len(payload) <= MAX_BATCH_BYTES, 'HISTORY_ARCHIVE_SIZE')
        require(digest(payload) == checksum and chain == digest(canonical(
            dict(generation=generation, previous=previous, checksum=checksum,
                 effect_id=self.effect_id, stream=self.stream))), 'HISTORY_ARCHIVE_INTEGRITY')

    def unpack(self, row):
        self.archive_header(row)
        payload = row[4]
        decompressor = zlib.decompressobj()
        raw = decompressor.decompress(payload, MAX_BATCH_BYTES + 1)
        require(len(raw) <= MAX_BATCH_BYTES and decompressor.eof and not decompressor.unused_data and
                not decompressor.unconsumed_tail, 'HISTORY_ARCHIVE_SIZE')
        value = json.loads(raw)
        require(value['schema'] == 'fc-mesh-runtime-history-v1' and
                value['effect_id'] == self.effect_id and value['stream'] == self.stream and
                0 < len(value['records']) <= MAX_BATCH_RECORDS, 'HISTORY_ARCHIVE_BINDING')
        for record in value['records']:
            require(record['files'] and record['settlement'], 'HISTORY_SETTLEMENT_REQUIRED')
            name = archive_name(record['name'])
            prefix = 'records/cycles/' if self.stream == 'coordinator' else 'records/publications/' + self.stream + '/'
            require(name.startswith(prefix) and '/' not in name[len(prefix):], 'HISTORY_ARCHIVE_PATH')
            self.settlement(record['settlement'])
            rpc_files = {}
            if self.stream == 'coordinator':
                proof = record['settlement']['history_settlement']
                require(proof['operation_id'] == Path(name).name, 'HISTORY_OPERATION_BINDING')
                for spelling, checksum in proof['rpc_files'].items():
                    filename = relative(self.root, Path(spelling))
                    require(re.fullmatch(r'records/rpc-[a-f0-9]{64}-(intent|result)\.json', filename) and
                            re.fullmatch('[a-f0-9]{64}', checksum), 'HISTORY_ARCHIVE_PATH')
                    rpc_files[filename] = checksum
            captured_rpc = {}
            captured_load = {}
            for filename, item in record['files'].items():
                require(archive_name(filename).startswith(name + '/') or filename in rpc_files,
                        'HISTORY_ARCHIVE_PATH')
                content = base64.b64decode(item['data'], validate=True)
                require(digest(content) == item['sha256'], 'HISTORY_ARCHIVE_FILE_INTEGRITY')
                if filename in rpc_files:
                    require(item['sha256'] == rpc_files[filename], 'HISTORY_RPC_BINDING')
                    captured_rpc[filename] = content
                if self.stream == 'load':
                    captured_load[filename[len(name)+1:]] = content
            if self.stream == 'load':
                self.load_settlement(Path(name).name, record['settlement'], captured_load)
            require(set(captured_rpc) == set(rpc_files), 'HISTORY_RPC_BINDING')
            for filename in captured_rpc:
                stem = filename.rsplit('-', 1)[0]
                require(stem + '-intent.json' in captured_rpc and stem + '-result.json' in captured_rpc,
                        'HISTORY_RPC_PAIR_REQUIRED')
                if not filename.endswith('-intent.json'):
                    continue
                intent = json.loads(captured_rpc[filename])
                terminal = json.loads(captured_rpc[stem + '-result.json'])
                request_pin = digest(canonical(intent['request']))
                require(stem == 'records/rpc-' + request_pin and intent['request_sha256'] == request_pin and
                        intent['effect_id'] == self.effect_id and
                        intent['request']['operation_id'] == Path(name).name and
                        terminal['intent_sha256'] == digest(captured_rpc[filename]), 'HISTORY_RPC_BINDING')
        return value

    def load_settlement(self, name, settlement, files):
        self.settlement(settlement)
        require(set(files) == {'intent.json', 'result.json', 'stdout', 'stderr'}, 'HISTORY_LOAD_FILES')
        intent = json.loads(files['intent.json'])
        require(intent['effect_id'] == self.effect_id and intent['sample_id'] == name and
                intent['business_replay'] is False and
                settlement['intent_sha256'] == digest(files['intent.json']) and
                settlement == json.loads(files['result.json']) and
                settlement['stdout_sha256'] == digest(files['stdout']) and
                settlement['stderr_sha256'] == digest(files['stderr']), 'HISTORY_LOAD_BINDING')

    def settlement(self, value):
        require(self.stream != 'rpc', 'RPC_HISTORY_VERIFIER_REQUIRED')
        if self.stream == 'coordinator':
            require(value.get('result') in ('NOOP', 'COMMITTED'), 'HISTORY_UNSETTLED')
            proof = value.get('history_settlement', {})
            require(proof.get('schema') == 'fc-mesh-cycle-settlement-v1', 'HISTORY_UNSETTLED')
            if value['result'] == 'COMMITTED':
                require(set(proof['cleaned']) == {'RU', 'NL', 'NL2'} and all(
                    item['result'] == 'CLEANED' and item['operation_id'] == proof['operation_id']
                    for item in proof['cleaned'].values()), 'HISTORY_UNSETTLED')
            else:
                require(not proof['cleaned'] and not proof['rpc_files'], 'HISTORY_UNSETTLED')
        elif self.stream == 'load':
            observed = value.get('value', {})
            require(value.get('effect_id') == self.effect_id and value.get('result') == 'LOAD_SAMPLE_COMPLETED' and
                    type(value.get('exit_code')) is int and value['exit_code'] == 0 and
                    type(observed.get('current')) is bool and
                    observed.get('result') == ('CURRENT' if observed['current'] else 'UNAVAILABLE'),
                    'HISTORY_LOAD_UNSETTLED')
        else:
            require(value.get('effect_id') == self.effect_id and value.get('value', {}).get('result') in
                    (self.stream.upper() + '_PUBLISHED', 'SKIPPED_MAINTENANCE'), 'HISTORY_UNSETTLED')

    def checkpoint(self, connection):
        generation, chain, scrub = connection.execute(
            'SELECT generation,chain,scrub FROM checkpoint WHERE id=1').fetchone()
        if generation:
            row = connection.execute('SELECT * FROM batches WHERE generation=?', (generation,)).fetchone()
            require(row is not None and row[3] == chain, 'HISTORY_CHECKPOINT_INTEGRITY')
            self.archive_header(row)
        else:
            require(chain == ZERO, 'HISTORY_CHECKPOINT_INTEGRITY')
        return generation, chain, scrub

    def cleanup(self, connection, row):
        value = self.unpack(row)
        for record in value['records']:
            for name, item in record['files'].items():
                path = self.root / name
                require(relative(self.root, path) == name, 'HISTORY_ARCHIVE_PATH')
                if path.exists() or path.is_symlink():
                    require(digest(read(path)) == item['sha256'], 'HISTORY_SOURCE_CHANGED')
                    path.unlink()
                    sync_directory(path.parent)
            path = self.root / record['name']
            require(relative(self.root, path) == record['name'], 'HISTORY_ARCHIVE_PATH')
            if path.is_dir():
                require(not list(path.iterdir()), 'HISTORY_UNACCOUNTED_FILE')
                path.rmdir()
                sync_directory(path.parent)
        connection.execute('UPDATE batches SET cleaned=1 WHERE generation=?', (row[0],))

    def recover(self, connection):
        generation, chain, scrub = self.checkpoint(connection)
        cursor = connection.execute('SELECT * FROM batches INDEXED BY batches_pending WHERE cleaned=0 ORDER BY generation')
        for row in cursor:
            self.cleanup(connection, row)
        if generation:
            selected = scrub % generation + 1
            row = connection.execute('SELECT * FROM batches WHERE generation=?', (selected,)).fetchone()
            require(row is not None, 'HISTORY_CHAIN_GAP')
            self.unpack(row)
            previous = ZERO if selected == 1 else connection.execute(
                'SELECT chain FROM batches WHERE generation=?', (selected - 1,)).fetchone()[0]
            require(row[1] == previous, 'HISTORY_CHAIN_BROKEN')
            connection.execute('UPDATE checkpoint SET scrub=? WHERE id=1', (selected,))
        return generation, chain

    def assert_active(self, connection, paths):
        for path in paths:
            name = relative(self.root, path)
            require(connection.execute('SELECT 1 FROM retired WHERE name=?', (name,)).fetchone() is None,
                    'HISTORY_RETIRED_REPLAY')

    def archive(self, connection, records):
        require(0 < len(records) <= MAX_BATCH_RECORDS, 'HISTORY_BATCH_BOUND')
        generation, previous = self.recover(connection)
        self.assert_active(connection, [record['path'] for record in records])
        require(shutil.disk_usage(self.root).free >= RESERVE_BYTES + 2 * MAX_BATCH_BYTES,
                'HISTORY_DISK_RESERVE')
        captured = []
        total = 0
        for record in records:
            require(record['settlement'] and record['files'], 'HISTORY_SETTLEMENT_REQUIRED')
            self.settlement(record['settlement'])
            files = {}
            for path in record['files']:
                raw = read(path)
                total += len(raw)
                require(total <= MAX_BATCH_BYTES // 2, 'HISTORY_BATCH_BOUND')
                files[relative(self.root, path)] = dict(sha256=digest(raw), data=base64.b64encode(raw).decode())
            captured.append(dict(name=relative(self.root, record['path']), files=files,
                                 settlement=record['settlement']))
        raw = canonical(dict(schema='fc-mesh-runtime-history-v1', effect_id=self.effect_id,
                             stream=self.stream, records=captured))
        require(len(raw) <= MAX_BATCH_BYTES, 'HISTORY_BATCH_BOUND')
        payload = zlib.compress(raw)
        checksum = digest(payload)
        chain = digest(canonical(dict(generation=generation + 1, previous=previous, checksum=checksum,
                                      effect_id=self.effect_id, stream=self.stream)))
        row = (generation + 1, previous, checksum, chain, payload, 0)
        self.unpack(row)
        connection.execute('BEGIN IMMEDIATE')
        try:
            require(self.checkpoint(connection)[:2] == (generation, previous), 'HISTORY_CONCURRENT_CHECKPOINT')
            connection.execute('INSERT INTO batches VALUES (?,?,?,?,?,?)', row)
            connection.executemany('INSERT INTO retired VALUES (?,?)',
                                   [(record['name'], generation + 1) for record in captured])
            connection.execute('UPDATE checkpoint SET generation=?,chain=? WHERE id=1', (generation + 1, chain))
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        stored = connection.execute('SELECT * FROM batches WHERE generation=?', (generation + 1,)).fetchone()
        self.cleanup(connection, stored)
        return generation + 1

    def verify(self):
        with self.database() as connection:
            require(connection.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'HISTORY_DATABASE_INTEGRITY')
            generation, chain, unused = self.checkpoint(connection)
            previous = ZERO
            count = 0
            for row in connection.execute('SELECT * FROM batches ORDER BY generation'):
                count += 1
                require(row[0] == count and row[1] == previous, 'HISTORY_CHAIN_BROKEN')
                value = self.unpack(row)
                for record in value['records']:
                    require(connection.execute('SELECT generation FROM retired WHERE name=?',
                                               (record['name'],)).fetchone() == (count,), 'HISTORY_REPLAY_INDEX')
                previous = row[3]
            require(count == generation and previous == chain, 'HISTORY_CHECKPOINT_INTEGRITY')
            return dict(generation=generation, chain=chain, result='ARCHIVES_VERIFIED')
