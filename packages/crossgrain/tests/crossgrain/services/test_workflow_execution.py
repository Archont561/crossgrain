from __future__ import annotations

import shutil
from pathlib import Path
from types import MappingProxyType

import pytest
from crossgrain.domain import TaskKey
from crossgrain.errors import CrossgrainError
from crossgrain.plugins import (
    PluginContext,
    PluginWorkspaceSnapshot,
    RegisteredWorkflowAction,
    WorkflowActionDescriptor,
    WorkflowActionPort,
)
from crossgrain.services.execution import RunOptions, TaskInvocationBuilder
from crossgrain.services.workflow_execution import (
    WorkflowTaskCommandInvoker,
    _current_platform,
    compile_workflow,
    execute_workflow,
    resolve_workflow_inputs,
)
from crossgrain.services.workflows import validate_workflow_data


def _workflow(data):
    return validate_workflow_data(data)


def test_plugin_action_plan_and_runtime_outputs_share_workflow_dag(workspace_factory):
    workspace = workspace_factory(tasks={})
    observed = []

    def normalize(context, inputs):
        assert context.workflow == "plugin-flow"
        assert context.job == "produce"
        return {"value": inputs["value"].strip().upper()}

    def consume(context, inputs):
        observed.append((context.step, inputs["value"]))
        return {}

    snapshot = PluginWorkspaceSnapshot.from_workspace(workspace)
    plugin_context = PluginContext("demo", snapshot, MappingProxyType({}))
    normalize_action = RegisteredWorkflowAction(
        "demo",
        1,
        plugin_context,
        WorkflowActionDescriptor(
            action_id="normalize",
            version="1.0.0",
            inputs={"value": WorkflowActionPort("string")},
            outputs={"value": WorkflowActionPort("string")},
            platforms=(_current_platform(),),
            effects=("workspace-read",),
            run=normalize,
        ),
    )
    consume_action = RegisteredWorkflowAction(
        "demo",
        1,
        plugin_context,
        WorkflowActionDescriptor(
            action_id="consume",
            version="2.1.0",
            inputs={"value": WorkflowActionPort("string")},
            outputs={},
            platforms=(_current_platform(),),
            effects=(),
            run=consume,
        ),
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "plugin-flow",
            "inputs": {"message": {"type": "string"}},
            "jobs": {
                "consume": {
                    "needs": ["produce"],
                    "inputs": {
                        "result": {
                            "type": "string",
                            "from": {"needs": "produce", "output": "result"},
                        }
                    },
                    "steps": [
                        {
                            "id": "use-result",
                            "plugin": "demo",
                            "action": "consume",
                            "with": {"value": {"job_input": "result"}},
                        }
                    ],
                },
                "produce": {
                    "inputs": {
                        "message": {
                            "type": "string",
                            "from": {"workflow": "message"},
                        }
                    },
                    "outputs": {
                        "result": {
                            "type": "string",
                            "from": {"step": "normalize", "output": "value"},
                        }
                    },
                    "steps": [
                        {
                            "id": "normalize",
                            "plugin": "demo",
                            "action": "normalize",
                            "with": {"value": {"job_input": "message"}},
                        }
                    ],
                },
            },
        }
    )
    compiled = compile_workflow(
        workflow,
        workspace,
        ["message=private-value"],
        actions={
            ("demo", "normalize"): normalize_action,
            ("demo", "consume"): consume_action,
        },
    )
    plan = compiled.plan().as_dict()
    assert "private-value" not in str(plan)
    assert plan["order"].index("@workflow/plugin-flow/produce/normalize") < plan[
        "order"
    ].index("@workflow/plugin-flow/consume/use-result")
    normalize_node = next(
        node for node in plan["nodes"] if node["action"] == "normalize"
    )
    assert normalize_node["plugin"] == "demo"
    assert normalize_node["version"] == "1.0.0"
    assert normalize_node["api_major"] == 1
    assert normalize_node["effects"] == ["workspace-read"]
    assert normalize_node["cache"] == "disabled"
    assert observed == []

    assert execute_workflow(
        compiled, RunOptions(jobs=2, fresh=False, cache_enabled=False)
    )
    assert observed == [("use-result", "PRIVATE-VALUE")]


