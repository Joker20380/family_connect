"""Copy pinned inputs to new private staging; never extract, install or execute them."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import time

from scripts.verify_runtime_images import private_json, require


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def isolated_path(path, forbidden):
    path = Path(path).absolute()
    require(path.resolve() == path, 'STAGING_SYMLINK_PATH')
    for source in forbidden:
        source = Path(source).resolve()
        require(source != path and source not in path.parents and path not in source.parents,
                'STAGING_OVERLAPS_ACTIVATION_PATH')
    return path


def preflight(parent, required_bytes, reserve_bytes):
    require(required_bytes >= 0 and reserve_bytes > 0, 'STAGING_STORAGE_ARGUMENT')
    free = shutil.disk_usage(parent).free
    require(free >= required_bytes + reserve_bytes, 'STAGING_STORAGE_RESERVE')
    return dict(free_bytes=free, required_bytes=required_bytes, reserve_bytes=reserve_bytes,
                runtime_footprint_measured=False, business_reserve_qualified=False)


def create_stage(path, forbidden, required_bytes, reserve_bytes):
    path = isolated_path(path, forbidden)
    require(path.parent.stat().st_uid == os.getuid(), 'STAGING_PARENT_OWNER')
    space = preflight(path.parent, required_bytes, reserve_bytes)
    path.mkdir(mode=0o700)
    private_json(path / 'staging-boundary.json', dict(schema=1, stage=str(path),
        forbidden_paths=[str(value) for value in forbidden], storage=space,
        automation_review_required=True, activation_authorized=False))
    return path


def copy_pinned(source, destination, expected_sha256, expected_bytes, *, reserve_bytes,
                seconds=120):
    require(re.fullmatch('[0-9a-f]{64}', expected_sha256) is not None and expected_bytes >= 0,
            'INPUT_PIN')
    source, destination = Path(source), Path(destination)
    parent = destination.parent
    require(parent.resolve() == parent.absolute() and parent.stat().st_uid == os.getuid() and
            parent.stat().st_mode & 0o077 == 0, 'PRIVATE_STAGING_DIRECTORY')
    space = preflight(parent, expected_bytes, reserve_bytes)
    deadline = time.monotonic() + seconds
    def within_budget():
        require(time.monotonic() < deadline, 'STAGING_COPY_BUDGET')
    source_fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(source_fd, 'rb') as original:
        before = os.fstat(original.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size == expected_bytes, 'INPUT_TYPE_OR_SIZE')
        output_fd = os.open(destination, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(output_fd, 'w+b') as output:
            digest = hashlib.sha256()
            copied = 0
            while chunk := original.read(1024 * 1024):
                within_budget()
                copied += len(chunk)
                require(copied <= expected_bytes, 'INPUT_GREW')
                output.write(chunk)
                digest.update(chunk)
            require(copied == expected_bytes and digest.hexdigest() == expected_sha256, 'INPUT_HASH_OR_SIZE')
            output.flush()
            os.fsync(output.fileno())
            output.seek(0)
            original.seek(0)
            readback = hashlib.sha256()
            checked = 0
            while chunk := output.read(1024 * 1024):
                within_budget()
                require(original.read(len(chunk)) == chunk, 'STAGING_BYTE_MISMATCH')
                readback.update(chunk)
                checked += len(chunk)
            require(not original.read(1) and checked == expected_bytes and
                    readback.hexdigest() == expected_sha256, 'STAGING_READBACK')
            require(stamp(before) == stamp(os.fstat(original.fileno())) == stamp(source.stat()),
                    'INPUT_CHANGED')
            after = os.fstat(output.fileno())
            require(stamp(after) == stamp(destination.stat()), 'STAGING_REPLACED')
        directory_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    return dict(schema=1, source=str(source), destination=str(destination), sha256=expected_sha256,
        bytes=checked, byte_comparison=True, file_and_directory_fsync=True,
        source_stamp=stamp(before), destination_stamp=stamp(after), storage_preflight=space,
        free_after_bytes=shutil.disk_usage(parent).free, activation_authorized=False,
        installation_package=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--boundary-json', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--bytes', type=int, required=True)
    parser.add_argument('--reserve-bytes', type=int, required=True)
    args = parser.parse_args()
    boundary = json.loads(args.boundary_json.read_text())
    require(boundary['automation_reviewed'] is True, 'AUTOMATION_REVIEW_REQUIRED')
    stage = create_stage(args.stage, boundary['forbidden_paths'], args.bytes, args.reserve_bytes)
    receipt = copy_pinned(args.source, stage / 'input.archive', args.sha256, args.bytes,
                          reserve_bytes=args.reserve_bytes)
    private_json(stage / 'copy-receipt.json', receipt)
    print('PINNED_INPUT_STAGED_NOT_ACTIVATED')


if __name__ == '__main__':
    main()
