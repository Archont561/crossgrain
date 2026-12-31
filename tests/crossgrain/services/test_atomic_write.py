import os
import stat

import pytest
from crossgrain.services.atomic_write import atomic_write_bytes


def test_atomic_write_replaces_content_and_applies_mode(tmp_path):
    target = tmp_path / "manifest.toml"
    target.write_bytes(b"before")

    written = atomic_write_bytes(target, b"after", prefix=".edit-", mode=0o751)

    assert written is True
    assert target.read_bytes() == b"after"
    if os.name != "nt":
        assert stat.S_IMODE(target.stat().st_mode) == 0o751
    assert list(tmp_path.glob(".edit-*")) == []


def test_atomic_write_no_clobber_preserves_existing_file(tmp_path):
    target = tmp_path / "manifest.toml"
    target.write_bytes(b"original")

    with pytest.raises(FileExistsError):
        atomic_write_bytes(
            target,
            b"replacement",
            prefix=".edit-",
            mode=0o644,
            must_create=True,
        )

    assert target.read_bytes() == b"original"
    assert list(tmp_path.glob(".edit-*")) == []


def test_atomic_write_skips_commit_and_cleans_temporary_file(tmp_path):
    target = tmp_path / "record.json"
    target.write_bytes(b"cached")
    checks = []

    def reject_commit():
        checks.append(True)
        return False

    written = atomic_write_bytes(
        target,
        b"stale",
        prefix=".record-",
        suffix=".tmp",
        commit_check=reject_commit,
    )

    assert written is False
    assert checks == [True]
    assert target.read_bytes() == b"cached"
    assert list(tmp_path.glob(".record-*.tmp")) == []
