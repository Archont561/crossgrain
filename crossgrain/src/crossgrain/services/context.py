"""Composition root for workspace-scoped service wiring."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain import WorkspaceView
from .affected import AffectedService
from .graph import GraphService
from .planning import PlanningService
from .selectors import SelectorService


@dataclass(frozen=True)
class AppContext:
    """Shared services built once for a loaded workspace."""

    workspace: WorkspaceView
    graph: GraphService
    selectors: SelectorService
    planning: PlanningService

    @classmethod
    def for_workspace(cls, workspace: WorkspaceView) -> "AppContext":
        """Build the standard service graph for a workspace."""
        graph = GraphService(workspace)
        selectors = SelectorService(workspace)
        planning = PlanningService(workspace, graph=graph, selectors=selectors)
        return cls(
            workspace=workspace,
            graph=graph,
            selectors=selectors,
            planning=planning,
        )

    def affected(self) -> AffectedService:
        """Build an affected service sharing this context's graph."""
        return AffectedService(self.workspace, graph=self.graph)