def test_plugin_action_type_mismatch_fails_before_action_runs(workspace_factory):
    workspace = workspace_factory(tasks={})
    called = []
    context = PluginContext(
        "demo", PluginWorkspaceSnapshot.from_workspace(workspace), MappingProxyType({})
    )
    registered = RegisteredWorkflowAction(
        "demo",
        1,
        context,
        WorkflowActionDescriptor(
            action_id="count",
            version="1.0.0",
            inputs={"count": WorkflowActionPort("integer")},
            outputs={},
            platforms=(_current_platform(),),
            effects=(),
            run=lambda context, values: called.append(values) or {},
        ),
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "typed-action",
            "jobs": {
                "run": {
                    "steps": [
                        {
                            "id": "count",
                            "plugin": "demo",
                            "action": "count",
                            "with": {"count": "not-an-integer"},
                        }
                    ]
                }
            },
        }
    )
    with pytest.raises(CrossgrainError, match="declared type 'integer'"):
        compile_workflow(workflow, workspace, actions={("demo", "count"): registered})
    assert called == []


def test_plugin_action_host_platform_is_checked_before_execution(
    workspace_factory, monkeypatch
):
    workspace = workspace_factory(tasks={})
    context = PluginContext(
        "demo", PluginWorkspaceSnapshot.from_workspace(workspace), MappingProxyType({})
    )
    registered = RegisteredWorkflowAction(
        "demo",
        1,
        context,
        WorkflowActionDescriptor(
            action_id="windows-only",
            version="1.0.0",
            inputs={},
            outputs={},
            platforms=("win-64",),
            effects=(),
            run=lambda context, values: {},
        ),
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "platform-action",
            "jobs": {
                "run": {
                    "steps": [
                        {
                            "id": "platform",
                            "plugin": "demo",
                            "action": "windows-only",
                        }
                    ]
                }
            },
        }
    )
    monkeypatch.setattr(
        "crossgrain.services.workflow_execution._current_platform",
        lambda: "linux-64",
    )
    with pytest.raises(CrossgrainError, match="does not support host platform"):
        compile_workflow(
            workflow,
            workspace,
            actions={("demo", "windows-only"): registered},
        )


def test_plugin_action_output_contract_is_enforced_at_runtime(workspace_factory):
    workspace = workspace_factory(tasks={})
    context = PluginContext(
        "demo", PluginWorkspaceSnapshot.from_workspace(workspace), MappingProxyType({})
    )
    registered = RegisteredWorkflowAction(
        "demo",
        1,
        context,
        WorkflowActionDescriptor(
            action_id="bad-output",
            version="1.0.0",
            inputs={},
            outputs={"result": WorkflowActionPort("string")},
            platforms=(_current_platform(),),
            effects=(),
            run=lambda context, values: {"unexpected": "value"},
        ),
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "bad-output-flow",
            "jobs": {
                "run": {
                    "steps": [
                        {
                            "id": "bad",
                            "plugin": "demo",
                            "action": "bad-output",
                        }
                    ]
                }
            },
        }
    )
    compiled = compile_workflow(
        workflow, workspace, actions={("demo", "bad-output"): registered}
    )
    assert not execute_workflow(
        compiled, RunOptions(jobs=1, fresh=False, cache_enabled=False)
    )


