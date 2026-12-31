"""Pluggy-based optional capability loading for Crossgrain.

Entry-point metadata is inspected first; only explicitly enabled plugins are
imported. Pluggy supplies the hook contract, while Crossgrain owns activation,
compatibility, immutable context construction, and command mounting.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

import pluggy
from narthex import App, CommandGroup

from .domain import WorkspaceView
from .errors import CrossgrainError

PLUGIN_ENTRYPOINT_GROUP = "crossgrain.plugins"
PLUGIN_API_MAJOR = 1
_PLUGIN_ID = re.compile(r"^[a-z][a-z0-9_-]*$")

hookspec = pluggy.HookspecMarker("crossgrain")
hookimpl = pluggy.HookimplMarker("crossgrain")


def _freeze(value: Any) -> Any:
    """Recursively freeze TOML/JSON-shaped data before giving it to a plugin."""
    if isinstance(value, Mapping):
        return MappingProxyType(
            {str(key): _freeze(item) for key, item in value.items()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


def _json_mapping(value: Any, *, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or not all(isinstance(k, str) for k in value):
        raise CrossgrainError(f"{label} must be a table with string keys")
    return _freeze(value)


@dataclass(frozen=True)
class PluginWorkspaceSnapshot:
    """Immutable, documented workspace facts exposed to enabled plugins."""

    root: Path
    metadata: Mapping[str, Any]
    projects: tuple[Mapping[str, Any], ...]
    tasks: tuple[Mapping[str, Any], ...]
    macro_dirs: tuple[str, ...]

    @classmethod
    def from_workspace(cls, workspace: WorkspaceView) -> PluginWorkspaceSnapshot:
        projects = []
        for project in sorted(workspace.projects.values(), key=lambda item: item.name):
            data = project.metadata.model_dump(mode="json")
            data["root"] = project.path.relative_to(workspace.root).as_posix()
            projects.append(_freeze(data))

        tasks = []
        for task in sorted(
            (item for item in workspace.tasks.values() if item.project is None),
            key=lambda item: item.name,
        ):
            data = task.definition.model_dump(mode="json", exclude={"env"})
            data.update(name=task.name, selector=task.key)
            tasks.append(_freeze(data))

        return cls(
            root=workspace.root,
            metadata=_freeze(workspace.manifest.workspace.model_dump(mode="json")),
            projects=tuple(projects),
            tasks=tuple(tasks),
            macro_dirs=tuple(workspace.manifest.documentation.macro_dirs),
        )


@dataclass(frozen=True)
class PluginContext:
    """Per-plugin immutable public context; this is not a security sandbox."""

    plugin_id: str
    workspace: PluginWorkspaceSnapshot
    settings: Mapping[str, Any]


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
    """Versioned, typed operation contributed by an enabled plugin.

    Actions are trusted in-process plugin code, not a sandbox. Caching is
    intentionally restricted to disabled until a complete executor fingerprint
    and persisted typed-output contract is implemented.
    """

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
        object.__setattr__(self, "inputs", _freeze(self.inputs))
        object.__setattr__(self, "outputs", _freeze(self.outputs))
        object.__setattr__(self, "platforms", tuple(self.platforms))
        object.__setattr__(self, "effects", tuple(self.effects))


@dataclass(frozen=True)
class RegisteredWorkflowAction:
    """An action descriptor bound to a validated enabled-plugin context."""

    plugin_id: str
    api_major: int
    context: PluginContext
    descriptor: WorkflowActionDescriptor


@dataclass(frozen=True)
class PluginInfo:
    """Stable identity and compatibility declaration returned by a plugin."""

    plugin_id: str
    api_major: int

    def __post_init__(self) -> None:
        if not _PLUGIN_ID.fullmatch(self.plugin_id):
            raise ValueError(f"invalid plugin ID: {self.plugin_id!r}")
        if (
            isinstance(self.api_major, bool)
            or not isinstance(self.api_major, int)
            or self.api_major < 1
        ):
            raise ValueError("plugin api_major must be a positive integer")


@dataclass(frozen=True)
class PluginCommandGroup:
    """A plugin-owned Narthex group or an explicitly marked compatibility alias."""

    group: CommandGroup[Any]
    parent: tuple[str, ...] = ()
    compatibility_alias: bool = False


class CrossgrainPluginHooks:
    """Pluggy hookspecs implemented by optional Crossgrain capability plugins."""

    @hookspec(firstresult=True)
    def crossgrain_plugin_info(self) -> PluginInfo:
        """Return this plugin's stable ID and supported Crossgrain API major."""

    @hookspec
    def crossgrain_cli_commands(
        self, context: PluginContext
    ) -> Sequence[PluginCommandGroup]:
        """Return plugin-owned command groups for this enabled workspace."""

    @hookspec
    def crossgrain_workflow_actions(
        self, context: PluginContext
    ) -> Sequence[WorkflowActionDescriptor]:
        """Return statically declared workflow actions for this enabled plugin."""


