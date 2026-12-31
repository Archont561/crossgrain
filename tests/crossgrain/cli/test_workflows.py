from __future__ import annotations

from pathlib import Path

import tomlkit
from crossgrain.cli import app
from crossgrain.services.execution import (
    ExecutionService,
    RunOptions,
    TaskCommandInvoker,
)
from crossgrain.services.planning import PlanningService
from crossgrain.services.workflow_execution import compile_workflow, execute_workflow
from crossgrain.services.workflows import discover_workflows
from crossgrain.services.workspace import WorkspaceService
from narthex_cli import NarthexTestRunner

_TASK_COMMAND = "python -c \"open('workflow-ran.txt', 'w').write('ran')\""
_WORKFLOW = """schema_version: 1
name: sample
triggers:
  - id: manual
    type: manual
jobs:
  marker:
    steps:
      - task: workflow-marker
"""


def _setup(demo):
    manifest_path = demo / "crossgrain.toml"
    manifest = tomlkit.parse(manifest_path.read_text(encoding="utf-8"))
    manifest["tasks"]["workflow-marker"] = {"command": _TASK_COMMAND}
    manifest_path.write_text(tomlkit.dumps(manifest), encoding="utf-8")
    workflow_path = demo / ".crossgrain/workflows/sample.yaml"
    workflow_path.parent.mkdir(parents=True, exist_ok=True)
    workflow_path.write_text(_WORKFLOW, encoding="utf-8")
    return demo / "workflow-ran.txt"


def test_workflow_cli_list_plan_and_dry_run_are_manual_and_side_effect_free(
    demo, monkeypatch
):
    marker = _setup(demo)
    monkeypatch.chdir(demo)
    runner = NarthexTestRunner()

    listed = runner.invoke(app, ["workflow", "list"])
    assert listed.exit_code == 0, listed.err
    assert "sample" in listed.stdout
    assert not marker.exists()

    planned = runner.invoke(app, ["workflow", "plan", "sample"])
    assert planned.exit_code == 0, planned.err
    assert "workflow-marker" in planned.stdout
    assert not marker.exists()

    dry = runner.invoke(app, ["--dry-run", "workflow", "run", "sample"])
    assert dry.exit_code == 0, dry.err
    assert "workflow-marker" in dry.stdout
    assert dry.stdout == planned.stdout
    assert not marker.exists()


def test_workflow_cli_run_requires_name_and_executes_only_explicitly(demo, monkeypatch):
    marker = _setup(demo)
    monkeypatch.chdir(demo)
    runner = NarthexTestRunner()

    missing = runner.invoke(app, ["workflow", "run"])
    assert missing.exit_code != 0
    assert not marker.exists()

    executed = runner.invoke(app, ["workflow", "run", "sample", "--cache=false"])
    assert executed.exit_code == 0, executed.err
    assert marker.read_text(encoding="utf-8") == "ran"


