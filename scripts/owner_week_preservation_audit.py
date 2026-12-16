"""Finite read-only host audit. Progress digests exist only after a stable EOF."""

import hashlib
import ctypes
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import uuid

BUDGET_SECONDS = 180
HARD_GRACE_SECONDS = 10
CLEANUP_SECONDS = 15
BLOCK_BYTES = 4 * 1024 * 1024
BASE = Path('/mnt/data/family-connect-work')


def identity(metadata):
    return {name: getattr(metadata, name) for name in
            ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_uid', 'st_gid')}


def decoded_cas_blocks(descriptor, entry, check):
    with os.fdopen(os.dup(descriptor), 'rb') as stream:
        raw = stream.read(128 * 1024 + 1)
    if len(raw) > 128 * 1024:
        raise ValueError('HOST_AUDIT_CAS_MANIFEST_LIMIT')
    manifest = json.loads(raw)
    expected = entry['expected']
    if manifest['decoded_sha256'] != expected['sha256'] or manifest['decoded_bytes'] != expected['decoded_bytes']:
        raise ValueError('HOST_AUDIT_CAS_EXPECTED_DIGEST')
    library = ctypes.CDLL('libzstd.so.1')
    library.ZSTD_decompress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
    library.ZSTD_decompress.restype = ctypes.c_size_t
    library.ZSTD_isError.argtypes = [ctypes.c_size_t]
    library.ZSTD_isError.restype = ctypes.c_uint
    destination = ctypes.create_string_buffer(BLOCK_BYTES)
    for checksum in manifest['chunks']:
        check()
        if len(checksum) != 64 or any(character not in '0123456789abcdef' for character in checksum):
            raise ValueError('HOST_AUDIT_CAS_CHUNK_NAME')
        path = Path(entry['cas_store'])/(checksum+'.zst')
        if path.resolve(strict=True) != path:
            raise ValueError('HOST_AUDIT_CAS_SYMLINK')
        with path.open('rb') as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= 2 * BLOCK_BYTES:
                raise ValueError('HOST_AUDIT_CAS_CHUNK_SIZE')
            compressed = stream.read(2 * BLOCK_BYTES + 1)
            if identity(os.fstat(stream.fileno())) != identity(before) or identity(path.lstat()) != identity(before):
                raise ValueError('HOST_AUDIT_CAS_CHUNK_CHANGED')
        decoded_size = library.ZSTD_decompress(destination, BLOCK_BYTES, compressed, len(compressed))
        if library.ZSTD_isError(decoded_size) or not 0 < decoded_size <= BLOCK_BYTES:
            raise ValueError('HOST_AUDIT_CAS_DECODE')
        block = destination.raw[:decoded_size]
        if hashlib.sha256(block).hexdigest() != checksum:
            raise ValueError('HOST_AUDIT_CAS_CHUNK_DIGEST')
        yield block


def scan(entries, budget, emit):
    started = time.monotonic()
    deadline = started + budget
    completed = []
    current = None
    def check():
        if time.monotonic() >= deadline:
            raise TimeoutError('HOST_AUDIT_DEADLINE')
    try:
        for entry in entries:
            check()
            path = Path(entry['path'])
            current = dict(path=str(path), category=entry['category'], bytes_read=0,
                           started=time.monotonic(), read_seconds=0., hash_seconds=0.)
            emit(dict(event='start', file=current.copy()))
            if path.resolve(strict=True) != path:
                raise ValueError('HOST_AUDIT_SYMLINK')
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                before = os.fstat(descriptor)
                if not stat.S_ISREG(before.st_mode):
                    raise ValueError('HOST_AUDIT_NOT_REGULAR')
                current.update(before=identity(before), logical_bytes=before.st_size,
                               allocated_bytes=before.st_blocks * 512)
                expected = entry.get('expected', {})
                for field in ('uid', 'gid', 'mode'):
                    actual = stat.S_IMODE(before.st_mode) if field == 'mode' else getattr(before, 'st_' + field)
                    if field in expected and actual != expected[field]:
                        raise ValueError('HOST_AUDIT_METADATA_CHANGED')
                if entry['category'] != 'historical':
                    if entry['category'] == 'retained_cas':
                        current['logical_bytes'] = expected['decoded_bytes']
                        blocks = iter(decoded_cas_blocks(descriptor, entry, check))
                    else:
                        blocks = iter(lambda: os.read(descriptor, BLOCK_BYTES), b'')
                    digest = hashlib.sha256()
                    while True:
                        check()
                        tick = time.monotonic()
                        block = next(blocks, b'')
                        current['read_seconds'] += time.monotonic() - tick
                        if not block:
                            break
                        tick = time.monotonic()
                        digest.update(block)
                        current['hash_seconds'] += time.monotonic() - tick
                        current['bytes_read'] += len(block)
                        emit(dict(event='progress', file=current.copy()))
                    check()
                    if current['bytes_read'] != current['logical_bytes']:
                        raise ValueError('HOST_AUDIT_SHORT_READ')
                after = os.fstat(descriptor)
                current['after'] = identity(after)
                if identity(before) != identity(after) or identity(path.lstat()) != identity(after):
                    raise ValueError('HOST_AUDIT_FILE_CHANGED')
                if entry['category'] != 'historical':
                    full_digest = digest.hexdigest()
                    if full_digest != expected['sha256']:
                        raise ValueError('HOST_AUDIT_HASH_CHANGED')
                    current['sha256'] = full_digest
                current['ended'] = time.monotonic()
                current['metadata_seconds'] = current['ended'] - current['started'] - current['read_seconds'] - current['hash_seconds']
                completed.append(current.copy())
                emit(dict(event='complete', file=current.copy()))
            finally:
                os.close(descriptor)
            current = None
        check()
        result = dict(status='PASS', completed=completed, progress=None)
    except Exception as error:
        result = dict(status='FAIL', completed=completed, progress=current,
                      reason=type(error).__name__ + ':' + str(error))
    result.update(elapsed=time.monotonic() - started, budget=budget)
    emit(dict(event='result', result=result))
    return result


def cleanup(name):
    started = time.monotonic()
    errors = []
    for command in (['docker', 'rm', '-f', name], ['docker', 'ps', '-aq', '--filter', 'name=^/' + name + '$']):
        try:
            result = subprocess.run(command, capture_output=True, timeout=max(.01, CLEANUP_SECONDS - (time.monotonic() - started)))
            if command[1] == 'ps':
                return dict(status='PASS' if result.returncode == 0 and not result.stdout.strip() else 'UNKNOWN',
                            elapsed=time.monotonic() - started, errors=errors)
            if result.returncode:
                errors.append(result.stderr.decode(errors='replace')[-1000:])
        except Exception as error:
            errors.append(str(error))
    return dict(status='UNKNOWN', elapsed=time.monotonic() - started, errors=errors)


def execute(root, phase, image, entries, *, budget=BUDGET_SECONDS):
    from scripts import owner_week_service_sandbox as sandbox
    started = time.monotonic()
    name = 'fc-host-audit-' + uuid.uuid4().hex
    source = Path(__file__).resolve()
    record = dict(name=name, image=image, interpreter='/usr/bin/python3.14', no_bytecode=True,
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), budget=budget,
                  hard_deadline_seconds=budget + HARD_GRACE_SECONDS, cleanup_budget=CLEANUP_SECONDS,
                  network='none', devices=[], read_only=True, started=started, phase=phase)
    sandbox.save(root / ('audit-' + phase + '.intent.json'), record)
    process = None
    failure = None
    output = root / ('audit-' + phase + '.jsonl')
    command = ['docker', 'run', '-i', '--rm', '--name', name, '--network', 'none', '--read-only',
               '-v', str(BASE) + ':/e:ro', '-v', str(source) + ':/audit.py:ro',
               '--entrypoint', record['interpreter'], image, '-B', '/audit.py']
    try:
        with output.open('xb') as stream, (root / ('audit-' + phase + '.stderr')).open('xb') as errors:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=stream, stderr=errors)
            process.communicate(json.dumps(dict(entries=entries, budget=budget)).encode(), timeout=budget + HARD_GRACE_SECONDS)
            if process.returncode:
                raise ValueError('HOST_AUDIT_HELPER_EXIT:' + str(process.returncode))
    except Exception as error:
        failure = type(error).__name__ + ':' + str(error)
    finally:
        client_stopped = True
        if process is not None and process.poll() is None:
            process.kill()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                client_stopped = False
        stopped = cleanup(name)
        if not client_stopped:
            stopped['status'] = 'UNKNOWN'
        sandbox.save(root / ('audit-' + phase + '.cleanup.json'), stopped)
    events = []
    try:
        for line in output.read_text().splitlines():
            events.append(json.loads(line))
        result = events[-1]['result']
        if sum(event.get('event') == 'result' for event in events) != 1 or events[-1]['event'] != 'result':
            raise ValueError('HOST_AUDIT_RESULT_ORDER')
        if result['status'] == 'PASS' and [entry['path'] for entry in entries] != [entry['path'] for entry in result['completed']]:
            raise ValueError('HOST_AUDIT_RESULT_INCOMPLETE')
        if result['status'] == 'PASS':
            for entry, observed in zip(entries, result['completed']):
                if observed['before'] != observed['after'] or (entry['category'] != 'historical' and
                    (observed['sha256'] != entry['expected']['sha256'] or observed['bytes_read'] != observed['logical_bytes'])):
                    raise ValueError('HOST_AUDIT_RESULT_BINDING')
    except Exception as error:
        failure = failure or 'HOST_AUDIT_MALFORMED:' + str(error)
        result = dict(status='FAIL', completed=[event['file'] for event in events if event.get('event') == 'complete'],
                      progress=next((event['file'] for event in reversed(events) if 'file' in event), None))
    result.update(helper=record, cleanup=stopped, total_elapsed=time.monotonic() - started,
                  startup_seconds=(events[0]['file']['started'] - started) if events and 'file' in events[0] else None)
    if failure or stopped['status'] != 'PASS':
        result.update(status='FAIL', reason=result.get('reason') or failure or 'HOST_AUDIT_CLEANUP_UNKNOWN',
                      helper_failure=failure)
    sandbox.save(root / ('audit-' + phase + '.receipt.json'), result)
    if result['status'] != 'PASS':
        raise ValueError(result.get('reason', 'HOST_AUDIT_FAILED'))
    return result


if __name__ == '__main__':
    request = json.load(sys.stdin)
    outcome = scan(request['entries'], request['budget'], lambda event: print(json.dumps(event), flush=True))
    raise SystemExit(0 if outcome['status'] == 'PASS' else 1)