def _find_command_group(app: App, parent: tuple[str, ...]) -> CommandGroup[Any]:
    current: CommandGroup[Any] = app
    for name in parent:
        matches = [
            mount.group for mount in current.declarations.mounts if mount.name == name
        ]
        if len(matches) != 1:
            raise CrossgrainError(
                f"plugin command parent {' '.join(parent)!r} is missing or ambiguous at {name!r}"
            )
        current = matches[0]
    return current


def _check_mount_available(
    app: App,
    *,
    plugin_id: str,
    contribution: PluginCommandGroup,
    reserved: dict[tuple[tuple[str, ...], str], str],
) -> None:
    group = contribution.group
    if not isinstance(group, CommandGroup):
        raise CrossgrainError(
            f"plugin {plugin_id!r} returned a non-CommandGroup CLI contribution"
        )
    if contribution.compatibility_alias:
        if not contribution.parent or not group.name.startswith(f"{plugin_id}-"):
            raise CrossgrainError(
                f"plugin {plugin_id!r} compatibility aliases must be nested under a host group "
                f"and use a {plugin_id!r}- prefixed name"
            )
    elif contribution.parent or group.name != plugin_id:
        raise CrossgrainError(
            f"plugin {plugin_id!r} must contribute its primary command group at the root "
            f"with the name {plugin_id!r}"
        )

    parent = _find_command_group(app, contribution.parent)
    name = group.name
    key = (contribution.parent, name)
    if key in reserved:
        raise CrossgrainError(
            f"plugin command collision at {' '.join((*contribution.parent, name))!r}: "
            f"plugins {reserved[key]!r} and {plugin_id!r}"
        )
    existing_mounts = {mount.name for mount in parent.declarations.mounts}
    existing_commands = {command.name for command in parent.declarations.commands}
    if name in existing_mounts or name in existing_commands:
        raise CrossgrainError(
            f"plugin {plugin_id!r} command group collides at "
            f"{' '.join((*contribution.parent, name))!r}"
        )
    reserved[key] = plugin_id


def _enabled_entry_points(enabled: Sequence[str]) -> dict[str, EntryPoint]:
    discovered = list(entry_points(group=PLUGIN_ENTRYPOINT_GROUP))
    by_name: dict[str, EntryPoint] = {}
    enabled_ids = set(enabled)
    for point in discovered:
        if point.name not in enabled_ids:
            continue
        if not _PLUGIN_ID.fullmatch(point.name):
            raise CrossgrainError(
                f"invalid Crossgrain plugin entry-point ID: {point.name!r}"
            )
        if point.name in by_name:
            raise CrossgrainError(
                f"duplicate Crossgrain plugin entry-point ID: {point.name!r}"
            )
        by_name[point.name] = point

    missing = sorted(enabled_ids - by_name.keys())
    if missing:
        available = ", ".join(sorted({point.name for point in discovered})) or "none"
        raise CrossgrainError(
            f"enabled Crossgrain plugin(s) not installed: {', '.join(missing)}; "
            f"available plugins: {available}"
        )
    return {name: by_name[name] for name in sorted(set(enabled))}


