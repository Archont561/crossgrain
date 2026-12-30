from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services import git_hooks
from crossgrain.services.git_hooks import (
    HOOK_EVENTS,
    _git_bash_path,
    inspect_hooks,
    install_hooks,
    uninstall_hooks,
)


def test_windows_executable_paths_translate_to_git_bash_posix_paths() -> None:
    assert (
        _git_bash_path(r"C:\Users\Dev Tools\crossgrain.exe")
        == "/c/Users/Dev Tools/crossgrain.exe"
    )
    assert (
        _git_bash_path("//server/share/tools/crossgrain.exe")
        == "//server/share/tools/crossgrain.exe"
    )


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo with spaces"
    root.mkdir()
    subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
    return root


def hooks_dir(root: Path) -> Path:
    output = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "rev-parse",
            "--path-format=absolute",
            "--git-path",
            "hooks",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return Path(output)


def fake_executable(path: Path) -> Path:
    executable = path / "crossgrain fake"
    executable.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        "with open(os.environ['HOOK_CAPTURE'], 'a', encoding='utf-8') as out:\n"
        "    json.dump({'argv': sys.argv[1:], 'stdin': sys.stdin.buffer.read().hex()}, out)\n"
        "    out.write('\\n')\n",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    return executable


def hook_script_command(path: Path) -> list[str]:
    if os.name != "nt":
        return [str(path)]
    candidates = [shutil.which("sh")]
    git = shutil.which("git")
    if git is not None:
        git_root = Path(git).resolve().parent.parent
        candidates.extend(
            [str(git_root / "bin" / "sh.exe"), str(git_root / "usr" / "bin" / "sh.exe")]
        )
    shell = next(
        (
            candidate
            for candidate in candidates
            if candidate and Path(candidate).is_file()
        ),
        None,
    )
    if shell is None:
        pytest.skip("Git for Windows POSIX shell is unavailable")
    return [shell, _git_bash_path(str(path.resolve()))]


def run_hook(path: Path, args: list[str], *, stdin: bytes = b"") -> dict:
    capture = path.parent / "captured.json"
    env = {**os.environ, "HOOK_CAPTURE": str(capture)}
    capture.unlink(missing_ok=True)
    subprocess.run(
        [*hook_script_command(path), *args],
        input=stdin,
        env=env,
        check=True,
        capture_output=True,
    )
    return json.loads(capture.read_text(encoding="utf-8").splitlines()[-1])


def test_install_dispatchers_forward_exact_hook_protocol(
    git_repo: Path, tmp_path: Path
) -> None:
    executable = fake_executable(tmp_path)
    installed = install_hooks(git_repo, executable=str(executable))

    assert {item.hook for item in installed} == set(HOOK_EVENTS)
    directory = hooks_dir(git_repo)
    if os.name != "nt":
        for hook in HOOK_EVENTS:
            assert (directory / hook).stat().st_mode & 0o111

    pre_commit = run_hook(directory / "pre-commit", [])
    assert pre_commit["argv"] == ["trigger", "git-hook.pre-commit"]
    assert pre_commit["stdin"] == ""

    message_path = str(tmp_path / "commit message; $(safe).txt")
    (tmp_path / "commit message; $(safe).txt").write_text("subject\n", encoding="utf-8")
    commit_msg = run_hook(directory / "commit-msg", [message_path])
    assert commit_msg["argv"] == [
        "trigger",
        "git-hook.commit-msg",
        "--hook-arg",
        message_path,
    ]

    prepare = run_hook(
        directory / "prepare-commit-msg", [message_path, "merge", "deadbeef"]
    )
    assert prepare["argv"] == [
        "trigger",
        "git-hook.prepare-commit-msg",
        "--hook-arg",
        message_path,
        "--hook-arg",
        "merge",
        "--hook-arg",
        "deadbeef",
    ]

    refs = b"refs/heads/main 0123456789 refs/heads/main abcdef0123\n"
    pre_push = run_hook(
        directory / "pre-push", ["origin", "ssh://host/repo with spaces"], stdin=refs
    )
    assert pre_push["argv"] == [
        "trigger",
        "git-hook.pre-push",
        "--hook-arg",
        "origin",
        "--hook-arg",
        "ssh://host/repo with spaces",
    ]
    assert pre_push["stdin"] == refs.hex()


