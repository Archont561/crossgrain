"""Exercise reusable services on Crossgrain's own workspace."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.graph import GraphService
from crossgrain.services.planning import PlanningService
from crossgrain.services.workspace import WorkspaceService
from hypothesis import given
from hypothesis import strategies as st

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
    topological_order = draw(st.permutations(range(size)))
    dependencies = {node: [] for node in range(size)}
    for index, node in enumerate(topological_order):
        candidates = list(topological_order[:index])
        chosen = draw(st.sets(st.sampled_from(candidates))) if candidates else set()
        dependencies[node] = sorted(chosen)
    selected = draw(st.lists(st.integers(min_value=0, max_value=size - 1), max_size=25))
    return dependencies, selected


@st.composite
def cyclic_task_graphs(draw):
    size = draw(st.integers(min_value=1, max_value=20))
    cycle_size = draw(st.integers(min_value=1, max_value=size))
    cycle = draw(
        st.lists(
            st.integers(min_value=0, max_value=size - 1),
            min_size=cycle_size,
            max_size=cycle_size,
            unique=True,
        )
    )
    dependencies = {node: [] for node in range(size)}
    for index, node in enumerate(cycle):
        dependencies[node] = [cycle[(index + 1) % cycle_size]]
    return dependencies, cycle[0]


@given(acyclic_task_graphs())
def test_task_order_is_unique_complete_and_topological(case):
    dependencies, selected = case
    tasks = {
        str(node): SimpleNamespace(deps=[str(dep) for dep in deps])
        for node, deps in dependencies.items()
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


@given(cyclic_task_graphs())
def test_task_order_rejects_cycles(case):
    dependencies, selected = case
    tasks = {
        str(node): SimpleNamespace(deps=[str(dep) for dep in deps])
        for node, deps in dependencies.items()
    }

    with pytest.raises(CrossgrainError, match="task cycle"):
        GraphService(SimpleNamespace(tasks=tasks)).task_order([str(selected)])
