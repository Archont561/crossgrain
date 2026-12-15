"""Checks are named aliases for explicitly configured root tasks."""

from __future__ import annotations

import typer

from ..services.checks import CheckService
from ._app import app
from .common import checked, workspace

check_app = typer.Typer(
    invoke_without_command=True, help="Run explicitly configured workspace check tasks."
)
app.add_typer(check_app, name="check")


def _run(kind: str, base: str | None = None):
    if not CheckService(workspace()).run(kind, base=base, emit=typer.echo):
        raise typer.Exit(1)


@check_app.callback()
@checked
def check_default(ctx: typer.Context):
    """Run the configured root check task."""
    if ctx.invoked_subcommand is None:
        _run("all")


@check_app.command("boundaries")
@checked
def boundaries():
    """Run the configured boundary checker task."""
    _run("boundaries")


@check_app.command("commits")
@checked
def commits(
    base: str | None = typer.Option(
        None, "--base", help="Passed to the check task as CROSSGRAIN_CHECK_BASE."
    ),
):
    """Run the configured commit checker task."""
    _run("commits", base)
