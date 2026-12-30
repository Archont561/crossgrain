"""Compile local workflows into, and execute them with, the task DAG."""

from __future__ import annotations

import copy
import json
import re
import shutil
import tempfile
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from ..adapters.processes import run_argv
from ..domain import Task, TaskKey, WorkspaceView
from ..errors import CrossgrainError
from ..models import TaskDefinition
from .execution import ExecutionService, RunOptions, TaskCommandInvoker
from .planning import PlanningService
from .workflows import WorkflowDefinition

_SHELL_PROFILE = {
    "bash": ("bash", ".sh"),
    "sh": ("sh", ".sh"),
    "pwsh": ("pwsh", ".ps1"),
    "powershell": ("powershell.exe", ".ps1"),
    "cmd": ("cmd.exe", ".cmd"),
}
_SHELL_MARKER = "__CROSSGRAIN_WORKFLOW_SHELL__:"


@dataclass(frozen=True)
class WorkflowPlanNode:
    key: str
    kind: str
    source: str
    dependencies: tuple[str, ...]
    shell: str | None = None
    bindings: tuple[str, ...] = ()


@dataclass(frozen=True)
class WorkflowPlan:
    workflow: str
    inputs: tuple[tuple[str, str], ...]
    selected: tuple[str, ...]
    order: tuple[str, ...]
    nodes: tuple[WorkflowPlanNode, ...]

    def as_dict(self) -> dict[str, Any]:
        """Return a value-redacted, JSON-compatible plan representation."""
        return {
            "workflow": self.workflow,
            "inputs": [{"name": name, "type": kind} for name, kind in self.inputs],
            "selected": list(self.selected),
            "order": list(self.order),
            "nodes": [
                {
                    "id": node.key,
                    "kind": node.kind,
                    "source": node.source,
                    "depends_on": list(node.dependencies),
                    **({"shell": node.shell} if node.shell is not None else {}),
                    **({"bindings": list(node.bindings)} if node.bindings else {}),
                }
                for node in self.nodes
            ],
        }


@dataclass(frozen=True)
class ShellInvocation:
    shell: str
    script: str
    cwd: Path


@dataclass
class CompiledWorkflow:
    workflow: WorkflowDefinition
    workspace: WorkspaceView
    selected: tuple[str, ...]
    shell_steps: dict[str, ShellInvocation]
    node_metadata: dict[str, tuple[str, str, str | None]]
    input_types: tuple[tuple[str, str], ...]

    def plan(self) -> WorkflowPlan:
        """Compile a read-only plan with the standard Crossgrain planner."""
        task_plan = PlanningService(self.workspace).plan_selected(list(self.selected))
        graph = PlanningService(self.workspace).graph
        nodes = tuple(
            WorkflowPlanNode(
                key=key,
                kind=self.node_metadata.get(key, ("task", key, None))[0],
                source=self.node_metadata.get(key, ("task", key, None))[1],
                dependencies=tuple(
                    dependency
                    for dependency in graph.task_prerequisites(key)
                    if dependency in task_plan.order
                ),
                shell=self.node_metadata.get(key, ("task", key, None))[2],
                bindings=tuple(
                    sorted(
                        name
                        for name, value in self.workspace.tasks[key].env.items()
                        if name in self.workspace.tasks[key].definition.env
                        and value is not None
                    )
                ),
            )
            for key in task_plan.order
        )
        return WorkflowPlan(
            workflow=self.workflow.name,
            inputs=self.input_types,
            selected=task_plan.selected,
            order=task_plan.order,
            nodes=nodes,
        )


def _contained_path(root: Path, value: str, *, label: str) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        resolved = candidate.resolve(strict=False)
        resolved.relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError) as exc:
        raise CrossgrainError(f"{label} must resolve inside the workspace") from exc
    return resolved


def _parse_scalar(kind: str, raw: str, *, name: str, values: list[str] | None) -> Any:
    if kind == "string":
        return raw
    if kind == "boolean":
        if raw not in {"true", "false"}:
            raise CrossgrainError(
                f"workflow input {name!r} must be exactly true or false"
            )
        return raw == "true"
    if kind == "integer":
        if not re.fullmatch(r"[+-]?[0-9]+", raw):
            raise CrossgrainError(f"workflow input {name!r} must be a base-10 integer")
        return int(raw, 10)
    if kind == "enum":
        if values is None or raw not in values:
            raise CrossgrainError(
                f"workflow input {name!r} is not one of its declared enum values"
            )
        return raw
    if kind == "path":
        if not raw:
            raise CrossgrainError(f"workflow path input {name!r} cannot be empty")
        return raw
    raise CrossgrainError(f"workflow input {name!r} cannot be parsed as a scalar")