def test_workflow_compiles_step_and_needs_edges_as_control_edges(workspace_factory):
    workspace = workspace_factory(
        tasks={
            "base": {"command": "python -c \"print('base')\"", "cache": False},
            "build": {
                "command": "python -c \"print('build')\"",
                "depends": ["base"],
                "cache": False,
            },
            "finish": {"command": "python -c \"print('finish')\"", "cache": False},
        }
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "ordered",
            "jobs": {
                "publish": {
                    "needs": ["verify"],
                    "steps": [{"task": "finish"}],
                },
                "verify": {
                    "steps": [
                        {"task": "build"},
                        {"id": "shell-check", "shell": "sh", "run": "true"},
                    ]
                },
            },
        }
    )

    compiled = compile_workflow(workflow, workspace)
    plan = compiled.plan()
    by_key = {node.key: node for node in plan.nodes}
    shell_key = "@workflow/ordered/verify/shell-check"

    assert plan.order.index("base") < plan.order.index("build")
    assert plan.order.index("build") < plan.order.index(shell_key)
    assert plan.order.index(shell_key) < plan.order.index("finish")
    assert "base" in workspace.tasks["build"].deps
    assert "@workflow/ordered/verify/shell-check" not in workspace.tasks["finish"].deps
    assert shell_key in compiled.workspace.tasks["finish"].workflow_deps
    assert "build" not in compiled.workspace.tasks["finish"].deps
    assert by_key["finish"].dependencies == (shell_key,)
    assert by_key["build"].dependencies == ("base",)

    invocation = TaskInvocationBuilder(compiled.workspace).build(
        compiled.workspace.tasks["finish"]
    )
    assert invocation.env["CROSSGRAIN_INPUTS_JSON"] == "{}"


def test_workflow_output_binding_reaches_shell_environment_without_plan_leakage(
    workspace_factory,
):
    workspace = workspace_factory(
        tasks={
            "build": {
                "command": "python -c \"print('build')\"",
                "outputs": {"bundle": "dist/bundle.zip"},
                "cache": False,
            }
        }
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "artifact-flow",
            "jobs": {
                "build": {
                    "steps": [{"task": "build"}],
                    "outputs": {
                        "bundle": {
                            "type": "path",
                            "from": {"task": "build", "output": "bundle"},
                        }
                    },
                },
                "consume": {
                    "needs": ["build"],
                    "inputs": {
                        "bundle": {
                            "type": "path",
                            "from": {"needs": "build", "output": "bundle"},
                        }
                    },
                    "steps": [
                        {
                            "id": "inspect",
                            "shell": "sh",
                            "env": {"BUNDLE": {"job_input": "bundle"}},
                            "run": 'test -n "$BUNDLE"',
                        }
                    ],
                },
            },
        }
    )

    compiled = compile_workflow(workflow, workspace)
    shell_key = "@workflow/artifact-flow/consume/inspect"
    expected_path = str(workspace.tasks["build"].outputs["bundle"]["absolute"])

    assert compiled.workspace.tasks[shell_key].env["BUNDLE"] == expected_path
    assert expected_path not in str(compiled.plan().as_dict())
    assert compiled.workspace.tasks[shell_key].cache is False
    assert compiled.workspace.tasks[shell_key].outputs == {}


def test_resolve_workflow_inputs_is_strict_and_paths_keep_order(tmp_path: Path):
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "typed",
            "inputs": {
                "profile": {
                    "type": "enum",
                    "values": ["fast", "full"],
                    "default": "fast",
                },
                "enabled": {"type": "boolean"},
                "count": {"type": "integer", "default": 2},
                "targets": {"type": "paths", "default": []},
            },
            "jobs": {"check": {"steps": [{"task": "check"}]}},
        }
    )

    values = resolve_workflow_inputs(
        workflow,
        tmp_path,
        [
            "enabled=true",
            "profile=full",
            "targets=src/a.py",
            "targets=src/b.py",
            "count=003",
        ],
    )

    assert values == {
        "profile": "full",
        "enabled": True,
        "count": 3,
        "targets": [str(tmp_path / "src/a.py"), str(tmp_path / "src/b.py")],
    }
    with pytest.raises(CrossgrainError, match="exactly true or false"):
        resolve_workflow_inputs(workflow, tmp_path, ["enabled=yes"])
    with pytest.raises(CrossgrainError, match="only one value"):
        resolve_workflow_inputs(workflow, tmp_path, ["enabled=true", "enabled=false"])
    with pytest.raises(CrossgrainError, match="inside the workspace"):
        resolve_workflow_inputs(
            workflow, tmp_path, ["enabled=true", "targets=../outside"]
        )


