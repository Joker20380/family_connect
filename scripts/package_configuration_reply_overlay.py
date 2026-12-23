"""Add the settings replies to the pinned, actually serving HTTP runtime."""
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
PATCH = 'deploy/friends/configuration-reply-runtime.patch'
ADDED = 'control/friends/issued_configuration.py'
# The serving handler has the capture gate and the graceful stop, both absent from main.
SERVING = {'friends_http.py': '42032e6fb24d43694c2532f83d227dc0c6feba16ee5a2b552d67aeecd87f9570',
           'control/friends/access.py': 'a28a59b751394d0cf60ee2a5b315c70e020cb5eb25955a10d6824287616defa5',
           'control/capture_gate.py': 'da28d940e2e17e2dbb1fbbde8cc04c59d29cffc8762ada717135504e2ffa4906',
           'control/friends/http_lifecycle.py': '3b25ad6378991ec9703aaf0b1ab8f9f1896e97cc4ddf2e52df7ab450eb5240de'}
CHANGED = ('friends_http.py', 'control/friends/access.py')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build(baseline, expected_sha256, output, source=ROOT):
    raw = Path(baseline).read_bytes()
    if len(raw) > 8 * 1024 * 1024 or digest(raw) != expected_sha256:
        raise ValueError('Serving archive pin mismatch or size bound')
    patch = source / PATCH
    with zipfile.ZipFile(io.BytesIO(raw)) as archive, tempfile.TemporaryDirectory() as directory:
        entries = archive.infolist()
        names = archive.namelist()
        if (len(names) != len(set(names)) or sum(entry.file_size for entry in entries) > 32 * 1024 * 1024
                or any(Path(name).is_absolute() or '..' in Path(name).parts for name in names)
                or any(stat.S_ISLNK(entry.external_attr >> 16) for entry in entries)):
            raise ValueError('Invalid runtime inventory')
        if ADDED in names:
            raise ValueError('Settings replies already installed; require a new reviewed delta')
        for member, expected in SERVING.items():
            if member not in names or digest(archive.read(member)) != expected:
                raise ValueError('Unreviewed serving member: ' + member)
        stage = Path(directory)
        for member in CHANGED:
            target = stage / member
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
        subprocess.run(['git', 'apply', '--check', str(patch)], cwd=stage, check=True, capture_output=True)
        subprocess.run(['git', 'apply', str(patch)], cwd=stage, check=True, capture_output=True)
        if {str(path.relative_to(stage)) for path in stage.rglob('*') if path.is_file()} != set(CHANGED):
            raise ValueError('Unexpected overlay member')
        replacements = {member: (stage / member).read_bytes() for member in CHANGED}
        replacements[ADDED] = (source / ADDED).read_bytes()
        for member, content in replacements.items():
            compile(content, member, 'exec')
        before = {name: digest(archive.read(name)) for name in names}
        prefix = raw[:min(entry.header_offset for entry in entries)]
        with Path(output).open('xb') as stream:
            stream.write(prefix)
            with zipfile.ZipFile(stream, 'w') as candidate:
                candidate.comment = archive.comment
                for entry in entries:
                    candidate.writestr(entry, replacements.get(entry.filename, archive.read(entry)))
                entry = zipfile.ZipInfo(ADDED, (1980, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                candidate.writestr(entry, replacements[ADDED])
    with zipfile.ZipFile(output) as candidate:
        after = {name: digest(candidate.read(name)) for name in candidate.namelist()}
    changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    if changed != sorted((*CHANGED, ADDED)):
        raise ValueError('Unexpected runtime delta')
    return dict(schema=1, baseline_sha256=expected_sha256, candidate_sha256=digest(Path(output).read_bytes()),
                patch_sha256=digest(patch.read_bytes()), changed=changed, before=before, after=after,
                boundary='Settings replies only; no deployment or release acceptance')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--expected-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.baseline, args.expected_sha256, args.output), sort_keys=True))


if __name__ == '__main__':
    main()
