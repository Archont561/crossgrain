"""Select initial tasks; prerequisites are planned separately."""

from dataclasses import dataclass
import fnmatch
from typing import Protocol

from ..domain import WorkspaceView
from ..errors import CrossgrainError


class TaskSelector(Protocol):
    def keys(self, workspace: WorkspaceView) -> list[str]: ...


@dataclass(frozen=True)
class _RootTaskSelector:
    name: str

    def keys(self, workspace: WorkspaceView) -> list[str]:
        task = workspace.tasks.get(self.name)
        if task is not None and task.project is None:
            return [self.name]
        return []


@dataclass(frozen=True)
class _ScopedTaskSelector:
    scope: str
    name: str

    def keys(self, workspace: WorkspaceView) -> list[str]:
        return [
            task.key
            for task in workspace.tasks.values()
            if task.project
            and task.name == self.name
            and (
                not self.scope
                or task.project == self.scope
                or fnmatch.fnmatchcase(
                    workspace.projects[task.project]
                    .path.relative_to(workspace.root)
                    .as_posix(),
                    self.scope,
                )
            )
        ]


def parse_selector(selector: str) -> TaskSelector:
    if ":" not in selector:
        return _RootTaskSelector(selector)
    scope, name = selector.rsplit(":", 1)
    return _ScopedTaskSelector(scope, name)


class SelectorService:
    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def select(self, selector: str, tags: list[str] | None = None) -> list[str]:
        ws = self.workspace
        selected = parse_selector(selector).keys(ws)
        if tags:
            selected = [key for key in selected if self._matches_tags(key, tags)]
        if not selected:
            raise CrossgrainError(
                f"no tasks match {selector!r}" + (f" and tags {tags}" if tags else "")
            )
        return sorted(selected)

    def _matches_tags(self, key: str, tags: list[str]) -> bool:
        task = self.workspace.tasks[key]
        project = self.workspace.projects[task.project] if task.project else None
        return all(
            tag in task.tags or (project is not None and tag in project.tags)
            for tag in tags
        )
