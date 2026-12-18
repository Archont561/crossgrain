"""Read-only project and task graph views."""

from __future__ import annotations

from narthex import CommandGroup, Depends

from ..services.context import AppContext as ServiceContext
from ._app import CrossgrainContext, Text, app
from .common import checked, get_service_context

graph_app = CommandGroup("graph", help="Inspect project and task dependency graphs.")
app.include(graph_app)


@graph_app.cmd("projects")
@checked
def projects(
    ctx: CrossgrainContext, services: ServiceContext = Depends(get_service_context)
) -> None:
    """Show project -> prerequisite project edges (read-only)."""
    view = services.graph.project_graph()
    nodes = list(view.nodes)
    edges = [{"project": node, "prerequisite": dep} for node, dep in view.edges]
    if ctx.json:
        ctx.output({"nodes": nodes, "edges": edges})
    else:
        lines = [
            node
            + (
                f" -> {', '.join(dep for source, dep in view.edges if source == node)}"
                if any(source == node for source, _ in view.edges)
                else ""
            )
            for node in nodes
        ]
        ctx.output(Text("\n".join(lines)))


@graph_app.cmd("tasks")
@checked
def tasks(
    ctx: CrossgrainContext, services: ServiceContext = Depends(get_service_context)
) -> None:
    """Show task -> prerequisite task edges (read-only)."""
    view = services.graph.task_graph()
    nodes = list(view.nodes)
    edges = [{"task": node, "prerequisite": dep} for node, dep in view.edges]
    if ctx.json:
        ctx.output({"nodes": nodes, "edges": edges})
    else:
        lines = [
            node
            + (
                f" -> {', '.join(dep for source, dep in view.edges if source == node)}"
                if any(source == node for source, _ in view.edges)
                else ""
            )
            for node in nodes
        ]
        ctx.output(Text("\n".join(lines)))
