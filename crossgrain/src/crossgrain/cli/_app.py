"""Shared root Typer application; command modules register against this app."""

import typer

app = typer.Typer(
    no_args_is_help=True,
    help="Crossgrain: an experimental, independent workspace task runner.",
)