def test_workflow_watch_dry_plan_and_foreground_dispatch(demo, monkeypatch):
    marker = _setup(demo)
    workflow_path = demo / ".crossgrain/workflows/sample.yaml"
    workflow_path.write_text(
        _WORKFLOW.replace(
            "  - id: manual\n    type: manual",
            "  - id: manual\n    type: manual\n  - id: source-watch\n    type: watch\n    include: [src/*.txt]\n    exclude: [src/generated.txt]",
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(demo)
    runner = NarthexTestRunner()
    planned = runner.invoke(app, ["--dry-run", "workflow", "watch", "sample"])
    assert planned.exit_code == 0, planned.err
    ordinary_plan = runner.invoke(app, ["workflow", "plan", "sample"])
    assert ordinary_plan.exit_code == 0, ordinary_plan.err
    assert planned.stdout == ordinary_plan.stdout
    assert "workflow-marker" in planned.stdout
    assert not marker.exists()

    calls = []

    class WatchStub:
        def load(self):
            return WorkspaceService().load(demo)

        def watch_files(self, workspace, include, exclude, config, dispatch):
            calls.append((include, exclude))
            assert dispatch([], True) is True
            return True

    from crossgrain.cli import workflows as workflow_cli
    from crossgrain.cli.common import get_watch_service

    monkeypatch.setitem(
        app.dependency_overrides, get_watch_service, lambda: WatchStub()
    )
    monkeypatch.setattr(workflow_cli, "execute_workflow", lambda *a, **k: True)
    executed = runner.invoke(app, ["workflow", "watch", "sample"])
    assert executed.exit_code == 0, executed.err
    assert calls == [(["src/*.txt"], ["src/generated.txt"])]


def test_workflow_watch_requires_explicit_structural_declaration(demo, monkeypatch):
    _setup(demo)
    monkeypatch.chdir(demo)
    result = NarthexTestRunner().invoke(app, ["workflow", "watch", "sample"])
    assert result.exit_code != 0
    assert "exactly one structural watch trigger" in result.err


def test_workflow_watch_declaration_is_closed_and_workspace_relative():
    import pytest
    from crossgrain.services.workflows import (
        WorkflowValidationError,
        validate_workflow_data,
    )

    base = {
        "schema_version": 1,
        "name": "watchable",
        "triggers": [{"id": "watch", "type": "watch", "include": ["src/**/*.py"]}],
        "jobs": {"build": {"steps": [{"task": "workflow-marker"}]}},
    }
    valid = validate_workflow_data(base)
    assert valid.triggers[0].type == "watch"

    for invalid_trigger in (
        {"id": "watch", "type": "watch", "include": ["../outside"]},
        {"id": "watch", "type": "watch", "include": ["/absolute/path"]},
        {"id": "watch", "type": "watch", "include": ["C:/outside"]},
        {
            "id": "watch",
            "type": "watch",
            "include": ["src/**"],
            "when": "changed_files != []",
        },
    ):
        data = {**base, "triggers": [invalid_trigger]}
        with pytest.raises(WorkflowValidationError):
            validate_workflow_data(data)


def test_workflow_cli_accepts_repeated_input_values_and_rejects_escape(
    demo, monkeypatch
):
    workflow_path = demo / ".crossgrain/workflows/typed.yaml"
    workflow_path.parent.mkdir(parents=True, exist_ok=True)
    workflow_path.write_text(
        """schema_version: 1
name: typed
inputs:
  targets:
    type: paths
jobs:
  consume:
    inputs:
      files:
        type: paths
        from: {workflow: targets}
    steps:
      - id: inspect
        shell: sh
        env:
          TARGETS: {job_input: files}
        run: test -n \\"$TARGETS\\"
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(demo)
    runner = NarthexTestRunner()

    planned = runner.invoke(
        app,
        [
            "workflow",
            "plan",
            "typed",
            "--input",
            "targets=first=piece",
            "--input",
            "targets=second",
        ],
    )
    assert planned.exit_code == 0, planned.err
    assert "TARGETS" in planned.stdout
    assert "first=piece" not in planned.stdout
    assert str(demo / "second") not in planned.stdout

    escaped = runner.invoke(
        app, ["workflow", "plan", "typed", "--input", "targets=../outside"]
    )
    assert escaped.exit_code != 0
    assert "inside the workspace" in escaped.err


def test_docs_readonly_pilot_plan_matches_existing_direct_task_selection(repo):
    runner = NarthexTestRunner()
    workflow_plan = runner.invoke(app, ["workflow", "plan", "docs-readonly"])
    assert workflow_plan.exit_code == 0, workflow_plan.err
    assert "docs:css-test" in workflow_plan.stdout
    assert "docs:typecheck" in workflow_plan.stdout

    css_plan = runner.invoke(app, ["plan", "docs:css-test"])
    typecheck_plan = runner.invoke(app, ["plan", "docs:typecheck"])
    assert css_plan.exit_code == 0, css_plan.err
    assert typecheck_plan.exit_code == 0, typecheck_plan.err
    assert "docs:css-test [selected]" in css_plan.stdout
    assert "docs:typecheck [selected]" in typecheck_plan.stdout


def test_document_generation_workflows_plan_the_existing_generation_tasks(repo):
    workflows = discover_workflows(repo)
    workspace = WorkspaceService().load(repo)

    for name, task in (
        ("generate-project-docs", "crossgrain:generate-project-docs"),
        ("generate-workspace-docs", "crossgrain:generate-workspace-docs"),
    ):
        compiled = compile_workflow(workflows[name], workspace)
        assert compiled.plan().selected == (task,)


def test_root_check_pilot_plan_and_dry_run_match_direct_check_plan(repo):
    workspace = WorkspaceService().load(repo)
    workflow = discover_workflows(repo)["root-check-pilot"]
    compiled = compile_workflow(workflow, workspace)
    direct_plan = PlanningService(workspace).plan("check")
    workflow_plan = compiled.plan()

    assert workflow_plan.selected == direct_plan.selected
    assert workflow_plan.order == direct_plan.order

    runner = NarthexTestRunner()
    planned = runner.invoke(app, ["workflow", "plan", "root-check-pilot"])
    dry = runner.invoke(app, ["--dry-run", "workflow", "run", "root-check-pilot"])
    direct = runner.invoke(app, ["plan", "check"])
    assert planned.exit_code == 0, planned.err
    assert dry.exit_code == 0, dry.err
    assert direct.exit_code == 0, direct.err
    assert planned.stdout == dry.stdout
    rendered_order = [
        line.split(" [selected]")[0].split(" <- ")[0]
        for line in direct.stdout.splitlines()
        if line
    ]
    assert tuple(rendered_order) == direct_plan.order


def test_repository_check_workflow_composes_the_direct_check_task(repo):
    workspace = WorkspaceService().load(repo)
    workflow = discover_workflows(repo)["repository-check"]
    compiled = compile_workflow(workflow, workspace)
    direct_plan = PlanningService(workspace).plan("check")
    assert compiled.plan().selected == direct_plan.selected
    assert compiled.plan().order == direct_plan.order


def test_root_check_pilot_execution_status_and_output_match_direct_check(
    repo, monkeypatch
):
    workspace = WorkspaceService().load(repo)
    workflow = discover_workflows(repo)["root-check-pilot"]
    compiled = compile_workflow(workflow, workspace)
    options = RunOptions(cache_enabled=False)
    invocations = []

    def command_for(_self, task):
        return task.command

    def run_command(_self, command, *, cwd, env):
        invocations.append(
            (
                command,
                cwd,
                {
                    name: value
                    for name, value in env.items()
                    if name.startswith("CROSSGRAIN_")
                },
            )
        )
        return 0

    coverage_output = workspace.tasks["crossgrain:test"].outputs["coverage"]["absolute"]
    path_exists = Path.exists

    def exists(path):
        return True if path == coverage_output else path_exists(path)

    monkeypatch.setattr(Path, "exists", exists)
    monkeypatch.setenv("PIXI_EXE", "/test/pixi")
    monkeypatch.setattr(TaskCommandInvoker, "command_for", command_for)
    monkeypatch.setattr(TaskCommandInvoker, "run", run_command)

    workflow_events = []
    workflow_ok = execute_workflow(compiled, options, emit=workflow_events.append)
    workflow_invocations = list(invocations)
    invocations.clear()

    direct_events = []
    direct_ok = ExecutionService(workspace).run(
        ["check"], options, emit=direct_events.append
    )

    assert workflow_ok is direct_ok is True
    assert workflow_events == direct_events
    assert workflow_invocations == invocations


def test_docs_pilot_execution_status_and_output_match_direct_task_runs(
    repo, monkeypatch
):
    workspace = WorkspaceService().load(repo)
    workflow = discover_workflows(repo)["docs-readonly"]
    compiled = compile_workflow(workflow, workspace)
    options = RunOptions(cache_enabled=False)
    actual_commands = []

    def command_for(_self, task):
        return task.command

    def run_command(_self, command, *, cwd, env):
        actual_commands.append((command, cwd))
        return 0

    monkeypatch.setenv("PIXI_EXE", "/test/pixi")
    monkeypatch.setattr(TaskCommandInvoker, "command_for", command_for)
    monkeypatch.setattr(TaskCommandInvoker, "run", run_command)

    workflow_output = []
    workflow_ok = execute_workflow(compiled, options, emit=workflow_output.append)
    workflow_commands = list(actual_commands)
    actual_commands.clear()

    direct_output = []
    direct_ok = True
    service = ExecutionService(workspace)
    for key in ("docs:css-test", "docs:typecheck"):
        direct_ok = service.run([key], options, emit=direct_output.append) and direct_ok

    assert workflow_ok is direct_ok is True
    assert workflow_output == direct_output
    assert workflow_commands == actual_commands
    assert [line.split()[1] for line in workflow_output if line.startswith("done")] == [
        "docs:css-test",
        "docs:typecheck",
    ]
