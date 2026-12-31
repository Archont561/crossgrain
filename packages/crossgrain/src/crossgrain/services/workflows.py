"""Static validation and deterministic discovery for local workflow v1 files.

This module never dispatches work. It reads workflow documents, checks their
closed schema and references, and returns typed definitions for later planning.
"""

from __future__ import annotations

import json
import tomllib
from collections import deque
from collections.abc import Mapping, Sequence
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from jsonschema import Draft202012Validator
from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    ValidationError,
    model_validator,
)

from crossgrain.errors import CrossgrainError
from crossgrain.models import WorkflowDiscoverySettings
from crossgrain.services.lua_workflows import validate_lua_source
from crossgrain.services.yaml_loader import safe_load

WorkflowInputType = Literal["string", "boolean", "integer", "enum", "path", "paths"]
ShellName = Literal["bash", "sh", "pwsh", "powershell", "cmd"]
GitHookEvent = Literal[
    "git-hook.pre-commit",
    "git-hook.prepare-commit-msg",
    "git-hook.commit-msg",
    "git-hook.pre-push",
]
GitHookContext = Literal["git-index", "commit-message", "working-tree"]
Identifier = Annotated[str, Field(min_length=1, pattern=r"^[A-Za-z][A-Za-z0-9_.-]*$")]


class WorkflowModel(BaseModel):
    """Strict workflow-model base; unknown fields are never ignored."""

    model_config = ConfigDict(extra="forbid", strict=True, populate_by_name=True)


class InputDefinition(WorkflowModel):
    type: WorkflowInputType
    description: str | None = None
    default: JsonValue | None = None
    values: list[str] | None = None

    @model_validator(mode="after")
    def check_values_and_default(self) -> InputDefinition:
        if self.type == "enum":
            if not self.values:
                raise ValueError("enum input requires non-empty values")
            if self.default is not None and self.default not in self.values:
                raise ValueError("enum default must be one of values")
        elif self.values is not None:
            raise ValueError("values is only valid for enum inputs")

        value = self.default
        if value is None:
            return self
        matches = {
            "string": lambda v: isinstance(v, str),
            "boolean": lambda v: isinstance(v, bool),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "enum": lambda v: isinstance(v, str),
            "path": lambda v: isinstance(v, str),
            "paths": lambda v: (
                isinstance(v, list) and all(isinstance(item, str) for item in v)
            ),
        }[self.type](value)
        if not matches:
            raise ValueError(f"default does not match input type {self.type!r}")
        return self


class ManualTrigger(WorkflowModel):
    id: Identifier
    type: Literal["manual"]


class WatchTrigger(WorkflowModel):
    """Closed structural filesystem selector for foreground watch."""

    id: Identifier
    type: Literal["watch"]
    include: list[str] = Field(min_length=1)
    exclude: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_paths(self) -> WatchTrigger:
        for pattern in [*self.include, *self.exclude]:
            path = Path(pattern)
            if (
                not pattern
                or path.is_absolute()
                or (len(pattern) > 1 and pattern[1] == ":")
                or ".." in path.parts
                or "${{" in pattern
                or "\\" in pattern
            ):
                raise ValueError(
                    "watch paths must be workspace-relative POSIX patterns without expressions"
                )
        return self


class GitHookTrigger(WorkflowModel):
    """Explicit opt-in mapping from one Git hook event to a workflow."""

    id: Identifier
    type: Literal["git-hook"]
    event: GitHookEvent
    context: GitHookContext

    @model_validator(mode="after")
    def check_context(self) -> GitHookTrigger:
        required_context = {
            "git-hook.pre-commit": "git-index",
            "git-hook.prepare-commit-msg": "commit-message",
            "git-hook.commit-msg": "commit-message",
            "git-hook.pre-push": "working-tree",
        }[self.event]
        if self.context != required_context:
            raise ValueError(
                f"{self.event} trigger requires context {required_context!r}"
            )
        return self


class JobInput(WorkflowModel):
    type: WorkflowInputType
    values: list[str] | None = None
    from_: dict[str, str] = Field(validation_alias=AliasChoices("from", "from_"))

    @model_validator(mode="after")
    def check_enum_values(self) -> JobInput:
        if self.type == "enum" and not self.values:
            raise ValueError("enum job input requires non-empty values")
        if self.type != "enum" and self.values is not None:
            raise ValueError("values is only valid for enum job inputs")
        return self


