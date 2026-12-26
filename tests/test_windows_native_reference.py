import hashlib
import json

import pytest

from scripts import stage_linux_native as staging


def test_windows_worker_is_built_from_its_own_reference_and_no_other_sources_pass(tmp_path):
    windows, linux = staging.windows_reference(), staging.reference()
    # Two files, so that a version for one system never moves the other. They may name the same sources.
    assert windows['paths'] == linux['paths']
    try:
        receipt = staging.stage(tmp_path / 'windows', policy=windows)
    except staging.subprocess.CalledProcessError:
        pytest.skip('the pinned Windows sources are not in this shallow checkout')
    assert receipt['native_source_commit'] == windows['commit']
    changed = json.loads((tmp_path / 'windows/clients/shared/android106-reference.json').read_text())
    assert changed['desktop_adaptations']['carrier/telemost/vp8.go']['sha256'] == hashlib.sha256(
        (tmp_path / 'windows/carrier/telemost/vp8.go').read_bytes()).hexdigest()
    with pytest.raises(ValueError, match='closure mismatch'):
        staging.verify(tmp_path / 'windows', dict(windows, closure_sha256='0' * 64))
    (tmp_path / 'windows/carrier/telemost/vp8.go').write_bytes(b'package telemost\n')
    with pytest.raises(ValueError, match='closure mismatch'):
        staging.verify(tmp_path / 'windows', windows)
