import pytest
from crossgrain.core import Workspace, run


@pytest.fixture
def cached_demo(demo):
    """Arrange a demo workspace whose build outputs have a valid cache record."""
    workspace = Workspace(demo)
    messages = []
    assert run(workspace, ["app:build"], 2, False, messages.append)
    messages.clear()
    return demo, workspace, messages


def test_run_writes_declared_output_on_first_execution(demo):
    workspace = Workspace(demo)

    assert run(workspace, ["app:build"], 2, False)

    assert (
        demo / "packages/app/generated/app.txt"
    ).read_text().strip() == "app-v1 using core-v1"


def test_run_reuses_successful_task_and_prerequisite_cache(cached_demo):
    _demo, workspace, messages = cached_demo

    assert run(workspace, ["app:build"], 2, False, messages.append)

    assert "cached  core:build" in messages
    assert "cached  app:build" in messages


def test_run_invalidates_cache_when_prerequisite_input_changes(cached_demo):
    demo, workspace, messages = cached_demo

    (demo / "packages/core/src.txt").write_text("core-v2\n")
    messages.clear()
    assert run(workspace, ["app:build"], 2, False, messages.append)

    assert "run     core:build" in messages
    assert "run     app:build" in messages
    assert "core-v2" in (demo / "packages/app/generated/app.txt").read_text()


def test_run_rebuilds_when_declared_output_is_modified(cached_demo):
    demo, workspace, messages = cached_demo
    output = demo / "packages/app/generated/app.txt"
    output.write_text("stale output\n")
    messages.clear()
    assert run(workspace, ["app:build"], 2, False, messages.append)

    assert "run     app:build" in messages
    assert "core-v1" in output.read_text()


def test_run_rebuilds_when_declared_output_is_deleted(cached_demo):
    demo, workspace, messages = cached_demo

    (demo / "packages/app/generated/app.txt").unlink()
    messages.clear()
    assert run(workspace, ["app:build"], 2, False, messages.append)

    assert "run     app:build" in messages
    assert (demo / "packages/app/generated/app.txt").is_file()


def test_fresh_run_bypasses_existing_cache(cached_demo):
    _demo, workspace, messages = cached_demo

    assert run(workspace, ["app:build"], 2, True, messages.append)

    assert not any(message.startswith("cached") for message in messages)


def test_failure_blocks_downstream(demo, set_project_task_command):
    set_project_task_command("core", "build", 'python -c "raise SystemExit(3)"')
    w = Workspace(demo)
    log = []
    assert not run(w, ["app:build"], 2, False, log.append)
    assert any(x.startswith("failed  core:build") for x in log)
    assert "blocked app:build" in log


def test_missing_outputs_fail(demo, set_project_task_command):
    set_project_task_command("core", "build", "python -c \"print('no output')\"")
    w = Workspace(demo)
    log = []
    assert not run(w, ["core:build"], 1, False, log.append)
    assert any("missing declared outputs" in x for x in log)


def test_parallel_independent_tasks_and_shared_prerequisite(workspace_factory):
    workspace = workspace_factory(
        tasks={
            "left": {"command": "python rendezvous.py left right"},
            "right": {"command": "python rendezvous.py right left"},
            "all": {
                "command": "python -c 'print(123)'",
                "depends": ["left", "right"],
            },
        },
        files={
            "rendezvous.py": """import pathlib, sys, time
pathlib.Path(sys.argv[1]).touch()
deadline = time.monotonic() + 15
while not pathlib.Path(sys.argv[2]).exists():
    if time.monotonic() >= deadline: raise SystemExit(1)
    time.sleep(.01)
"""
        },
    )
    log = []
    assert run(workspace, ["all"], 2, False, log.append)
    assert log.index("done    left") < log.index("run     all")
    assert log.index("done    right") < log.index("run     all")


