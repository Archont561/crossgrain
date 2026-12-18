"""Test release verification and GitHub glue without contacting GitHub."""

import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "tools/scripts/release_ci.py").is_file()
)


@pytest.fixture
def release_ci(tmp_path, monkeypatch):
    script = tmp_path / "tools/scripts/release_ci.py"
    script.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "tools/scripts/release_ci.py", script)
    monkeypatch.syspath_prepend(str(ROOT / "tools/src"))
    monkeypatch.syspath_prepend(str(ROOT / "crossgrain/src"))
    monkeypatch.setenv(
        "PYTHONPATH",
        os.pathsep.join(
            [
                str(ROOT / "tools/src"),
                str(ROOT / "crossgrain/src"),
                os.environ.get("PYTHONPATH", ""),
            ]
        ),
    )
    project = tmp_path / "crossgrain"
    project.mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname="crossgrain"\nversion="0.1.0"\n', newline="\n"
    )
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "core.autocrlf", "false"], check=True
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.name", "Test"], check=True
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.email", "test@example.invalid"],
        check=True,
    )
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qm", "initial"], check=True)
    commit = subprocess.run(
        ["git", "-C", str(tmp_path), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout.strip()
    dist = tmp_path / "release-artifacts/dist"
    dist.mkdir(parents=True)
    (dist / "crossgrain-0.1.0-py3-none-any.whl").write_bytes(b"wheel")
    (dist / "crossgrain-0.1.0.tar.gz").write_bytes(b"source")
    (tmp_path / "release-artifacts/CHANGELOG.md").write_text(
        "release notes\n", newline="\n"
    )
    for key, value in {
        "EXPECTED_COMMIT": commit,
        "GITHUB_REPOSITORY": "owner/repository",
        "GITHUB_REF": "refs/tags/v0.1.0",
        "GITHUB_REF_NAME": "v0.1.0",
    }.items():
        monkeypatch.setenv(key, value)
    module = runpy.run_path(str(script))
    utility_globals = module["output_commit"].__globals__
    module["CommitOutputEnvironment"] = utility_globals["CommitOutputEnvironment"]
    module["subprocess"] = subprocess
    calls = []
    real_run = subprocess.run

    def fake_run(args, *a, **kw):
        if args[0] == "gh":
            calls.append(args)
            return subprocess.CompletedProcess(
                args, 0, stdout=commit if args[1] == "api" else ""
            )
        return real_run(args, *a, **kw)

    monkeypatch.setattr(module["subprocess"], "run", fake_run)
    return tmp_path, module, calls


def test_build_writes_only_validated_commit_output(release_ci, monkeypatch):
    root, module, _ = release_ci
    output = root / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    module["output_commit"](root)
    assert (
        output.read_text() == f"commit={__import__('os').environ['EXPECTED_COMMIT']}\n"
    )


def test_verify_and_publish_use_checked_tag_and_files(release_ci):
    root, module, calls = release_ci
    module["publish_github"](root)
    assert [c[1] for c in calls] == ["api", "release"]
    assert calls[0][2] == "repos/owner/repository/commits/v0.1.0"
    assert calls[1][2:4] == ["create", "v0.1.0"]
    assert "--verify-tag" in calls[1] and "--notes-file" in calls[1]


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("EXPECTED_COMMIT", ""),
        ("EXPECTED_COMMIT", "a" * 40),
        ("GITHUB_REF", "refs/heads/main"),
        ("GITHUB_REF_NAME", "v0.2.0"),
        ("GITHUB_REPOSITORY", "bad repo"),
    ],
)
def test_invalid_release_context_never_publishes(release_ci, monkeypatch, key, value):
    root, module, calls = release_ci
    monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit):
        module["publish_github"](root)
    assert not any(call[1] == "release" for call in calls)


@pytest.mark.parametrize(
    "damage", ["missing", "empty", "extra", "wrong-name", "symlink", "changed-tag"]
)
def test_invalid_artifacts_or_changed_tag_never_publish(
    release_ci, monkeypatch, damage
):
    root, module, calls = release_ci
    dist = root / "release-artifacts/dist"
    wheel = dist / "crossgrain-0.1.0-py3-none-any.whl"
    if damage == "missing":
        wheel.unlink()
    elif damage == "empty":
        wheel.write_bytes(b"")
    elif damage == "extra":
        (dist / "other.txt").write_text("unexpected", newline="\n")
    elif damage == "wrong-name":
        wheel.rename(dist / "other-0.1.0-py3-none-any.whl")
    elif damage == "symlink":
        if sys.platform == "win32":
            pytest.skip("symlink creation is not universally permitted on Windows")
        wheel.unlink()
        wheel.symlink_to(dist / "crossgrain-0.1.0.tar.gz")
    else:

        def changed(args, *a, **kw):
            if args[0] == "gh":
                calls.append(args)
                return subprocess.CompletedProcess(args, 0, stdout="0" * 40)
            return subprocess.CompletedProcess(
                args, 0, stdout=__import__("os").environ["EXPECTED_COMMIT"]
            )

        monkeypatch.setattr(module["subprocess"], "run", changed)
    with pytest.raises(SystemExit):
        module["publish_github"](root)
    assert not any(call[1] == "release" for call in calls)


@pytest.mark.parametrize("value", [None, ""])
def test_commit_output_is_required(release_ci, monkeypatch, value):
    root, module, _ = release_ci
    if value is None:
        monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    else:
        monkeypatch.setenv("GITHUB_OUTPUT", value)
    with pytest.raises(SystemExit, match="GITHUB_OUTPUT is required"):
        module["output_commit"](root)


def test_commit_output_settings_ignore_dotenv_and_return_path(release_ci, monkeypatch):
    root, module, _ = release_ci
    monkeypatch.chdir(root)
    (root / ".env").write_text("GITHUB_OUTPUT=unexpected\n", newline="\n")
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    assert module["CommitOutputEnvironment"]().output is None
    monkeypatch.setenv("GITHUB_OUTPUT", str(root / "path with spaces"))
    assert module["CommitOutputEnvironment"]().output == root / "path with spaces"


def test_copied_release_entry_point_loads_utilities(release_ci, monkeypatch):
    root, _, _ = release_ci
    output = root / "ci-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    result = subprocess.run(
        [sys.executable, str(root / "tools/scripts/release_ci.py"), "output-commit"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert (
        output.read_text() == f"commit={__import__('os').environ['EXPECTED_COMMIT']}\n"
    )
