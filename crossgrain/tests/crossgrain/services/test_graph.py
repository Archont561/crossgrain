"""Exercise reusable services on Crossgrain's own workspace."""

from pathlib import Path
from types import SimpleNamespace
import shutil
import pytest
from hypothesis import given, strategies as st
from crossgrain.errors import CrossgrainError
from crossgrain.services.artifacts import ArtifactService
from crossgrain.services.execution import ExecutionService
from crossgrain.services.graph import GraphService
from crossgrain.services.planning import PlanningService
from crossgrain.services.projects import ProjectService
from crossgrain.services.workspace import WorkspaceService

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain" / "crossgrain.toml").is_file()
)
DEMO = ROOT / "crossgrain/examples/demo"


def test_services_share_graph_and_plan():
    ws = WorkspaceService().load(ROOT / "crossgrain")
    graph = GraphService(ws)
    assert (
        "crossgrain:test",
        "crossgrain:check-boundaries",
    ) in graph.task_graph().edges
    plan = PlanningService(ws, graph).plan("check")
    assert plan.selected == ("check",)
    assert (
        plan.order.index("crossgrain:check-boundaries")
        < plan.order.index("crossgrain:test")
        < plan.order.index("check")
    )
    assert "repo-check" in plan.order
    assert ws.order(["check"]) == list(plan.order)


@st.composite
def acyclic_task_graphs(draw):
    size = draw(st.integers(min_value=1, max_value=15))
    dependencies = []
    for node in range(size):
        candidates = list(range(node))
        chosen = draw(st.sets(st.sampled_from(candidates))) if candidates else set()
        dependencies.append(sorted(chosen))
    selected = draw(st.lists(st.integers(min_value=0, max_value=size - 1), max_size=25))
    return dependencies, selected


@given(acyclic_task_graphs())
def test_task_order_is_unique_complete_and_topological(case):
    dependencies, selected = case
    tasks = {
        str(node): SimpleNamespace(deps=[str(dep) for dep in deps])
        for node, deps in enumerate(dependencies)
    }
    order = GraphService(SimpleNamespace(tasks=tasks)).task_order(
        [str(node) for node in selected]
    )
    expected = set()
    pending = [str(node) for node in selected]
    while pending:
        key = pending.pop()
        if key not in expected:
            expected.add(key)
            pending.extend(tasks[key].deps)
    assert set(order) == expected
    assert len(order) == len(expected)
    positions = {key: index for index, key in enumerate(order)}
    for key in order:
        assert all(positions[dep] < positions[key] for dep in tasks[key].deps)


@given(st.integers(min_value=1, max_value=20))
def test_task_order_rejects_cycles(size):
    tasks = {
        str(node): SimpleNamespace(deps=[str((node + 1) % size)])
        for node in range(size)
    }
    with pytest.raises(CrossgrainError, match="task cycle"):
        GraphService(SimpleNamespace(tasks=tasks)).task_order(["0"])
