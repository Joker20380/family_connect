import json

import pytest

from scripts import stage_linux_native as staging


def test_windows_worker_has_its_own_reference_and_linux_keeps_the_accepted_one(tmp_path):
    windows, linux = staging.windows_reference(), staging.reference()
    assert windows['commit'] != linux['commit'] and windows['paths'] == linux['paths']
    try:
        receipt = staging.stage(tmp_path / 'windows', policy=windows)
    except staging.subprocess.CalledProcessError:
        pytest.skip('the pinned Windows sources are not in this shallow checkout')
    assert receipt['native_source_commit'] == windows['commit']
    changed = json.loads((tmp_path / 'windows/clients/shared/android106-reference.json').read_text())
    assert changed['desktop_adaptations']['carrier/telemost/vp8.go']['source_commit'].startswith('35a77230')
    with pytest.raises(ValueError, match='closure mismatch'):
        staging.verify(tmp_path / 'windows')
