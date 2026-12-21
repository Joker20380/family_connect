import hashlib
from pathlib import Path

import pytest

from scripts import prepare_awg_diagnostic_capsule as capsule
from scripts import finalize_awg_diagnostic as packaging


def test_unaccepted_archive_or_apk_never_creates_capsule(tmp_path, monkeypatch):
    source = tmp_path / 'source.tar.gz'
    apk = tmp_path / 'public.apk'
    source.write_bytes(b'archive')
    apk.write_bytes(b'apk')
    output = tmp_path / 'candidate'
    with pytest.raises(ValueError, match='input mismatch'):
        capsule.prepare(tmp_path, source, apk, tmp_path, output)
    assert not output.exists()
    monkeypatch.setattr(capsule, 'SOURCE_SHA', hashlib.sha256(source.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match='input mismatch'):
        capsule.prepare(tmp_path, source, apk, tmp_path, output)
    assert not output.exists()


def test_existing_capsule_never_rewritten(tmp_path, monkeypatch):
    source = tmp_path / 'source'
    apk = tmp_path / 'apk'
    source.write_bytes(b'source')
    apk.write_bytes(b'apk')
    monkeypatch.setattr(capsule, 'SOURCE_SHA', capsule.sha(source))
    monkeypatch.setattr(capsule, 'APK_SHA', capsule.sha(apk))
    output = tmp_path / 'candidate'
    output.mkdir()
    marker = output / 'receipt'
    marker.write_bytes(b'keep')
    with pytest.raises(ValueError, match='already exists'):
        capsule.prepare(tmp_path, source, apk, tmp_path, output)
    assert marker.read_bytes() == b'keep'


def test_overlay_is_only_diagnostics_not_profile_or_transport_configuration():
    assert len(capsule.OVERLAY) == len(set(capsule.OVERLAY)) == 9
    assert all(Path(name).suffix in ('.java', '.xml') for name in capsule.OVERLAY)
    assert not any(name.endswith(('ProfileStore.java', 'AppVpnAndroid.java', 'FriendsAccessAndroid.java',
                                  'ControlFriendsCatalog.java', 'AwgParameters.java')) for name in capsule.OVERLAY)


def test_finalizer_preserves_original_zip_entries_and_compiled_java(tmp_path, monkeypatch):
    import os
    import zipfile
    tool = os.environ.get('FC_ZIPALIGN')
    if not tool:
        pytest.skip('Real Android SDK zipalign required')
    baseline, compiled = tmp_path / 'old.apk', tmp_path / 'compiled.apk'
    with zipfile.ZipFile(baseline, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('classes.dex', b'old java')
        archive.writestr('lib/arm64-v8a/libfc-awg.so', b'pinned native')
        archive.writestr('assets/profile-policy', b'pinned policy')
    with zipfile.ZipFile(compiled, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('classes.dex', b'diagnostic java')
        archive.writestr('lib/arm64-v8a/libfc-awg.so', b'different native')
        archive.writestr('assets/foreign', b'not retained')
    monkeypatch.setattr(packaging, 'APK_SHA', capsule.sha(baseline))
    output = tmp_path / 'final.apk'
    result = packaging.finalize(baseline, compiled, capsule.sha(compiled), output, Path(tool))
    assert result['unsigned']
    with zipfile.ZipFile(output) as archive:
        assert archive.read('classes.dex') == b'diagnostic java'
        assert archive.read('lib/arm64-v8a/libfc-awg.so') == b'pinned native'
        assert archive.read('assets/profile-policy') == b'pinned policy'
        assert 'assets/foreign' not in archive.namelist()
    with pytest.raises(ValueError, match='Immutable'):
        packaging.finalize(baseline, compiled, capsule.sha(compiled), output, Path(tool))
    with pytest.raises(ValueError, match='input hash'):
        packaging.finalize(baseline, compiled, '0' * 64, tmp_path / 'bad.apk', Path(tool))
    assert not (tmp_path / 'bad.apk').exists()
