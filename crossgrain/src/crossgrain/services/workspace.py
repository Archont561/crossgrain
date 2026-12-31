"""Workspace discovery, manifest loading and validation."""

from __future__ import annotations

import glob
import tomllib
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from pydantic import ValidationError

from ..domain import Project, Task, TaskKey
from ..domain_utils import safe_path, string_list, token
from ..errors import CrossgrainError
from ..models import (
    ProjectDependency,
    ProjectManifest,
    ProjectMetadata,
    ProjectNode,
    TaskDependency,
    TaskNode,
    TaskRef,
    WorkspaceManifest,
    WorkspaceOntology,
)
from .affected import AffectedService
from .graph import GraphService
from .selectors import SelectorService
from .settings import effective_settings as _effective_settings


def read_toml(path: Path) -> dict:
    try:
        with path.open("rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise CrossgrainError(f"{path}: {e}") from e


def validate_manifest(model, path: Path):
    try:
        return model.model_validate(read_toml(path))
    except ValidationError as e:
        details = "; ".join(
            f"{'.'.join(str(x) for x in error['loc'])}: {error['msg']}"
            for error in e.errors(include_url=False)
        )
        raise CrossgrainError(f"{path}: {details}") from e


@dataclass
class _WorkspaceData:
    root: Path
    manifest: WorkspaceManifest
    projects: dict[str, Project]
    tasks: dict[str, Task]


def validate_output_overlaps(tasks: dict[str, Task]) -> None:
    """Reject outputs that overlap across tasks."""
    output_paths: list[tuple[Path, str]] = []
    for task in tasks.values():
        for out in task.outputs.values():
            path = out["absolute"]
            for prev, owner in output_paths:
                if (
                    path == prev
                    or path.is_relative_to(prev)
                    or prev.is_relative_to(path)
                ):
                    raise CrossgrainError(
                        f"overlapping outputs: {owner} and {task.key}"
                    )
            output_paths.append((path, task.key))


def validate_project_cycles(projects: dict[str, Project]) -> None:
    """Reject dependency cycles across projects."""
    view = SimpleNamespace(projects=projects, tasks={}, root=Path("."), manifest=None)
    GraphService(view).validate_project_cycles()


def resolve_and_validate_dependencies(tasks: dict[str, Task]) -> None:
    """Resolve task dependency refs and validate the task graph."""
    for task in tasks.values():
        for ref in task.depends:
            resolved = TaskKey.resolve_dependency(ref, project=task.project)
            if resolved not in tasks:
                raise CrossgrainError(f"{task.key}: unknown prerequisite {ref}")
            if resolved not in task.deps:
                task.deps.append(resolved)
    view = SimpleNamespace(projects={}, tasks=tasks, root=Path("."), manifest=None)
    GraphService(view).task_order(list(tasks))  # validate even unselected definitions
    for task in tasks.values():
        names: dict[str, str] = {}
        for dep in task.deps:
            for name in tasks[dep].outputs:
                key = token(name)
                if key in names:
                    raise CrossgrainError(
                        f"{task.key}: dependency output environment collision: "
                        f"{names[key]} and {dep}:{name}"
                    )
                names[key] = f"{dep}:{name}"


class WorkspaceBuilder:
    """Load and validate a workspace from a root directory."""

    def load(self, root: Path) -> _WorkspaceData:
        root = root.resolve()
        manifest = validate_manifest(WorkspaceManifest, root / "crossgrain.toml")
        projects: dict[str, Project] = {}
        tasks: dict[str, Task] = {}
        self._add_tasks(manifest.tasks, None, root, root, tasks)
        if manifest.project is not None:
            root_project = manifest.project
            name = root_project.name
            if name in projects or name in tasks:
                raise CrossgrainError(
                    f"duplicate, invalid, or root-task-colliding project name: {name}"
                )
            projects[name] = Project(
                name,
                root,
                root_project.dependencies,
                root_project.tags,
                root_project.sources,
                ProjectMetadata.model_validate(
                    root_project.model_dump(exclude={"documentation", "tasks"})
                ),
            )
            self._add_tasks(root_project.tasks, name, root, root, tasks)
        excludes = self._resolve_excludes(root, manifest)
        paths = self._discover_project_paths(
            root, manifest.workspace.projects, excludes
        )
        self._load_projects(root, paths, projects, tasks)
        self._validate_project_dependencies(projects)
        self._validate_project_sources(root, projects)
        validate_output_overlaps(tasks)
        validate_project_cycles(projects)
        resolve_and_validate_dependencies(tasks)
        return _WorkspaceData(
            root=root, manifest=manifest, projects=projects, tasks=tasks
        )

    @staticmethod
    def _resolve_excludes(root: Path, manifest: WorkspaceManifest) -> set[Path]:
        excludes: set[Path] = set()
        for item in manifest.workspace.project_excludes:
            excluded = safe_path(root, item, root)
            if excluded == root or any(c in item for c in "*?["):
                raise CrossgrainError(
                    f"project exclusion must be an exact project path: {item}"
                )
            excludes.add(excluded)
        return excludes

    @staticmethod
    def _discover_project_paths(
        root: Path, patterns: list[str], excludes: set[Path]
    ) -> list[Path]:
        paths: set[Path] = set()
        for pattern in patterns:
            safe_path(root, pattern, root)
            for match in glob.glob(str(root / pattern), recursive=True):
                path = Path(match).resolve()
                if not path.is_relative_to(root):
                    raise CrossgrainError(f"project escapes workspace: {match}")
                path = (
                    path if path.name == "crossgrain.toml" else path / "crossgrain.toml"
                )
                if (
                    path.is_file()
                    and path != root / "crossgrain.toml"
                    and path.parent not in excludes
                ):
                    paths.add(path)
        return sorted(paths)

    def _load_projects(
        self,
        root: Path,
        paths: list[Path],
        projects: dict[str, Project],
        tasks: dict[str, Task],
    ) -> None:
        for path in paths:
            manifest = validate_manifest(ProjectManifest, path)
            project_meta = manifest.project
            name = project_meta.name
            if name in projects or name in tasks:
                raise CrossgrainError(
                    f"duplicate, invalid, or root-task-colliding project name: {name}"
                )
            projects[name] = Project(
                name,
                path.parent,
                project_meta.dependencies,
                project_meta.tags,
                project_meta.sources,
                project_meta,
            )
            self._add_tasks(manifest.tasks, name, path.parent, root, tasks)

    @staticmethod
    def _validate_project_dependencies(projects: dict[str, Project]) -> None:
        for project in projects.values():
            for dep in project.dependencies:
                if dep not in projects:
                    raise CrossgrainError(
                        f"{project.name}: unknown project dependency {dep}"
                    )

    @staticmethod
    def _validate_project_sources(root: Path, projects: dict[str, Project]) -> None:
        for project in projects.values():
            for source in project.sources:
                safe_path(project.path, source, root)

    def _add_tasks(self, table, project, cwd, root, tasks):
        if not isinstance(table, dict):
            raise CrossgrainError("tasks must be a table")
        for name, definition in table.items():
            raw_def = definition.model_dump(exclude_none=True)
            key = TaskKey.for_task(project=project, name=name).value
            if ":" in name or not name or not isinstance(raw_def, dict):
                raise CrossgrainError(f"invalid task {key}")
            command = raw_def.get("command")
            if not isinstance(command, str) or not command.strip():
                raise CrossgrainError(f"{key}: command must be a nonempty string")
            raw = raw_def.get("outputs", {})
            if not isinstance(raw, dict):
                raise CrossgrainError(f"{key}: outputs must be a table")
            outputs = {}
            output_tokens = set()
            for output_name, value in raw.items():
                spec = {"path": value} if isinstance(value, str) else value
                if not isinstance(spec, dict) or not isinstance(spec.get("path"), str):
                    raise CrossgrainError(f"{key}: output {output_name} needs a path")
                if token(output_name) in output_tokens:
                    raise CrossgrainError(
                        f"{key}: output environment name collision: {output_name}"
                    )
                output_tokens.add(token(output_name))
                path = safe_path(cwd, spec["path"], root)
                if path == root or path == cwd:
                    raise CrossgrainError(
                        f"{key}: output cannot be workspace or project directory"
                    )
                outputs[output_name] = {**spec, "absolute": path}
            ins = raw_def.get("inputs")
            if ins is not None:
                ins = string_list(ins, f"{key}.inputs")
                for item in ins:
                    safe_path(cwd, item, root)
            env = raw_def.get("env", {})
            if not isinstance(env, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in env.items()
            ):
                raise CrossgrainError(f"{key}: env must map strings to strings")
            if not isinstance(raw_def.get("cache", True), bool):
                raise CrossgrainError(f"{key}: cache must be boolean")
            tasks[key] = Task(
                key,
                name,
                project,
                cwd,
                command,
                string_list(raw_def.get("depends", []), f"{key}.depends"),
                ins,
                outputs,
                string_list(raw_def.get("tags", []), f"{key}.tags"),
                env,
                raw_def.get("cache", True),
                definition,
            )


class Workspace:
    def __init__(self, root: Path):
        data = WorkspaceBuilder().load(root)
        self.root = data.root
        self.manifest = data.manifest
        self.projects = data.projects
        self.tasks = data.tasks

    def effective_settings(self, **cli_overrides):
        return _effective_settings(self.manifest.settings, **cli_overrides)

    def ontology(self) -> WorkspaceOntology:
        """Return the validated definitions and resolved graph as Pydantic models."""
        refs = {
            key: TaskRef(project=t.project, name=t.name)
            for key, t in self.tasks.items()
        }
        return WorkspaceOntology(
            workspace=self.manifest.workspace,
            projects=[
                ProjectNode(
                    root=p.path.relative_to(self.root).as_posix(), metadata=p.metadata
                )
                for p in sorted(self.projects.values(), key=lambda p: p.name)
            ],
            tasks=[
                TaskNode(
                    ref=refs[k],
                    cwd=t.cwd.relative_to(self.root).as_posix() or ".",
                    definition=t.definition,
                )
                for k, t in sorted(self.tasks.items())
            ],
            project_dependencies=[
                ProjectDependency(project=p, prerequisite=d)
                for p, d in GraphService(self).project_graph().edges
            ],
            task_dependencies=[
                TaskDependency(task=refs[k], prerequisite=refs[d])
                for k, d in GraphService(self).task_graph().edges
            ],
        )

    def _add_tasks(self, table, project, cwd):
        WorkspaceBuilder()._add_tasks(table, project, cwd, self.root, self.tasks)

    def _validate_output_overlaps(self) -> None:
        """Reject outputs that overlap across tasks."""
        validate_output_overlaps(self.tasks)

    def _resolve_and_validate_dependencies(self) -> None:
        """Resolve task dependency refs and validate the task graph."""
        resolve_and_validate_dependencies(self.tasks)

    def _project_cycles(self):
        validate_project_cycles(self.projects)

    def select(self, selector: str, tags: list[str] | None = None) -> list[str]:
        return SelectorService(self).select(selector, tags)

    def order(self, selected: list[str]) -> list[str]:
        return GraphService(self).task_order(selected)

    def affected(
        self, selected: list[str], changed: list[str]
    ) -> tuple[list[str], dict[str, list[str]]]:
        return AffectedService(self).affected(selected, changed)


def find_root(path: Path) -> Path:
    for p in [path.resolve(), *path.resolve().parents]:
        f = p / "crossgrain.toml"
        if f.is_file() and isinstance(read_toml(f).get("workspace"), dict):
            return p
    raise CrossgrainError(
        "no workspace crossgrain.toml found in current directory or parents"
    )


class WorkspaceService:
    def load(self, directory: Path) -> Workspace:
        return Workspace(find_root(directory))
