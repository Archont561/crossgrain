"""Framework-independent workflow action contracts.

Keep these types separate from plugin discovery/CLI registration so the task
execution service does not inherit the Narthex presentation dependency.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from .plugins import PluginContext

WorkflowActionValueType = Literal[
    "string", "boolean", "integer", "enum", "path", "paths"
]
_ACTION_ID = re.compile(r"^[a-z][a-z0-9_-]*$")
_ACTION_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?$")
_ACTION_EFFECTS = frozenset(
    {"workspace-read", "workspace-write", "external-process", "network"}
)
_ACTION_PLATFORMS = frozenset(
    {"linux-64", "linux-aarch64", "osx-64", "osx-arm64", "win-64", "win-arm64"}
)


def _freeze_ports(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType(
            {key: _freeze_ports(item) for key, item in value.items()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_ports(item) for item in value)
    return value


@dataclass(frozen=True)
class WorkflowActionPort:
    """One closed workflow value declaration in an action input/output schema."""

    type: WorkflowActionValueType
    required: bool = True
    values: tuple[str, ...] | None = None
    default: Any = None

    def __post_init__(self) -> None:
        if self.type not in {"string", "boolean", "integer", "enum", "path", "paths"}:
            raise ValueError(f"unsupported workflow action port type: {self.type!r}")
        if not isinstance(self.required, bool):
            raise TypeError("workflow action port required must be boolean")
        if self.type == "enum":
            if (
                not self.values
                or any(not isinstance(value, str) for value in self.values)
                or len(self.values) != len(set(self.values))
            ):
                raise ValueError(
                    "enum workflow action ports require unique string values"
                )
            object.__setattr__(self, "values", tuple(self.values))
        elif self.values is not None:
            raise ValueError("values are only valid for enum workflow action ports")
        if self.default is not None and self.required:
            raise ValueError("required workflow action ports cannot declare a default")
        if self.default is not None:
            valid = {
                "string": lambda value: isinstance(value, str),
                "boolean": lambda value: isinstance(value, bool),
                "integer": lambda value: (
                    isinstance(value, int) and not isinstance(value, bool)
                ),
                "enum": lambda value: (
                    isinstance(value, str) and value in (self.values or ())
                ),
                "path": lambda value: isinstance(value, str),
                "paths": lambda value: (
                    isinstance(value, (list, tuple))
                    and all(isinstance(item, str) for item in value)
                ),
            }[self.type](self.default)
            if not valid:
                raise ValueError("workflow action port default does not match its type")
            if self.type == "paths":
                object.__setattr__(self, "default", tuple(self.default))


@dataclass(frozen=True)
class WorkflowActionContext:
    """Read-only identity/context supplied to one declared workflow action."""

    plugin: PluginContext
    workflow: str
    job: str
    step: str


@dataclass(frozen=True)
class WorkflowActionDescriptor:
    """Versioned typed operation contributed to a local workflow."""

    action_id: str
    version: str
    inputs: Mapping[str, WorkflowActionPort]
    outputs: Mapping[str, WorkflowActionPort]
    platforms: tuple[str, ...]
    effects: tuple[str, ...]
    run: Callable[[WorkflowActionContext, Mapping[str, Any]], Mapping[str, Any]]
    cache_policy: Literal["disabled"] = "disabled"

    def __post_init__(self) -> None:
        if not _ACTION_ID.fullmatch(self.action_id):
            raise ValueError(f"invalid workflow action ID: {self.action_id!r}")
        if not _ACTION_VERSION.fullmatch(self.version):
            raise ValueError("workflow action version must be major.minor.patch")
        if not self.platforms or len(self.platforms) != len(set(self.platforms)):
            raise ValueError("workflow actions require unique supported platforms")
        unknown_platforms = set(self.platforms) - _ACTION_PLATFORMS
        if unknown_platforms:
            raise ValueError(
                "unsupported workflow action platform(s): "
                + ", ".join(sorted(unknown_platforms))
            )
        if len(self.effects) != len(set(self.effects)):
            raise ValueError("workflow action effects must be unique")
        unknown_effects = set(self.effects) - _ACTION_EFFECTS
        if unknown_effects:
            raise ValueError(
                "unknown workflow action effect(s): "
                + ", ".join(sorted(unknown_effects))
            )
        if self.cache_policy != "disabled":
            raise ValueError("workflow action caching is not implemented; use disabled")
        if not callable(self.run):
            raise TypeError("workflow action run must be callable")
        for label, ports in (("input", self.inputs), ("output", self.outputs)):
            if not isinstance(ports, Mapping):
                raise TypeError(f"workflow action {label}s must be a mapping")
            for name, port in ports.items():
                if not isinstance(name, str) or not _ACTION_ID.fullmatch(name):
                    raise ValueError(f"invalid workflow action {label} name: {name!r}")
                if not isinstance(port, WorkflowActionPort):
                    raise TypeError(
                        f"workflow action {label} {name!r} must use WorkflowActionPort"
                    )
                if label == "output" and (
                    not port.required or port.default is not None
                ):
                    raise ValueError(
                        f"workflow action output {name!r} must be required and have no default"
                    )
        object.__setattr__(self, "inputs", _freeze_ports(self.inputs))
        object.__setattr__(self, "outputs", _freeze_ports(self.outputs))
        object.__setattr__(self, "platforms", tuple(self.platforms))
        object.__setattr__(self, "effects", tuple(self.effects))


@dataclass(frozen=True)
class RegisteredWorkflowAction:
    """An action descriptor bound to a validated enabled-plugin context."""

    plugin_id: str
    api_major: int
    context: PluginContext
    descriptor: WorkflowActionDescriptor
