"""Bounded read-only ELF closure census of the already observed RU nginx master.

Main may stream this file to Python stdin; it never runs nginx, writes a file,
reads environment/key material, or discovers unrelated processes. An identity
change refuses the census rather than searching for a replacement process.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import time


PID = 794445
START_TICKS = '111965404'
EXPECTED = {
    '/usr/sbin/nginx': 'b98d977f4936e1be05f2ecffb10143c232b24c286d66882952b105fdce08f083',
    '/usr/lib/libcrypto.so.3': 'b737ff6c1e585ba6be514d17c84e2d8347921558c13db2fdb5513578797d8413',
    '/usr/lib/libssl.so.3': '3bb7fa63a3d6fb71884976bcda01c2fb2cf4145774cfa480ee8a509103c7093a',
    '/usr/lib/libpcre2-8.so.0.16.0': 'c5e37308ec7231b700cebdcf2b49cc0572a4b4631e03da9921fc33e4bc970f6e',
    '/usr/lib/libz.so.1.3.2': 'a1e2c03dcdedba98a06a00cadfb67a0e0b1cd93986860ec0c5ce66e789c44e57',
}
LIMIT = 16 * 1024 * 1024


def require(condition, code):
    if not condition:
        raise ValueError(code)


def stable(info):
    return tuple(getattr(info, field) for field in (
        'st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink', 'st_size',
        'st_mtime_ns', 'st_ctime_ns'))


def read(path, maximum=LIMIT, virtual=False):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, 'FILE_BOUND')
        raw = stream.read(maximum + 1)
        require(len(raw) <= maximum and stable(before) == stable(os.fstat(stream.fileno())), 'FILE_CHANGED')
        require(virtual or len(raw) == before.st_size, 'FILE_SIZE')
    return raw, before


def elf(raw):
    require(len(raw) >= 64 and raw[:6] == b'\x7fELF\x02\x01', 'ELF64_LITTLE_ENDIAN_REQUIRED')
    header = struct.unpack_from('<16sHHIQQQIHHHHHH', raw)
    offset, size, count = header[5], header[9], header[10]
    require(size == 56 and 0 < count <= 128 and offset + size * count <= len(raw), 'ELF_HEADERS')
    segments = [struct.unpack_from('<IIQQQQQQ', raw, offset + index * size) for index in range(count)]
    interpreter, needed, string_table = None, [], None
    for kind, flags, file_offset, address, physical, file_size, memory_size, alignment in segments:
        require(file_offset + file_size <= len(raw), 'ELF_SEGMENT')
        if kind == 3:
            require(interpreter is None and 1 < file_size <= 256, 'ELF_INTERPRETER')
            value = raw[file_offset:file_offset + file_size]
            require(value.endswith(b'\0') and b'\0' not in value[:-1], 'ELF_INTERPRETER')
            interpreter = value[:-1].decode('ascii')
        if kind == 2:
            require(file_size % 16 == 0 and file_size <= 65536, 'ELF_DYNAMIC')
            for entry in range(file_offset, file_offset + file_size, 16):
                tag, value = struct.unpack_from('<QQ', raw, entry)
                if tag == 0:
                    break
                if tag == 1:
                    needed.append(value)
                if tag == 5:
                    string_table = value
                require(tag not in (15, 29), 'ELF_RPATH_REQUIRES_SEPARATE_REVIEW')
    names = []
    if needed:
        require(string_table is not None and len(needed) <= 32, 'ELF_STRTAB')
        tables = [segment[2] + string_table - segment[3] for segment in segments
                  if segment[0] == 1 and segment[3] <= string_table < segment[3] + segment[5]]
        require(len(tables) == 1, 'ELF_STRTAB_MAPPING')
        for relative in needed:
            start = tables[0] + relative
            end = raw.find(b'\0', start, min(start + 256, len(raw)))
            require(0 <= start < end, 'ELF_NEEDED_STRING')
            name = raw[start:end].decode('ascii')
            require(re.fullmatch(r'[A-Za-z0-9_.+-]+', name) is not None, 'ELF_NEEDED_NAME')
            names.append(name)
    return dict(interpreter=interpreter, needed=names)


def process():
    raw, info = read('/proc/' + str(PID) + '/stat', 4096, virtual=True)
    start = raw.decode().rsplit(')', 1)[1].split()[19]
    require(start == START_TICKS, 'PROCESS_GENERATION_CHANGED')
    prefix = '/proc/' + str(PID)
    require(os.readlink(prefix + '/exe') == '/usr/sbin/nginx', 'PROCESS_EXECUTABLE_CHANGED')
    return dict(pid=PID, start_ticks=start, mount_namespace=os.readlink(prefix + '/ns/mnt'),
                network_namespace=os.readlink(prefix + '/ns/net'))


def inventory():
    deadline = time.monotonic() + 25
    identity = process()
    prefix = '/proc/' + str(PID) + '/root'
    raw_maps, ignored = read('/proc/' + str(PID) + '/maps', 131072, virtual=True)
    paths = set()
    for line in raw_maps.decode().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and 'x' in fields[1] and fields[5].startswith('/'):
            path = fields[5]
            require(re.fullmatch(r'/(?:usr/)?(?:lib|sbin)/[A-Za-z0-9_./+-]+', path) is not None and
                    '..' not in Path(path).parts, 'UNREVIEWED_MAPPED_PATH')
            paths.add(path)
    require(set(EXPECTED) <= paths and len(paths) <= 32, 'MAPPED_CLOSURE')
    files, identities, total = {}, {}, 0
    for path in sorted(paths):
        require(time.monotonic() < deadline, 'DEADLINE')
        raw, info = read(prefix + path)
        total += len(raw)
        require(total <= 64 * 1024 * 1024 and info.st_uid == 0 and not info.st_mode & 0o022, 'FILE_BINDING')
        checksum = hashlib.sha256(raw).hexdigest()
        require(path not in EXPECTED or checksum == EXPECTED[path], 'OBSERVED_GENERATION_CHANGED')
        files[path] = dict(sha256=checksum, bytes=len(raw), uid=info.st_uid, gid=info.st_gid,
                           mode=stat.S_IMODE(info.st_mode), elf=elf(raw), read_path=prefix + path)
        identities[path] = (info.st_dev, info.st_ino)
    interpreter = files['/usr/sbin/nginx']['elf']['interpreter']
    require(interpreter is not None, 'DYNAMIC_INTERPRETER_REQUIRED')
    info = os.stat(prefix + interpreter)
    matches = [path for path, identity_pair in identities.items() if identity_pair == (info.st_dev, info.st_ino)]
    require(len(matches) == 1, 'INTERPRETER_NOT_MAPPED')
    loader = matches[0]
    aliases = {}
    directories = {str(Path(path).parent) for path in paths} | {str(Path(interpreter).parent)}
    for name in sorted({name for item in files.values() for name in item['elf']['needed']}):
        matches = set()
        for directory in directories:
            try:
                info = os.stat(prefix + directory + '/' + name)
            except FileNotFoundError:
                continue
            matches.update(path for path, identity_pair in identities.items()
                           if identity_pair == (info.st_dev, info.st_ino))
        require(len(matches) == 1, 'NEEDED_NOT_UNIQUELY_MAPPED')
        aliases[name] = matches.pop()
    require(process() == identity and time.monotonic() < deadline, 'PROCESS_CHANGED_OR_DEADLINE')
    return dict(schema='fc-ru-nginx-elf-capsule-v1', result='OBSERVED_NOT_EXECUTED', process=identity,
                loader=loader, interpreter=interpreter, files=files, aliases=aliases,
                maps_sha256=hashlib.sha256(raw_maps).hexdigest(), production_qualified=False,
                writes_requested=False, private_key_bytes_read=False)


if __name__ == '__main__':
    try:
        print(json.dumps(inventory(), sort_keys=True))
    except Exception as error:
        print(json.dumps(dict(result='REFUSED', error_type=type(error).__name__,
                              reason=str(error) if isinstance(error, ValueError) else 'OS_OR_PARSE_ERROR',
                              writes_requested=False, production_qualified=False), sort_keys=True))
        raise SystemExit(1) from None