class JobOutput(WorkflowModel):
    type: WorkflowInputType
    from_: dict[str, str] = Field(validation_alias=AliasChoices("from", "from_"))


class WorkflowDataPort(WorkflowModel):
    """Closed typed port used by first-party Lua data steps."""

    type: WorkflowInputType
    required: bool = True
    values: list[str] | None = None
    default: JsonValue | None = None

    @model_validator(mode="after")
    def check_port(self) -> WorkflowDataPort:
        if self.type == "enum":
            if not self.values or len(self.values) != len(set(self.values)):
                raise ValueError("enum workflow data ports require unique values")
        elif self.values is not None:
            raise ValueError("values are only valid for enum workflow data ports")
        if self.default is not None:
            if self.required:
                raise ValueError("required workflow data ports cannot have defaults")
            valid = {
                "string": lambda value: isinstance(value, str),
                "boolean": lambda value: isinstance(value, bool),
                "integer": lambda value: (
                    isinstance(value, int) and not isinstance(value, bool)
                ),
                "enum": lambda value: (
                    isinstance(value, str) and value in (self.values or [])
                ),
                "path": lambda value: isinstance(value, str) and bool(value),
                "paths": lambda value: (
                    isinstance(value, list)
                    and all(isinstance(item, str) and item for item in value)
                ),
            }[self.type](self.default)
            if not valid:
                raise ValueError("workflow data port default does not match its type")
        return self


class LuaStep(WorkflowModel):
    """Static source and closed per-invocation ports for a trusted Lua step."""

    script: str = Field(min_length=1)
    inputs: dict[Identifier, WorkflowDataPort] = Field(default_factory=dict)
    outputs: dict[Identifier, WorkflowDataPort] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_outputs(self) -> LuaStep:
        script_path = Path(self.script)
        if (
            script_path.is_absolute()
            or ".." in script_path.parts
            or "\\" in self.script
            or "${{" in self.script
        ):
            raise ValueError("Lua script path must be a static workspace-relative path")
        if script_path.suffix.lower() != ".lua":
            raise ValueError("Lua script path must end in .lua")
        for name, port in self.outputs.items():
            if not port.required or port.default is not None:
                raise ValueError(
                    f"Lua output {name!r} must be required and have no default"
                )
        return self


class WorkflowStep(WorkflowModel):
    task: str | None = None
    id: Identifier | None = None
    shell: ShellName | None = None
    run: str | None = None
    working_directory: str | None = Field(
        default=None,
        validation_alias=AliasChoices("working-directory", "working_directory"),
    )
    env: dict[str, JsonValue | dict[str, str]] = Field(default_factory=dict)
    plugin: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_-]*$")
    action: Identifier | None = None
    lua: LuaStep | None = None
    with_: dict[str, JsonValue | dict[str, str]] = Field(
        default_factory=dict, validation_alias=AliasChoices("with", "with_")
    )

    @model_validator(mode="after")
    def check_variant(self) -> WorkflowStep:
        is_task = self.task is not None
        is_shell = self.shell is not None or self.run is not None
        is_plugin = self.plugin is not None or self.action is not None
        is_lua = self.lua is not None
        if sum((is_task, is_shell, is_plugin, is_lua)) != 1:
            raise ValueError(
                "step must be exactly one of a task reference, shell step, plugin action, or Lua step"
            )
        if is_task and (
            self.run is not None
            or self.shell is not None
            or self.working_directory is not None
            or self.env
            or self.plugin is not None
            or self.action is not None
            or self.with_
        ):
            raise ValueError("task step cannot declare shell or plugin-only fields")
        if is_shell and (
            self.id is None
            or self.shell is None
            or self.run is None
            or self.plugin is not None
            or self.action is not None
            or self.with_
        ):
            raise ValueError("shell step requires id, shell, and run only")
        if is_plugin and (
            self.id is None
            or self.plugin is None
            or self.action is None
            or self.run is not None
            or self.shell is not None
            or self.working_directory is not None
            or self.env
        ):
            raise ValueError("plugin action step requires id, plugin, and action only")
        if self.run is not None and "${{" in self.run:
            raise ValueError(
                "workflow expressions are not supported in literal shell scripts"
            )
        return self


