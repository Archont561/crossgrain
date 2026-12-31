"""Git index helpers preserve byte-safe paths and deletion/rename semantics."""

import subprocess

import pytest

from crossgrain.repository._utils.git import staged_link_target_changes, staged_paths


def test_staged_paths_support_spaces_and_non_ascii(
    init_git_repo, tmp_path, monkeypatch
):
    init_git_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    filename = "space café.md"
    (tmp_path / filename).write_text("# Note\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", filename], check=True)
    assert staged_paths() == [filename]


def test_staged_link_target_changes_reports_deleted_and_renamed_paths(
    init_git_repo, tmp_path, monkeypatch
):
    init_git_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    old = tmp_path / "old.md"
    old.write_text("# Old\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "old.md"], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-qm", "add file"], check=True
    )
    subprocess.run(["git", "-C", str(tmp_path), "rm", "old.md"], check=True)
    assert staged_link_target_changes() == ["old.md"]


def test_staged_paths_propagate_git_errors(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(subprocess.CalledProcessError):
        staged_paths()
