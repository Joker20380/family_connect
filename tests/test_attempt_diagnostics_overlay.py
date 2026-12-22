import ast
import subprocess
import zipfile
from pathlib import Path

import pytest

from scripts.package_attempt_diagnostics_overlay import ROOT, MEMBER, SERVING_MEMBER_SHA256, build, digest


def serving_source(tmp_path):
    stage = tmp_path / 'stage'
    path = stage / MEMBER
    path.parent.mkdir(parents=True)
    path.write_bytes((ROOT / MEMBER).read_bytes())
    subprocess.run(['git', 'apply', '--reverse', str(ROOT / 'deploy/friends/attempt-diagnostics-runtime.patch')],
                   cwd=stage, check=True, capture_output=True)
    source = path.read_text().replace('import threading\n', 'from contextlib import nullcontext\n')
    source = source.replace('def start_retention(path):\n    stopped = threading.Event()',
        'def start_retention(path, *, capture_gate=None):\n    from control.friends.http_lifecycle import Retention\n    stopped = Retention()')
    source = source.replace('                prune(path, int(time.time()))',
        '                with capture_gate.operation() if capture_gate is not None else nullcontext():\n                    prune(path, int(time.time()))')
    source = source.replace("    worker = threading.Thread(target=run, name='support-retention', daemon=True)\n    worker.start()\n    return stopped\n",
        "    return stopped.start(run, name='support-retention')\n")
    raw = source.encode()
    assert digest(raw) == SERVING_MEMBER_SHA256
    return raw


def baseline(tmp_path, *, member=None, name=MEMBER):
    path = tmp_path / 'baseline.pyz'
    with path.open('xb') as stream:
        stream.write(b'#!/usr/bin/env python3\n')
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.comment = b'accepted runtime'
            archive.writestr(name, serving_source(tmp_path) if member is None else member)
            archive.writestr('control/friends/paid_beta.py', b'accepted paid enforcement')
            archive.writestr('control/capture_gate.py', b'accepted capture gate')
            archive.writestr('control/friends/http_lifecycle.py', b'accepted lifecycle')
    return path


def test_only_validator_changes_and_accepted_runtime_lifecycle_survives(tmp_path):
    prior = baseline(tmp_path)
    output = tmp_path / 'candidate.pyz'
    receipt = build(prior, digest(prior.read_bytes()), output)
    assert receipt['changed'] == [MEMBER]
    assert output.read_bytes().startswith(b'#!/usr/bin/env python3\n')
    with zipfile.ZipFile(prior) as old, zipfile.ZipFile(output) as new:
        assert new.namelist() == old.namelist() and new.comment == old.comment
        for name in old.namelist():
            if name != MEMBER:
                assert old.read(name) == new.read(name)
        previous, candidate = old.read(MEMBER), new.read(MEMBER)
        boundary = b'\ndef request(access, path, value):\n'
        assert previous.split(boundary)[1] == candidate.split(boundary)[1]
        tree = ast.parse(candidate)
        current = ast.parse((ROOT / MEMBER).read_bytes())
        for name in ('validate_attempt', 'unique', 'validate'):
            select = lambda tree: next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
            assert ast.dump(select(tree)) == ast.dump(select(current))
        assert b'with capture_gate.operation()' in candidate
        assert b"return stopped.start(run, name='support-retention')" in candidate


def test_wrong_archive_or_member_never_creates_candidate(tmp_path):
    prior = baseline(tmp_path, member=b'unknown runtime, must not overwrite')
    output = tmp_path / 'candidate.pyz'
    with pytest.raises(ValueError, match='pin'):
        build(prior, '0' * 64, output)
    with pytest.raises(ValueError, match='Unreviewed'):
        build(prior, digest(prior.read_bytes()), output)
    assert not output.exists()


def test_existing_candidate_is_immutable(tmp_path):
    prior = baseline(tmp_path)
    output = tmp_path / 'candidate.pyz'
    output.write_bytes(b'preserved candidate')
    with pytest.raises(FileExistsError):
        build(prior, digest(prior.read_bytes()), output)
    assert output.read_bytes() == b'preserved candidate'


@pytest.mark.parametrize('bad_name', ['../private', '/absolute'])
def test_unexpected_member_paths_are_rejected(tmp_path, bad_name):
    prior = baseline(tmp_path)
    with zipfile.ZipFile(prior, 'a') as archive:
        archive.writestr(bad_name, b'not extracted')
    output = tmp_path / 'candidate.pyz'
    with pytest.raises(ValueError, match='inventory'):
        build(prior, digest(prior.read_bytes()), output)
    assert not output.exists()
