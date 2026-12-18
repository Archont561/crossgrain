from crossgrain.core import Workspace, run


def test_run_cache_invalidation_and_output_injection(demo):
    w = Workspace(demo)
    messages = []
    assert run(w, ["app:build"], 2, False, messages.append)
    assert (
        demo / "packages/app/generated/app.txt"
    ).read_text().strip() == "app-v1 using core-v1"
    messages.clear()
    assert run(w, ["app:build"], 2, False, messages.append)
    assert "cached  core:build" in messages and "cached  app:build" in messages
    (demo / "packages/core/src.txt").write_text("core-v2\n")
    messages.clear()
    assert run(w, ["app:build"], 2, False, messages.append)
    assert "run     core:build" in messages and "run     app:build" in messages
    assert "core-v2" in (demo / "packages/app/generated/app.txt").read_text()
    (demo / "packages/app/generated/app.txt").write_text("stale output\n")
    messages.clear()
    assert run(w, ["app:build"], 2, False, messages.append)
    assert "run     app:build" in messages
    assert "core-v2" in (demo / "packages/app/generated/app.txt").read_text()
    (demo / "packages/app/generated/app.txt").unlink()
    messages.clear()
    assert run(w, ["app:build"], 2, False, messages.append)
    assert "run     app:build" in messages
    messages.clear()
    assert run(w, ["app:build"], 2, True, messages.append)
    assert not any(x.startswith("cached") for x in messages)


def test_failure_blocks_downstream(demo):
    p = demo / "packages/core/scripts/build.py"
    p.write_text("raise SystemExit(3)\n")
    w = Workspace(demo)
    log = []
    assert not run(w, ["app:build"], 2, False, log.append)
    assert any(x.startswith("failed  core:build") for x in log)
    assert "blocked app:build" in log


def test_missing_outputs_fail(demo):
    (demo / "packages/core/scripts/build.py").write_text('print("no output")\n')
    w = Workspace(demo)
    log = []
    assert not run(w, ["core:build"], 1, False, log.append)
    assert any("missing declared outputs" in x for x in log)


def test_parallel_independent_tasks_and_shared_prerequisite(tmp_path):
    (tmp_path / "crossgrain.toml").write_text("""[workspace]
projects=[]
[tasks.left]
command="python rendezvous.py left right"
[tasks.right]
command="python rendezvous.py right left"
[tasks.all]
command="python -c 'print(123)'"
depends=["left", "right"]
""")
    (tmp_path / "rendezvous.py").write_text("""import pathlib, sys, time
pathlib.Path(sys.argv[1]).touch()
for i in range(100):
    if pathlib.Path(sys.argv[2]).exists(): break
    time.sleep(.02)
else: raise SystemExit(1)
""")
    w = Workspace(tmp_path)
    log = []
    assert run(w, ["all"], 2, False, log.append)
    assert log.index("done    left") < log.index("run     all")
    assert log.index("done    right") < log.index("run     all")


def test_pixi_requirement_preflights_prerequisites_before_any_side_effects(
    tmp_path, monkeypatch
):
    import pytest
    from crossgrain.errors import CrossgrainError

    (tmp_path / "crossgrain.toml").write_text("""[workspace]
projects=[]
[tasks.first]
command="python -c \\"open('first.txt','w').write('ran')\\""
[tasks.required]
command="python -c \\"open('required.txt','w').write('ran')\\""
require-env="docs"
[tasks.all]
command="python -c \\"open('all.txt','w').write('ran')\\""
depends=["first", "required"]
""")
    monkeypatch.delenv("PIXI_ENVIRONMENT_NAME", raising=False)
    ws = Workspace(tmp_path)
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


def test_incompatible_pixi_requirements_fail_before_any_tasks(tmp_path, monkeypatch):
    import pytest
    from crossgrain.errors import CrossgrainError

    (tmp_path / "crossgrain.toml").write_text("""[workspace]
projects=[]
[tasks.one]
command="echo one"
require-env="docs"
[tasks.two]
command="echo two"
require-env="release"
[tasks.all]
command="echo all"
depends=["one", "two"]
""")
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "docs")
    logs = []
    with pytest.raises(CrossgrainError, match="incompatible Pixi environment") as err:
        run(Workspace(tmp_path), ["all"], 2, False, logs.append)
    assert "one" in str(err.value) and "two" in str(err.value)
    assert not logs


def test_pixi_requirement_is_checked_before_cache_hit_and_cannot_be_spoofed(
    tmp_path, monkeypatch
):
    import pytest
    from crossgrain.errors import CrossgrainError
    from crossgrain.services.execution import ExecutionService

    (tmp_path / "crossgrain.toml").write_text("""[workspace]
projects=[]
[tasks.build]
command="python -c \\"open('output.txt','w').write('ok')\\""
inputs=[]
outputs.result="output.txt"
require-env="docs"
""")
    ws = Workspace(tmp_path)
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


def test_pixi_requirement_cli_hint_and_ontology(tmp_path, monkeypatch):
    import json

    from crossgrain.cli import app
    from crossgrain.models import WorkspaceOntology
    from narthex_cli import NarthexTestRunner

    (tmp_path / "crossgrain.toml").write_text("""[workspace]
projects=[]
[tasks.build]
command="echo build"
require-env="docs"
""")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PIXI_ENVIRONMENT_NAME", raising=False)
    result = NarthexTestRunner().invoke(app, ["run", "build"])
    assert result.exit_code == 1
    assert "--environment=docs crossgrain run build" in result.output
    result = NarthexTestRunner().invoke(app, ["ontology"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["tasks"][0]["definition"]["require_env"] == "docs"
    assert (
        WorkspaceOntology.model_validate_json(result.output)
        .tasks[0]
        .definition.require_env
        == "docs"
    )
