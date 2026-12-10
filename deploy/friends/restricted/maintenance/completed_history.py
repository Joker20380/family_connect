"""Bound the hot completion ledger without forgetting native operation identities."""
from contextlib import contextmanager
import os
import re
import shutil
import sqlite3
import stat

from credential_renewal import atomic, canonical, digest, parse, private_directory, read_private, require

HOT_LIMIT = 128
ZERO = '0' * 64


def sync(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


@contextmanager
def database(state, *, create=False):
    root = state/'completion-history'
    marker = root/'initialized.json'
    path = root/'completed.sqlite3'
    if not root.exists():
        require(create, 'COMPLETION_HISTORY_MISSING')
        root.mkdir(mode=0o700)
        sync(state)
    private_directory(root)
    established = marker.exists()
    if established:
        require(parse(read_private(marker)) == dict(schema=1, purpose='NATIVE_COMPLETED_OPERATION_INDEX'),
                'COMPLETION_HISTORY_BINDING')
        require(path.exists() and path.stat().st_size >= 4096, 'COMPLETION_HISTORY_MISSING')
    for candidate in (path, root/'completed.sqlite3-journal'):
        if candidate.exists() or candidate.is_symlink():
            info = candidate.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and
                    not info.st_mode & 0o077 and info.st_nlink == 1, 'COMPLETION_HISTORY_PATH')
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    os.close(descriptor)
    connection = sqlite3.connect(path, timeout=5, isolation_level=None)
    try:
        connection.execute('PRAGMA synchronous=FULL')
        connection.execute('PRAGMA journal_mode=DELETE')
        connection.execute('PRAGMA cache_size=-1024')
        if not established:
            require(create, 'COMPLETION_HISTORY_UNINITIALIZED')
            connection.execute('BEGIN IMMEDIATE')
            connection.execute('CREATE TABLE IF NOT EXISTS operations '
                               '(operation TEXT PRIMARY KEY, receipt BLOB NOT NULL, sha256 TEXT NOT NULL, '
                               'sequence INTEGER UNIQUE NOT NULL, previous TEXT NOT NULL, chain TEXT NOT NULL)')
            connection.execute('CREATE TABLE IF NOT EXISTS checkpoint '
                               '(id INTEGER PRIMARY KEY CHECK(id=1), sequence INTEGER NOT NULL, chain TEXT NOT NULL)')
            connection.execute('INSERT OR IGNORE INTO checkpoint VALUES (1,0,?)', (ZERO,))
            connection.commit()
            sync(root)
            atomic(marker, canonical(dict(schema=1, purpose='NATIVE_COMPLETED_OPERATION_INDEX')))
        sequence, chain = connection.execute('SELECT sequence,chain FROM checkpoint WHERE id=1').fetchone()
        if sequence:
            last = connection.execute('SELECT * FROM operations WHERE sequence=?', (sequence,)).fetchone()
            require(last is not None and checked(last)[1] == chain, 'COMPLETION_HISTORY_CHECKPOINT')
        else:
            require(chain == ZERO, 'COMPLETION_HISTORY_CHECKPOINT')
        yield connection
    finally:
        connection.close()


def checked(row):
    operation, raw, checksum, sequence, previous, chain = row
    require(re.fullmatch('[a-z0-9-]{16,96}', operation) is not None and
            len(raw) <= 4096 and digest(raw) == checksum and
            chain == digest(canonical(dict(operation=operation, sha256=checksum,
                sequence=sequence, previous=previous))), 'COMPLETION_HISTORY_INTEGRITY')
    value = parse(raw)
    require(value['result'] == 'CLEANED', 'COMPLETION_HISTORY_UNSETTLED')
    return value, chain


