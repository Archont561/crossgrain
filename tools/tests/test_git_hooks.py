"""Real Lefthook, Crossgrain, Convco, and Git in disposable repositories."""

import os
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="POSIX shell hooks require a Unix shell"
)

ROOT = next(
    p for p in Path(__file__).resolve().parents if (p / "tools/__main__.py").is_file()
)


@pytest.fixture
def hook_repo(tmp_path, monkeypatch):
    if os.name == "nt":
        pytest.skip(
            "hook test uses a POSIX shell wrapper for the installed Pixi environment"
        )
    root = tmp_path / "repo with spaces"
    root.mkdir()
    for name in (
        "crossgrain.toml",
        "lefthook.yml",
        "rude.toml",
        ".rumdl.toml",
        "lychee.toml",
        ".vale.ini",
        "tools/__main__.py",
        "crossgrain/crossgrain.toml",
        "docs/crossgrain.toml",
    ):
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    shutil.copytree(ROOT / ".vale", root / ".vale")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(
        ["git", "-C", str(root), "config", "core.autocrlf", "false"], check=True
    )
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
    subprocess.run(
        ["git", "-C", str(root), "config", "user.email", "test@example.invalid"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(root), "commit", "--allow-empty", "-qm", "chore: baseline"],
        check=True,
    )
    # The test already runs inside Pixi; the shim preserves the real Crossgrain/Convco binaries.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim = bin_dir / "pixi"
    shim.write_text(
        '#!/bin/sh\n[ "$1" = run ] && shift\n[ "$1" = --locked ] && shift\nexec "$@"\n',
        newline="\n",
    )
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv(
        "PYTHONPATH",
        os.pathsep.join(
            [str(ROOT), str(ROOT / "tools/src"), os.environ.get("PYTHONPATH", "")]
        ),
    )
    result = subprocess.run(
        ["lefthook", "install"],
        check=False,
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return root


def test_commit_message_hook_uses_git_message_without_interpolating_argument(
    hook_repo, tmp_path
):
    git = ["git", "-C", str(hook_repo)]
    message_path = subprocess.run(
        [*git, "rev-parse", "--git-path", "COMMIT_EDITMSG"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()
    message_path = Path(message_path)
    if not message_path.is_absolute():
        message_path = hook_repo / message_path

    message_path.write_text("feat: valid subject\n\n# Git comment\n", newline="\n")
    sentinel = tmp_path / "should-not-exist"
    argument = tmp_path / f"message $(touch {sentinel}) ' literal.txt"
    hook = hook_repo / ".git/hooks/commit-msg"
    valid = subprocess.run(
        [str(hook), str(argument)],
        check=False,
        cwd=hook_repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert valid.returncode == 0, valid.stdout + valid.stderr
    assert not sentinel.exists()

    message_path.write_text("a bad commit message\n", newline="\n")
    invalid = subprocess.run(
        [str(hook), str(argument)],
        check=False,
        cwd=hook_repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert invalid.returncode != 0, invalid.stdout + invalid.stderr


def test_real_git_commit_rejects_bad_message_and_accepts_conventional(hook_repo):
    git = ["git", "-C", str(hook_repo)]
    subprocess.run([*git, "add", "-A"], check=True)
    env = os.environ.copy()
    invalid = subprocess.run(
        [*git, "commit", "-qm", "bad subject"],
        check=False,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert invalid.returncode != 0, invalid.stdout + invalid.stderr
    valid = subprocess.run(
        [*git, "commit", "-qm", "feat: valid subject"],
        check=False,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert valid.returncode == 0, valid.stdout + valid.stderr
    log = subprocess.run(
        [*git, "log", "-1", "--format=%s"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert log.stdout.strip() == "feat: valid subject"


def test_non_slow_task_excludes_only_slow_tests(tmp_path):
    manifest = tomllib.loads((ROOT / "crossgrain/crossgrain.toml").read_text())
    task = manifest["tasks"]["test-fast"]
    assert "non-slow" in task["tags"] and task["cache"] is False
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\nmarkers =\n    slow: slow test\n", newline="\n"
    )
    (tmp_path / "test_samples.py").write_text(
        "import pytest\ndef test_fast(): pass\n@pytest.mark.slow\ndef test_slow(): assert False\n",
        newline="\n",
    )
    command = shlex.split(task["command"])
    command[0] = sys.executable
    result = subprocess.run(
        command,
        check=False,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout and "1 deselected" in result.stdout


def test_pre_commit_blocks_staged_bad_markdown(hook_repo):
    git = ["git", "-C", str(hook_repo)]
    bad = hook_repo / "bad.md"
    bad.write_text("# Missing separation\n##Missing space\n", newline="\n")
    subprocess.run([*git, "add", "-A"], check=True)
    result = subprocess.run(
        [*git, "commit", "-qm", "docs: add note"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode != 0
    assert "rumdl" in result.stdout + result.stderr
    assert "MD" in result.stdout + result.stderr


def test_commit_message_hook_fails_when_file_is_missing(hook_repo):
    git = ["git", "-C", str(hook_repo)]
    message_path = subprocess.run(
        [*git, "rev-parse", "--git-path", "COMMIT_EDITMSG"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()
    message_path = Path(message_path)
    if not message_path.is_absolute():
        message_path = hook_repo / message_path
    message_path.unlink(missing_ok=True)

    hook = hook_repo / ".git/hooks/commit-msg"
    result = subprocess.run(
        [str(hook), "unused-argument.txt"],
        check=False,
        cwd=hook_repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode != 0


def test_pre_commit_blocks_bad_shell_script(hook_repo):
    git = ["git", "-C", str(hook_repo)]
    (hook_repo / "bad script.sh").write_text(
        "#!/bin/sh\nprintf '%s\\n' $1\n", newline="\n"
    )
    subprocess.run([*git, "add", "-A"], check=True)
    result = subprocess.run(
        [*git, "commit", "-qm", "fix: check shell"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode != 0
    assert "shellcheck" in result.stdout + result.stderr
    assert "SC2086" in result.stdout + result.stderr
