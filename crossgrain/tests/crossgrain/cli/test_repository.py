"""Narthex integration tests for built-in Crossgrain repository commands."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from narthex.testing import run

from crossgrain.cli import repository as app_module
from crossgrain.core import Workspace
from crossgrain.services.execution import TaskInvocationBuilder
from crossgrain.repository.commands import isolation as isolation_module

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pixi.toml").is_file())


def _patch_release_side_effects(monkeypatch, tmp_path, seen=None):
    output = tmp_path / "CHANGELOG.md"
    monkeypatch.setattr(app_module, "ROOT", tmp_path)
    monkeypatch.setattr(
        app_module, "validate_release_ref", lambda root, settings: "a" * 40
    )

    def validate_dist(root, context):
        artifact = context.input("distributions")
        if seen is not None:
            seen["input-artifact"] = artifact
        return artifact.path

    def validate_output(root, context):
        artifact = context.output("changelog")
        if seen is not None:
            seen["output-artifact"] = artifact
        return artifact.path

    monkeypatch.setattr(app_module, "validate_distributions", validate_dist)
    monkeypatch.setattr(app_module, "validate_changelog_output", validate_output)
    monkeypatch.setattr(
        app_module,
        "generate_changelog",
        lambda root, path: path.write_text("# Release notes\n", encoding="utf-8"),
    )
    monkeypatch.delenv("CROSSGRAIN_REHEARSAL", raising=False)
    monkeypatch.delenv("CROSSGRAIN_RELEASE_REF", raising=False)
    monkeypatch.delenv("CROSSGRAIN_RELEASE_SHA", raising=False)
    return output


def test_release_notes_injects_crossgrain_artifact_context(monkeypatch, tmp_path):
    output = _patch_release_side_effects(monkeypatch, tmp_path)
    seen = {}

    class FakeTaskContext:
        def input(self, name):
            seen["input"] = name
            return type("Artifact", (), {"path": tmp_path / "dist"})()

        def output(self, name):
            seen["output"] = name
            return type("Artifact", (), {"path": output})()

    fake_context = FakeTaskContext()
    result = run(
        app_module.app,
        "release-notes",
        replace={app_module.task_context: lambda: fake_context},
        cwd=tmp_path,
        env={},
    )

    assert result.code == 0, result.err
    assert "Generated release notes" in result.out
    assert seen == {"input": "distributions", "output": "changelog"}
    assert output.read_text(encoding="utf-8") == "# Release notes\n"


def test_release_notes_reads_executor_built_artifact_context(monkeypatch, tmp_path):
    seen = {}
    output = _patch_release_side_effects(monkeypatch, tmp_path, seen)
    manifest = """[workspace]
name = "crossgrain-test"
projects = []

[tasks.build]
command = "python -c 'pass'"
[tasks.build.outputs.distributions]
path = "release-artifacts/dist"
role = "package"
format = "python-distributions"

[tasks.release-notes]
command = "crossgrain release-notes"
depends = ["build"]
[tasks.release-notes.outputs.changelog]
path = "CHANGELOG.md"
role = "release-notes"
format = "markdown"
"""
    (tmp_path / "crossgrain.toml").write_text(manifest, encoding="utf-8")
    workspace = Workspace(tmp_path)
    invocation = TaskInvocationBuilder(workspace).build(
        workspace.tasks["release-notes"]
    )
    monkeypatch.setenv(
        "CROSSGRAIN_INPUTS_JSON", invocation.env["CROSSGRAIN_INPUTS_JSON"]
    )
    monkeypatch.setenv(
        "CROSSGRAIN_OUTPUTS_JSON", invocation.env["CROSSGRAIN_OUTPUTS_JSON"]
    )

    result = run(app_module.app, "release-notes", cwd=tmp_path, env={})
    assert result.code == 0, result.err
    assert "Generated release notes" in result.out
    assert seen["input-artifact"].path == tmp_path / "release-artifacts/dist"
    assert seen["input-artifact"].role == "package"
    assert seen["input-artifact"].producer == "build"
    assert seen["output-artifact"].path == output
    assert seen["output-artifact"].format == "markdown"
    assert output.exists()


def test_release_notes_fails_closed_without_crossgrain_artifact_context(
    monkeypatch, tmp_path
):
    monkeypatch.delenv("CROSSGRAIN_INPUTS_JSON", raising=False)
    monkeypatch.delenv("CROSSGRAIN_OUTPUTS_JSON", raising=False)
    result = run(app_module.app, "release-notes", cwd=tmp_path, env={})
    assert result.code != 0
    assert "task context is not available" in result.err.lower()


def test_repository_commands_appear_in_crossgrain_help():
    result = run(app_module.app, "--help")
    assert result.code == 0, result.err
    assert "usage: crossgrain" in result.out.lower()
    for command in (
        "release-notes",
        "json-schema-check",
        "backlog-config-check",
        "tox-config-check",
        "lint-repo",
        "commit-message",
        "lint-changed",
        "lint-staged",
        "check-links",
        "lint-jinja",
        "restore-isolock-profiles",
        "release-ci",
    ):
        assert command in result.out
    assert app_module.app.mcp is False
    assert app_module.ROOT == ROOT


def test_crossgrain_console_entrypoint_runs_outside_checkout(tmp_path):
    bin_dir = Path(sys.executable).parent
    executable = next(
        (
            candidate
            for candidate in (bin_dir / "crossgrain", bin_dir / "crossgrain.exe")
            if candidate.is_file()
        ),
        None,
    )
    if executable is None:
        found = shutil.which("crossgrain")
        executable = Path(found) if found else None
    assert executable is not None, (
        "crossgrain must be installed in the test environment"
    )
    result = subprocess.run(
        [str(executable), "lint-repo", "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "complete lint command set" in result.stdout


def test_crossgrain_repository_module_imports_outside_checkout(tmp_path):
    core_source = ROOT / "crossgrain/src"
    inherited = os.environ.get("PYTHONPATH", "").split(os.pathsep)
    search_path = [str(core_source)] + [
        str(Path(entry).resolve())
        for entry in inherited
        if entry and Path(entry).resolve() != ROOT
    ]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(search_path)
    result = subprocess.run(
        [sys.executable, "-c", "import crossgrain.cli.repository"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    cli_result = subprocess.run(
        [sys.executable, "-m", "crossgrain", "lint-repo", "--help"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert cli_result.returncode == 0, cli_result.stderr
    assert "complete lint command set" in cli_result.stdout


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Isolock bootstrap profiles are Linux-only",
)
def test_restore_isolock_profiles_are_crossgrain_commands(monkeypatch, tmp_path):
    seed = tmp_path / ".isolock/bin/isolock"
    seed.parent.mkdir(parents=True)
    seed.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    seed.chmod(0o755)
    bootstrap = tmp_path / ".isolock/bootstrap.sh"
    bootstrap.parent.mkdir(parents=True, exist_ok=True)
    bootstrap.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(app_module, "ROOT", tmp_path)
    monkeypatch.setattr(isolation_module.subprocess, "run", fake_run)
    result = run(
        app_module.app,
        "restore-isolock-profiles",
        "--mode",
        "offline",
        cwd=tmp_path,
        env={},
    )
    assert result.code == 0, result.err
    assert calls[0][0] == [
        "sh",
        str(bootstrap),
        "--profile",
        "default",
        "--platform",
        "linux-64",
        "--offline",
    ]
    assert [call[0][1] for call in calls[1:]] == ["sync"] * 4
