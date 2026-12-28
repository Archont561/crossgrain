"""Narthex repository-tools integration tests."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from crossgrain.core import Workspace
from crossgrain.services.execution import TaskInvocationBuilder
from tools import app as app_module
from narthex.testing import run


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


def test_repository_app_declares_distinct_console_entrypoint():
    tools_project = tomllib.loads(
        (app_module.ROOT / "tools/pyproject.toml").read_text(encoding="utf-8")
    )["project"]
    crossgrain_project = tomllib.loads(
        (app_module.ROOT / "packages/crossgrain/pyproject.toml").read_text(
            encoding="utf-8"
        )
    )["project"]
    tools_scripts = tools_project["scripts"]
    crossgrain_scripts = crossgrain_project["scripts"]

    assert tools_scripts == {"crossgrain-tools": "tools.app:main"}
    assert set(tools_scripts).isdisjoint(crossgrain_scripts)
    assert "narthex" not in tools_scripts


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
name = "tools-test"
projects = []

[tasks.build]
command = "python -c 'pass'"
[tasks.build.outputs.distributions]
path = "release-artifacts/dist"
role = "package"
format = "python-distributions"

[tasks.release-notes]
command = "python -m tools release-notes"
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


def test_narthex_help_lists_tools_without_exposing_mcp_commands():
    result = run(app_module.app, "--help")
    assert result.code == 0, result.err
    assert "usage: crossgrain-tools" in result.out.lower()
    assert "release-notes" in result.out
    assert "check-pixi-lock" in result.out
    assert "json-schema-check" in result.out
    assert "backlog-config-check" in result.out
    assert "tox-config-check" in result.out
    assert "lint-repo" in result.out
    assert "lint-changed" in result.out
    assert "lint-staged" in result.out
    assert "check-links" in result.out
    assert "prose" in result.out
    assert "lint-jinja" in result.out
    assert "restore-isolock-profiles" in result.out
    assert "release-ci" in result.out
    assert app_module.app.mcp is False
    assert app_module.ROOT == Path(__file__).resolve().parents[2]


def test_crossgrain_tools_console_entrypoint_runs_outside_checkout(tmp_path):
    bin_dir = Path(sys.executable).parent
    executable = next(
        (
            candidate
            for candidate in (
                bin_dir / "crossgrain-tools",
                bin_dir / "crossgrain-tools.exe",
            )
            if candidate.is_file()
        ),
        None,
    )
    if executable is None:
        found = shutil.which("crossgrain-tools")
        executable = Path(found) if found else None
    assert executable is not None, (
        "crossgrain-tools must be installed in the test environment"
    )
    result = subprocess.run(
        [str(executable), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "restore-isolock-profiles" in result.stdout


def test_tools_app_imports_repository_helpers_from_outside_checkout(tmp_path):
    repository = app_module.ROOT.resolve()
    tools_source = Path(app_module.__file__).resolve().parents[1]
    inherited = os.environ.get("PYTHONPATH", "").split(os.pathsep)
    search_path = [str(tools_source)] + [
        str(Path(entry).resolve())
        for entry in inherited
        if entry and Path(entry).resolve() != repository
    ]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(search_path)
    result = subprocess.run(
        [sys.executable, "-c", "import tools.app"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    module_result = subprocess.run(
        [sys.executable, "-m", "tools", "--help"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert module_result.returncode == 0, module_result.stderr
    assert "restore-isolock-profiles" in module_result.stdout


def test_pixi_executable_is_an_explicit_narthex_environment_option(monkeypatch):
    calls = []

    class Result:
        returncode = 0

    monkeypatch.setattr(
        app_module.subprocess,
        "run",
        lambda args, **kwargs: calls.append((args, kwargs)) or Result(),
    )
    result = run(
        app_module.app,
        "check-pixi-lock",
        env={"PIXI_EXE": "/opt/pixi"},
    )
    assert result.code == 0, result.err
    assert calls == [
        (["/opt/pixi", "lock", "--check"], {"cwd": app_module.ROOT, "check": False})
    ]


def test_pixi_lock_check_fails_with_actionable_error_when_run_outside_pixi():
    result = run(app_module.app, "check-pixi-lock", env={})
    assert result.code == 1
    assert "run this check through pixi" in result.err.lower()


def test_restore_isolock_profiles_are_app_commands(monkeypatch, tmp_path):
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
    monkeypatch.setattr(app_module.subprocess, "run", fake_run)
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