def register_enabled_plugins(app: App, workspace: WorkspaceView) -> tuple[str, ...]:
    """Load configured entry points and mount their validated Narthex groups.

    Disabled entry points are never loaded. Plugin settings are validated as a
    mapping only for the corresponding enabled plugin; plugin-specific schema
    validation remains the plugin's responsibility.
    """
    activation = workspace.manifest.plugins
    enabled = tuple(activation.enabled)
    if not enabled:
        app._crossgrain_workflow_actions = MappingProxyType({})
        return ()

    selected = _enabled_entry_points(enabled)
    snapshot = PluginWorkspaceSnapshot.from_workspace(workspace)
    contributions: list[tuple[str, PluginCommandGroup]] = []
    actions: dict[tuple[str, str], RegisteredWorkflowAction] = {}

    for plugin_id, point in selected.items():
        try:
            plugin = point.load()
        except Exception as exc:
            raise CrossgrainError(
                f"failed to load enabled Crossgrain plugin {plugin_id!r}: {exc}"
            ) from exc

        manager = pluggy.PluginManager("crossgrain")
        manager.add_hookspecs(CrossgrainPluginHooks)
        try:
            registered = manager.register(plugin, name=plugin_id)
            if registered is None:
                raise CrossgrainError(
                    f"plugin object already registered: {plugin_id!r}"
                )
            manager.check_pending()
            info = manager.hook.crossgrain_plugin_info()
        except CrossgrainError:
            raise
        except Exception as exc:
            raise CrossgrainError(
                f"invalid plugin {plugin_id!r}: registration failed: {exc}"
            ) from exc

        if not isinstance(info, PluginInfo):
            raise CrossgrainError(
                f"plugin {plugin_id!r} must return PluginInfo from crossgrain_plugin_info"
            )
        if info.plugin_id != plugin_id:
            raise CrossgrainError(
                f"plugin entry point {plugin_id!r} declares mismatched ID {info.plugin_id!r}"
            )
        if info.api_major != PLUGIN_API_MAJOR:
            raise CrossgrainError(
                f"plugin {plugin_id!r} supports Crossgrain plugin API major {info.api_major}; "
                f"host requires {PLUGIN_API_MAJOR}"
            )

        raw_settings = (activation.model_extra or {}).get(plugin_id, {})
        settings = _json_mapping(raw_settings, label=f"plugins.{plugin_id}")
        context = PluginContext(plugin_id, snapshot, settings)
        try:
            groups = manager.hook.crossgrain_cli_commands(context=context)
            action_groups = manager.hook.crossgrain_workflow_actions(context=context)
        except Exception as exc:
            raise CrossgrainError(
                f"plugin {plugin_id!r} failed while registering capabilities: {exc}"
            ) from exc
        if len(groups) > 1 or any(
            not isinstance(group, Sequence) or isinstance(group, (str, bytes))
            for group in groups
        ):
            raise CrossgrainError(
                f"plugin {plugin_id!r} must return a sequence of CLI command groups"
            )
        for group in groups:
            for contribution in group:
                if not isinstance(contribution, PluginCommandGroup):
                    raise CrossgrainError(
                        f"plugin {plugin_id!r} returned an invalid CLI command contribution"
                    )
                contributions.append((plugin_id, contribution))
        if len(action_groups) > 1 or any(
            not isinstance(group, Sequence) or isinstance(group, (str, bytes))
            for group in action_groups
        ):
            raise CrossgrainError(
                f"plugin {plugin_id!r} must return a sequence of workflow actions"
            )
        for group in action_groups:
            for descriptor in group:
                if not isinstance(descriptor, WorkflowActionDescriptor):
                    raise CrossgrainError(
                        f"plugin {plugin_id!r} returned an invalid workflow action descriptor"
                    )
                key = (plugin_id, descriptor.action_id)
                if key in actions:
                    raise CrossgrainError(
                        f"plugin {plugin_id!r} has duplicate workflow action "
                        f"{descriptor.action_id!r}"
                    )
                actions[key] = RegisteredWorkflowAction(
                    plugin_id, info.api_major, context, descriptor
                )

    reserved: dict[tuple[tuple[str, ...], str], str] = {}
    for plugin_id, contribution in contributions:
        _check_mount_available(
            app,
            plugin_id=plugin_id,
            contribution=contribution,
            reserved=reserved,
        )
    for plugin_id, contribution in contributions:
        try:
            parent = _find_command_group(app, contribution.parent)
            parent.include(contribution.group)
        except Exception as exc:
            raise CrossgrainError(
                f"could not mount commands for plugin {plugin_id!r}: {exc}"
            ) from exc
    app._crossgrain_workflow_actions = MappingProxyType(actions)
    return tuple(selected)


def registered_workflow_actions(
    app,
) -> Mapping[tuple[str, str], RegisteredWorkflowAction]:
    """Return the workflow actions registered with this CLI app instance."""
    actions = getattr(app, "_crossgrain_workflow_actions", {})
    if not isinstance(actions, Mapping):
        raise CrossgrainError("Crossgrain plugin action registry is invalid")
    return actions
