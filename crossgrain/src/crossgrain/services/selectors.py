"""Select initial tasks; prerequisites are planned separately."""

import fnmatch
from ..domain import WorkspaceView
from ..errors import CrossgrainError


class SelectorService:
    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def select(self, selector: str, tags: list[str] | None = None) -> list[str]:
        ws = self.workspace
        if ":" not in selector:
            selected = (
                [selector]
                if selector in ws.tasks and ws.tasks[selector].project is None
                else []
            )
        else:
            scope, name = selector.rsplit(":", 1)
            selected = [
                t.key
                for t in ws.tasks.values()
                if t.project
                and t.name == name
                and (
                    not scope
                    or t.project == scope
                    or fnmatch.fnmatchcase(
                        ws.projects[t.project].path.relative_to(ws.root).as_posix(),
                        scope,
                    )
                )
            ]
        if tags:
            selected = [
                k
                for k in selected
                if all(
                    tag in ws.tasks[k].tags
                    or (
                        ws.tasks[k].project
                        and tag in ws.projects[ws.tasks[k].project].tags
                    )
                    for tag in tags
                )
            ]
        if not selected:
            raise CrossgrainError(
                f"no tasks match {selector!r}" + (f" and tags {tags}" if tags else "")
            )
        return sorted(selected)