def resolve_workflow_inputs(
    workflow: WorkflowDefinition,
    workspace_root: Path,
    assignments: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Parse repeated ``NAME=VALUE`` values and apply validated defaults."""
    supplied: dict[str, list[str]] = {}
    for assignment in assignments:
        if "=" not in assignment:
            raise CrossgrainError("workflow inputs must use NAME=VALUE syntax")
        name, raw = assignment.split("=", 1)
        if not name:
            raise CrossgrainError("workflow input name cannot be empty")
        if name not in workflow.inputs:
            raise CrossgrainError(f"unknown workflow input {name!r}")
        supplied.setdefault(name, []).append(raw)

    resolved: dict[str, Any] = {}
    root = workspace_root.resolve()
    for name, definition in workflow.inputs.items():
        raw_values = supplied.get(name, [])
        if definition.type == "paths":
            if raw_values:
                values = []
                for raw in raw_values:
                    if not raw:
                        raise CrossgrainError(
                            f"workflow paths input {name!r} cannot contain an empty path"
                        )
                    values.append(
                        str(
                            _contained_path(root, raw, label=f"workflow input {name!r}")
                        )
                    )
            elif definition.default is not None:
                values = [
                    str(_contained_path(root, item, label=f"workflow input {name!r}"))
                    for item in definition.default
                ]
            else:
                raise CrossgrainError(
                    f"required workflow input {name!r} was not provided"
                )
            resolved[name] = values
            continue

        if len(raw_values) > 1:
            raise CrossgrainError(f"workflow input {name!r} accepts only one value")
        if raw_values:
            value = _parse_scalar(
                definition.type,
                raw_values[0],
                name=name,
                values=definition.values,
            )
        elif definition.default is not None:
            value = definition.default
        else:
            raise CrossgrainError(f"required workflow input {name!r} was not provided")

        if definition.type == "path":
            value = str(_contained_path(root, value, label=f"workflow input {name!r}"))
        resolved[name] = value
    return resolved


def _resolve_task_key(
    reference: str, workspace: WorkspaceView, *, workflow: str
) -> str:
    key = TaskKey.parse(reference).value
    if key not in workspace.tasks:
        raise CrossgrainError(
            f"workflow {workflow!r} references unknown task {reference!r}"
        )
    return key


def _as_env_string(value: Any, *, name: str) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int)):
        return str(value)
    if isinstance(value, list):
        return json.dumps(value, ensure_ascii=False)
    raise CrossgrainError(
        f"environment binding {name!r} is not a supported scalar or paths value"
    )


def compile_workflow(
    workflow: WorkflowDefinition,
    workspace: WorkspaceView,
    assignments: list[str] | tuple[str, ...] = (),
) -> CompiledWorkflow:
    """Resolve workflow references and compile ordering into an ephemeral task DAG.

    Existing tasks are copied for this invocation. Their declared task
    prerequisites remain separate from workflow-only ordering edges, preserving
    their normal output environment and cache identity.
    """
    workflow_inputs = resolve_workflow_inputs(workflow, workspace.root, assignments)
    compiled_workspace = copy.copy(workspace)
    compiled_workspace.tasks = {
        key: copy.copy(task) for key, task in workspace.tasks.items()
    }
    for task in compiled_workspace.tasks.values():
        task.deps = list(task.deps)
        task.workflow_deps = []

    step_keys: dict[tuple[str, int], str] = {}
    task_refs: dict[tuple[str, int], str] = {}
    shell_steps: dict[str, ShellInvocation] = {}
    metadata: dict[str, tuple[str, str, str | None]] = {}

    for job_name, job in workflow.jobs.items():
        for index, step in enumerate(job.steps):
            source = f"{workflow.name}/{job_name}/{step.id or index + 1}"
            if step.task is not None:
                key = _resolve_task_key(step.task, workspace, workflow=workflow.name)
                if key in task_refs.values():
                    raise CrossgrainError(
                        f"workflow {workflow.name!r} references task {step.task!r} more than once"
                    )
                step_keys[(job_name, index)] = key
                task_refs[(job_name, index)] = key
                metadata[key] = ("task", source, None)
                continue

            assert (
                step.id is not None and step.shell is not None and step.run is not None
            )
            node_key = f"@workflow/{workflow.name}/{job_name}/{step.id}"
            if node_key in compiled_workspace.tasks:
                raise CrossgrainError(
                    f"workflow node identity collides with task {node_key!r}"
                )
            cwd = (
                _contained_path(workspace.root, step.working_directory, label=source)
                if step.working_directory is not None
                else workspace.root
            )
            environment: dict[str, str] = {}
            for variable, binding in step.env.items():
                if variable.startswith("CROSSGRAIN_"):
                    raise CrossgrainError(
                        f"{source}: environment name {variable!r} is reserved by Crossgrain"
                    )
                if not isinstance(binding, dict):
                    environment[variable] = _as_env_string(binding, name=variable)

            definition = TaskDefinition(
                command="<Crossgrain workflow shell step>",
                inputs=[],
                env=environment,
                cache=False,
            )
            compiled_workspace.tasks[node_key] = Task(
                key=node_key,
                name=step.id,
                project=None,
                cwd=cwd,
                command=definition.command,
                depends=[],
                inputs=[],
                outputs={},
                tags=["workflow"],
                env=environment,
                cache=False,
                definition=definition,
            )
            step_keys[(job_name, index)] = node_key
            shell_steps[node_key] = ShellInvocation(step.shell, step.run, cwd)
            metadata[node_key] = ("shell", source, step.shell)

    # Resolve task-backed job outputs. The v1 task-output contract is paths only;
    # tasks continue to own creation and validation of their declared artifacts.
    job_outputs: dict[tuple[str, str], Any] = {}
    for job_name, job in workflow.jobs.items():
        for output_name, output in job.outputs.items():
            if output.type not in {"path", "paths"}:
                raise CrossgrainError(
                    f"workflow {workflow.name!r} job output {job_name}.{output_name} "
                    "must have type path or paths"
                )
            task_key = _resolve_task_key(
                output.from_["task"], workspace, workflow=workflow.name
            )
            task_output_name = output.from_["output"]
            task_output = workspace.tasks[task_key].outputs.get(task_output_name)
            if task_output is None:
                raise CrossgrainError(
                    f"workflow {workflow.name!r} output {job_name}.{output_name} "
                    f"references undeclared task output {task_key}.{task_output_name}"
                )
            path = str(task_output["absolute"])
            job_outputs[(job_name, output_name)] = (
                [path] if output.type == "paths" else path
            )

    job_inputs: dict[tuple[str, str], Any] = {}
    for job_name, job in workflow.jobs.items():
        for input_name, job_input in job.inputs.items():
            job_inputs[(job_name, input_name)] = _resolve_job_input(
                job_input,
                workflow_inputs,
                job_outputs=job_outputs,
                workflow=workflow.name,
            )

    # Replace each shell environment placeholder with its fully resolved typed
    # value. No data is substituted into shell source text.
    for job_name, job in workflow.jobs.items():
        for index, step in enumerate(job.steps):
            if step.shell is None:
                continue
            key = step_keys[(job_name, index)]
            shell_task = compiled_workspace.tasks[key]
            for variable, binding in step.env.items():
                if isinstance(binding, dict):
                    if set(binding) == {"job_input"}:
                        value = job_inputs[(job_name, binding["job_input"])]
                    else:
                        value = job_outputs[(binding["needs"], binding["output"])]
                    shell_task.env[variable] = _as_env_string(value, name=variable)
            shell_task.definition.env = dict(shell_task.env)

    # Jobs may be declared before their `needs`; resolve job edges independently
    # of mapping order (the schema's semantic pass already proved acyclicity).
    pending = set(workflow.jobs)
    terminal_nodes: dict[str, str] = {}
    while pending:
        ready = sorted(
            job_name
            for job_name in pending
            if all(
                dependency in terminal_nodes
                for dependency in workflow.jobs[job_name].needs
            )
        )
        if not ready:
            raise CrossgrainError(f"workflow {workflow.name!r} has cyclic job ordering")
        for job_name in ready:
            job = workflow.jobs[job_name]
            nodes = [step_keys[(job_name, index)] for index in range(len(job.steps))]
            first = compiled_workspace.tasks[nodes[0]]
            first.workflow_deps.extend(
                terminal_nodes[dependency] for dependency in job.needs
            )
            for previous, current in pairwise(nodes):
                compiled_workspace.tasks[current].workflow_deps.append(previous)
            terminal_nodes[job_name] = nodes[-1]
            pending.remove(job_name)

    selected = tuple(
        step_keys[(job_name, index)]
        for job_name, job in workflow.jobs.items()
        for index, _ in enumerate(job.steps)
    )
    compiled = CompiledWorkflow(
        workflow=workflow,
        workspace=compiled_workspace,
        selected=selected,
        shell_steps=shell_steps,
        node_metadata=metadata,
        input_types=tuple(
            (name, definition.type) for name, definition in workflow.inputs.items()
        ),
    )
    # Combined task prerequisites and workflow edges must remain one acyclic DAG.
    compiled.plan()
    return compiled


def _resolve_job_input(
    job_input,
    workflow_inputs: dict[str, Any],
    *,
    job_outputs: dict[tuple[str, str], Any],
    workflow: str,
) -> Any:
    source = job_input.from_
    if set(source) == {"workflow"}:
        value = workflow_inputs[source["workflow"]]
    elif set(source) == {"needs", "output"}:
        output_key = (source["needs"], source["output"])
        if output_key not in job_outputs:
            raise CrossgrainError(
                f"workflow {workflow!r} cannot resolve dependency output "
                f"{source['needs']}.{source['output']}"
            )
        value = job_outputs[output_key]
    else:
        raise CrossgrainError(f"workflow {workflow!r} has an invalid job input binding")
    if job_input.type == "enum" and job_input.values is not None:
        values = value if isinstance(value, list) else [value]
        if any(item not in job_input.values for item in values):
            raise CrossgrainError(
                "workflow job input is outside its declared enum values"
            )
    return value


class WorkflowTaskCommandInvoker(TaskCommandInvoker):
    """Adapt shell-step nodes to fixed argv profiles inside the task executor."""

    def __init__(self, shell_steps: dict[str, ShellInvocation]):
        self.shell_steps = shell_steps
        self.executables: dict[str, str] = {}

    def command_for(self, task: Task) -> str:
        if task.key in self.shell_steps:
            return _SHELL_MARKER + task.key
        return super().command_for(task)

    def preflight(self) -> None:
        """Check every shell executable and working directory before any node runs."""
        for key, invocation in self.shell_steps.items():
            executable, _suffix = _SHELL_PROFILE[invocation.shell]
            resolved = shutil.which(executable)
            if resolved is None:
                raise CrossgrainError(
                    f"workflow shell step {key!r} requires executable {executable!r}, "
                    "which is not installed"
                )
            if not invocation.cwd.exists() or not invocation.cwd.is_dir():
                raise CrossgrainError(
                    f"workflow shell step {key!r} working directory is unavailable: "
                    f"{invocation.cwd}"
                )
            self.executables[key] = resolved

    def run(
        self,
        command: str,
        *,
        cwd: Path,
        env: dict[str, str],
        stdin: bytes | None = None,
    ) -> int:
        if not command.startswith(_SHELL_MARKER):
            if stdin is None:
                return super().run(command, cwd=cwd, env=env)
            return super().run(command, cwd=cwd, env=env, stdin=stdin)
        key = command.removeprefix(_SHELL_MARKER)
        invocation = self.shell_steps.get(key)
        executable = self.executables.get(key)
        if invocation is None or executable is None:
            raise CrossgrainError(f"workflow shell step {key!r} was not preflighted")
        _configured_executable, suffix = _SHELL_PROFILE[invocation.shell]
        script_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="", suffix=suffix, delete=False
            ) as script_file:
                script_path = Path(script_file.name)
                script_file.write(invocation.script)
            assert script_path is not None
            argv = _shell_argv(invocation.shell, executable, str(script_path))
            if stdin is None:
                return run_argv(argv, cwd=cwd, env=env)
            return run_argv(argv, cwd=cwd, env=env, stdin=stdin)
        finally:
            if script_path is not None:
                script_path.unlink(missing_ok=True)


def _shell_argv(shell: str, executable: str, script_path: str) -> list[str]:
    if shell == "bash":
        return [
            executable,
            "--noprofile",
            "--norc",
            "-e",
            "-o",
            "pipefail",
            script_path,
        ]
    if shell == "sh":
        return [executable, "-e", script_path]
    if shell in {"pwsh", "powershell"}:
        return [
            executable,
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            script_path,
        ]
    if shell == "cmd":
        return [executable, "/d", "/c", script_path]
    raise CrossgrainError(f"unsupported workflow shell {shell!r}")


def execute_workflow(
    compiled: CompiledWorkflow,
    options: RunOptions,
    *,
    emit=None,
    runtime_env: dict[str, str] | None = None,
) -> bool:
    """Preflight then execute the compiled nodes through ExecutionService."""
    invoker = WorkflowTaskCommandInvoker(compiled.shell_steps)
    invoker.preflight()
    return ExecutionService(compiled.workspace, invoker=invoker).run(
        list(compiled.selected),
        options,
        emit=emit,
        runtime_env=runtime_env,
    )
