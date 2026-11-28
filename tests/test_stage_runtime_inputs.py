import hashlib
import os

import pytest

from scripts import stage_runtime_inputs as staging


def sample(tmp_path):
    source = tmp_path / 'source'
    source.write_bytes(b'synthetic-input' * 1024)
    stage = staging.create_stage(tmp_path / 'private', [tmp_path / 'live'], 16384, 1)
    return source, stage, hashlib.sha256(source.read_bytes()).hexdigest()


def test_copy_fsync_exact_bytes_and_preserve_source(tmp_path):
    source, stage, digest = sample(tmp_path)
    before = staging.stamp(source.stat())
    receipt = staging.copy_pinned(source, stage / 'artifact', digest, source.stat().st_size, reserve_bytes=1)
    assert receipt['byte_comparison'] and receipt['file_and_directory_fsync']
    assert not receipt['activation_authorized'] and not receipt['installation_package']
    assert (stage / 'artifact').read_bytes() == source.read_bytes()
    assert (stage / 'artifact').stat().st_mode & 0o777 == 0o600
    assert before == staging.stamp(source.stat())


@pytest.mark.parametrize('suffix', ['', '/child', '/../'])
def test_stage_refuses_mount_ancestor_or_descendant(tmp_path, suffix):
    live = tmp_path / 'live'
    with pytest.raises(ValueError, match='STAGING_OVERLAPS|STAGING_SYMLINK'):
        staging.create_stage(str(live) + suffix, [live], 1, 1)


def test_stage_refuses_symlink_alias(tmp_path):
    (tmp_path / 'alias').symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match='SYMLINK'):
        staging.create_stage(tmp_path / 'alias' / 'private', [], 1, 1)


def test_stage_never_reuses_directory(tmp_path):
    source, stage, digest = sample(tmp_path)
    with pytest.raises(FileExistsError):
        staging.create_stage(stage, [], 1, 1)


def test_insufficient_space_precedes_creation(tmp_path, monkeypatch):
    monkeypatch.setattr(staging.shutil, 'disk_usage', lambda unused: type('Disk', (), {'free': 9})())
    with pytest.raises(ValueError, match='STORAGE_RESERVE'):
        staging.create_stage(tmp_path / 'new', [], 10, 1)
    assert not (tmp_path / 'new').exists()


def test_copy_refuses_links_and_overwrite(tmp_path):
    source, stage, digest = sample(tmp_path)
    link = tmp_path / 'link'
    link.symlink_to(source)
    with pytest.raises(OSError):
        staging.copy_pinned(link, stage / 'artifact', digest, source.stat().st_size, reserve_bytes=1)
    destination = stage / 'existing'
    destination.write_bytes(b'keep')
    with pytest.raises(FileExistsError):
        staging.copy_pinned(source, destination, digest, source.stat().st_size, reserve_bytes=1)
    assert destination.read_bytes() == b'keep'


@pytest.mark.parametrize('change,reason', [('digest', 'HASH'), ('size', 'SIZE'), ('budget', 'BUDGET')])
def test_failure_preserves_input_and_has_no_success_receipt(tmp_path, change, reason):
    source, stage, digest = sample(tmp_path)
    size = source.stat().st_size
    with pytest.raises(ValueError, match=reason):
        staging.copy_pinned(source, stage / 'artifact', '0' * 64 if change == 'digest' else digest,
                           size + 1 if change == 'size' else size, reserve_bytes=1,
                           seconds=0 if change == 'budget' else 120)
    assert source.exists() and not (stage / 'copy-receipt.json').exists()


def test_public_stage_and_fifo_input_refused(tmp_path):
    source, stage, digest = sample(tmp_path)
    stage.chmod(0o755)
    with pytest.raises(ValueError, match='PRIVATE_STAGING'):
        staging.copy_pinned(source, stage / 'artifact', digest, source.stat().st_size, reserve_bytes=1)
    stage.chmod(0o700)
    fifo = tmp_path / 'fifo'
    os.mkfifo(fifo)
    with pytest.raises(ValueError, match='INPUT_TYPE'):
        staging.copy_pinned(fifo, stage / 'artifact', digest, 0, reserve_bytes=1)
