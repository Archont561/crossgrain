"""Release lifecycle command scaffolds: no tags, writes or publishing."""

from __future__ import annotations
import typer
from ._app import app
from .common import not_implemented

release_app = typer.Typer(
    no_args_is_help=True, help="[Scaffold] Release-unit lifecycle; not implemented."
)
app.add_typer(release_app, name="release")


@release_app.command("units")
def units():
    """[Scaffold] List configured release units; not implemented."""
    not_implemented("release units")


@release_app.command("plan")
def plan(
    unit: str | None = typer.Argument(None, help="Optional release unit."),
    base: str | None = typer.Option(None, "--base"),
):
    """[Scaffold] Produce a read-only release proposal; not implemented."""
    not_implemented("release plan")


@release_app.command("prepare")
def prepare(unit: str, dry_run: bool = typer.Option(False, "--dry-run")):
    """[Scaffold] Prepare a release via a designated backend; not implemented."""
    not_implemented("release prepare")


@release_app.command("publish")
def publish(unit: str, dry_run: bool = typer.Option(False, "--dry-run")):
    """[Scaffold] Publish an approved release; not implemented."""
    not_implemented("release publish")
