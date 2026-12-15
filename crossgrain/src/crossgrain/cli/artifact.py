"""Inspect declared artifacts without executing tasks."""

from __future__ import annotations

import json

import typer

from ..services.artifacts import ArtifactService
from ._app import app
from .common import checked, workspace

artifact_app = typer.Typer(
    no_args_is_help=True, help="Inspect declared task outputs; no freshness is implied."
)
app.add_typer(artifact_app, name="artifact")


@artifact_app.command("list")
@checked
def list_artifacts(
    selector: str | None = typer.Argument(
        None, help="Optional task selector; includes its prerequisites."
    ),
    as_json: bool = typer.Option(False, "--json"),
):
    """List declared outputs (read-only; existence does not imply freshness)."""
    ws = workspace()
    artifacts = [
        item.model_dump(mode="json") for item in ArtifactService(ws).list(selector)
    ]
    if as_json:
        typer.echo(json.dumps(artifacts, indent=2))
    else:
        for item in artifacts:
            typer.echo(
                f"{item['reference']}\t{item['path']}\t{item['role'] or '-'}\t{item['format'] or '-'}\t{'present' if item['exists'] else 'missing'}"
            )


@artifact_app.command("show")
@checked
def show_artifact(reference: str, as_json: bool = typer.Option(False, "--json")):
    """Show TASK:OUTPUT or PROJECT:TASK:OUTPUT (read-only)."""
    ws = workspace()
    data = ArtifactService(ws).show(reference).model_dump(mode="json")
    if as_json:
        typer.echo(json.dumps(data, indent=2))
    else:
        for key, value in data.items():
            typer.echo(f"{key}: {value if value is not None else '-'}")