def lookup(state, operation):
    hot = parse(read_private(state/'completed.json')) if (state/'completed.json').exists() else {}
    archived = None
    if (state/'completion-history').exists():
        with database(state) as connection:
            row = connection.execute('SELECT * FROM operations WHERE operation=?', (operation,)).fetchone()
            if row is not None:
                archived = checked(row)[0]
    if operation in hot:
        require(archived is None or hot[operation] == archived, 'COMPLETION_HISTORY_CONFLICT')
        return hot[operation]
    return archived


def compact(state):
    if (state/'completion-history').exists():
        with database(state):
            pass
    path = state/'completed.json'
    if not path.exists():
        return {}
    raw = read_private(path)
    hot = parse(raw)
    if len(hot) <= HOT_LIMIT:
        return hot
    owner = parse(read_private(state/'owner.json')) if (state/'owner.json').exists() else None
    candidates = sorted((name for name, value in hot.items() if value.get('result') == 'CLEANED' and
                         (owner is None or owner['operation_id'] != name)),
                        key=lambda name: (hot[name]['timestamp'], name))[:len(hot) - HOT_LIMIT]
    if not candidates:
        return hot
    require(shutil.disk_usage(state).free >= 16 * 1024 * 1024, 'COMPLETION_HISTORY_DISK_RESERVE')
    for name in candidates:
        require(re.fullmatch('[a-z0-9-]{16,96}', name) is not None, 'OPERATION_ID')
        root = state/'archive'/name
        private_directory(root)
        manifest_raw = read_private(root/'archive-manifest.json')
        manifest = parse(manifest_raw)
        require(digest(canonical(manifest)) == hot[name]['manifest_sha256'], 'ARCHIVE_HASH_MISMATCH')
        require(set(item.name for item in root.iterdir()) == {*manifest, 'archive-manifest.json'}, 'ARCHIVE_HASH_MISMATCH')
        for filename, expected in manifest.items():
            require('/' not in filename and filename not in ('.', '..'), 'ARCHIVE_PATH')
            require(digest(read_private(root/filename)) == expected, 'ARCHIVE_HASH_MISMATCH')
    with database(state, create=True) as connection:
        connection.execute('BEGIN IMMEDIATE')
        try:
            sequence, previous = connection.execute('SELECT sequence,chain FROM checkpoint WHERE id=1').fetchone()
            for name in candidates:
                row = connection.execute('SELECT * FROM operations WHERE operation=?', (name,)).fetchone()
                if row is not None:
                    require(checked(row)[0] == hot[name], 'COMPLETION_HISTORY_CONFLICT')
                    continue
                receipt = canonical(hot[name])
                checksum = digest(receipt)
                sequence += 1
                chain = digest(canonical(dict(operation=name, sha256=checksum, sequence=sequence, previous=previous)))
                connection.execute('INSERT INTO operations VALUES (?,?,?,?,?,?)',
                                   (name, receipt, checksum, sequence, previous, chain))
                previous = chain
            connection.execute('UPDATE checkpoint SET sequence=?,chain=? WHERE id=1', (sequence, previous))
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        for name in candidates:
            require(checked(connection.execute('SELECT * FROM operations WHERE operation=?', (name,)).fetchone())[0]
                    == hot[name], 'COMPLETION_HISTORY_READBACK')
    require(read_private(path) == raw, 'COMPLETION_HISTORY_CONCURRENT_WRITE')
    retained = {name: value for name, value in hot.items() if name not in candidates}
    atomic(path, canonical(retained))
    return retained


def verify(state):
    with database(state) as connection:
        require(connection.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'COMPLETION_HISTORY_INTEGRITY')
        previous, count = ZERO, 0
        for row in connection.execute('SELECT * FROM operations ORDER BY sequence'):
            count += 1
            require(row[3] == count and row[4] == previous, 'COMPLETION_HISTORY_CHAIN')
            unused, previous = checked(row)
        require(connection.execute('SELECT sequence,chain FROM checkpoint WHERE id=1').fetchone() ==
                (count, previous), 'COMPLETION_HISTORY_CHECKPOINT')
        return dict(result='COMPLETED_HISTORY_VERIFIED', operations=count, chain=previous)
