"""Build a prerequisite-first plan without executing any tasks."""

from dataclasses import dataclass

from ..domain import WorkspaceView
from .graph import GraphService
from .selectors import SelectorService


@dataclass(frozen=True)
class TaskPlan:
    selected: tuple[str, ...]
    order: tuple[str, ...]


class PlanningService:
    def __init__(
        self,
        workspace: WorkspaceView,
        graph: GraphService | None = None,
        selectors: SelectorService | None = None,
    ):
        self.selectors = selectors or SelectorService(workspace)
        self.graph = graph or GraphService(workspace)

    def plan(self, selector: str, tags: list[str] | None = None) -> TaskPlan:
        selected = self.selectors.select(selector, tags)
        return self.plan_selected(selected)

    def plan_selected(self, selected: list[str]) -> TaskPlan:
        return TaskPlan(tuple(selected), tuple(self.graph.task_order(selected)))