def test_unknown_task_and_combined_dependency_cycle_fail_before_execution(
    workspace_factory,
):
    workspace = workspace_factory(
        tasks={
            "first": {"command": "python -c \"print('first')\"", "depends": ["second"]},
            "second": {"command": "python -c \"print('second')\""},
        }
    )
    invalid = _workflow(
        {
            "schema_version": 1,
            "name": "cycle",
            "jobs": {"job": {"steps": [{"task": "first"}, {"task": "second"}]}},
        }
    )
    with pytest.raises(CrossgrainError, match="cycle"):
        compile_workflow(invalid, workspace)

    unknown = _workflow(
        {
            "schema_version": 1,
            "name": "missing",
            "jobs": {"job": {"steps": [{"task": "missing"}]}},
        }
    )
    with pytest.raises(CrossgrainError, match="unknown task"):
        compile_workflow(unknown, workspace)


def test_task_reference_canonicalization_uses_workspace_keys(workspace_factory):
    workspace = workspace_factory(
        tasks={"root-task": {"command": 'python -c "print(1)"'}}
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "canonical",
            "jobs": {"job": {"steps": [{"task": ":root-task"}]}},
        }
    )
    compiled = compile_workflow(workflow, workspace)
    assert compiled.selected == (TaskKey.parse("root-task").value,)


def test_shell_invoker_uses_fixed_argv_and_removes_temp_script(monkeypatch, tmp_path):
    key = "@workflow/sample/job/step"
    invoker = WorkflowTaskCommandInvoker(
        {
            key: type(
                "Spec",
                (),
                {"shell": "sh", "script": "printf 'exact'\n", "cwd": tmp_path},
            )()
        }
    )
    monkeypatch.setattr(shutil, "which", lambda executable: f"/bin/{executable}")
    captured = {}

    def run_argv(argv, cwd, env):
        captured["argv"] = argv
        captured["cwd"] = cwd
        captured["script"] = Path(argv[-1]).read_text(encoding="utf-8")
        captured["path"] = Path(argv[-1])
        return 0

    monkeypatch.setattr("crossgrain.services.workflow_execution.run_argv", run_argv)
    invoker.preflight()
    code = invoker.run("__CROSSGRAIN_WORKFLOW_SHELL__:" + key, cwd=tmp_path, env={})

    assert code == 0
    assert captured["argv"][0] == "/bin/sh"
    assert captured["argv"][1] == "-e"
    assert captured["script"] == "printf 'exact'\n"
    assert not captured["path"].exists()


def test_shell_script_is_removed_even_if_process_is_interrupted(monkeypatch, tmp_path):
    key = "@workflow/sample/job/step"
    spec = type("Spec", (), {"shell": "sh", "script": "sleep 1", "cwd": tmp_path})()
    invoker = WorkflowTaskCommandInvoker({key: spec})
    monkeypatch.setattr(shutil, "which", lambda executable: f"/bin/{executable}")
    paths = []

    def interrupted(argv, cwd, env):
        paths.append(Path(argv[-1]))
        raise KeyboardInterrupt

    monkeypatch.setattr("crossgrain.services.workflow_execution.run_argv", interrupted)
    invoker.preflight()
    with pytest.raises(KeyboardInterrupt):
        invoker.run("__CROSSGRAIN_WORKFLOW_SHELL__:" + key, cwd=tmp_path, env={})
    assert paths and not paths[0].exists()


