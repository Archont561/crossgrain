"""Read-only project and task graph views."""

from __future__ import annotations

import json

import typer

from ..services.graph import GraphService
from ._app import app
from .common import checked, workspace

graph_app = typer.Typer(
    no_args_is_help=True, help="Inspect project and task dependency graphs."
)
app.add_typer(graph_app, name="graph")


@graph_app.command("projects")
@checked
def projects(
    as_json: bool = typer.Option(
        False, "--json", help="Output nodes and edges as JSON."
    ),
):
    """Show project -> prerequisite project edges (read-only)."""
    ws = workspace()
    view = GraphService(ws).project_graph()
    nodes = list(view.nodes)
    edges = [{"project": n, "prerequisite": d} for n, d in view.edges]
    if as_json:
        typer.echo(json.dumps({"nodes": nodes, "edges": edges}, indent=2))
    else:
        for n in nodes:
            deps = [d for source, d in view.edges if source == n]
            typer.echo(n + (f" -> {', '.join(deps)}" if deps else ""))


@graph_app.command("tasks")
@checked
def tasks(
    as_json: bool = typer.Option(
        False, "--json", help="Output nodes and edges as JSON."
    ),
):
    """Show task -> prerequisite task edges (read-only)."""
    ws = workspace()
    view = GraphService(ws).task_graph()
    nodes = list(view.nodes)
    edges = [{"task": n, "prerequisite": d} for n, d in view.edges]
    if as_json:
        typer.echo(json.dumps({"nodes": nodes, "edges": edges}, indent=2))
    else:
        for n in nodes:
            deps = [d for source, d in view.edges if source == n]
            typer.echo(n + (f" -> {', '.join(deps)}" if deps else ""))
