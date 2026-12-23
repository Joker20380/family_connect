import difflib
import json
import os

import pytest

from scripts import mesh_frame_gateway_source as frame


@pytest.fixture
def capsule(tmp_path, monkeypatch):
    source = tmp_path / 'accepted'
    source.mkdir()
    files = {name: b'package telemost\n\nconst fixture = 1\n' for name in frame.CHANGED}
    files['carrier/canonical-reader.go'] = b'unchanged canonical reader\n'
    for name, raw in files.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    manifest = json.dumps({'files': {name: frame.digest(raw) for name, raw in files.items()}}).encode()
    (source / 'source-manifest.json').write_bytes(manifest)
    monkeypatch.setattr(frame, 'MANIFEST_SHA256', frame.digest(manifest))
    patch = ''.join(''.join(difflib.unified_diff(files[name].decode().splitlines(True),
        files[name].decode().replace('= 1', '= 2').splitlines(True),
        fromfile='a/' + name, tofile='b/' + name)) for name in sorted(frame.CHANGED)).encode()
    monkeypatch.setattr(frame, 'PATCH_SHA256', frame.digest(patch))
    monkeypatch.setattr(frame, 'committed', lambda repo, revision, name:
        patch if name == frame.PATCH else b'package telemost\n')
    return source, files, patch


def test_projection_preserves_predecessor_and_canonical_reader(capsule, tmp_path):
    source, before, _ = capsule
    output = tmp_path / 'projected'
    receipt = frame.materialize(source, output, 'HEAD')
    assert frame.accepted(source) == before
    assert (output / 'carrier/canonical-reader.go').read_bytes() == before['carrier/canonical-reader.go']
    assert set(receipt['files']) == set(before) | set(frame.TESTS)
    assert receipt['operation_permit'] is None
    assert receipt['production_configuration'] == 'absent'
    assert all(frame.digest((output / name).read_bytes()) == sha for name, sha in receipt['files'].items())
    assert (output / 'source-manifest.json').stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize('variant', ['changed', 'extra', 'missing', 'symlink', 'hardlink', 'manifest'])
def test_rejects_modified_or_linked_predecessor(capsule, variant):
    source, _, _ = capsule
    target = source / 'carrier/canonical-reader.go'
    if variant == 'changed':
        target.write_bytes(b'changed\n')
    elif variant == 'extra':
        (source / 'private-profile.json').write_bytes(b'not a source member')
    elif variant == 'missing':
        target.unlink()
    elif variant == 'symlink':
        target.unlink()
        target.symlink_to(source / 'source-manifest.json')
    elif variant == 'hardlink':
        os.link(target, source / 'linked.go')
    else:
        (source / 'source-manifest.json').write_bytes(b'{}')
    with pytest.raises(ValueError):
        frame.accepted(source)


def test_does_not_overwrite_existing_output(capsule, tmp_path):
    source, before, _ = capsule
    output = tmp_path / 'existing'
    output.mkdir()
    sentinel = output / 'keep'
    sentinel.write_bytes(b'keep')
    with pytest.raises(ValueError, match='already exists'):
        frame.materialize(source, output, 'HEAD')
    assert sentinel.read_bytes() == b'keep'
    assert frame.accepted(source) == before


def test_does_not_project_inside_predecessor(capsule):
    source, before, _ = capsule
    with pytest.raises(ValueError, match='accepted source'):
        frame.materialize(source, source / 'new', 'HEAD')
    assert frame.accepted(source) == before


def test_requires_exact_reviewed_patch(capsule):
    _, files, patch = capsule
    with pytest.raises(ValueError, match='patch mismatch'):
        frame.project(files, patch + b'\n')


def test_rejects_change_outside_reviewed_members(capsule, monkeypatch):
    _, files, patch = capsule
    extra = b'--- a/carrier/canonical-reader.go\n+++ b/carrier/canonical-reader.go\n@@ -1 +1 @@\n-unchanged canonical reader\n+changed canonical reader\n'
    monkeypatch.setattr(frame, 'PATCH_SHA256', frame.digest(patch + extra))
    with pytest.raises(ValueError, match='unreviewed source boundary'):
        frame.project(files, patch + extra)
