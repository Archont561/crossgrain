from __future__ import annotations

import typer

from ..services.reports import ReportService
from ._app import app
from .common import checked, workspace


@app.command()
@checked
def report(
    selector: str,
    role: str = typer.Option(..., "--role", help="coverage, diagnostics, or tests"),
):
    """Summarize declared artifacts that exist on disk; does not run tasks."""
    result = ReportService(workspace()).summarize(selector, role)
    for item in result.items:
        typer.echo(item.message)
    typer.echo(
        "Note: files are read as-is; freshness and cross-file merging are not verified."
    )
    if result.has_errors:
        raise typer.Exit(1)
