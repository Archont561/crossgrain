"""Typed ontology and manifest schemas.

Manifest models are validated by the runner. Graph and lifecycle models define
an experimental interchange vocabulary; they do not themselves execute tasks,
record runs, or implement release management.
"""

from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import Annotated, Literal

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    field_validator,
    model_validator,
)

from .settings import ManifestSettings

NonEmpty = Annotated[str, Field(min_length=1)]


class CrossgrainModel(BaseModel):
    """Common strict model: spelling mistakes are errors, not silently ignored."""

    model_config = ConfigDict(extra="forbid", strict=True)


class PluginActivation(BaseModel):
    """Enabled plugin IDs plus raw, lazily interpreted per-plugin TOML tables."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)
    model_config = ConfigDict(extra="allow", strict=True)

    enabled: list[NonEmpty] = Field(default_factory=list)

    @field_validator("enabled")
    @classmethod
    def unique_plugin_ids(cls, value: list[str]) -> list[str]:
        invalid = [
            item for item in value if not re.fullmatch(r"[a-z][a-z0-9_-]*", item)
        ]
        if invalid:
            raise ValueError(f"invalid plugin ID(s): {', '.join(invalid)}")
        if len(set(value)) != len(value):
            raise ValueError("plugins.enabled must not contain duplicate IDs")
        return value


class WorkspaceMetadata(CrossgrainModel):
    name: NonEmpty | None = None
    description: str | None = None
    version: NonEmpty | None = None
    metadata: dict[NonEmpty, JsonValue] = Field(default_factory=dict)
    projects: list[NonEmpty] = Field(default_factory=list)
    project_excludes: list[NonEmpty] = Field(default_factory=list)


class ProjectMetadata(CrossgrainModel):
    name: NonEmpty
    description: str | None = None
    version: NonEmpty | None = None
    metadata: dict[NonEmpty, JsonValue] = Field(default_factory=dict)
    kind: NonEmpty | None = None
    languages: list[NonEmpty] = Field(default_factory=list)
    tags: list[NonEmpty] = Field(default_factory=list)
    dependencies: list[NonEmpty] = Field(default_factory=list)
    sources: list[NonEmpty] = Field(default_factory=lambda: ["**/*"])

    @field_validator("name")
    @classmethod
    def no_colon(cls, name: str) -> str:
        if ":" in name:
            raise ValueError("project names cannot contain a colon")
        return name


class ArtifactDefinition(CrossgrainModel):
    path: NonEmpty
    role: NonEmpty | None = None
    format: NonEmpty | None = None


class PixiTaskOptions(CrossgrainModel):
    """Pixi environment and lock behavior for one task command."""

    environment: NonEmpty
    locked: bool = True

    @field_validator("environment")
    @classmethod
    def valid_environment_name(cls, value: str) -> str:
        if value != value.strip() or any(
            ord(char) < 32 or ord(char) == 127 for char in value
        ):
            raise ValueError(
                "Pixi environment name cannot have surrounding whitespace or control characters"
            )
        return value


GitHookEvent = Literal[
    "git-hook.pre-commit",
    "git-hook.prepare-commit-msg",
    "git-hook.commit-msg",
    "git-hook.pre-push",
]
GitHookContext = Literal["git-index", "commit-message", "working-tree"]


class TaskGitHookTrigger(CrossgrainModel):
    """Explicit event/context subscription for one task."""

    type: Literal["git-hook"] = "git-hook"
    event: GitHookEvent
    context: GitHookContext

    @model_validator(mode="after")
    def check_context(self) -> TaskGitHookTrigger:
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


class TaskDefinition(CrossgrainModel):
    command: NonEmpty
    triggers: list[TaskGitHookTrigger] = Field(default_factory=list)
    hook_stdin: bool = Field(
        default=False,
        validation_alias=AliasChoices("hook-stdin", "hook_stdin"),
        serialization_alias="hook-stdin",
    )
    depends: list[NonEmpty] = Field(default_factory=list)
    inputs: list[NonEmpty] | None = None
    outputs: dict[NonEmpty, NonEmpty | ArtifactDefinition] = Field(default_factory=dict)
    tags: list[NonEmpty] = Field(default_factory=list)
    env: dict[NonEmpty, str] = Field(default_factory=dict)
    require_env: NonEmpty | None = Field(
        default=None,
        validation_alias=AliasChoices("require-env", "require_env"),
        serialization_alias="require-env",
    )
    pixi: PixiTaskOptions | None = None
    cache: bool = True

    @field_validator("require_env")
    @classmethod
    def valid_pixi_environment(cls, value: str | None) -> str | None:
        if value is not None and (
            value != value.strip()
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
        ):
            raise ValueError(
                "Pixi environment name cannot have surrounding whitespace or control characters"
            )
        return value

    @model_validator(mode="after")
    def validate_environment_mode(self):
        if self.require_env is not None and self.pixi is not None:
            raise ValueError("require-env and pixi options cannot be combined")
        trigger_keys = [(item.event, item.context) for item in self.triggers]
        if len(trigger_keys) != len(set(trigger_keys)):
            raise ValueError("task hook triggers must be unique by event and context")
        if self.hook_stdin and not self.triggers:
            raise ValueError("hook-stdin requires at least one task hook trigger")
        return self

    @field_validator("command")
    @classmethod
    def nonblank_command(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("command cannot be blank")
        return value


class DocumentationSettings(CrossgrainModel):
    """Optional template paths, relative to the workspace root; builtin is reserved."""

    readme_template: NonEmpty | None = None
    agents_template: NonEmpty | None = None


class WorkspaceDocumentationSettings(DocumentationSettings):
    """Separate workspace-root templates from defaults for project documents."""

    workspace_readme_template: NonEmpty | None = None
    workspace_agents_template: NonEmpty | None = None
    workspace_templates: dict[NonEmpty, NonEmpty] = Field(default_factory=dict)
    macro_dirs: list[NonEmpty] = Field(default_factory=list)


class WorkflowDiscoverySettings(CrossgrainModel):
    """Additive local workflow discovery roots relative to the workspace."""

    directories: list[NonEmpty] = Field(default_factory=list)


class VersionManifest(CrossgrainModel):
    """A manifest file that carries a version to stamp."""

    path: NonEmpty
    kind: Literal[
        "pyproject",
        "npm",
        "cargo",
        "cargo-workspace",
        "rattler-recipe",
        "python-module",
        "version-file",
        "toml",
        "json",
    ]
    key: NonEmpty | None = None  # required for toml/json kinds

    @model_validator(mode="after")
    def validate_key(self) -> VersionManifest:
        if self.kind in {"toml", "json"} and not self.key:
            raise ValueError(f"{self.kind} manifest requires key: {self.path}")
        return self


class ReleaseUnit(CrossgrainModel):
    """A group of projects/manifests versioned together."""

    name: NonEmpty
    projects: list[NonEmpty] = Field(default_factory=list)
    strategy: Literal["independent", "fixed", "linked", "unversioned"] = "fixed"
    version: NonEmpty | None = None
    version_source: NonEmpty | None = None
    manifests: list[VersionManifest] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unit(self) -> ReleaseUnit:
        if self.strategy in {"fixed", "linked"} and self.version is None:
            raise ValueError("fixed/linked release units require a version")
        if not self.projects and not self.manifests:
            raise ValueError("release unit must declare projects or manifests")
        return self


class ReleaseConfig(CrossgrainModel):
    units: list[ReleaseUnit] = Field(default_factory=list)


class WorkspaceManifest(CrossgrainModel):
    workspace: WorkspaceMetadata
    plugins: PluginActivation = Field(default_factory=PluginActivation)
    settings: ManifestSettings = Field(default_factory=ManifestSettings)
    documentation: WorkspaceDocumentationSettings = Field(
        default_factory=WorkspaceDocumentationSettings
    )
    workflows: WorkflowDiscoverySettings = Field(
        default_factory=WorkflowDiscoverySettings
    )
    release: ReleaseConfig = Field(default_factory=ReleaseConfig)
    tasks: dict[NonEmpty, TaskDefinition] = Field(default_factory=dict)


class ProjectManifest(CrossgrainModel):
    project: ProjectMetadata
    documentation: DocumentationSettings = Field(default_factory=DocumentationSettings)
    tasks: dict[NonEmpty, TaskDefinition] = Field(default_factory=dict)


class ProjectNode(CrossgrainModel):
    """A discovered project's metadata and workspace-relative root."""

    root: NonEmpty
    metadata: ProjectMetadata


