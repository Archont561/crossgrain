import subprocess

from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_cli_affected_git(demo, monkeypatch):
    def git(*args):
        subprocess.run(["git", "-C", str(demo), *args], check=True, capture_output=True)

    git("init")
    git("config", "core.autocrlf", "false")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    git("add", ".")
    git("commit", "-m", "initial")
    (demo / "packages/core/src.txt").write_text("changed")
    monkeypatch.chdir(demo)
    result = NarthexTestRunner().invoke(app, ["affected", ":test", "--base", "HEAD"])
    assert (
        result.exit_code == 0
        and "app:test" in result.stdout
        and "core:test" in result.stdout
    )
