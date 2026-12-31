"""Compile local workflows into, and execute them with, the task DAG."""

from __future__ import annotations

import copy
import hashlib
import json
import platform
import re
import shutil
import sys
import tempfile
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType
from typing import Any

from ..adapters.processes import run_argv
from ..domain import Task, TaskKey, WorkspaceView
from ..errors import CrossgrainError
from ..models import TaskDefinition
from ..workflow_actions import (
    RegisteredWorkflowAction,
    WorkflowActionContext,
    WorkflowActionPort,
)
from .execution import ExecutionService, RunOptions, TaskCommandInvoker
from .lua_workflows import LUA_RUNTIME_VERSION, run_lua_step, validate_lua_source
from .planning import PlanningService
from .workflows import WorkflowDataPort, WorkflowDefinition

_SHELL_PROFILE = {
    "bash": ("bash", ".sh"),
    "sh": ("sh", ".sh"),
    "pwsh": ("pwsh", ".ps1"),
    "powershell": ("powershell.exe", ".ps1"),
    "cmd": ("cmd.exe", ".cmd"),
}
_SHELL_MARKER = "__CROSSGRAIN_WORKFLOW_SHELL__:"
_ACTION_MARKER = "__CROSSGRAIN_WORKFLOW_ACTION__:"
_LUA_MARKER = "__CROSSGRAIN_WORKFLOW_LUA__:"


@dataclass(frozen=True)
class WorkflowPlanNode:
    key: str
    kind: str
    source: str
    dependencies: tuple[str, ...]
    shell: str | None = None
    bindings: tuple[str, ...] = ()
    plugin: str | None = None
    action: str | None = None
    version: str | None = None
    api_major: int | None = None
    platforms: tuple[str, ...] = ()
    effects: tuple[str, ...] = ()
    cache_policy: str | None = None
    content_hash: str | None = None
    input_types: tuple[tuple[str, str], ...] = ()
    output_types: tuple[tuple[str, str], ...] = ()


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
                    **(
                        {
                            "inputs": [
                                {"name": name, "type": kind}
                                for name, kind in node.input_types
                            ],
                            "outputs": [
                                {"name": name, "type": kind}
                                for name, kind in node.output_types
                            ],
                        }
                        if node.input_types or node.output_types
                        else {}
                    ),
                    **(
                        {
                            "plugin": node.plugin,
                            "action": node.action,
                            "version": node.version,
                            "api_major": node.api_major,
                            "platforms": list(node.platforms),
                            "effects": list(node.effects),
                            "cache": node.cache_policy,
                        }
                        if node.plugin is not None
                        else {}
                    ),
                    **(
                        {
                            "runtime": node.version,
                            "content_hash": node.content_hash,
                            "cache": node.cache_policy,
                        }
                        if node.content_hash is not None
                        else {}
                    ),
                }
                for node in self.nodes
            ],
        }


@dataclass(frozen=True)
class WorkflowValueReference:
    """A statically declared workflow/job output binding."""

    kind: str
    name: str
    job: str | None = None


@dataclass(frozen=True)
class ActionOutputReference:
    """A typed value that becomes available after a plugin action succeeds."""

    node_key: str
    output: str


@dataclass(frozen=True)
class PluginActionInvocation:
    """One validated, statically declared action invocation."""

    registered: RegisteredWorkflowAction
    context: WorkflowActionContext
    inputs: Mapping[str, Any]


@dataclass(frozen=True)
class LuaInvocation:
    """One statically typed Lua source invocation within the task DAG."""

    context: WorkflowActionContext
    script_path: Path
    source: str
    content_hash: str
    inputs: Mapping[str, Any]
    input_ports: Mapping[str, WorkflowActionPort]
    outputs: Mapping[str, WorkflowActionPort]
    bindings: tuple[str, ...]


@dataclass(frozen=True)
class ShellInvocation:
    shell: str
    script: str
    cwd: Path
    runtime_env: dict[str, ActionOutputReference] = field(default_factory=dict)


