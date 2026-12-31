"""Closed value declarations used by local Lua workflow steps."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal

WorkflowValueType = Literal["string", "boolean", "integer", "enum", "path", "paths"]


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class WorkflowPort:
    """One typed input/output declaration for a local workflow value."""

    type: WorkflowValueType
    required: bool = True
    values: tuple[str, ...] | None = None
    default: Any = None

    def __post_init__(self) -> None:
        if self.type not in {"string", "boolean", "integer", "enum", "path", "paths"}:
            raise ValueError(f"unsupported workflow value type: {self.type!r}")
        if not isinstance(self.required, bool):
            raise TypeError("workflow port required must be boolean")
        if self.type == "enum":
            if (
                not self.values
                or any(not isinstance(value, str) for value in self.values)
                or len(self.values) != len(set(self.values))
            ):
                raise ValueError("enum workflow ports require unique string values")
            object.__setattr__(self, "values", tuple(self.values))
        elif self.values is not None:
            raise ValueError("values are only valid for enum workflow ports")
        if self.default is not None and self.required:
            raise ValueError("required workflow ports cannot declare a default")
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
                raise ValueError("workflow port default does not match its type")
            if self.type == "paths":
                object.__setattr__(self, "default", tuple(self.default))


@dataclass(frozen=True)
class WorkflowStepContext:
    """Identity of a local workflow step running in the task DAG."""

    workflow: str
    job: str
    step: str
