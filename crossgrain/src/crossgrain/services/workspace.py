"""Workspace discovery, manifest loading and validation."""

from __future__ import annotations
import glob
import tomllib
from pathlib import Path
from pydantic import ValidationError
from ..errors import CrossgrainError
from ..domain import Project, Task
from ..domain_utils import safe_path, string_list, token
from .settings import effective_settings as _effective_settings
from ..models import (
    WorkspaceManifest,
    ProjectManifest,
    WorkspaceOntology,
    ProjectNode,
    TaskNode,
    TaskRef,
    ProjectDependency,
    TaskDependency,
)
from .graph import GraphService
from .selectors import SelectorService
from .affected import AffectedService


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


class Workspace:
    def __init__(self, root: Path):
        self.root = root.resolve()
        manifest_path = self.root / "crossgrain.toml"
        self.manifest = validate_manifest(WorkspaceManifest, manifest_path)
        patterns = self.manifest.workspace.projects
        self.projects: dict[str, Project] = {}
        self.tasks: dict[str, Task] = {}
        self._add_tasks(self.manifest.tasks, None, self.root)
        paths = set()
        excludes = set()
        for item in self.manifest.workspace.project_excludes:
            excluded = safe_path(self.root, item, self.root)
            if excluded == self.root or any(c in item for c in "*?["):
                raise CrossgrainError(
                    f"project exclusion must be an exact project path: {item}"
                )
            excludes.add(excluded)
        for pattern in patterns:
            safe_path(self.root, pattern, self.root)
            for match in glob.glob(str(self.root / pattern), recursive=True):
                path = Path(match).resolve()
                if not path.is_relative_to(self.root):
                    raise CrossgrainError(f"project escapes workspace: {match}")
                path = (
                    path if path.name == "crossgrain.toml" else path / "crossgrain.toml"
                )
                if (
                    path.is_file()
                    and path != self.root / "crossgrain.toml"
                    and path.parent not in excludes
                ):
                    paths.add(path)
        for path in sorted(paths):
            manifest = validate_manifest(ProjectManifest, path)
            p = manifest.project
            name = p.name
            if name in self.projects or name in self.tasks:
                raise CrossgrainError(
                    f"duplicate, invalid, or root-task-colliding project name: {name}"
                )
            self.projects[name] = Project(
                name, path.parent, p.dependencies, p.tags, p.sources, p
            )
            self._add_tasks(manifest.tasks, name, path.parent)
        for p in self.projects.values():
            for dep in p.dependencies:
                if dep not in self.projects:
                    raise CrossgrainError(f"{p.name}: unknown project dependency {dep}")
        for project in self.projects.values():
            for source in project.sources:
                safe_path(project.path, source, self.root)
        output_paths = []
        for task in self.tasks.values():
            for out in task.outputs.values():
                p = out["absolute"]
                for prev, owner in output_paths:
                    if p == prev or p.is_relative_to(prev) or prev.is_relative_to(p):
                        raise CrossgrainError(
                            f"overlapping outputs: {owner} and {task.key}"
                        )
                output_paths.append((p, task.key))
        self._project_cycles()
        for t in self.tasks.values():
            for ref in t.depends:
                if ref.startswith(":"):
                    ref = ref[1:]  # explicit workspace-root prerequisite
                elif ":" not in ref:
                    ref = f"{t.project}:{ref}" if t.project else ref
                if ref not in self.tasks:
                    raise CrossgrainError(f"{t.key}: unknown prerequisite {ref}")
                if ref not in t.deps:
                    t.deps.append(ref)
        self.order(list(self.tasks))  # validate even unselected definitions
        for task in self.tasks.values():
            names = {}
            for dep in task.deps:
                for name in self.tasks[dep].outputs:
                    key = token(name)
                    if key in names:
                        raise CrossgrainError(
                            f"{task.key}: dependency output environment collision: {names[key]} and {dep}:{name}"
                        )
                    names[key] = f"{dep}:{name}"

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
        if not isinstance(table, dict):
            raise CrossgrainError("tasks must be a table")
        for name, definition in table.items():
            d = definition.model_dump(exclude_none=True)
            key = f"{project}:{name}" if project else name
            if ":" in name or not name or not isinstance(d, dict):
                raise CrossgrainError(f"invalid task {key}")
            command = d.get("command")
            if not isinstance(command, str) or not command.strip():
                raise CrossgrainError(f"{key}: command must be a nonempty string")
            raw = d.get("outputs", {})
            if not isinstance(raw, dict):
                raise CrossgrainError(f"{key}: outputs must be a table")
            outputs = {}
            output_tokens = set()
            for n, value in raw.items():
                spec = {"path": value} if isinstance(value, str) else value
                if not isinstance(spec, dict) or not isinstance(spec.get("path"), str):
                    raise CrossgrainError(f"{key}: output {n} needs a path")
                if token(n) in output_tokens:
                    raise CrossgrainError(
                        f"{key}: output environment name collision: {n}"
                    )
                output_tokens.add(token(n))
                path = safe_path(cwd, spec["path"], self.root)
                if path == self.root or path == cwd:
                    raise CrossgrainError(
                        f"{key}: output cannot be workspace or project directory"
                    )
                outputs[n] = {**spec, "absolute": path}
            ins = d.get("inputs")
            if ins is not None:
                ins = string_list(ins, f"{key}.inputs")
                for x in ins:
                    safe_path(cwd, x, self.root)
            env = d.get("env", {})
            if not isinstance(env, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in env.items()
            ):
                raise CrossgrainError(f"{key}: env must map strings to strings")
            if not isinstance(d.get("cache", True), bool):
                raise CrossgrainError(f"{key}: cache must be boolean")
            self.tasks[key] = Task(
                key,
                name,
                project,
                cwd,
                command,
                string_list(d.get("depends", []), f"{key}.depends"),
                ins,
                outputs,
                string_list(d.get("tags", []), f"{key}.tags"),
                env,
                d.get("cache", True),
                definition,
            )

    def _project_cycles(self):
        GraphService(self).validate_project_cycles()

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