class TaskRef(CrossgrainModel):
    project: NonEmpty | None = None  # None means workspace root
    name: NonEmpty


class TaskNode(CrossgrainModel):
    ref: TaskRef
    cwd: NonEmpty  # workspace-relative directory; root is '.'
    definition: TaskDefinition


class ProjectDependency(CrossgrainModel):
    project: NonEmpty
    prerequisite: NonEmpty


class TaskDependency(CrossgrainModel):
    task: TaskRef
    prerequisite: TaskRef


class WorkspaceOntology(CrossgrainModel):
    """Resolved snapshot of definitions and edges, not an execution record."""

    workspace: WorkspaceMetadata
    projects: list[ProjectNode] = Field(default_factory=list)
    tasks: list[TaskNode] = Field(default_factory=list)
    project_dependencies: list[ProjectDependency] = Field(default_factory=list)
    task_dependencies: list[TaskDependency] = Field(default_factory=list)


class ArtifactRef(CrossgrainModel):
    producer: TaskRef
    name: NonEmpty


class ArtifactInstance(CrossgrainModel):
    artifact: ArtifactRef
    run_id: NonEmpty
    path: NonEmpty
    digest: NonEmpty | None = None


class TaskRunState(str, Enum):
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"
    CACHED = "cached"
    CANCELLED = "cancelled"


class TaskRun(CrossgrainModel):
    run_id: NonEmpty
    task: TaskRef
    state: TaskRunState = Field(strict=False)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    exit_code: int | None = None
    artifacts: list[ArtifactInstance] = Field(default_factory=list)


class ChangeKind(str, Enum):
    ADDED = "added"
    MODIFIED = "modified"
    DELETED = "deleted"
    RENAMED = "renamed"
    UNKNOWN = "unknown"


class FileChange(CrossgrainModel):
    path: NonEmpty
    kind: ChangeKind = Field(strict=False)
    old_path: NonEmpty | None = None

    @model_validator(mode="after")
    def validate_old_path(self):
        if self.kind == ChangeKind.RENAMED and self.old_path is None:
            raise ValueError("renamed changes require old_path")
        if self.kind != ChangeKind.RENAMED and self.old_path is not None:
            raise ValueError("old_path is only valid for renamed changes")
        return self


class ChangeSet(CrossgrainModel):
    base_revision: NonEmpty
    changes: list[FileChange] = Field(default_factory=list)


class OwnedFile(CrossgrainModel):
    """Proposed ownership fact; a null project means workspace-owned."""

    path: NonEmpty
    project: NonEmpty | None = None


class PolicyRule(CrossgrainModel):
    """Proposed dependency boundary, not evaluated by the current runner."""

    name: NonEmpty
    effect: Literal["allow", "deny"]
    source_tags: list[NonEmpty] = Field(default_factory=list)
    target_tags: list[NonEmpty] = Field(default_factory=list)
    description: str | None = None