def test_installed_hooks_are_dispatched_by_real_git_commit_and_push(
    git_repo: Path, tmp_path: Path
) -> None:
    executable = fake_executable(tmp_path)
    capture = tmp_path / "git-hook-calls.jsonl"
    env = {**os.environ, "HOOK_CAPTURE": str(capture)}
    install_hooks(git_repo, executable=str(executable))

    subprocess.run(
        ["git", "-C", str(git_repo), "config", "user.name", "Hook Test"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(git_repo), "config", "user.email", "hook@example.invalid"],
        check=True,
    )
    (git_repo / "tracked.txt").write_text("hook test\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(git_repo), "add", "tracked.txt"], check=True)
    subprocess.run(
        ["git", "-C", str(git_repo), "commit", "-m", "feat: hook integration"],
        check=True,
        capture_output=True,
        env=env,
    )
    calls = [
        json.loads(line) for line in capture.read_text(encoding="utf-8").splitlines()
    ]
    assert [call["argv"][1] for call in calls] == [
        "git-hook.pre-commit",
        "git-hook.prepare-commit-msg",
        "git-hook.commit-msg",
    ]
    assert calls[1]["argv"][2:4] == ["--hook-arg", ".git/COMMIT_EDITMSG"]

    remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", str(remote)], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(git_repo), "remote", "add", "origin", str(remote)],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(git_repo), "push", "origin", "HEAD:refs/heads/main"],
        check=True,
        capture_output=True,
        env=env,
    )
    last = json.loads(capture.read_text(encoding="utf-8").splitlines()[-1])
    assert last["argv"] == [
        "trigger",
        "git-hook.pre-push",
        "--hook-arg",
        "origin",
        "--hook-arg",
        str(remote),
    ]
    assert last["stdin"]