def test_shell_profiles_use_fixed_argument_vectors(monkeypatch, tmp_path):
    from crossgrain.services.workflow_execution import _shell_argv

    expected = {
        "bash": [
            "/bin/bash",
            "--noprofile",
            "--norc",
            "-e",
            "-o",
            "pipefail",
            "/tmp/script.sh",
        ],
        "sh": ["/bin/sh", "-e", "/tmp/script.sh"],
        "pwsh": [
            "/bin/pwsh",
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            "/tmp/script.ps1",
        ],
        "powershell": [
            "/bin/powershell.exe",
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            "/tmp/script.ps1",
        ],
        "cmd": ["/bin/cmd.exe", "/d", "/c", "/tmp/script.cmd"],
    }
    for shell, argv in expected.items():
        executable = argv[0]
        actual = _shell_argv(shell, executable, argv[-1])
        assert actual == argv


def test_shell_preflight_rejects_missing_executable_before_tasks(monkeypatch, tmp_path):
    key = "@workflow/sample/job/step"
    spec = type("Spec", (), {"shell": "bash", "script": "true", "cwd": tmp_path})()
    invoker = WorkflowTaskCommandInvoker({key: spec})
    monkeypatch.setattr(shutil, "which", lambda _executable: None)
    with pytest.raises(CrossgrainError, match="not installed"):
        invoker.preflight()


def test_execute_workflow_runs_task_and_shell_nodes_through_executor(
    workspace_factory, tmp_path
):
    if shutil.which("sh") is None:
        pytest.skip("sh is not installed")
    workspace = workspace_factory(
        tasks={"write": {"command": "python -c \"print('task')\"", "cache": False}}
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "execute",
            "jobs": {
                "job": {
                    "steps": [
                        {"task": "write"},
                        {
                            "id": "marker",
                            "shell": "sh",
                            "run": "printf 'shell' > marker.txt",
                        },
                    ]
                }
            },
        }
    )
    compiled = compile_workflow(workflow, workspace)
    assert execute_workflow(compiled, RunOptions(cache_enabled=False))
    assert (tmp_path / "marker.txt").read_text(encoding="utf-8") == "shell"


def test_execute_workflow_forwards_hook_runtime_environment(
    workspace_factory, monkeypatch
):
    workspace = workspace_factory(
        tasks={"check": {"command": "python -c 'pass'", "cache": False}}
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "hook-run",
            "jobs": {"job": {"steps": [{"task": "check"}]}},
        }
    )
    compiled = compile_workflow(workflow, workspace)
    received = {}

    def run(_service, selected, options, *, emit=None, runtime_env=None):
        received.update(selected=selected, options=options, runtime_env=runtime_env)
        return True

    monkeypatch.setattr(
        "crossgrain.services.workflow_execution.ExecutionService.run", run
    )
    runtime_env = {"CROSSGRAIN_HOOK_NAME": "commit-msg"}
    assert execute_workflow(
        compiled,
        RunOptions(cache_enabled=False),
        runtime_env=runtime_env,
    )
    assert received["runtime_env"] == runtime_env


def test_execute_workflow_propagates_shell_exit_status(workspace_factory):
    if shutil.which("sh") is None:
        pytest.skip("sh is not installed")
    workspace = workspace_factory(
        tasks={"unused": {"command": "python -c 'pass'", "cache": False}}
    )
    workflow = _workflow(
        {
            "schema_version": 1,
            "name": "failing-shell",
            "jobs": {
                "job": {"steps": [{"id": "fail", "shell": "sh", "run": "exit 7"}]}
            },
        }
    )
    compiled = compile_workflow(workflow, workspace)
    events = []
    assert not execute_workflow(
        compiled, RunOptions(cache_enabled=False), emit=events.append
    )
    assert any("failed" in event and "exit 7" in event for event in events)
