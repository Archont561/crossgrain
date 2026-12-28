"""Exercise Crossgrain's real Gitleaks tasks against disposable Git history."""

import random
import shutil
import string
import subprocess
from pathlib import Path

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/crossgrain/crossgrain.toml").is_file()
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )


def scan(repo, task):
    return subprocess.run(
        ["crossgrain", "run", task],
        check=False,
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.fixture
def repository(tmp_path):
    assert shutil.which("gitleaks"), (
        "Gitleaks must be installed in the test environment"
    )
    for name in (
        "crossgrain.toml",
        "packages/crossgrain/crossgrain.toml",
        "packages/crossgrain-github/crossgrain.toml",
        "docs/crossgrain.toml",
    ):
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "clean.txt").write_text("ordinary text\n")
    git(tmp_path, "add", "clean.txt")
    git(tmp_path, "commit", "-qm", "initial")
    return tmp_path


def test_scans_staged_changes_and_full_history_without_printing_secret(repository):
    clean = scan(repository, "secrets-history")
    assert clean.returncode == 0, clean.stdout + clean.stderr
    random_source = random.Random(137)
    token = (
        "gh"
        + "p_"
        + "".join(random_source.choices(string.ascii_letters + string.digits, k=36))
    )
    secret_file = repository / "secret.txt"
    secret_file.write_text("token = " + token + "\n")
    # Unstaged content must not be mistaken for staged content.
    assert scan(repository, "secrets-staged").returncode == 0
    git(repository, "add", "secret.txt")
    staged = scan(repository, "secrets-staged")
    assert staged.returncode != 0, staged.stdout + staged.stderr
    assert "github-pat" in staged.stdout + staged.stderr
    assert token not in staged.stdout + staged.stderr
    git(repository, "commit", "-qm", "add synthetic secret")
    git(repository, "rm", "secret.txt")
    git(repository, "commit", "-qm", "remove synthetic secret")
    history = scan(repository, "secrets-history")
    assert history.returncode != 0, history.stdout + history.stderr
    assert "github-pat" in history.stdout + history.stderr
    assert token not in history.stdout + history.stderr
    assert scan(repository, "secrets-staged").returncode == 0
