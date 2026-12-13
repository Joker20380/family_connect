import os

import pytest

from scripts.development_storage_audit import audit


def test_counts_allocated_blocks_once_for_hardlinks(tmp_path):
    original = tmp_path / "payload"
    original.write_bytes(b"data" * 1024)
    os.link(original, tmp_path / "alias")
    result = audit(tmp_path)
    assert result["complete"]
    assert result["allocated_bytes"] == (tmp_path.stat().st_blocks + original.stat().st_blocks) * 512
    assert len(result["largest_files"]) == 1


def test_does_not_follow_directory_or_file_symlinks(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "large").write_bytes(b"data" * 1024)
    scanned = tmp_path / "scanned"
    scanned.mkdir()
    (scanned / "alias").symlink_to(outside, target_is_directory=True)
    (scanned / "file").symlink_to(outside / "large")
    result = audit(scanned)
    assert result["allocated_bytes"] == sum(path.lstat().st_blocks * 512 for path in [scanned, *scanned.iterdir()])
    assert not any(path.endswith("large") for _, _, path in result["largest_files"])


def test_sparse_logical_size_is_not_physical_usage(tmp_path):
    sparse = tmp_path / "sparse"
    with sparse.open("wb") as stream:
        stream.truncate(128 * 1024**2)
    result = audit(tmp_path)
    allocated, logical, path = result["largest_files"][0]
    assert logical == 128 * 1024**2
    assert allocated == sparse.stat().st_blocks * 512
    assert path == str(sparse)


def test_candidates_are_observations_not_cleanup(tmp_path):
    candidate = tmp_path / "caches"
    candidate.mkdir()
    payload = candidate / "keep"
    payload.write_bytes(b"keep")
    before = payload.stat()
    result = audit(tmp_path)
    assert result["review_candidates_not_deletion_authority"][0]["path"] == str(candidate)
    assert payload.stat() == before
    assert payload.read_bytes() == b"keep"
    assert result["directories_are_nested_not_additive"]


def test_unreadable_observation_is_not_complete(tmp_path, monkeypatch):
    def broken_walk(root, followlinks, onerror):
        onerror(PermissionError(13, "denied", str(tmp_path / "private")))
        return iter(())
    monkeypatch.setattr(os, "walk", broken_walk)
    result = audit(tmp_path)
    assert not result["complete"]
    assert result["errors"][0]["error"] == "PermissionError"


@pytest.mark.parametrize("limit", [0, -1])
def test_refuses_invalid_limit(tmp_path, limit):
    with pytest.raises(ValueError):
        audit(tmp_path, limit)
