"""Inspect a relocated, non-executable copy of the accepted amd64 runtime."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_system_python import verify_record_member

ACCEPTED_DISTRIBUTIONS = {
    'cffi': '2.1.1', 'cryptography': '46.0.7', 'lxmf': '1.1.1', 'pip': '25.1.1',
    'pycparser': '3.12', 'pyserial': '3.5', 'rns': '1.5.1',
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_regular(path, limit=128 * 1024**2):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as source:
        before = os.fstat(source.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, 'DEPENDENCY_READ_BOUND')
        raw = source.read(limit + 1)
        after = os.fstat(source.fileno())
    stamp = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_mode)
    require(len(raw) == before.st_size and stamp(before) == stamp(after) == stamp(path.lstat()),
            'DEPENDENCY_READ_CHANGED')
    return raw


def resolve(root, name, *, directory=False):
    require(name.startswith('/') and '..' not in PurePosixPath(name).parts, 'DEPENDENCY_PATH')
    pending = list(PurePosixPath(name).parts[1:])
    resolved = []
    links = []
    while pending:
        component = pending.pop(0)
        if component in ('', '.'):
            continue
        if component == '..':
            require(bool(resolved), 'DEPENDENCY_ESCAPE')
            resolved.pop()
            continue
        path = root.joinpath(*resolved, component)
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            target = str(path.readlink())
            links.append(dict(path='/' + '/'.join([*resolved, component]), target=target))
            require(len(links) <= 32, 'DEPENDENCY_LINK_LOOP')
            if target.startswith('/'):
                resolved = []
            pending = list(PurePosixPath(target).parts[(1 if target.startswith('/') else 0):]) + pending
        else:
            require(stat.S_ISDIR(info.st_mode) if pending or directory else stat.S_ISREG(info.st_mode), 'DEPENDENCY_TYPE')
            resolved.append(component)
    require(bool(resolved), 'DEPENDENCY_ROOT')
    return root.joinpath(*resolved), links


def elf(raw):
    if not raw.startswith(b'\x7fELF'):
        return None
    require(len(raw) >= 64 and raw[4:7] == b'\x02\x01\x01', 'ELF_CLASS_OR_ENDIAN')
    require(struct.unpack_from('<H', raw, 18)[0] == 62, 'ELF_ARCHITECTURE')
    offset = struct.unpack_from('<Q', raw, 32)[0]
    entry_size, count = struct.unpack_from('<HH', raw, 54)
    require(entry_size == 56 and count <= 256 and offset + entry_size * count <= len(raw), 'ELF_HEADERS')
    loads, dynamic, interpreter = [], [], None
    for index in range(count):
        kind, flags, start, virtual, physical, size, memory, alignment = struct.unpack_from('<IIQQQQQQ', raw, offset + index * entry_size)
        require(start + size <= len(raw), 'ELF_SEGMENT')
        if kind == 1:
            loads.append((virtual, start, size))
        elif kind == 2:
            require(size % 16 == 0, 'ELF_DYNAMIC_SIZE')
            dynamic = list(struct.iter_unpack('<qQ', raw[start:start+size]))
        elif kind == 3:
            require(interpreter is None and raw[start:start+size].endswith(b'\0'), 'ELF_INTERPRETER')
            interpreter = raw[start:start+size-1].decode('ascii')
    values = dict(dynamic)
    require(not any(kind in (1, 15, 29) for kind, value in dynamic) or 5 in values, 'ELF_STRTAB_MISSING')
    needed = []
    search = []
    if 5 in values:
        address, length = values[5], values.get(10, 0)
        candidates = [start + address - virtual for virtual, start, size in loads
                      if virtual <= address and address + length <= virtual + size]
        require(len(candidates) == 1 and length > 0, 'ELF_STRTAB')
        strings = raw[candidates[0]:candidates[0]+length]
        for kind, index in dynamic:
            if kind in (1, 15, 29):
                require(index < len(strings) and b'\0' in strings[index:], 'ELF_STRING')
                value = strings[index:].split(b'\0', 1)[0].decode('ascii')
                (needed if kind == 1 else search).append(value)
    return dict(interpreter=interpreter, needed=needed, search=search, architecture='amd64')


def records(root, site):
    directory, links = resolve(root, site, directory=True)
    require(not links, 'RECORD_SITE_LINK')
    result = []
    for metadata_directory in sorted(directory.iterdir()):
        if not metadata_directory.name.endswith('.dist-info'):
            continue
        require(stat.S_ISDIR(metadata_directory.lstat().st_mode), 'RECORD_METADATA_DIRECTORY')
        record = metadata_directory / 'RECORD'
        metadata = read_regular(record.with_name('METADATA'), 4 * 1024**2).decode()
        names = re.findall(r'^Name: (.+)$', metadata, re.M)
        versions = re.findall(r'^Version: (.+)$', metadata, re.M)
        require(len(names) == len(versions) == 1, 'RECORD_METADATA')
        name, version = names[0], versions[0]
        checked = {}
        for filename, encoded, size in csv.reader(io.StringIO(read_regular(record, 4 * 1024**2).decode())):
            path = PurePosixPath(filename)
            require(not path.is_absolute(), 'RECORD_ABSOLUTE_PATH')
            normalized = list(PurePosixPath(site).parts[1:])
            for component in path.parts:
                if component == '..':
                    require(bool(normalized), 'RECORD_ESCAPE')
                    normalized.pop()
                elif component != '.':
                    normalized.append(component)
            target = '/' + '/'.join(normalized)
            require(target.startswith('/opt/basic-python/'), 'RECORD_VENV_ESCAPE')
            actual, links = resolve(root, target)
            require(not links, 'RECORD_SYMLINK')
            if not encoded:
                require(path.name == 'RECORD' or path.suffix == '.pyc', 'RECORD_UNHASHED_CODE')
                continue
            require(target not in checked, 'RECORD_DUPLICATE_MEMBER')
            kind, expected = encoded.split('=', 1)
            raw = read_regular(actual)
            checked[target] = verify_record_member(raw, kind, expected, int(size), name)
        require(bool(checked), 'RECORD_EMPTY')
        result.append(dict(name=name, version=version, members=checked))
    require(bool(result), 'RECORDS_MISSING')
    return result


def inspect(root):
    root = Path(root).resolve(strict=True)
    result = dict(schema=1, executable=False, files={}, links={}, elf={}, shebangs={}, missing=[])
    started = time.monotonic()
    total = 0
    for path in sorted(root.rglob('*')):
        require(time.monotonic() - started < 120 and len(result['files']) + len(result['links']) < 16384,
                'DEPENDENCY_INVENTORY_BOUND')
        name = '/' + path.relative_to(root).as_posix()
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            result['links'][name] = str(path.readlink())
            continue
        if stat.S_ISDIR(info.st_mode):
            continue
        require(stat.S_ISREG(info.st_mode), 'SOFTWARE_SPECIAL_FILE')
        raw = read_regular(path)
        total += len(raw)
        require(total <= 768 * 1024**2, 'DEPENDENCY_TOTAL_BOUND')
        result['files'][name] = dict(sha256=hashlib.sha256(raw).hexdigest(), size=len(raw), mode=stat.S_IMODE(info.st_mode))
        native = elf(raw)
        if native:
            require(not native['search'], 'ELF_SEARCH_PATH_REQUIRES_EXPLICIT_CONTRACT:' + name)
            edges = []
            for library in ([native['interpreter']] if native['interpreter'] else []) + native['needed']:
                require(library.startswith('/') or '/' not in library, 'ELF_LIBRARY_PATH')
                choices = [library] if library.startswith('/') else [prefix + library for prefix in
                    ('/lib/x86_64-linux-gnu/', '/usr/lib/x86_64-linux-gnu/')]
                found = None
                for choice in choices:
                    try:
                        target, links = resolve(root, choice)
                    except FileNotFoundError:
                        continue
                    found = dict(request=library, path='/' + target.relative_to(root).as_posix(), links=links)
                    break
                if found is None:
                    result['missing'].append(dict(consumer=name, library=library, searched=choices))
                else:
                    edges.append(found)
            result['elf'][name] = dict(**native, edges=edges)
        elif raw.startswith(b'#!'):
            result['shebangs'][name] = raw.split(b'\n', 1)[0][2:].decode('utf-8')
    result['distributions'] = records(root, '/opt/basic-python/lib/python3.14/site-packages')
    require(len(result['distributions']) == len(ACCEPTED_DISTRIBUTIONS) and
            {row['name']: row['version'] for row in result['distributions']} == ACCEPTED_DISTRIBUTIONS,
            'ACCEPTED_DISTRIBUTIONS_CHANGED')
    configuration, links = resolve(root, '/opt/basic-python/pyvenv.cfg')
    require(not links, 'VENV_CONFIGURATION_LINK')
    settings = dict(line.split(' = ', 1) for line in read_regular(configuration, 16384).decode().splitlines() if line)
    require(settings.get('home') == '/usr/bin' and settings.get('include-system-site-packages') == 'false' and
            settings.get('version') == '3.14.4' and settings.get('executable') == '/usr/bin/python3.14',
            'VENV_CONFIGURATION')
    interpreter, chain = resolve(root, '/opt/basic-python/bin/python')
    require(interpreter == root / 'usr/bin/python3.14', 'VENV_INTERPRETER')
    require('/usr/lib/python3.14/encodings/__init__.py' in result['files'] and
            '/usr/lib/python3.14/os.py' in result['files'], 'VENV_STDLIB')
    for name, value in result['shebangs'].items():
        if name.startswith('/opt/basic-python/bin/'):
            require(value.startswith('/opt/basic-python/bin/python') and len(value.split()) == 1, 'VENV_SHEBANG')
            resolved, ignored = resolve(root, value)
            require(resolved == interpreter, 'VENV_SHEBANG_INTERPRETER')
    result['venv'] = dict(configuration=settings, interpreter='/usr/bin/python3.14', links=chain,
                         interpreter_sha256=result['files']['/usr/bin/python3.14']['sha256'])
    result['native_closed'] = not result['missing']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    value = inspect(args.root)
    with args.out.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
    require(value['native_closed'], 'NATIVE_DEPENDENCY_CLOSURE_OPEN')


if __name__ == '__main__':
    main()
