"""Exercise change-based CI selection using real disposable Git repositories."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "scripts/lint_changed.py").is_file()
)


def git(root, *args):
    return subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout.strip()


@pytest.fixture
def change_module(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "crossgrain_lint_changed", ROOT / "scripts/lint_changed.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def repository(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "core.autocrlf", "false")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    (tmp_path / "initial.py").write_text("value = 1\n", newline="\n")
    git(tmp_path, "add", "initial.py")
    git(tmp_path, "commit", "-qm", "initial")
    return tmp_path


def commit(root, message):
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def test_changed_lint_skips_skills_pinned_by_lockfile(
    change_module, tmp_path, monkeypatch, capsys
):
    import _utils.changes as changes

    captured = {}

    def fake_lint_paths(paths, **kwargs):
        captured["paths"] = paths
        captured["kwargs"] = kwargs
        return 0

    monkeypatch.setattr(changes, "lint_paths", fake_lint_paths)
    paths = [
        ".agents/skills/tdd/SKILL.md",
        "backlog/tasks/task-example.md",
    ]
    assert changes.lint_changed_files(tmp_path, paths, False) == 0
    assert captured["paths"] == ["backlog/tasks/task-example.md"]
    assert captured["kwargs"] == {"root": tmp_path, "label": "changed"}
    assert (
        "Skipping style lint for 1 files pinned by skills-lock.json."
        in capsys.readouterr().out
    )


def test_pull_request_and_push_identify_docs_only(change_module, repository):
    base = git(repository, "rev-parse", "HEAD")
    document = repository / "docs/content/docs/guide with spaces.mdx"
    document.parent.mkdir(parents=True)
    document.write_text("# Guide\n", newline="\n")
    commit(repository, "add docs")
    event = {"pull_request": {"base": {"sha": base}}}
    paths = change_module.changed_paths(repository, "pull_request", event)
    assert paths == ["docs/content/docs/guide with spaces.mdx"]
    assert change_module.is_docs_only(paths)
    assert change_module.changed_paths(repository, "push", {"before": base}) == paths


def test_deletion_and_cross_category_renames_force_full_checks(
    change_module, repository
):
    base = git(repository, "rev-parse", "HEAD")
    docs = repository / "docs"
    docs.mkdir()
    git(repository, "mv", "initial.py", "docs/renamed.mdx")
    commit(repository, "rename")
    paths = change_module.changed_paths(repository, "push", {"before": base})
    assert set(paths) == {"initial.py", "docs/renamed.mdx"}
    assert not change_module.is_docs_only(paths)
    previous = git(repository, "rev-parse", "HEAD")
    (docs / "renamed.mdx").unlink()
    commit(repository, "remove docs")
    paths = change_module.changed_paths(repository, "push", {"before": previous})
    assert paths == ["docs/renamed.mdx"] and change_module.is_docs_only(paths)


def test_missing_or_invalid_comparison_uses_full_checks(change_module, repository):
    current = git(repository, "rev-parse", "HEAD")
    for name, event in (
        ("push", {"before": "0" * 40}),
        ("push", {"before": "f" * 40}),
        ("push", {"before": current, "deleted": True}),
        ("push", {"before": current}),
        ("pull_request", {"pull_request": None}),
        ("workflow_dispatch", {}),
    ):
        assert change_module.changed_paths(repository, name, event) is None
        assert not change_module.is_docs_only(None)


def test_ci_lint_uses_changed_files_and_emits_docs_flag(
    change_module, repository, tmp_path, monkeypatch, capsys
):
    for name in ("rude.toml", ".rumdl.toml", ".vale.ini", "lychee.toml"):
        shutil.copy(ROOT / name, repository / name)
    shutil.copytree(ROOT / ".vale", repository / ".vale")
    commit(repository, "lint config")
    base = git(repository, "rev-parse", "HEAD")
    doc = repository / "docs/guide.mdx"
    doc.parent.mkdir()
    doc.write_text("# Guide\n\nUseful content.\n", newline="\n")
    commit(repository, "docs")
    event = tmp_path.parent / (tmp_path.name + "-event.json")
    event.write_text(json.dumps({"before": base}), newline="\n")
    output = tmp_path.parent / (tmp_path.name + "-output")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(change_module, "ROOT", repository)
    assert change_module.main() == 0
    assert output.read_text() == "docs_only=true\n"
    log = capsys.readouterr().out
    assert "+ rumdl" in log and "+ lychee" in log and "+ ruff" not in log
    base = git(repository, "rev-parse", "HEAD")
    (repository / "changed.py").write_text("value = 1\n", newline="\n")
    commit(repository, "python")
    event.write_text(json.dumps({"before": base}), newline="\n")
    assert change_module.main() == 0
    assert output.read_text().endswith("docs_only=false\n")
    log = capsys.readouterr().out
    assert "+ rude" in log and "+ ruff check" in log and "+ ruff format" in log


def test_unknown_event_falls_back_to_full_lint(
    change_module, repository, tmp_path, monkeypatch
):
    output = tmp_path.parent / (tmp_path.name + "-fallback-output")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(change_module, "ROOT", repository)
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert change_module.main() == 0
    assert calls[0][0][1] == str(repository / "scripts/lint_repo.py")
    assert output.read_text() == "docs_only=false\n"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell shim")
def test_ci_lefthook_group_runs_changed_lint(repository, tmp_path):
    if os.name == "nt":
        pytest.skip("the Pixi shim uses a POSIX shell")
    for name in (
        "rude.toml",
        ".rumdl.toml",
        ".vale.ini",
        "lefthook.yml",
        "lychee.toml",
    ):
        shutil.copy(ROOT / name, repository / name)
    shutil.copytree(ROOT / ".vale", repository / ".vale")
    (repository / "scripts").mkdir()
    for name in ("lint_changed.py", "lint_repo.py"):
        shutil.copy(ROOT / "scripts" / name, repository / "scripts" / name)
    shutil.copytree(
        ROOT / "scripts/_utils",
        repository / "scripts/_utils",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (repository / "crossgrain.toml").write_text(
        "[workspace]\nprojects=[]\n"
        '[tasks.ci-lint]\ncommand="lefthook run ci --no-auto-install"\ncache=false\n'
        '[tasks.lint-changed]\ncommand="python scripts/lint_changed.py"\ncache=false\n',
        newline="\n",
    )
    base = commit(repository, "configure ci hook")
    doc = repository / "docs/guide.mdx"
    doc.parent.mkdir()
    doc.write_text("# Guide\n\nUseful content.\n", newline="\n")
    commit(repository, "change docs")
    event = tmp_path.parent / (tmp_path.name + "-hook-event.json")
    event.write_text(json.dumps({"before": base}), newline="\n")
    output = tmp_path.parent / (tmp_path.name + "-hook-output")
    bin_dir = tmp_path.parent / (tmp_path.name + "-bin")
    bin_dir.mkdir()
    shim = bin_dir / "pixi"
    shim.write_text(
        '#!/bin/sh\n[ "$1" = run ] || exit 2\nshift\n[ "$1" = --locked ] || exit 2\nshift\nexec "$@"\n',
        newline="\n",
    )
    shim.chmod(0o755)
    env = os.environ.copy()
    env.update(
        {
            "PATH": str(bin_dir) + os.pathsep + env["PATH"],
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_EVENT_PATH": str(event),
            "GITHUB_OUTPUT": str(output),
        }
    )
    result = subprocess.run(
        ["crossgrain", "run", "ci-lint"],
        check=False,
        cwd=repository,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert output.read_text() == "docs_only=true\n"
    assert "rumdl" in result.stdout
    assert not (repository / ".git/hooks/pre-commit").exists()

    base = git(repository, "rev-parse", "HEAD")
    doc.write_text("# Guide\n\n##Missing space\n", newline="\n")
    commit(repository, "break docs")
    event.write_text(json.dumps({"before": base}), newline="\n")
    output.unlink()
    failed = subprocess.run(
        ["crossgrain", "run", "ci-lint"],
        check=False,
        cwd=repository,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert failed.returncode != 0, failed.stdout + failed.stderr
    assert not output.exists()


def test_ci_settings_ignore_dotenv_and_parse_optional_paths(
    change_module, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "GITHUB_EVENT_NAME=push\nGITHUB_OUTPUT=unexpected\n", newline="\n"
    )
    for name in ("GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH", "GITHUB_OUTPUT"):
        monkeypatch.delenv(name, raising=False)
    settings = change_module.CIEnvironment()
    assert settings.event_name == ""
    assert settings.event_path is None and settings.output is None
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(tmp_path / "event with spaces"))
    monkeypatch.setenv("GITHUB_OUTPUT", "")
    settings = change_module.CIEnvironment()
    assert settings.event_path == tmp_path / "event with spaces"
    assert settings.output is None


@pytest.mark.parametrize("payload", ["not json", "[]", "null"])
def test_bad_ci_event_falls_back_without_skipping_checks(
    change_module, repository, tmp_path, monkeypatch, payload
):
    event = tmp_path.parent / (tmp_path.name + "-bad-event")
    event.write_text(payload, newline="\n")
    output = tmp_path.parent / (tmp_path.name + "-bad-output")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(change_module, "ROOT", repository)
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert change_module.main() == 0
    assert calls == [[sys.executable, str(repository / "scripts/lint_repo.py")]]
    assert output.read_text() == "docs_only=false\n"
