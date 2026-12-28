"""Conservative, explainable affected-task selection."""

import fnmatch
import os

from ..domain import WorkspaceView
from .graph import GraphService


class AffectedService:
    def __init__(self, workspace: WorkspaceView, graph: GraphService | None = None):
        self.workspace = workspace
        self.graph = graph or GraphService(workspace)

    def project_reasons(self, changed: list[str]) -> dict[str, list[str]]:
        # Unknown workspace changes conservatively affect every project.
        changed = [x.replace("\\", "/") for x in changed]
        reasons: dict[str, list[str]] = {k: [] for k in self.workspace.projects}
        unknown = []
        for path in changed:
            candidates = [
                p
                for p in self.workspace.projects.values()
                if path == p.path.relative_to(self.workspace.root).as_posix()
                or path.startswith(
                    p.path.relative_to(self.workspace.root).as_posix() + "/"
                )
            ]
            if not candidates:
                unknown.append(path)
                continue
            p = max(candidates, key=lambda x: len(x.path.parts))
            reasons[p.name].append(f"{path} changed in project")
        if unknown:
            for v in reasons.values():
                v.append("workspace/unknown change: " + ", ".join(unknown))
        progress = True
        while progress:
            progress = False
            for p in self.workspace.projects.values():
                for dep in self.graph.project_prerequisites(p.name):
                    message = f"dependency {dep} is affected"
                    if reasons[dep] and message not in reasons[p.name]:
                        reasons[p.name].append(message)
                        progress = True
        return reasons

    def affected(
        self, selected: list[str], changed: list[str]
    ) -> tuple[list[str], dict[str, list[str]]]:
        changed = [x.replace("\\", "/") for x in changed]
        reasons = self.project_reasons(changed)
        task_reasons = {}

        def task_why(k):
            if k in task_reasons:
                return task_reasons[k]
            t = self.workspace.tasks[k]
            why = (
                list(reasons[t.project])
                if t.project
                else ([f"workspace changes: {', '.join(changed)}"] if changed else [])
            )
            for pattern in t.inputs or []:
                absolute = os.path.normpath(str(t.cwd / pattern))
                for path in changed:
                    candidate = str(self.workspace.root / path)
                    if fnmatch.fnmatchcase(candidate, absolute) or fnmatch.fnmatchcase(
                        candidate, absolute.replace("**/", "")
                    ):
                        why.append(f"declared input {path} matched {pattern}")
            for dep in self.graph.task_prerequisites(k):
                if task_why(dep):
                    why.append(f"prerequisite {dep} is affected")
            task_reasons[k] = why
            return why

        chosen, explanations = [], {}
        for k in selected:
            why = task_why(k)
            if why:
                chosen.append(k)
                explanations[k] = why
        return chosen, explanations
