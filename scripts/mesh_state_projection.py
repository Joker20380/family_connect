"""Explicit, closed-world state projection; runtime and derived data are not authority."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import stat

from scripts.mesh_http_retirement import digest, require

SCHEMA = 'fc-mesh-state-projection-v1'
TRANSFERS = {'authoritative', 'identity', 'history'}
KINDS = TRANSFERS | {'runtime', 'fence-evidence', 'retain-source', 'derived', 'partition'}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def relative(value):
    path = PurePosixPath(value)
    require(value == path.as_posix() and not path.is_absolute() and
            '..' not in path.parts and value not in ('', '.'), 'PROJECTION_RELATIVE_PATH:' + value)
    return path


def absolute(value):
    path = Path(value)
    require(path.is_absolute() and '..' not in path.parts and str(path) == value,
            'PROJECTION_ABSOLUTE_PATH:' + value)
    return path


def validate(projection, roots, databases):
    require(projection['schema'] == SCHEMA and projection['physical_target'] == 'NL1' and
            projection['logical_authority'] == 'RU', 'PROJECTION_SCOPE')
    require(projection['source_sha256'] == digest(Path(__file__).read_bytes()), 'PROJECTION_SOURCE_PIN')
    require(set(projection['roots']) == set(roots), 'PROJECTION_ROOT_SET')
    for label, root in projection['roots'].items():
        require(root['source'] == roots[label], 'PROJECTION_ROOT_SOURCE:' + label)
        absolute(root['source'])
        require(root['metadata']['kind'] == 'directory', 'PROJECTION_ROOT_TYPE:' + label)
        if any(name.startswith(label + '/') and entry['class'] in TRANSFERS | {'partition'}
               for name, entry in projection['entries'].items()):
            require(root['metadata']['uid'] == 0 and not root['metadata']['mode'] & 0o022,
                    'PROJECTION_AUTHORITY_ROOT:' + label)
    destinations = []
    for name, entry in projection['entries'].items():
        parts = relative(name).parts
        require(len(parts) >= 2 and parts[0] in roots, 'PROJECTION_CHILD:' + name)
        if len(parts) > 2:
            parent = '/'.join(parts[:-1])
            require(projection['entries'].get(parent, {}).get('class') == 'partition', 'PROJECTION_PARTITION_PARENT:' + name)
        require(entry['class'] in KINDS and entry['role'] and entry['producer'] and entry['barrier'],
                'PROJECTION_ROLE:' + name)
        require(entry['source'] == str(Path(roots[parts[0]]).joinpath(*parts[1:])), 'PROJECTION_SOURCE:' + name)
        require(type(entry['required']) is bool and entry['source_identity'] and entry['target_identity'],
                'PROJECTION_IDENTITY:' + name)
        require(entry['metadata']['kind'] in ('file', 'directory'), 'PROJECTION_TYPE:' + name)
        if entry['class'] in TRANSFERS:
            destination = relative(entry['destination'])
            require(destination.parts[0] in {'authoritative': ('state',), 'identity': ('identity', 'state'), 'history': ('history',)}[entry['class']],
                    'PROJECTION_DESTINATION_CLASS:' + name)
            destinations.append(destination)
            require(entry['content']['kind'] in ('opaque', 'json', 'sqlite', 'pem'), 'PROJECTION_CONTENT:' + name)
            require(entry['metadata']['uid'] == 0 and not entry['metadata']['mode'] & 0o022,
                    'PROJECTION_AUTHORITY_METADATA:' + name)
            require(entry['target_metadata']['uid'] == 0 and not entry['target_metadata']['mode'] & 0o022,
                    'PROJECTION_TARGET_AUTHORITY_METADATA:' + name)
            require((name in databases) == (entry['content']['kind'] == 'sqlite'), 'PROJECTION_SQLITE:' + name)
            if entry['metadata']['kind'] == 'directory':
                require(entry['completeness'] == 'recursive-final-inventory' and
                        set(entry['descendant_modes']) == {'file', 'directory'}, 'PROJECTION_SUBTREE:' + name)
                require(all(type(mode) is int and 0 < mode <= 0o777 and not mode & 0o022
                            for modes in entry['descendant_modes'].values() for mode in modes),
                        'PROJECTION_SUBTREE_METADATA:' + name)
        else:
            require(entry['destination'] is None, 'PROJECTION_NONPAYLOAD_DESTINATION:' + name)
            require(entry['disposition'] in ('verified-runtime-package', 'retain-source', 'regenerate-after-admission', 'partition'),
                    'PROJECTION_DISPOSITION:' + name)
            if entry['class'] == 'partition':
                require(entry['metadata']['kind'] == 'directory' and entry['disposition'] == 'partition',
                        'PROJECTION_PARTITION:' + name)
            if entry['class'] == 'runtime':
                require(len(entry['runtime_input_sha256']) == 64 and
                        entry['runtime_delivery'] == 'SEPARATE_VERIFIED_PACKAGE_REQUIRED', 'PROJECTION_RUNTIME_INPUT:' + name)
            if entry['class'] == 'derived':
                require(entry['disposition'] == 'regenerate-after-admission' and
                        entry['freshness'] == 'unavailable-until-new-valid-sample' and entry['binding'],
                        'PROJECTION_DERIVED_POLICY:' + name)
                require(entry['metadata']['kind'] == 'file' and entry['target_identity']['name'] and
                        entry['target_public_destination'] and entry['new_producer'], 'PROJECTION_DERIVED_TARGET:' + name)
                relative(entry['target_public_destination'])
    require(all(left != right and left not in right.parents and right not in left.parents
                for index, left in enumerate(destinations) for right in destinations[index + 1:]),
            'PROJECTION_TARGET_OVERLAP')
    require(set(databases) <= set(projection['entries']), 'PROJECTION_REQUIRED_DATABASES')
    for name in databases:
        require(projection['entries'][name]['required'] and
                projection['entries'][name]['class'] == 'authoritative', 'PROJECTION_REQUIRED_DATABASE:' + name)
    target = projection['target']
    absolute(target['root'])
    require(len(target['machine_id']) == 32 and target['api']['physical_gateway'] == '185.10.158.212',
            'PROJECTION_TARGET_HOST')
    require(target['api']['root'] == str(Path(projection['entries']['access/access.db']['destination']).parent),
            'PROJECTION_API_REGISTRY_MAPPING')
    relative(target['api']['notices_export'])
    require(target['api']['notices_export'] in [str(item) for item in destinations], 'PROJECTION_API_EXPORT_MAPPING')
    derived_names = [name.replace('/', '--') for name, entry in projection['entries'].items() if entry['class'] == 'derived']
    require(len(derived_names) == len(set(derived_names)), 'PROJECTION_DERIVED_NAME_COLLISION')
    return projection


def metadata(path, expected):
    require(not any(parent.is_symlink() for parent in (path, *path.parents)), 'PROJECTION_SYMLINK:' + str(path))
    info = path.lstat()
    kind = 'directory' if stat.S_ISDIR(info.st_mode) else 'file' if stat.S_ISREG(info.st_mode) else 'other'
    actual = dict(kind=kind, uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode))
    require(actual == expected and (kind != 'file' or info.st_nlink == 1), 'PROJECTION_METADATA:' + str(path))
    return info


def file_record(path, expected, budget, content=None):
    before = metadata(path, expected)
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino), 'PROJECTION_REPLACED:' + str(path))
        prefix = stream.read(32)
        stream.seek(0)
        while chunk := stream.read(1024 * 1024):
            budget.remaining()
            checksum.update(chunk)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    require(identity(before) == identity(after) == identity(current), 'PROJECTION_CHANGED:' + str(path))
    if content:
        require(not content.get('nonempty', False) or before.st_size > 0, 'PROJECTION_EMPTY:' + str(path))
        if content['kind'] == 'json':
            require(before.st_size <= 2 * 1024 * 1024, 'PROJECTION_JSON_SIZE:' + str(path))
            value = json.loads(path.read_bytes())
            require(isinstance(value, dict) and set(content.get('required_keys', ())) <= set(value),
                    'PROJECTION_JSON_SCHEMA:' + str(path))
        if content['kind'] == 'pem':
            require(prefix.startswith(b'-----BEGIN '), 'PROJECTION_PEM:' + str(path))
        if content['kind'] == 'sqlite':
            require(prefix.startswith(b'SQLite format 3\0'), 'PROJECTION_SQLITE_HEADER:' + str(path))
    require(identity(before) == identity(path.lstat()), 'PROJECTION_CHANGED:' + str(path))
    budget.remaining()
    return dict(expected, sha256=checksum.hexdigest(), size=before.st_size,
                sqlite=prefix.startswith(b'SQLite format 3\0'))


def bind_readback(entry, budget):
    binding = entry['binding']
    source = absolute(binding['source'])
    require(str(source) == entry['source'], 'PROJECTION_BIND_SOURCE')
    require(type(binding['pid']) is int and binding['pid'] > 0, 'PROJECTION_BIND_PID')
    proc = Path('/proc') / str(binding['pid'])
    require((proc / 'stat').read_text().rsplit(')', 1)[1].split()[19] == binding['start_ticks'],
            'PROJECTION_BIND_PROCESS')
    require(Path('/proc/sys/kernel/random/boot_id').read_text().strip() == binding['boot_id'], 'PROJECTION_BIND_BOOT')
    require((proc / 'cgroup').read_text() == binding['cgroup'], 'PROJECTION_BIND_CGROUP')
    destination = absolute(binding['destination'])
    visible = proc / 'root' / str(destination).lstrip('/')
    require(os.path.samestat(source.stat(), visible.stat()), 'PROJECTION_BIND_SOURCE_MISMATCH')
    require(digest((proc / 'mountinfo').read_bytes()) == binding['mountinfo_sha256'], 'PROJECTION_MOUNT_CHANGED')
    budget.remaining()


def children(path, budget):
    result = []
    with os.scandir(path) as entries:
        for entry in entries:
            budget.remaining()
            result.append(Path(entry.path))
    budget.remaining()
    return sorted(result)


def descendants(path, budget):
    for child in children(path, budget):
        yield child
        if stat.S_ISDIR(child.lstat().st_mode):
            yield from descendants(child, budget)


def inventory(projection, roots, budget, databases, delivered=False):
    records = {}

    def partition(prefix, root, expected):
        metadata(root, expected)
        entries = {Path(name).name: (name, entry) for name, entry in projection['entries'].items()
                   if str(PurePosixPath(name).parent) == prefix and
                   (not delivered or entry['class'] in TRANSFERS | {'partition'})}
        actual = {child.name for child in children(root, budget)}
        sidecars = {Path(name).name + suffix for name in databases if str(PurePosixPath(name).parent) == prefix
                    for suffix in ('-wal', '-shm')} if not delivered else set()
        unknown = actual - set(entries) - sidecars
        require(not unknown, 'PROJECTION_UNCLASSIFIED:' + prefix + ':' + ','.join(sorted(unknown)))
        for child_name, (name, entry) in sorted(entries.items()):
            budget.remaining()
            path = root / child_name
            require(child_name in actual or not entry['required'], 'PROJECTION_REQUIRED:' + name)
            if child_name not in actual:
                continue
            metadata(path, entry['metadata'])
            if entry['class'] == 'partition':
                records[name] = entry['metadata']
                partition(name, path, entry['metadata'])
                continue
            if entry['class'] not in TRANSFERS:
                if entry['class'] == 'derived':
                    bind_readback(entry, budget)
                continue
            if entry['metadata']['kind'] == 'file':
                records[name] = file_record(path, entry['metadata'], budget, entry['content'])
            else:
                records[name] = entry['metadata']
                for child in descendants(path, budget):
                    info = child.lstat()
                    kind = 'directory' if stat.S_ISDIR(info.st_mode) else 'file'
                    require(stat.S_IMODE(info.st_mode) in entry['descendant_modes'][kind],
                            'PROJECTION_DESCENDANT_MODE:' + str(child))
                    child_meta = dict(kind=kind, uid=entry['metadata']['uid'], gid=entry['metadata']['gid'],
                                      mode=stat.S_IMODE(info.st_mode))
                    metadata(child, child_meta)
                    key = name + '/' + child.relative_to(path).as_posix()
                    records[key] = child_meta if kind == 'directory' else file_record(child, child_meta, budget)
        if not delivered:
            for child_name in sorted(actual & sidecars):
                base_name = prefix + '/' + child_name[:-4]
                require(base_name in records, 'PROJECTION_ORPHAN_SQLITE_SIDECAR:' + child_name)
                entry = projection['entries'][base_name]
                record = file_record(root / child_name, entry['metadata'], budget)
                if child_name.endswith('-wal'):
                    records[prefix + '/' + child_name] = record

    for label, root_value in roots.items():
        expected = projection['roots'][label]['metadata']
        records[label + '/.'] = expected
        partition(label, Path(root_value), expected)
    budget.remaining()
    return records


def target_identity(entry):
    identity = entry['target_identity']
    account = pwd.getpwnam(identity['name'])
    require(account.pw_uid == identity['uid'] and account.pw_gid == identity['gid'], 'PROJECTION_TARGET_IDENTITY')
    return identity


def entry_for(projection, name):
    matches = [key for key in projection['entries'] if name == key or name.startswith(key + '/')]
    require(bool(matches), 'PROJECTION_UNMAPPED:' + name)
    key = max(matches, key=len)
    return key, projection['entries'][key]


def target_relative(projection, name):
    relative(name)
    key, entry = entry_for(projection, name)
    require(entry['class'] in TRANSFERS, 'PROJECTION_TARGET_NONSTATE:' + name)
    return Path(entry['destination']).joinpath(*PurePosixPath(name).parts[len(PurePosixPath(key).parts):])


def derived_history(projection, directory, budget):
    from scripts.mesh_http_retirement import sync_directory
    result = {}
    directory.mkdir(mode=0o700)
    for name, entry in projection['entries'].items():
        if entry['class'] != 'derived':
            continue
        bind_readback(entry, budget)
        source = Path(entry['source'])
        record = file_record(source, entry['metadata'], budget)
        before = source.stat()
        require(before.st_size <= 2 * 1024 * 1024, 'DERIVED_SNAPSHOT_SIZE')
        raw = source.read_bytes()
        require(digest(raw) == record['sha256'] and before.st_mtime_ns == source.stat().st_mtime_ns,
                'DERIVED_SNAPSHOT_CHANGED')
        destination = directory / name.replace('/', '--')
        with destination.open('xb') as copied:
            os.fchmod(copied.fileno(), 0o600)
            copied.write(raw)
            copied.flush()
            os.fsync(copied.fileno())
        os.utime(destination, ns=(before.st_atime_ns, before.st_mtime_ns))
        with destination.open('rb') as copied:
            os.fsync(copied.fileno())
        result[destination.name] = dict(source=name, sha256=record['sha256'], mtime_ns=before.st_mtime_ns,
                                       source_metadata=entry['metadata'], freshness='HISTORICAL_NOT_CURRENT',
                                       new_producer=entry['new_producer'], target_identity=entry['target_identity'])
    sync_directory(directory)
    budget.remaining()
    return result


def verify_derived(projection, records, directory, budget):
    expected = {name.replace('/', '--') for name, entry in projection['entries'].items() if entry['class'] == 'derived'}
    require(set(records) == expected == {path.name for path in directory.iterdir()}, 'DERIVED_HISTORY_SET')
    for name, record in records.items():
        path = directory / name
        copied = file_record(path, dict(kind='file', uid=0, gid=0, mode=0o600), budget)
        require(copied['sha256'] == record['sha256'] and path.stat().st_mtime_ns == record['mtime_ns'] and
                record['freshness'] == 'HISTORICAL_NOT_CURRENT', 'DERIVED_HISTORY_CHANGED')
        entry = projection['entries'][record['source']]
        require(entry['class'] == 'derived' and record['source_metadata'] == entry['metadata'] and
                record['target_identity'] == entry['target_identity'] and record['new_producer'] == entry['new_producer'],
                'DERIVED_HISTORY_BINDING')
    budget.remaining()
