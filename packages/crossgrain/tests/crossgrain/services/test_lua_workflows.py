from __future__ import annotations

import logging
from pathlib import Path

import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.execution import RunOptions
from crossgrain.services.lua_workflows import run_lua_step, validate_lua_source
from crossgrain.services.workflow_execution import compile_workflow, execute_workflow
from crossgrain.services.workflows import validate_workflow_data


def _workflow(data):
    return validate_workflow_data(data)


def test_lua_runtime_exposes_typed_inputs_outputs_and_structured_logs(caplog) -> None:
    source = "log.info('uppercasing'); outputs.result = string.upper(inputs.value)"
    with caplog.at_level(logging.INFO, logger="crossgrain.workflow"):
        outputs = run_lua_step(
            source,
            inputs={"value": "crossgrain"},
            workflow="sample",
            job="transform",
            step="upper",
            source_path="scripts/upper.lua",
        )

    assert outputs == {"result": "CROSSGRAIN"}
    paths = run_lua_step(
        "outputs.joined = table.concat(inputs.paths, ',')",
        inputs={"paths": ["src", "tests"]},
        workflow="sample",
        job="transform",
        step="join",
        source_path="scripts/join.lua",
    )
    assert paths == {"joined": "src,tests"}
    assert "workflow=sample job=transform step=upper uppercasing" in caplog.text


def test_lua_inputs_are_read_only_and_python_bridge_is_not_exposed() -> None:
    with pytest.raises(CrossgrainError, match="Lua runtime error"):
        run_lua_step(
            "inputs.value = 'changed'",
            inputs={"value": "fixed"},
            workflow="sample",
            job="transform",
            step="mutate",
            source_path="scripts/mutate.lua",
        )
    with pytest.raises(CrossgrainError, match="Lua runtime error"):
        run_lua_step(
            "inputs.paths[1] = 'changed'",
            inputs={"paths": ["fixed"]},
            workflow="sample",
            job="transform",
            step="mutate-nested",
            source_path="scripts/mutate-nested.lua",
        )
    with pytest.raises(CrossgrainError, match="Lua runtime error"):
        run_lua_step(
            "outputs.value = python.eval('1 + 1')",
            inputs={},
            workflow="sample",
            job="transform",
            step="bridge",
            source_path="scripts/bridge.lua",
        )


def test_lua_source_syntax_and_data_contracts_are_bounded() -> None:
    validate_lua_source("outputs.value = 'ok'", label="ok.lua")
    with pytest.raises(CrossgrainError, match="invalid Lua syntax"):
        validate_lua_source("function broken(\n", label="broken.lua")
    with pytest.raises(CrossgrainError, match="1 MiB"):
        run_lua_step(
            "outputs.value = 'ok'",
            inputs={"oversized": "x" * (1024 * 1024 + 1)},
            workflow="sample",
            job="transform",
            step="size",
            source_path="scripts/size.lua",
        )


def test_lua_runtime_rejects_infinite_loops_with_location() -> None:
    with pytest.raises(
        CrossgrainError, match=r"scripts/loop.lua\):1: Lua runtime error"
    ):
        run_lua_step(
            "while true do end",
            inputs={},
            workflow="sample",
            job="transform",
            step="loop",
            source_path="scripts/loop.lua",
        )


def test_workflow_lua_steps_compile_into_static_dag_and_pass_declared_outputs(
    workspace_factory,
) -> None:
    workspace = workspace_factory(tasks={})
    scripts = workspace.root / "scripts"
    scripts.mkdir()
    (scripts / "normalize.lua").write_text(
        "outputs.text = string.upper(inputs.text)", encoding="utf-8"
    )
    (scripts / "decorate.lua").write_text(
        "outputs.text = '[' .. inputs.text .. ']'", encoding="utf-8"
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "lua-pipeline",
            "inputs": {"title": {"type": "string"}},
            "jobs": {
                "transform": {
                    "inputs": {
                        "title": {"type": "string", "from": {"workflow": "title"}}
                    },
                    "outputs": {
                        "result": {
                            "type": "string",
                            "from": {"step": "decorate", "output": "text"},
                        }
                    },
                    "steps": [
                        {
                            "id": "normalize",
                            "lua": {
                                "script": "scripts/normalize.lua",
                                "inputs": {"text": {"type": "string"}},
                                "outputs": {"text": {"type": "string"}},
                            },
                            "with": {"text": {"job_input": "title"}},
                        },
                        {
                            "id": "decorate",
                            "lua": {
                                "script": "scripts/decorate.lua",
                                "inputs": {"text": {"type": "string"}},
                                "outputs": {"text": {"type": "string"}},
                            },
                            "with": {"text": {"step": "normalize", "output": "text"}},
                        },
                    ],
                }
            },
        }
    )
    compiled = compile_workflow(workflow, workspace, ["title=hello"])
    plan = compiled.plan().as_dict()
    assert [node["kind"] for node in plan["nodes"]] == ["lua", "lua"]
    assert plan["nodes"][0]["content_hash"]
    assert "Lupa" in plan["nodes"][0]["runtime"]
    assert plan["nodes"][0]["cache"] == "disabled"
    assert plan["nodes"][0]["inputs"] == [{"name": "text", "type": "string"}]
    assert plan["nodes"][0]["outputs"] == [{"name": "text", "type": "string"}]
    assert plan["nodes"][1]["bindings"] == ["text <- step.normalize.text"]
    assert execute_workflow(compiled, RunOptions(cache_enabled=False))


def test_workflow_lua_output_contract_is_checked_before_consumers_run(
    workspace_factory,
) -> None:
    workspace = workspace_factory(tasks={})
    script = workspace.root / "bad-output.lua"
    script.write_text("outputs.result = 10", encoding="utf-8")
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "bad-output",
            "jobs": {
                "job": {
                    "steps": [
                        {
                            "id": "produce",
                            "lua": {
                                "script": "bad-output.lua",
                                "outputs": {"result": {"type": "string"}},
                            },
                        }
                    ]
                }
            },
        }
    )
    compiled = compile_workflow(workflow, workspace)

    assert not execute_workflow(compiled, RunOptions(cache_enabled=False))


def test_workflow_lua_rejects_forward_and_mismatched_step_bindings() -> None:
    data = {
        "schema_version": 1,
        "name": "bad-lua",
        "jobs": {
            "job": {
                "steps": [
                    {
                        "id": "first",
                        "lua": {
                            "script": "step.lua",
                            "inputs": {"value": {"type": "integer"}},
                            "outputs": {"value": {"type": "integer"}},
                        },
                        "with": {"value": {"step": "later", "output": "value"}},
                    },
                    {
                        "id": "later",
                        "lua": {
                            "script": "step.lua",
                            "outputs": {"value": {"type": "string"}},
                        },
                    },
                ]
            }
        },
    }
    with pytest.raises(CrossgrainError, match="must reference an earlier step"):
        _workflow(data)


def test_workflow_discovery_checks_lua_before_execution(tmp_path: Path) -> None:
    from crossgrain.services.workflows import discover_workflows

    workflow_dir = tmp_path / ".crossgrain" / "workflows"
    workflow_dir.mkdir(parents=True)
    (tmp_path / "bad.lua").write_text("this is not valid Lua !", encoding="utf-8")
    (workflow_dir / "bad.yml").write_text(
        "schema_version: 1\nname: bad\njobs:\n  check:\n    steps:\n"
        "      - id: invalid\n        lua:\n          script: bad.lua\n",
        encoding="utf-8",
    )

    with pytest.raises(CrossgrainError, match="invalid Lua syntax"):
        discover_workflows(tmp_path)
