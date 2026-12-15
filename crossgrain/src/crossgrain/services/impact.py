"""Conservative project impact derived from project and task relationships."""

from ..domain import WorkspaceView
from .affected import AffectedService
from .graph import GraphService


class ImpactService:
    def __init__(self, workspace: WorkspaceView, graph: GraphService | None = None):
        self.workspace = workspace
        self.graph = graph or GraphService(workspace)

    def project_reasons(self, changed: list[str]) -> dict[str, list[str]]:
        affected = AffectedService(self.workspace, graph=self.graph)
        reasons = affected.project_reasons(changed)
        # Explicit cross-project task inputs and prerequisite edges can affect
        # a project even without a declared project dependency.
        selected, task_reasons = affected.affected(
            sorted(self.workspace.tasks), changed
        )
        for key in selected:
            project = self.workspace.tasks[key].project
            if project and not reasons[project]:
                reasons[project].append(
                    f"task {key} is affected: {task_reasons[key][0]}"
                )
        graph = self.graph
        changed_any = True
        while changed_any:
            changed_any = False
            for project in self.workspace.projects:
                for dep in graph.project_prerequisites(project):
                    msg = f"dependency {dep} is affected"
                    if reasons[dep] and msg not in reasons[project]:
                        reasons[project].append(msg)
                        changed_any = True
        return reasons
