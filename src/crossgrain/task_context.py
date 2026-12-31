"""Typed access to Crossgrain task artifact metadata.

This reads the structured environment contract exposed by task execution
(`CROSSGRAIN_INPUTS_JSON` / `CROSSGRAIN_OUTPUTS_JSON`). It is a convenience
layer for scripts; environment values are untrusted process input, not a
security boundary.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import CrossgrainError

INPUTS_ENV = "CROSSGRAIN_INPUTS_JSON"
OUTPUTS_ENV = "CROSSGRAIN_OUTPUTS_JSON"


class TaskContextError(CrossgrainError):
    """The task context contract is missing or invalid."""


class TaskContextNotAvailable(TaskContextError):
    """The current process does not expose a Crossgrain task context."""


class TaskArtifactNotFound(TaskContextError, KeyError):
    """A named artifact is not present in the task context."""

    def __init__(self, kind: str, name: str, available: tuple[str, ...]):
        self.kind = kind
        self.name = name
        self.available = available
        names = ", ".join(available) if available else "<none>"
        super().__init__(f"unknown {kind} artifact {name!r}; available: {names}")


def _as_mapping(value: object, *, source: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TaskContextError(f"{source} must be a JSON object")
    for key in value:
        if not isinstance(key, str):
            raise TaskContextError(f"{source} keys must be strings")
    return value


def _parse_json(text: str, *, source: str) -> Mapping[str, Any]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TaskContextError(f"{source} is not valid JSON: {exc.msg}") from exc
    return _as_mapping(value, source=source)


def _coerce_optional_string(value: object, *, field: str, source: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TaskContextError(f"{source} field {field!r} must be a string or null")
    return value


def _parse_artifact(
    name: str, value: object, *, kind: str, source: str
) -> TaskArtifact:
    if not isinstance(name, str) or not name:
        raise TaskContextError(f"{source} contains an invalid artifact name")
    entry = _as_mapping(value, source=f"{source}[{name!r}]")
    if "path" not in entry:
        raise TaskContextError(f"{source}[{name!r}] is missing required field 'path'")
    path = entry["path"]
    if not isinstance(path, str) or not path:
        raise TaskContextError(
            f"{source}[{name!r}] field 'path' must be a non-empty string"
        )
    role = _coerce_optional_string(
        entry.get("role"), field="role", source=f"{source}[{name!r}]"
    )
    fmt = _coerce_optional_string(
        entry.get("format"), field="format", source=f"{source}[{name!r}]"
    )
    producer = _coerce_optional_string(
        entry.get("producer"), field="producer", source=f"{source}[{name!r}]"
    )
    return TaskArtifact(
        name=name, path=Path(path), role=role, format=fmt, producer=producer
    )


def _parse_artifacts(
    value: str | Mapping[str, object] | None,
    *,
    kind: str,
    source: str,
) -> dict[str, TaskArtifact]:
    if value is None:
        raise TaskContextError(f"{source} is required")
    mapping = (
        _parse_json(value, source=source)
        if isinstance(value, str)
        else _as_mapping(value, source=source)
    )
    artifacts: dict[str, TaskArtifact] = {}
    for name, entry in mapping.items():
        artifact = _parse_artifact(name, entry, kind=kind, source=source)
        artifacts[artifact.name] = artifact
    return artifacts


@dataclass(frozen=True, slots=True)
class TaskArtifact:
    """A named task artifact exposed by the Crossgrain execution contract."""

    name: str
    path: Path
    role: str | None = None
    format: str | None = None
    producer: str | None = None


@dataclass(frozen=True, slots=True)
class TaskContext:
    """Typed view of direct prerequisite inputs and declared task outputs."""

    inputs: Mapping[str, TaskArtifact]
    outputs: Mapping[str, TaskArtifact]

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        *,
        inputs_var: str = INPUTS_ENV,
        outputs_var: str = OUTPUTS_ENV,
    ) -> TaskContext:
        env = os.environ if environ is None else environ
        missing = [name for name in (inputs_var, outputs_var) if name not in env]
        if missing:
            missing_vars = ", ".join(missing)
            raise TaskContextNotAvailable(
                f"Crossgrain task context is not available (missing {missing_vars}); "
                "run this command as a Crossgrain task or construct TaskContext.from_json() in tests"
            )
        return cls(
            inputs=_parse_artifacts(env[inputs_var], kind="input", source=inputs_var),
            outputs=_parse_artifacts(
                env[outputs_var], kind="output", source=outputs_var
            ),
        )

    @classmethod
    def try_from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        *,
        inputs_var: str = INPUTS_ENV,
        outputs_var: str = OUTPUTS_ENV,
    ) -> TaskContext | None:
        env = os.environ if environ is None else environ
        if inputs_var not in env or outputs_var not in env:
            return None
        return cls.from_env(environ=env, inputs_var=inputs_var, outputs_var=outputs_var)

    @classmethod
    def from_json(
        cls,
        *,
        inputs_json: str | Mapping[str, object] | None = None,
        outputs_json: str | Mapping[str, object] | None = None,
        inputs_source: str = INPUTS_ENV,
        outputs_source: str = OUTPUTS_ENV,
    ) -> TaskContext:
        inputs = _parse_artifacts(inputs_json, kind="input", source=inputs_source)
        outputs = _parse_artifacts(outputs_json, kind="output", source=outputs_source)
        return cls(inputs=inputs, outputs=outputs)

    def input(self, name: str) -> TaskArtifact:
        """Return a direct prerequisite input artifact by name."""
        try:
            return self.inputs[name]
        except KeyError as exc:
            raise TaskArtifactNotFound("input", name, tuple(self.inputs)) from exc

    def output(self, name: str) -> TaskArtifact:
        """Return a declared task output artifact by name."""
        try:
            return self.outputs[name]
        except KeyError as exc:
            raise TaskArtifactNotFound("output", name, tuple(self.outputs)) from exc

    def require_input(self, name: str) -> TaskArtifact:
        """Return a direct prerequisite input artifact by name."""
        return self.input(name)

    def require_output(self, name: str) -> TaskArtifact:
        """Return a declared task output artifact by name."""
        return self.output(name)