def test_pixi_requirement_preflights_prerequisites_before_any_side_effects(
    tmp_path, workspace_factory, monkeypatch
):
    import pytest
    from crossgrain.errors import CrossgrainError

    ws = workspace_factory(
        tasks={
            "first": {"command": "python first.py"},
            "required": {"command": "python required.py", "require-env": "docs"},
            "all": {
                "command": "python all.py",
                "depends": ["first", "required"],
            },
        },
        files={
            f"{name}.py": (
                f"from pathlib import Path\nPath('{name}.txt').write_text('ran')\n"
            )
            for name in ("first", "required", "all")
        },
    )
    monkeypatch.delenv("PIXI_ENVIRONMENT_NAME", raising=False)
    with pytest.raises(CrossgrainError, match="Pixi environment 'docs'") as err:
        run(ws, ["all"], 2, False)
    assert "--environment=docs crossgrain run all" in str(err.value)
    assert not (tmp_path / "first.txt").exists()
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "wrong")
    with pytest.raises(CrossgrainError, match="current environment is 'wrong'"):
        run(ws, ["all"], 2, False)
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "docs")
    assert run(ws, ["all"], 2, False)
    assert all(
        (tmp_path / f"{name}.txt").is_file() for name in ("first", "required", "all")
    )


def test_incompatible_pixi_requirements_fail_before_any_tasks(
    workspace_factory, monkeypatch
):
    import pytest
    from crossgrain.errors import CrossgrainError

    workspace = workspace_factory(
        tasks={
            "one": {"command": "echo one", "require-env": "docs"},
            "two": {"command": "echo two", "require-env": "release"},
            "all": {"command": "echo all", "depends": ["one", "two"]},
        }
    )
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "docs")
    logs = []
    with pytest.raises(CrossgrainError, match="incompatible Pixi environment") as err:
        run(workspace, ["all"], 2, False, logs.append)
    assert "one" in str(err.value) and "two" in str(err.value)
    assert not logs


def test_pixi_requirement_is_checked_before_cache_hit_and_cannot_be_spoofed(
    workspace_factory, monkeypatch
):
    import pytest
    from crossgrain.errors import CrossgrainError
    from crossgrain.services.execution import ExecutionService

    ws = workspace_factory(
        tasks={
            "build": {
                "command": "python build.py",
                "inputs": [],
                "outputs": {"result": "output.txt"},
                "require-env": "docs",
            }
        },
        files={
            "build.py": "from pathlib import Path\nPath('output.txt').write_text('ok')\n"
        },
    )
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "docs")
    messages = []
    assert run(ws, ["build"], 1, False, messages.append)
    messages.clear()
    assert run(ws, ["build"], 1, False, messages.append)
    assert "cached  build" in messages
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "default")
    messages.clear()
    with pytest.raises(CrossgrainError, match="Pixi environment"):
        run(ws, ["build"], 1, False, messages.append)
    assert not messages
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "docs")
    with pytest.raises(CrossgrainError, match="cannot override"):
        ExecutionService(ws).run(
            ["build"], 1, runtime_env={"PIXI_ENVIRONMENT_NAME": "wrong"}
        )
    ws.tasks["build"].env["PIXI_ENVIRONMENT_NAME"] = "wrong"
    with pytest.raises(CrossgrainError, match="cannot override"):
        run(ws, ["build"], 1, False)


@pytest.fixture
def pixi_required_workspace(tmp_path, workspace_factory):
    """Workspace whose build task requires the docs Pixi environment."""
    workspace_factory(tasks={"build": {"command": "echo build", "require-env": "docs"}})
    return tmp_path


def test_pixi_requirement_cli_hint(pixi_required_workspace, monkeypatch):
    from crossgrain.cli import app
    from narthex_cli import NarthexTestRunner

    monkeypatch.chdir(pixi_required_workspace)
    monkeypatch.delenv("PIXI_ENVIRONMENT_NAME", raising=False)

    result = NarthexTestRunner().invoke(app, ["run", "build"])

    assert result.exit_code == 1
    assert "--environment=docs crossgrain run build" in result.output


def test_ontology_serializes_pixi_requirement(pixi_required_workspace, monkeypatch):
    import json

    from crossgrain.cli import app
    from crossgrain.models import WorkspaceOntology
    from narthex_cli import NarthexTestRunner

    monkeypatch.chdir(pixi_required_workspace)

    result = NarthexTestRunner().invoke(app, ["ontology"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["tasks"][0]["definition"]["require_env"] == "docs"
    assert (
        WorkspaceOntology.model_validate_json(result.output)
        .tasks[0]
        .definition.require_env
        == "docs"
    )
