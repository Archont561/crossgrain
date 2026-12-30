"""Project and task graphs: distinct edges and shared traversal semantics."""

from dataclasses import dataclass

from ..domain import WorkspaceView
from ..errors import CrossgrainError


@dataclass(frozen=True)
class GraphView:
    # Each edge is (dependent, prerequisite). Nodes/edges are deterministic.
    nodes: tuple[str, ...]
    edges: tuple[tuple[str, str], ...]


class GraphService:
    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def project_graph(self) -> GraphView:
        nodes = tuple(sorted(self.workspace.projects))
        return GraphView(
            nodes,
            tuple(
                (n, d) for n in nodes for d in self.workspace.projects[n].dependencies
            ),
        )

    def task_graph(self) -> GraphView:
        nodes = tuple(sorted(self.workspace.tasks))
        return GraphView(
            nodes,
            tuple((n, d) for n in nodes for d in self.task_prerequisites(n)),
        )

    def project_prerequisites(self, project: str) -> list[str]:
        return list(self.workspace.projects[project].dependencies)

    def task_prerequisites(self, task: str) -> list[str]:
        """Return task and ephemeral workflow ordering prerequisites."""
        item = self.workspace.tasks[task]
        return list(dict.fromkeys([*item.deps, *getattr(item, "workflow_deps", [])]))

    def project_dependents(self, project: str) -> list[str]:
        return sorted(
            p.name
            for p in self.workspace.projects.values()
            if project in p.dependencies
        )

    def validate_project_cycles(self) -> None:
        done, active = set(), []

        def visit(k):
            if k in active:
                raise CrossgrainError("project cycle: " + " -> ".join(active + [k]))
            if k in done:
                return
            active.append(k)
            for dep in self.project_prerequisites(k):
                visit(dep)
            active.pop()
            done.add(k)

        for key in self.workspace.projects:
            visit(key)

    def task_order(self, selected: list[str]) -> list[str]:
        result, active, done = [], [], set()

        def visit(k):
            if k in active:
                raise CrossgrainError("task cycle: " + " -> ".join(active + [k]))
            if k in done:
                return
            active.append(k)
            for dep in self.task_prerequisites(k):
                visit(dep)
            active.pop()
            done.add(k)
            result.append(k)

        for key in selected:
            visit(key)
        return result