class WorkflowJob(WorkflowModel):
    needs: list[Identifier] = Field(default_factory=list)
    inputs: dict[Identifier, JobInput] = Field(default_factory=dict)
    outputs: dict[Identifier, JobOutput] = Field(default_factory=dict)
    steps: list[WorkflowStep] = Field(min_length=1)


def _literal_type(value: Any) -> str | None:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return "paths"
    return None


class WorkflowDefinition(WorkflowModel):
    schema_version: Literal[1]
    name: Identifier
    inputs: dict[Identifier, InputDefinition] = Field(default_factory=dict)
    triggers: list[ManualTrigger | WatchTrigger | GitHookTrigger] = Field(
        default_factory=list
    )
    jobs: dict[Identifier, WorkflowJob] = Field(min_length=1)

    @model_validator(mode="after")
    def check_graph_and_bindings(self) -> WorkflowDefinition:
        trigger_ids = [trigger.id for trigger in self.triggers]
        if len(trigger_ids) != len(set(trigger_ids)):
            raise ValueError("trigger IDs must be unique")

        task_owners: dict[str, str] = {}
        for job_name, job in self.jobs.items():
            if len(job.needs) != len(set(job.needs)):
                raise ValueError(f"job {job_name!r} has duplicate needs")
            for dependency in job.needs:
                if dependency not in self.jobs:
                    raise ValueError(
                        f"job {job_name!r} needs unknown job {dependency!r}"
                    )
                if dependency == job_name:
                    raise ValueError(f"job {job_name!r} cannot need itself")

            declared_ids = [step.id for step in job.steps if step.id is not None]
            if len(declared_ids) != len(set(declared_ids)):
                raise ValueError(f"job {job_name!r} has duplicate step IDs")
            step_positions = {
                step.id: index
                for index, step in enumerate(job.steps)
                if step.id is not None
            }
            for step_index, step in enumerate(job.steps):
                if step.task is not None:
                    previous_job = task_owners.get(step.task)
                    if previous_job is not None:
                        raise ValueError(
                            f"task {step.task!r} is referenced by both job "
                            f"{previous_job!r} and job {job_name!r}"
                        )
                    task_owners[step.task] = job_name
                if step.lua is None:
                    continue
                unknown_inputs = set(step.with_) - set(step.lua.inputs)
                if unknown_inputs:
                    raise ValueError(
                        f"Lua step {step.id!r} has unknown input(s): "
                        + ", ".join(sorted(unknown_inputs))
                    )
                for input_name, port in step.lua.inputs.items():
                    if input_name not in step.with_:
                        if port.required and port.default is None:
                            raise ValueError(
                                f"Lua step {step.id!r} requires input {input_name!r}"
                            )
                        continue
                    binding = step.with_[input_name]
                    actual_type: str | None = None
                    actual_values: set[str] | None = None
                    if isinstance(binding, dict):
                        if set(binding) == {"job_input"}:
                            declared = job.inputs.get(binding["job_input"])
                            if declared is None:
                                raise ValueError(
                                    f"Lua step {step.id!r} references unknown job input "
                                    f"{binding['job_input']!r}"
                                )
                            actual_type, actual_values = (
                                declared.type,
                                set(declared.values or ()),
                            )
                        elif set(binding) == {"needs", "output"}:
                            dependency = binding["needs"]
                            if dependency not in job.needs:
                                raise ValueError(
                                    f"Lua step {step.id!r} references {dependency!r}, "
                                    "which is not listed in needs"
                                )
                            declared = self.jobs[dependency].outputs.get(
                                binding["output"]
                            )
                            if declared is None:
                                raise ValueError(
                                    f"Lua step {step.id!r} references unavailable output "
                                    f"{dependency}.{binding['output']}"
                                )
                            actual_type, actual_values = declared.type, None
                        elif set(binding) == {"step", "output"}:
                            producer_id = binding["step"]
                            producer_index = step_positions.get(producer_id)
                            if producer_index is None or producer_index >= step_index:
                                raise ValueError(
                                    f"Lua step {step.id!r} must reference an earlier step"
                                )
                            producer = job.steps[producer_index]
                            if producer.lua is None:
                                raise ValueError(
                                    f"Lua step {step.id!r} references a step without "
                                    "statically declared Lua outputs"
                                )
                            declared = producer.lua.outputs.get(binding["output"])
                            if declared is None:
                                raise ValueError(
                                    f"Lua step {step.id!r} references unavailable output "
                                    f"{producer_id}.{binding['output']}"
                                )
                            actual_type, actual_values = (
                                declared.type,
                                set(declared.values or ()),
                            )
                        else:
                            raise ValueError(
                                f"Lua step {step.id!r} input {input_name!r} has invalid binding"
                            )
                    else:
                        actual_type = _literal_type(binding)
                    literal_string_matches = (
                        not isinstance(binding, dict)
                        and isinstance(binding, str)
                        and port.type in {"string", "path", "enum"}
                    )
                    if actual_type != port.type and not literal_string_matches:
                        raise ValueError(
                            f"Lua step {step.id!r} input {input_name!r} expects "
                            f"{port.type!r}, but binding has type {actual_type!r}"
                        )
                    if (
                        port.type == "enum"
                        and isinstance(binding, str)
                        and binding not in (port.values or ())
                    ):
                        raise ValueError(
                            f"Lua step {step.id!r} input {input_name!r} is outside "
                            "its enum values"
                        )
                    if (
                        port.type == "enum"
                        and actual_values is not None
                        and not actual_values.issubset(set(port.values or ()))
                    ):
                        raise ValueError(
                            f"Lua step {step.id!r} input {input_name!r} enum is narrower "
                            "than its source"
                        )

            for input_name, binding in job.inputs.items():
                source = binding.from_
                if set(source) == {"workflow"}:
                    workflow_input = source["workflow"]
                    if workflow_input not in self.inputs:
                        raise ValueError(
                            f"job {job_name!r} input {input_name!r} references "
                            f"unknown workflow input {workflow_input!r}"
                        )
                    actual_type = self.inputs[workflow_input].type
                elif set(source) == {"needs", "output"}:
                    dependency, output_name = source["needs"], source["output"]
                    if dependency not in job.needs:
                        raise ValueError(
                            f"job {job_name!r} input {input_name!r} references "
                            f"{dependency!r}, which is not listed in needs"
                        )
                    output = self.jobs[dependency].outputs.get(output_name)
                    if output is None:
                        raise ValueError(
                            f"job {job_name!r} input {input_name!r} references "
                            f"unknown output {dependency}.{output_name}"
                        )
                    actual_type = output.type
                else:
                    raise ValueError(
                        f"job {job_name!r} input {input_name!r} has invalid from binding"
                    )
                if actual_type != binding.type:
                    raise ValueError(
                        f"job {job_name!r} input {input_name!r} expects "
                        f"{binding.type!r}, but source has type {actual_type!r}"
                    )

            for output_name, output in job.outputs.items():
                source = output.from_
                if set(source) == {"task", "output"}:
                    if not any(step.task == source["task"] for step in job.steps):
                        raise ValueError(
                            f"job {job_name!r} output {output_name!r} references "
                            f"task {source['task']!r} not present in the job"
                        )
                elif set(source) == {"step", "output"}:
                    action_step = next(
                        (step for step in job.steps if step.id == source["step"]),
                        None,
                    )
                    if action_step is None or not (
                        action_step.plugin is not None or action_step.lua is not None
                    ):
                        raise ValueError(
                            f"job {job_name!r} output {output_name!r} must reference "
                            "a plugin action or Lua step in the same job"
                        )
                    if action_step.lua is not None:
                        port = action_step.lua.outputs.get(source["output"])
                        if port is None or port.type != output.type:
                            raise ValueError(
                                f"job {job_name!r} output {output_name!r} does not "
                                "match the Lua step's declared output"
                            )
                else:
                    raise ValueError(
                        f"job {job_name!r} output {output_name!r} must reference "
                        "a task or plugin action step and declared output"
                    )

            for step in job.steps:
                for value in step.env.values():
                    if isinstance(value, dict):
                        if set(value) == {"job_input"}:
                            if value["job_input"] not in job.inputs:
                                raise ValueError(
                                    f"shell step {step.id!r} references unknown "
                                    f"job input {value['job_input']!r}"
                                )
                        elif set(value) == {"needs", "output"}:
                            dependency, output_name = value["needs"], value["output"]
                            if (
                                dependency not in job.needs
                                or output_name not in self.jobs[dependency].outputs
                            ):
                                raise ValueError(
                                    f"shell step {step.id!r} references unavailable "
                                    f"output {dependency}.{output_name}"
                                )
                        else:
                            raise ValueError(
                                f"shell step {step.id!r} has invalid environment binding"
                            )

        self._check_acyclic()
        return self

    def _check_acyclic(self) -> None:
        indegree = {job: 0 for job in self.jobs}
        consumers: dict[str, list[str]] = {job: [] for job in self.jobs}
        for job_name, job in self.jobs.items():
            indegree[job_name] = len(job.needs)
            for dependency in job.needs:
                consumers[dependency].append(job_name)
        ready = deque(sorted(name for name, degree in indegree.items() if degree == 0))
        visited = 0
        while ready:
            current = ready.popleft()
            visited += 1
            for child in sorted(consumers[current]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
        if visited != len(self.jobs):
            cyclic = sorted(name for name, degree in indegree.items() if degree)
            raise ValueError(
                f"workflow jobs contain dependency cycle: {', '.join(cyclic)}"
            )


class WorkflowValidationError(CrossgrainError):
    """A source-located workflow schema or semantic validation error."""


def _schema() -> dict[str, Any]:
    resource = files("crossgrain").joinpath("schemas/workflow-v1.schema.json")
    try:
        return json.loads(resource.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise WorkflowValidationError(
            f"could not load bundled workflow schema: {exc}"
        ) from exc


_WORKFLOW_SCHEMA = _schema()
Draft202012Validator.check_schema(_WORKFLOW_SCHEMA)
_WORKFLOW_VALIDATOR = Draft202012Validator(_WORKFLOW_SCHEMA)


def _json_path(parts: Sequence[object]) -> str:
    path = "$"
    for part in parts:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}"
    return path


def validate_workflow_data(
    data: Any, *, source: str = "<workflow>"
) -> WorkflowDefinition:
    """Validate decoded workflow data against JSON Schema and semantic models."""
    errors = sorted(
        _WORKFLOW_VALIDATOR.iter_errors(data),
        key=lambda error: (
            tuple(str(part) for part in error.absolute_path),
            error.message,
        ),
    )
    if errors:
        messages: list[str] = []
        for error in errors:
            path = _json_path(error.absolute_path)
            if error.validator == "additionalProperties" and isinstance(
                error.instance, Mapping
            ):
                allowed = set(error.schema.get("properties", {}))
                unexpected = sorted(set(error.instance) - allowed, key=str)
                messages.extend(
                    f"{path}.{field}: unsupported field" for field in unexpected
                )
            else:
                messages.append(f"{path}: {error.message}")
        raise WorkflowValidationError(f"{source}: {'; '.join(messages)}")
    try:
        return WorkflowDefinition.model_validate(data)
    except ValidationError as exc:
        details = "; ".join(
            f"{_json_path(error['loc'])}: {error['msg']}" for error in exc.errors()
        )
        raise WorkflowValidationError(f"{source}: {details}") from exc


def load_workflow(path: Path) -> WorkflowDefinition:
    """Read and statically validate a single workflow file without dispatch."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise WorkflowValidationError(
            f"{path}: could not read workflow: {exc}"
        ) from exc
    try:
        document = safe_load(raw)
    except yaml.YAMLError as exc:
        raise WorkflowValidationError(f"{path}: invalid YAML: {exc}") from exc
    return validate_workflow_data(document, source=str(path))


def _configured_directories(workspace: Path) -> list[str]:
    manifest_path = workspace / "crossgrain.toml"
    if not manifest_path.exists():
        return []
    try:
        manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise WorkflowValidationError(f"{manifest_path}: invalid TOML: {exc}") from exc
    workflows = manifest.get("workflows", {})
    if not isinstance(workflows, Mapping):
        raise WorkflowValidationError(f"{manifest_path}: [workflows] must be a table")
    try:
        return WorkflowDiscoverySettings.model_validate(workflows).directories
    except ValidationError as exc:
        details = "; ".join(error["msg"] for error in exc.errors())
        raise WorkflowValidationError(
            f"{manifest_path}: invalid [workflows] configuration: {details}"
        ) from exc


def _require_workspace_path(workspace: Path, value: str, *, source: str) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = workspace / candidate
    try:
        resolved = candidate.resolve(strict=False)
        resolved.relative_to(workspace.resolve())
    except (OSError, RuntimeError, ValueError) as exc:
        raise WorkflowValidationError(
            f"{source}: path must resolve inside the workspace: {value!r}"
        ) from exc
    return resolved


def _validate_workspace_paths(
    workflow: WorkflowDefinition, *, workspace: Path, source: Path
) -> None:
    for input_name, definition in workflow.inputs.items():
        if definition.default is None:
            continue
        values: list[str] = []
        if definition.type == "path" and isinstance(definition.default, str):
            values = [definition.default]
        elif definition.type == "paths" and isinstance(definition.default, list):
            values = [value for value in definition.default if isinstance(value, str)]
        for value in values:
            _require_workspace_path(
                workspace, value, source=f"{source}: input {input_name!r}"
            )

    for job_name, job in workflow.jobs.items():
        for step in job.steps:
            if step.working_directory is not None:
                _require_workspace_path(
                    workspace,
                    step.working_directory,
                    source=f"{source}: job {job_name!r} step {step.id!r}",
                )
            if step.lua is not None:
                script = _require_workspace_path(
                    workspace,
                    step.lua.script,
                    source=f"{source}: job {job_name!r} Lua step {step.id!r}",
                )
                if script.suffix.lower() != ".lua":
                    raise WorkflowValidationError(
                        f"{source}: job {job_name!r} Lua step {step.id!r} "
                        "script path must end in .lua"
                    )
                try:
                    script_text = script.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    raise WorkflowValidationError(
                        f"{source}: job {job_name!r} Lua step {step.id!r} "
                        f"could not read script {step.lua.script!r}"
                    ) from exc
                validate_lua_source(
                    script_text,
                    label=f"{source}: job {job_name!r} Lua step {step.id!r} "
                    f"({step.lua.script})",
                )


def discover_workflows(
    workspace_root: Path,
    *,
    directories: Sequence[str] | None = None,
) -> dict[str, WorkflowDefinition]:
    """Discover, validate, and return workflows by unique name in stable order.

    The default root is `.crossgrain/workflows`; configured roots are additive.
    This function reads files only and never starts tasks or shell processes.
    """
    try:
        workspace = workspace_root.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise WorkflowValidationError(
            f"workspace root is unavailable: {workspace_root}"
        ) from exc
    if not workspace.is_dir():
        raise WorkflowValidationError(f"workspace root is not a directory: {workspace}")

    configured = (
        list(directories)
        if directories is not None
        else _configured_directories(workspace)
    )
    candidates: list[Path] = []
    roots = [workspace / ".crossgrain" / "workflows"]
    roots.extend(
        Path(item) if Path(item).is_absolute() else workspace / item
        for item in configured
    )
    seen_roots: set[Path] = set()
    seen_files: set[Path] = set()

    for declared_root in roots:
        try:
            root = declared_root.resolve(strict=False)
            root.relative_to(workspace)
        except (OSError, RuntimeError, ValueError) as exc:
            raise WorkflowValidationError(
                f"workflow directory must remain inside workspace: {declared_root}"
            ) from exc
        if root in seen_roots:
            continue
        seen_roots.add(root)
        if not root.exists():
            if declared_root == roots[0]:
                continue
            raise WorkflowValidationError(
                f"configured workflow directory does not exist: {root}"
            )
        if not root.is_dir():
            raise WorkflowValidationError(
                f"workflow directory is not a directory: {root}"
            )

        for path in sorted(
            (*root.glob("*.yml"), *root.glob("*.yaml")), key=lambda item: item.name
        ):
            try:
                resolved = path.resolve(strict=True)
                resolved.relative_to(workspace)
            except (OSError, RuntimeError, ValueError) as exc:
                raise WorkflowValidationError(
                    f"workflow file must remain inside workspace: {path}"
                ) from exc
            if resolved not in seen_files:
                candidates.append(resolved)
                seen_files.add(resolved)

    discovered: dict[str, WorkflowDefinition] = {}
    sources: dict[str, Path] = {}
    for path in sorted(candidates, key=lambda item: item.as_posix()):
        workflow = load_workflow(path)
        _validate_workspace_paths(workflow, workspace=workspace, source=path)
        if workflow.name in discovered:
            raise WorkflowValidationError(
                f"duplicate workflow name {workflow.name!r}: "
                f"{sources[workflow.name]} and {path}"
            )
        discovered[workflow.name] = workflow
        sources[workflow.name] = path
    return discovered
