import subprocess

from crossgrain.core import Workspace, git_changes


def test_git_changed_staged_deleted_untracked(demo):
    def git(*args):
        subprocess.run(["git", "-C", str(demo), *args], check=True, capture_output=True)

    git("init")
    git("config", "core.autocrlf", "false")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    git("add", ".")
    git("commit", "-m", "initial")
    (demo / "packages/core/src.txt").unlink()
    (demo / "packages/app/new.txt").write_text("new")
    git("add", "-u")
    changed = git_changes(demo, "HEAD")
    assert "packages/core/src.txt" in changed and "packages/app/new.txt" in changed


def test_git_with_nested_workspace(demo):
    repo = demo.parent

    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

    git("init")
    git("config", "core.autocrlf", "false")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    git("add", ".")
    git("commit", "-m", "initial")
    (demo / "packages/core/src.txt").write_text("edit")
    (repo / "shared.txt").write_text("new shared file")
    paths = git_changes(demo, "HEAD")
    assert "packages/core/src.txt" in paths and "../shared.txt" in paths
    w = Workspace(demo)
    chosen, _ = w.affected(w.select(":test"), paths)
    assert chosen == ["app:test", "core:test"]