@dataclass
class CompiledWorkflow:
    workflow: WorkflowDefinition
    workspace: WorkspaceView
    selected: tuple[str, ...]
    shell_steps: dict[str, ShellInvocation]
    action_steps: dict[str, PluginActionInvocation]
    lua_steps: dict[str, LuaInvocation]
    node_metadata: dict[str, tuple[str, str, str | None]]
    input_types: tuple[tuple[str, str], ...]

    def plan(self) -> WorkflowPlan:
        """Compile a read-only plan with the standard Crossgrain planner."""
        task_plan = PlanningService(self.workspace).plan_selected(list(self.selected))
        graph = PlanningService(self.workspace).graph

        def plan_node(key: str) -> WorkflowPlanNode:
            kind, source, shell = self.node_metadata.get(key, ("task", key, None))
            action = self.action_steps.get(key)
            lua = self.lua_steps.get(key)
            descriptor = action.registered.descriptor if action is not None else None
            task = self.workspace.tasks[key]
            return WorkflowPlanNode(
                key=key,
                kind=kind,
                source=source,
                dependencies=tuple(
                    dependency
                    for dependency in graph.task_prerequisites(key)
                    if dependency in task_plan.order
                ),
                shell=shell,
                bindings=(
                    tuple(sorted(action.inputs))
                    if action is not None
                    else lua.bindings
                    if lua is not None
                    else tuple(
                        sorted(
                            name
                            for name, value in task.env.items()
                            if name in task.definition.env and value is not None
                        )
                    )
                ),
                plugin=action.registered.plugin_id if action is not None else None,
                action=descriptor.action_id if descriptor is not None else None,
                version=(
                    descriptor.version
                    if descriptor is not None
                    else LUA_RUNTIME_VERSION
                    if lua is not None
                    else None
                ),
                api_major=action.registered.api_major if action is not None else None,
                platforms=descriptor.platforms if descriptor is not None else (),
                effects=descriptor.effects if descriptor is not None else (),
                cache_policy=(
                    descriptor.cache_policy
                    if descriptor is not None
                    else "disabled"
                    if lua is not None
                    else None
                ),
                content_hash=lua.content_hash if lua is not None else None,
                input_types=(
                    tuple(
                        sorted(
                            (name, port.type)
                            for name, port in descriptor.inputs.items()
                        )
                    )
                    if descriptor is not None
                    else tuple(
                        sorted(
                            (name, port.type) for name, port in lua.input_ports.items()
                        )
                    )
                    if lua is not None
                    else ()
                ),
                output_types=(
                    tuple(
                        sorted(
                            (name, port.type)
                            for name, port in descriptor.outputs.items()
                        )
                    )
                    if descriptor is not None
                    else tuple(
                        sorted((name, port.type) for name, port in lua.outputs.items())
                    )
                    if lua is not None
                    else ()
                ),
            )

        nodes = tuple(plan_node(key) for key in task_plan.order)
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


def _current_platform() -> str:
    """Return the closed OS/architecture identifier used by action descriptors."""
    machine = platform.machine().lower()
    arch = {
        "x86_64": "64",
        "amd64": "64",
        "aarch64": "aarch64",
        "arm64": "arm64",
    }.get(machine)
    if sys.platform.startswith("linux") and arch is not None:
        return f"linux-{arch}"
    if sys.platform == "darwin" and machine in {"x86_64", "arm64"}:
        return f"osx-{machine}"
    if sys.platform == "win32" and machine in {"amd64", "x86_64", "arm64"}:
        return "win-arm64" if machine == "arm64" else "win-64"
    raise CrossgrainError(
        f"workflow plugin actions do not support host platform {sys.platform}/{machine}"
    )


def _validate_action_value(
    value: Any,
    port: WorkflowActionPort,
    *,
    root: Path,
    label: str,
    output: bool = False,
) -> Any:
    """Validate one action value and normalize contained paths."""
    kind = port.type
    if kind in {"string", "enum", "path"}:
        valid = isinstance(value, str)
    elif kind == "boolean":
        valid = isinstance(value, bool)
    elif kind == "integer":
        valid = isinstance(value, int) and not isinstance(value, bool)
    else:
        valid = isinstance(value, (list, tuple)) and all(
            isinstance(item, str) for item in value
        )
    if not valid:
        raise CrossgrainError(f"{label} must match declared type {kind!r}")
    if kind == "enum" and value not in (port.values or ()):
        raise CrossgrainError(f"{label} is outside the declared enum values")
    if kind in {"path", "paths"}:
        raw_paths = [value] if kind == "path" else list(value)
        if any(not item or "\x00" in item for item in raw_paths):
            raise CrossgrainError(f"{label} contains an empty or invalid path")
        paths = [_contained_path(root, item, label=label) for item in raw_paths]
        if output and any(not path.exists() for path in paths):
            raise CrossgrainError(
                f"{label} refers to an output path that does not exist"
            )
        normalized = [str(path) for path in paths]
        return normalized[0] if kind == "path" else normalized
    if isinstance(value, str) and "\x00" in value:
        raise CrossgrainError(f"{label} cannot contain NUL")
    return value


