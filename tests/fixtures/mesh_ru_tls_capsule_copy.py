"""Main-streamed RU read-only six-ELF copy; stdout is a tar, never a remote file.

No subprocess, nginx execution, image repacking, filesystem write or key read.
Only the exact observed process generation and six public files are accepted.
All bytes and final process identity are checked before the first stdout byte.
"""

import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import time


PID = 794445
START_TICKS = '111965404'
INVENTORY_SHA256 = 'f38d83b883b043e04a2b81696fa9f9c6cfb794146937f677aae25e44199de7a5'
FILES = {
    '/lib/ld-musl-x86_64.so.1': ('38d022ce7425ff105ccfb53598f606e6e5f5f0a34bfbc793d65e6f34c9d72806', 670312),
    '/usr/lib/libcrypto.so.3': ('b737ff6c1e585ba6be514d17c84e2d8347921558c13db2fdb5513578797d8413', 4989712),
    '/usr/lib/libpcre2-8.so.0.16.0': ('c5e37308ec7231b700cebdcf2b49cc0572a4b4631e03da9921fc33e4bc970f6e', 784352),
    '/usr/lib/libssl.so.3': ('3bb7fa63a3d6fb71884976bcda01c2fb2cf4145774cfa480ee8a509103c7093a', 839544),
    '/usr/lib/libz.so.1.3.2': ('a1e2c03dcdedba98a06a00cadfb67a0e0b1cd93986860ec0c5ce66e789c44e57', 108376),
    '/usr/sbin/nginx': ('b98d977f4936e1be05f2ecffb10143c232b24c286d66882952b105fdce08f083', 1328864),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def identity():
    prefix = '/proc/' + str(PID)
    with open(prefix + '/stat', 'rb') as stream:
        raw = stream.read(4097)
    require(len(raw) <= 4096 and raw.decode().rsplit(')', 1)[1].split()[19] == START_TICKS, 'PROCESS_GENERATION_CHANGED')
    require(os.readlink(prefix + '/exe') == '/usr/sbin/nginx' and
            os.readlink(prefix + '/ns/mnt') == 'mnt:[4026533184]' and
            os.readlink(prefix + '/ns/net') == 'net:[4026531833]', 'PROCESS_BINDING_CHANGED')
    with open(prefix + '/maps', 'rb') as stream:
        raw = stream.read(131073)
    require(len(raw) <= 131072, 'MAPS_BOUND')
    paths = set()
    for line in raw.decode().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and 'x' in fields[1] and fields[5].startswith('/'):
            paths.add(fields[5])
    require(paths == set(FILES), 'ELF_CLOSURE_CHANGED')


def stable(info):
    return tuple(getattr(info, name) for name in ('st_dev', 'st_ino', 'st_mode', 'st_uid',
                 'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def collect():
    deadline = time.monotonic() + 25
    identity()
    contents, bindings = {}, {}
    for path, (checksum, size) in FILES.items():
        require(time.monotonic() < deadline, 'DEADLINE')
        descriptor = os.open('/proc/' + str(PID) + '/root' + path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(descriptor, 'rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_size == size and before.st_uid == 0 and
                    before.st_gid == 0 and not before.st_mode & 0o022 and before.st_nlink == 1, 'FILE_BINDING_CHANGED')
            raw = stream.read(size + 1)
            require(len(raw) == size and hashlib.sha256(raw).hexdigest() == checksum and
                    stable(before) == stable(os.fstat(stream.fileno())), 'FILE_BYTES_CHANGED')
        contents['rootfs' + path] = raw
        bindings[path] = dict(sha256=checksum, bytes=size, uid=before.st_uid, gid=before.st_gid,
                              mode=stat.S_IMODE(before.st_mode))
    require(sum(len(raw) for raw in contents.values()) < 9 * 1024 * 1024, 'TOTAL_BOUND')
    identity()
    require(time.monotonic() < deadline, 'DEADLINE')
    manifest = dict(schema='fc-ru-nginx-readonly-copy-v1', inventory_sha256=INVENTORY_SHA256,
                    process=dict(pid=PID, start_ticks=START_TICKS), files=bindings,
                    remote_writes=False, executable_started=False, production_qualified=False)
    contents['copy-manifest.json'] = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    return contents


def emit(contents, output):
    with tarfile.open(fileobj=output, mode='w|', format=tarfile.USTAR_FORMAT) as archive:
        for name, raw in sorted(contents.items()):
            entry = tarfile.TarInfo(name)
            entry.uid = entry.gid = entry.mtime = 0
            entry.mode = 0o500 if name.startswith('rootfs/') else 0o600
            entry.size = len(raw)
            archive.addfile(entry, io.BytesIO(raw))


if __name__ == '__main__':
    try:
        emit(collect(), sys.stdout.buffer)
    except Exception as error:
        reason = str(error) if isinstance(error, ValueError) else 'OS_OR_STREAM_FAILURE'
        print(json.dumps(dict(result='COPY_REFUSED', reason=reason, error_type=type(error).__name__,
                              remote_writes=False)), file=sys.stderr)
        raise SystemExit(1) from None
