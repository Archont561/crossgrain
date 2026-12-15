from crossgrain.services.context import AppContext
from crossgrain.services.graph import GraphService
from crossgrain.services.planning import PlanningService
from crossgrain.services.selectors import SelectorService
from crossgrain.services.workspace import Workspace


def _workspace(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
projects=[]

[tasks.base]
command="echo base"

[tasks.app]
command="echo app"
depends=["base"]
"""
    )
    return Workspace(tmp_path)


def test_for_workspace_builds_shared_services(tmp_path):
    ws = _workspace(tmp_path)
    ctx = AppContext.for_workspace(ws)

    assert ctx.workspace is ws
    assert isinstance(ctx.graph, GraphService)
    assert isinstance(ctx.selectors, SelectorService)
    assert isinstance(ctx.planning, PlanningService)
    assert ctx.planning.graph is ctx.graph
    assert ctx.planning.selectors is ctx.selectors


def test_context_plans_with_shared_services(tmp_path):
    ws = _workspace(tmp_path)
    ctx = AppContext.for_workspace(ws)

    plan = ctx.planning.plan("app")

    assert plan.selected == ("app",)
    assert plan.order == ("base", "app")


def test_affected_shares_graph(tmp_path):
    ws = _workspace(tmp_path)
    ctx = AppContext.for_workspace(ws)

    affected = ctx.affected()

    assert affected.workspace is ws
    assert affected.graph is ctx.graph