def _workflow_action_port(port: WorkflowDataPort) -> WorkflowActionPort:
    return WorkflowActionPort(
        port.type,
        required=port.required,
        values=tuple(port.values) if port.values is not None else None,
        default=port.default,
    )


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


def _immutable_action_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType(
            {key: _immutable_action_value(item) for key, item in value.items()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(_immutable_action_value(item) for item in value)
    return value


def _as_env_string(value: Any, *, name: str) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int)):
        return str(value)
    if isinstance(value, (list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    raise CrossgrainError(
        f"environment binding {name!r} is not a supported scalar or paths value"
    )


def compile_workflow(
    workflow: WorkflowDefinition,
    workspace: WorkspaceView,
    assignments: list[str] | tuple[str, ...] = (),
    *,
    actions: Mapping[tuple[str, str], RegisteredWorkflowAction] | None = None,
) -> CompiledWorkflow:
    """Resolve workflow references and compile ordering into an ephemeral task DAG.

    Existing tasks are copied for this invocation. Their declared task
    prerequisites remain separate from workflow-only ordering edges, preserving
    their normal output environment and cache identity.
    """
    workflow_inputs = resolve_workflow_inputs(workflow, workspace.root, assignments)
    action_registry = actions or {}
    current_platform: str | None = None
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
    pending_actions: dict[
        str,
        tuple[RegisteredWorkflowAction, WorkflowActionContext, dict[str, Any]],
    ] = {}
    pending_lua: dict[
        str,
        tuple[
            WorkflowActionContext,
            Path,
            str,
            str,
            dict[str, WorkflowActionPort],
            dict[str, Any],
        ],
    ] = {}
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

            assert step.id is not None
            node_key = f"@workflow/{workflow.name}/{job_name}/{step.id}"
            if node_key in compiled_workspace.tasks:
                raise CrossgrainError(
                    f"workflow node identity collides with task {node_key!r}"
                )
            if step.lua is not None:
                lua_step = step.lua
                script_path = _contained_path(
                    workspace.root, lua_step.script, label=f"{source} Lua script"
                )
                if script_path.suffix.lower() != ".lua":
                    raise CrossgrainError(f"{source}: Lua script path must end in .lua")
                try:
                    script_bytes = script_path.read_bytes()
                    script_text = script_bytes.decode("utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    raise CrossgrainError(
                        f"{source}: could not read Lua source {lua_step.script!r}"
                    ) from exc
                validate_lua_source(script_text, label=f"{source} ({lua_step.script})")
                script_hash = hashlib.sha256(script_bytes).hexdigest()
                unknown_inputs = set(step.with_) - set(lua_step.inputs)
                if unknown_inputs:
                    raise CrossgrainError(
                        f"{source}: unknown Lua input(s): "
                        + ", ".join(sorted(unknown_inputs))
                    )
                lua_inputs: dict[str, Any] = {}
                for input_name, declared_port in lua_step.inputs.items():
                    port = _workflow_action_port(declared_port)
                    if input_name not in step.with_:
                        if port.default is not None:
                            lua_inputs[input_name] = _validate_action_value(
                                port.default,
                                port,
                                root=workspace.root,
                                label=f"{source} input {input_name!r}",
                            )
                        elif port.required:
                            raise CrossgrainError(
                                f"{source}: required Lua input {input_name!r} is missing"
                            )
                        continue
                    binding = step.with_[input_name]
                    if isinstance(binding, dict):
                        if set(binding) == {"job_input"}:
                            job_input_name = binding["job_input"]
                            job_input = job.inputs.get(job_input_name)
                            if job_input is None or job_input.type != port.type:
                                raise CrossgrainError(
                                    f"{source}: Lua input {input_name!r} has an "
                                    "unavailable or mismatched job input"
                                )
                            lua_inputs[input_name] = WorkflowValueReference(
                                "job-input", job_input_name
                            )
                        elif set(binding) == {"needs", "output"}:
                            dependency, output_name = (
                                binding["needs"],
                                binding["output"],
                            )
                            job_output = workflow.jobs[dependency].outputs[output_name]
                            if job_output.type != port.type:
                                raise CrossgrainError(
                                    f"{source}: Lua input {input_name!r} has a "
                                    "mismatched needs output type"
                                )
                            lua_inputs[input_name] = WorkflowValueReference(
                                "needs-output", output_name, dependency
                            )
                        elif set(binding) == {"step", "output"}:
                            producer_index = next(
                                index
                                for index, candidate in enumerate(job.steps)
                                if candidate.id == binding["step"]
                            )
                            producer_key = step_keys[(job_name, producer_index)]
                            producer = pending_lua[producer_key]
                            producer_port = producer[4].get(binding["output"])
                            if producer_port is None or producer_port.type != port.type:
                                raise CrossgrainError(
                                    f"{source}: Lua input {input_name!r} has an "
                                    "unavailable or mismatched earlier-step output"
                                )
                            if port.type == "enum" and not set(
                                producer_port.values or ()
                            ).issubset(port.values or ()):
                                raise CrossgrainError(
                                    f"{source}: Lua input {input_name!r} enum is narrower "
                                    "than its producer"
                                )
                            lua_inputs[input_name] = ActionOutputReference(
                                producer_key, binding["output"]
                            )
                        else:
                            raise CrossgrainError(
                                f"{source}: Lua input {input_name!r} has an invalid binding"
                            )
                    else:
                        lua_inputs[input_name] = _validate_action_value(
                            binding,
                            port,
                            root=workspace.root,
                            label=f"{source} input {input_name!r}",
                        )
                definition = TaskDefinition(
                    command="<Crossgrain workflow Lua step>",
                    inputs=[],
                    env={},
                    cache=False,
                )
                compiled_workspace.tasks[node_key] = Task(
                    key=node_key,
                    name=step.id,
                    project=None,
                    cwd=workspace.root,
                    command=definition.command,
                    depends=[],
                    inputs=[],
                    outputs={},
                    tags=["workflow", "lua"],
                    env={},
                    cache=False,
                    definition=definition,
                )
                action_context = WorkflowActionContext(
                    None, workflow.name, job_name, step.id
                )
                output_ports = {
                    name: _workflow_action_port(port)
                    for name, port in lua_step.outputs.items()
                }
                pending_lua[node_key] = (
                    action_context,
                    script_path,
                    script_text,
                    script_hash,
                    output_ports,
                    lua_inputs,
                )
                step_keys[(job_name, index)] = node_key
                metadata[node_key] = ("lua", f"{source}: {lua_step.script}", None)
                continue

            if step.plugin is not None:
                registered = action_registry.get((step.plugin, step.action or ""))
                if registered is None:
                    raise CrossgrainError(
                        f"workflow {workflow.name!r} action {step.plugin}/{step.action} "
                        "is unavailable; enable and install its plugin"
                    )
                descriptor = registered.descriptor
                if current_platform is None:
                    current_platform = _current_platform()
                if current_platform not in descriptor.platforms:
                    raise CrossgrainError(
                        f"workflow action {step.plugin}/{step.action} does not support "
                        f"host platform {current_platform}"
                    )
                unknown_inputs = set(step.with_) - set(descriptor.inputs)
                if unknown_inputs:
                    raise CrossgrainError(
                        f"{source}: unknown action input(s): "
                        + ", ".join(sorted(unknown_inputs))
                    )
                action_inputs: dict[str, Any] = {}
                for input_name, port in descriptor.inputs.items():
                    if input_name not in step.with_:
                        if port.default is not None:
                            action_inputs[input_name] = _validate_action_value(
                                port.default,
                                port,
                                root=workspace.root,
                                label=f"{source} input {input_name!r}",
                            )
                        elif port.required:
                            raise CrossgrainError(
                                f"{source}: required action input {input_name!r} is missing"
                            )
                        continue
                    binding = step.with_[input_name]
                    if isinstance(binding, dict):
                        if set(binding) == {"job_input"}:
                            job_input_name = binding["job_input"]
                            declared = job.inputs.get(job_input_name)
                            if declared is None:
                                raise CrossgrainError(
                                    f"{source}: action input {input_name!r} references "
                                    f"unknown job input {job_input_name!r}"
                                )
                            if declared.type != port.type:
                                raise CrossgrainError(
                                    f"{source}: action input {input_name!r} expects "
                                    f"{port.type!r}, got job input type {declared.type!r}"
                                )
                            if port.type == "enum" and not set(
                                declared.values or ()
                            ).issubset(port.values or ()):
                                raise CrossgrainError(
                                    f"{source}: job input enum is broader than action input "
                                    f"{input_name!r}"
                                )
                            action_inputs[input_name] = WorkflowValueReference(
                                "job-input", job_input_name
                            )
                        elif set(binding) == {"needs", "output"}:
                            dependency = binding["needs"]
                            output_name = binding["output"]
                            if dependency not in job.needs:
                                raise CrossgrainError(
                                    f"{source}: action input {input_name!r} references "
                                    f"{dependency!r}, which is not listed in needs"
                                )
                            upstream = workflow.jobs[dependency].outputs.get(
                                output_name
                            )
                            if upstream is None or upstream.type != port.type:
                                raise CrossgrainError(
                                    f"{source}: action input {input_name!r} has an "
                                    "unavailable or mismatched needs output"
                                )
                            action_inputs[input_name] = WorkflowValueReference(
                                "needs-output", output_name, dependency
                            )
                        elif set(binding) == {"step", "output"}:
                            producer_index = next(
                                (
                                    candidate_index
                                    for candidate_index, candidate in enumerate(
                                        job.steps
                                    )
                                    if candidate.id == binding["step"]
                                ),
                                None,
                            )
                            if producer_index is None or producer_index >= index:
                                raise CrossgrainError(
                                    f"{source}: action input {input_name!r} must reference "
                                    "an earlier step"
                                )
                            producer_key = step_keys[(job_name, producer_index)]
                            producer_ref = ActionOutputReference(
                                producer_key, binding["output"]
                            )
                            if producer_key in pending_actions:
                                source_port = pending_actions[producer_key][
                                    0
                                ].descriptor.outputs.get(binding["output"])
                            elif producer_key in pending_lua:
                                source_port = pending_lua[producer_key][4].get(
                                    binding["output"]
                                )
                            else:
                                source_port = None
                            if (
                                source_port is None
                                or source_port.type != port.type
                                or (
                                    source_port.type == "enum"
                                    and not set(source_port.values or ()).issubset(
                                        port.values or ()
                                    )
                                )
                            ):
                                raise CrossgrainError(
                                    f"{source}: action input {input_name!r} has a "
                                    "mismatched earlier-step output"
                                )
                            action_inputs[input_name] = producer_ref
                        else:
                            raise CrossgrainError(
                                f"{source}: action input {input_name!r} has an invalid binding"
                            )
                    else:
                        action_inputs[input_name] = _validate_action_value(
                            binding,
                            port,
                            root=workspace.root,
                            label=f"{source} input {input_name!r}",
                        )
                definition = TaskDefinition(
                    command="<Crossgrain workflow plugin action>",
                    inputs=[],
                    env={},
                    cache=False,
                )
                compiled_workspace.tasks[node_key] = Task(
                    key=node_key,
                    name=step.id,
                    project=None,
                    cwd=workspace.root,
                    command=definition.command,
                    depends=[],
                    inputs=[],
                    outputs={},
                    tags=["workflow", "plugin-action"],
                    env={},
                    cache=False,
                    definition=definition,
                )
                action_context = WorkflowActionContext(
                    registered.context, workflow.name, job_name, step.id
                )
                pending_actions[node_key] = (
                    registered,
                    action_context,
                    action_inputs,
                )
                step_keys[(job_name, index)] = node_key
                metadata[node_key] = ("plugin-action", source, None)
                continue

            assert step.shell is not None and step.run is not None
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

    # Resolve declared task artifacts and step outputs. Values remain references
    # until the producer node succeeds; no script is evaluated during planning.
    def declared_output_port(reference: ActionOutputReference) -> WorkflowActionPort:
        action_entry = pending_actions.get(reference.node_key)
        if action_entry is not None:
            port = action_entry[0].descriptor.outputs.get(reference.output)
        else:
            lua_entry = pending_lua.get(reference.node_key)
            port = lua_entry[4].get(reference.output) if lua_entry is not None else None
        if port is None:
            raise CrossgrainError("workflow value references an undeclared step output")
        return port

    job_outputs: dict[tuple[str, str], Any] = {}
    for job_name, job in workflow.jobs.items():
        for output_name, output in job.outputs.items():
            source = output.from_
            if "task" in source:
                if output.type not in {"path", "paths"}:
                    raise CrossgrainError(
                        f"workflow {workflow.name!r} task-backed output "
                        f"{job_name}.{output_name} must have type path or paths"
                    )
                task_key = _resolve_task_key(
                    source["task"], workspace, workflow=workflow.name
                )
                task_output_name = source["output"]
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
                continue

            step_index = next(
                (
                    index
                    for index, item in enumerate(job.steps)
                    if item.id == source["step"]
                ),
                None,
            )
            if step_index is None:
                raise CrossgrainError(
                    f"workflow {workflow.name!r} output {job_name}.{output_name} "
                    "references an unknown action step"
                )
            node_key = step_keys[(job_name, step_index)]
            action_entry = pending_actions.get(node_key)
            lua_entry = pending_lua.get(node_key)
            if action_entry is not None:
                port = action_entry[0].descriptor.outputs.get(source["output"])
            elif lua_entry is not None:
                port = lua_entry[4].get(source["output"])
            else:
                port = None
            if port is None or output.type != port.type:
                raise CrossgrainError(
                    f"workflow {workflow.name!r} output {job_name}.{output_name} "
                    "does not match the step's declared output type"
                )
            job_outputs[(job_name, output_name)] = ActionOutputReference(
                node_key, source["output"]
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

    action_steps: dict[str, PluginActionInvocation] = {}
    for node_key, (registered, action_context, raw_inputs) in pending_actions.items():
        resolved_inputs: dict[str, Any] = {}
        for name, value in raw_inputs.items():
            if isinstance(value, WorkflowValueReference):
                if value.kind == "job-input":
                    job_input = workflow.jobs[action_context.job].inputs[value.name]
                    value = job_inputs[(action_context.job, value.name)]
                    if (
                        isinstance(value, ActionOutputReference)
                        and job_input.type == "enum"
                    ):
                        source_port = declared_output_port(value)
                        if not set(source_port.values or ()).issubset(
                            job_input.values or ()
                        ):
                            raise CrossgrainError(
                                f"{workflow.name}/{action_context.job}/{action_context.step}: "
                                f"needs output values exceed job input {name!r} enum"
                            )
                else:
                    assert value.job is not None
                    value = job_outputs[(value.job, value.name)]
            if isinstance(value, ActionOutputReference):
                source_port = declared_output_port(value)
                target_port = registered.descriptor.inputs[name]
                if source_port.type != target_port.type:
                    raise CrossgrainError(
                        f"{workflow.name}/{action_context.job}/{action_context.step}: "
                        f"action input {name!r} has a mismatched output type"
                    )
                if source_port.type == "enum" and not set(
                    source_port.values or ()
                ).issubset(target_port.values or ()):
                    raise CrossgrainError(
                        f"{workflow.name}/{action_context.job}/{action_context.step}: "
                        f"needs output enum is broader than action input {name!r}"
                    )
            if not isinstance(value, ActionOutputReference):
                value = _validate_action_value(
                    value,
                    registered.descriptor.inputs[name],
                    root=workspace.root,
                    label=(
                        f"{workflow.name}/{action_context.job}/{action_context.step} "
                        f"input {name!r}"
                    ),
                )
            resolved_inputs[name] = value
        action_steps[node_key] = PluginActionInvocation(
            registered,
            action_context,
            MappingProxyType(resolved_inputs),
        )

    lua_steps: dict[str, LuaInvocation] = {}
    for node_key, (
        action_context,
        script_path,
        script_text,
        script_hash,
        output_ports,
        raw_inputs,
    ) in pending_lua.items():
        resolved_inputs: dict[str, Any] = {}
        for name, value in raw_inputs.items():
            if isinstance(value, WorkflowValueReference):
                if value.kind == "job-input":
                    value = job_inputs[(action_context.job, value.name)]
                else:
                    assert value.job is not None
                    value = job_outputs[(value.job, value.name)]
            target_port = _workflow_action_port(
                workflow.jobs[action_context.job]
                .steps[
                    next(
                        index
                        for index, item in enumerate(
                            workflow.jobs[action_context.job].steps
                        )
                        if item.id == action_context.step
                    )
                ]
                .lua.inputs[name]
            )
            if isinstance(value, ActionOutputReference):
                source_entry = pending_actions.get(value.node_key)
                if source_entry is not None:
                    source_port = source_entry[0].descriptor.outputs[value.output]
                else:
                    source_port = pending_lua[value.node_key][4][value.output]
                if source_port.type != target_port.type:
                    raise CrossgrainError(
                        f"{workflow.name}/{action_context.job}/{action_context.step}: "
                        f"Lua input {name!r} has a mismatched output type"
                    )
                if source_port.type == "enum" and not set(
                    source_port.values or ()
                ).issubset(target_port.values or ()):
                    raise CrossgrainError(
                        f"{workflow.name}/{action_context.job}/{action_context.step}: "
                        f"Lua input {name!r} enum is narrower than its producer"
                    )
            else:
                value = _validate_action_value(
                    value,
                    target_port,
                    root=workspace.root,
                    label=f"{workflow.name}/{action_context.job}/{action_context.step} input {name!r}",
                )
            resolved_inputs[name] = value
        step_definition = next(
            item
            for item in workflow.jobs[action_context.job].steps
            if item.id == action_context.step
        )
        lua_definition = step_definition.lua
        assert lua_definition is not None
        input_ports = {
            name: _workflow_action_port(port)
            for name, port in lua_definition.inputs.items()
        }
        bindings = []
        for name in lua_definition.inputs:
            binding = step_definition.with_.get(name)
            if isinstance(binding, dict):
                if set(binding) == {"job_input"}:
                    source = f"job_input.{binding['job_input']}"
                elif set(binding) == {"needs", "output"}:
                    source = f"needs.{binding['needs']}.{binding['output']}"
                else:
                    source = f"step.{binding['step']}.{binding['output']}"
            elif name in step_definition.with_:
                source = "literal"
            elif lua_definition.inputs[name].default is not None:
                source = "default"
            else:
                source = "optional"
            bindings.append(f"{name} <- {source}")
        lua_steps[node_key] = LuaInvocation(
            action_context,
            script_path,
            script_text,
            script_hash,
            MappingProxyType(resolved_inputs),
            MappingProxyType(input_ports),
            MappingProxyType(output_ports),
            tuple(sorted(bindings)),
        )

    # Replace each shell environment placeholder with its fully resolved typed
    # value. Action outputs remain references until their producer succeeds.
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
                    if isinstance(value, ActionOutputReference):
                        shell_steps[key].runtime_env[variable] = value
                    else:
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
        action_steps=action_steps,
        lua_steps=lua_steps,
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
    if (
        job_input.type == "enum"
        and job_input.values is not None
        and not isinstance(value, ActionOutputReference)
    ):
        values = value if isinstance(value, list) else [value]
        if any(item not in job_input.values for item in values):
            raise CrossgrainError(
                "workflow job input is outside its declared enum values"
            )
    return value


class WorkflowTaskCommandInvoker(TaskCommandInvoker):
    """Adapt shell and plugin nodes inside the existing task executor."""

    def __init__(
        self,
        shell_steps: dict[str, ShellInvocation],
        action_steps: dict[str, PluginActionInvocation] | None = None,
        lua_steps: dict[str, LuaInvocation] | None = None,
        *,
        workspace_root: Path | None = None,
        cancel_event: threading.Event | None = None,
    ):
        self.shell_steps = shell_steps
        self.action_steps = action_steps or {}
        self.lua_steps = lua_steps or {}
        self.workspace_root = workspace_root
        self.cancel_event = cancel_event or threading.Event()
        self.action_outputs: dict[str, Mapping[str, Any]] = {}
        self.executables: dict[str, str] = {}

    def cancel(self) -> None:
        """Request cooperative cancellation of active Lua nodes."""
        self.cancel_event.set()

    def command_for(self, task: Task) -> str:
        if task.key in self.shell_steps:
            return _SHELL_MARKER + task.key
        if task.key in self.action_steps:
            return _ACTION_MARKER + task.key
        if task.key in self.lua_steps:
            return _LUA_MARKER + task.key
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

    def _output_value(self, reference: ActionOutputReference) -> Any:
        try:
            return self.action_outputs[reference.node_key][reference.output]
        except KeyError as exc:
            raise CrossgrainError(
                "workflow action output was unavailable after its dependency completed"
            ) from exc

    def _run_action(self, key: str) -> int:
        invocation = self.action_steps.get(key)
        if invocation is None or self.workspace_root is None:
            raise CrossgrainError(f"workflow action {key!r} was not compiled")
        registered = invocation.registered
        descriptor = registered.descriptor
        resolved_inputs: dict[str, Any] = {}
        for name, value in invocation.inputs.items():
            if isinstance(value, ActionOutputReference):
                value = self._output_value(value)
            resolved_inputs[name] = _immutable_action_value(value)
        try:
            result = descriptor.run(
                invocation.context, MappingProxyType(resolved_inputs)
            )
        except Exception as exc:  # noqa: BLE001 - plugin callback boundary
            raise CrossgrainError(
                f"workflow action {registered.plugin_id}/{descriptor.action_id} "
                f"failed ({type(exc).__name__})"
            ) from None
        if not isinstance(result, Mapping) or not all(
            isinstance(name, str) for name in result
        ):
            raise CrossgrainError(
                f"workflow action {registered.plugin_id}/{descriptor.action_id} "
                "must return a mapping of declared outputs"
            )
        missing = set(descriptor.outputs) - set(result)
        unknown = set(result) - set(descriptor.outputs)
        if missing or unknown:
            details = []
            if missing:
                details.append("missing: " + ", ".join(sorted(missing)))
            if unknown:
                details.append("undeclared: " + ", ".join(sorted(unknown)))
            raise CrossgrainError(
                f"workflow action {registered.plugin_id}/{descriptor.action_id} "
                "returned invalid outputs (" + "; ".join(details) + ")"
            )
        outputs = {
            name: _validate_action_value(
                result[name],
                port,
                root=self.workspace_root,
                label=f"workflow action output {name!r}",
                output=True,
            )
            for name, port in descriptor.outputs.items()
        }
        self.action_outputs[key] = MappingProxyType(
            {name: _immutable_action_value(value) for name, value in outputs.items()}
        )
        return 0

    def _run_lua(self, key: str) -> int:
        invocation = self.lua_steps.get(key)
        if invocation is None or self.workspace_root is None:
            raise CrossgrainError(f"workflow Lua step {key!r} was not compiled")
        resolved_inputs: dict[str, Any] = {}
        for name, value in invocation.inputs.items():
            if isinstance(value, ActionOutputReference):
                value = self._output_value(value)
            resolved_inputs[name] = _immutable_action_value(value)
        result = run_lua_step(
            invocation.source,
            inputs=MappingProxyType(resolved_inputs),
            workflow=invocation.context.workflow,
            job=invocation.context.job,
            step=invocation.context.step,
            source_path=str(
                invocation.script_path.relative_to(self.workspace_root.resolve())
            ),
            cancelled=self.cancel_event.is_set,
        )
        missing = set(invocation.outputs) - set(result)
        unknown = set(result) - set(invocation.outputs)
        if missing or unknown:
            details = []
            if missing:
                details.append("missing: " + ", ".join(sorted(missing)))
            if unknown:
                details.append("undeclared: " + ", ".join(sorted(unknown)))
            raise CrossgrainError(
                f"workflow {invocation.context.workflow}/{invocation.context.job}/"
                f"{invocation.context.step}: Lua returned invalid outputs ("
                + "; ".join(details)
                + ")"
            )
        outputs = {
            name: _validate_action_value(
                result[name],
                port,
                root=self.workspace_root,
                label=(
                    f"workflow {invocation.context.workflow}/"
                    f"{invocation.context.job}/{invocation.context.step} output {name!r}"
                ),
                output=True,
            )
            for name, port in invocation.outputs.items()
        }
        self.action_outputs[key] = MappingProxyType(
            {name: _immutable_action_value(value) for name, value in outputs.items()}
        )
        return 0

    def run(
        self,
        command: str,
        *,
        cwd: Path,
        env: dict[str, str],
        stdin: bytes | None = None,
    ) -> int:
        if command.startswith(_LUA_MARKER):
            return self._run_lua(command.removeprefix(_LUA_MARKER))
        if command.startswith(_ACTION_MARKER):
            return self._run_action(command.removeprefix(_ACTION_MARKER))
        if not command.startswith(_SHELL_MARKER):
            if stdin is None:
                return super().run(command, cwd=cwd, env=env)
            return super().run(command, cwd=cwd, env=env, stdin=stdin)
        key = command.removeprefix(_SHELL_MARKER)
        invocation = self.shell_steps.get(key)
        executable = self.executables.get(key)
        if invocation is None or executable is None:
            raise CrossgrainError(f"workflow shell step {key!r} was not preflighted")
        shell_env = dict(env)
        for variable, reference in getattr(invocation, "runtime_env", {}).items():
            shell_env[variable] = _as_env_string(
                self._output_value(reference), name=variable
            )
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
                return run_argv(argv, cwd=cwd, env=shell_env)
            return run_argv(argv, cwd=cwd, env=shell_env, stdin=stdin)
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
    cancel_event: threading.Event | None = None,
) -> bool:
    """Preflight then execute the compiled nodes through ExecutionService."""
    invoker = WorkflowTaskCommandInvoker(
        compiled.shell_steps,
        compiled.action_steps,
        compiled.lua_steps,
        workspace_root=compiled.workspace.root,
        cancel_event=cancel_event,
    )
    invoker.preflight()
    return ExecutionService(compiled.workspace, invoker=invoker).run(
        list(compiled.selected),
        options,
        emit=emit,
        runtime_env=runtime_env,
    )