def test_module_invocation_installs_hooks_usable_by_git(tmp_path: Path) -> None:
    root = tmp_path / "module cli repo"
    root.mkdir()
    subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
    (root / "crossgrain.toml").write_text(
        '[workspace]\nname = "module-hook-test"\nprojects = []\n',
        encoding="utf-8",
    )
    package_src = Path(__file__).resolve().parents[3] / "src"
    env = {
        **os.environ,
        "PYTHONPATH": str(package_src) + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
    preview = subprocess.run(
        [sys.executable, "-m", "crossgrain", "--dry-run", "hooks", "install"],
        cwd=root,
        env=env,
        check=False,
        capture_output=True,
    )
    assert preview.returncode == 0, preview.stderr.decode(errors="replace")
    assert not any((hooks_dir(root) / hook).exists() for hook in HOOK_EVENTS)

    install = subprocess.run(
        [sys.executable, "-m", "crossgrain", "hooks", "install"],
        cwd=root,
        env=env,
        check=False,
        capture_output=True,
    )
    assert install.returncode == 0, install.stderr.decode(errors="replace")

    uninstall_preview = subprocess.run(
        [sys.executable, "-m", "crossgrain", "--dry-run", "hooks", "uninstall"],
        cwd=root,
        env=env,
        check=False,
        capture_output=True,
    )
    assert uninstall_preview.returncode == 0
    assert all((hooks_dir(root) / hook).exists() for hook in HOOK_EVENTS)

    for key, value in (
        ("user.name", "Hook Test"),
        ("user.email", "hook@example.invalid"),
    ):
        subprocess.run(["git", "-C", str(root), "config", key, value], check=True)
    subprocess.run(["git", "-C", str(root), "add", "crossgrain.toml"], check=True)
    commit = subprocess.run(
        ["git", "-C", str(root), "commit", "-m", "docs: installed hooks"],
        env=env,
        check=False,
        capture_output=True,
    )
    assert commit.returncode == 0, commit.stderr.decode(errors="replace")


def test_foreign_hooks_require_explicit_replacement_and_restore(
    git_repo: Path, tmp_path: Path
) -> None:
    directory = hooks_dir(git_repo)
    original = {}
    for hook in HOOK_EVENTS:
        path = directory / hook
        original[hook] = f"#!/bin/sh\necho custom-{hook}\n".encode()
        path.write_bytes(original[hook])
        path.chmod(0o750)

    _, statuses, _ = inspect_hooks(git_repo)
    assert all(item.state == "foreign" for item in statuses)
    with pytest.raises(CrossgrainError, match="--replace"):
        install_hooks(git_repo, executable="/bin/true")

    install_hooks(git_repo, executable="/bin/true", replace_foreign=True)
    for hook in HOOK_EVENTS:
        assert (
            (directory / hook)
            .read_bytes()
            .startswith(b"#!/bin/sh\n# crossgrain-hook: v1")
        )

    uninstall_hooks(git_repo)
    for hook in HOOK_EVENTS:
        assert (directory / hook).read_bytes() == original[hook]
        if os.name != "nt":
            assert (directory / hook).stat().st_mode & 0o777 == 0o750
    assert not (git_repo / ".git" / "crossgrain-hooks" / "pre-push.json").exists()


@pytest.mark.parametrize(
    ("contents", "manager"),
    [
        (b"#!/bin/sh\\n# lefthook\\n", "Lefthook"),
        (b'#!/bin/sh\\n. "$(dirname -- "$0")/_/husky.sh"\\n', "Husky"),
        (
            b"#!/usr/bin/env python3\\n# File generated by pre-commit: https://pre-commit.com\\n",
            "pre-commit",
        ),
    ],
)
def test_known_foreign_manager_markers_are_reported(
    git_repo: Path, contents: bytes, manager: str
) -> None:
    path = hooks_dir(git_repo) / "pre-push"
    path.write_bytes(contents)
    _, statuses, _ = inspect_hooks(git_repo)
    status = next(item for item in statuses if item.hook == "pre-push")
    assert status.state == "foreign"
    assert status.reason == manager


def test_custom_hooks_path_requires_shared_scope_consent(git_repo: Path) -> None:
    custom = git_repo / ".githooks"
    subprocess.run(
        ["git", "-C", str(git_repo), "config", "core.hooksPath", ".githooks"],
        check=True,
    )
    hooks_path, _statuses, shared = inspect_hooks(git_repo)
    assert hooks_path == custom.resolve()
    assert shared is True
    with pytest.raises(CrossgrainError, match="--shared"):
        install_hooks(git_repo, executable="/bin/true")

    installed = install_hooks(git_repo, executable="/bin/true", shared=True)
    assert all(item.state == "crossgrain-managed" for item in installed)
    with pytest.raises(CrossgrainError, match="--shared"):
        uninstall_hooks(git_repo)
    uninstall_hooks(git_repo, shared=True)


def test_missing_managed_hook_can_be_uninstalled_without_restoration(
    git_repo: Path,
) -> None:
    install_hooks(git_repo, executable="/bin/true")
    path = hooks_dir(git_repo) / "pre-push"
    path.unlink()

    _, statuses, _ = inspect_hooks(git_repo)
    assert (
        next(item for item in statuses if item.hook == "pre-push").state
        == "missing-managed"
    )
    uninstall_hooks(git_repo)
    assert not (git_repo / ".git" / "crossgrain-hooks" / "pre-push.json").exists()


def test_modified_managed_hook_is_never_overwritten_or_uninstalled(
    git_repo: Path,
) -> None:
    install_hooks(git_repo, executable="/bin/true")
    path = hooks_dir(git_repo) / "pre-push"
    path.write_bytes(path.read_bytes() + b"# local modification\n")

    with pytest.raises(CrossgrainError, match="modified-managed"):
        install_hooks(git_repo, executable="/bin/true", replace_foreign=True)
    with pytest.raises(CrossgrainError, match="modified"):
        uninstall_hooks(git_repo)


def test_install_rolls_back_prior_hook_writes_on_failure(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = hooks_dir(git_repo)
    before = {
        hook: (directory / hook).read_bytes() if (directory / hook).exists() else None
        for hook in HOOK_EVENTS
    }
    real_atomic_write = git_hooks._atomic_write
    failed = False

    def fail_on_commit_msg(path: Path, data: bytes, mode: int) -> None:
        nonlocal failed
        if path == directory / "commit-msg" and not failed:
            failed = True
            raise OSError("injected write failure")
        real_atomic_write(path, data, mode)

    monkeypatch.setattr(git_hooks, "_atomic_write", fail_on_commit_msg)
    with pytest.raises(CrossgrainError, match="hook installation failed"):
        install_hooks(git_repo, executable="/bin/true")

    assert {
        hook: (directory / hook).read_bytes() if (directory / hook).exists() else None
        for hook in HOOK_EVENTS
    } == before
    assert not (git_repo / ".git" / "crossgrain-hooks").exists()
