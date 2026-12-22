"""Update only the attempt validator in the pinned, actually serving HTTP runtime."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import stat
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MEMBER = 'control/friends/diagnostics.py'
# Accepted serving module includes capture-gated retention absent from main.
SERVING_MEMBER_SHA256 = '30d25321af38fef936f5ca98175a3a37ef233d4d4386d7dddfc83185cea61705'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build(baseline, expected_sha256, output, source=ROOT):
    raw = Path(baseline).read_bytes()
    if len(raw) > 8 * 1024 * 1024 or digest(raw) != expected_sha256:
        raise ValueError('Serving archive pin mismatch or size bound')
    patch = source / 'deploy/friends/attempt-diagnostics-runtime.patch'
    with zipfile.ZipFile(io.BytesIO(raw)) as archive, tempfile.TemporaryDirectory() as directory:
        entries = archive.infolist()
        names = archive.namelist()
        if (len(names) != len(set(names)) or MEMBER not in names
                or sum(entry.file_size for entry in entries) > 32 * 1024 * 1024
                or any(Path(name).is_absolute() or '..' in Path(name).parts for name in names)
                or any(stat.S_ISLNK(entry.external_attr >> 16) for entry in entries)):
            raise ValueError('Invalid runtime inventory')
        previous = archive.read(MEMBER)
        if digest(previous) != SERVING_MEMBER_SHA256:
            raise ValueError('Unreviewed diagnostics member; preserve installed lifecycle')
        stage = Path(directory)
        target = stage / MEMBER
        target.parent.mkdir(parents=True)
        target.write_bytes(previous)
        subprocess.run(['git', 'apply', '--check', str(patch)], cwd=stage, check=True, capture_output=True)
        subprocess.run(['git', 'apply', str(patch)], cwd=stage, check=True, capture_output=True)
        if {str(path.relative_to(stage)) for path in stage.rglob('*') if path.is_file()} != {MEMBER}:
            raise ValueError('Unexpected overlay member')
        replacement = target.read_bytes()
        compile(replacement, MEMBER, 'exec')
        # All database/authentication/retention operations stay byte-for-byte identical.
        boundary = b'\ndef request(access, path, value):\n'
        if previous.split(boundary, 1)[1] != replacement.split(boundary, 1)[1]:
            raise ValueError('Operational diagnostics behavior changed')
        before = {name: digest(archive.read(name)) for name in names}
        prefix = raw[:min(entry.header_offset for entry in entries)]
        with Path(output).open('xb') as stream:
            stream.write(prefix)
            with zipfile.ZipFile(stream, 'w') as candidate:
                candidate.comment = archive.comment
                for entry in entries:
                    candidate.writestr(entry, replacement if entry.filename == MEMBER else archive.read(entry))
    with zipfile.ZipFile(output) as candidate:
        after = {name: digest(candidate.read(name)) for name in candidate.namelist()}
    if {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)} != {MEMBER}:
        raise ValueError('Unexpected runtime delta')
    return dict(schema=1, baseline_sha256=expected_sha256, candidate_sha256=digest(Path(output).read_bytes()),
                patch_sha256=digest(patch.read_bytes()), changed=[MEMBER],
                before=before, after=after, boundary='Validator only; no deployment or release acceptance')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--expected-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.baseline, args.expected_sha256, args.output), sort_keys=True))


if __name__ == '__main__':
    main()
