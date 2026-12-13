"""Release groups: versions, bumps, and manifest stamping."""

from __future__ import annotations

import json

import typer

from ..services.release import ReleaseService
from ._app import app
from .common import checked, not_implemented, workspace

release_app = typer.Typer(
    no_args_is_help=True, help="Release groups and version management."
)
app.add_typer(release_app, name="release")


@release_app.command("units")
@checked
def units(as_json: bool = typer.Option(False, "--json", help="Output JSON.")):
    """List configured release units/groups."""
    ws = workspace()
    items = ReleaseService(ws).units()
    if as_json:
        typer.echo(
            json.dumps(
                [u.model_dump(mode="json", exclude_none=True) for u in items], indent=2
            )
        )
        return
    if not items:
        typer.echo("No release units configured.")
        return
    for unit in items:
        version = unit.version or "-"
        projects = ",".join(unit.projects) if unit.projects else "-"
        typer.echo(f"{unit.name}\t{unit.strategy}\t{version}\t{projects}")


@release_app.command("status")
@checked
def status(
    name: str | None = typer.Argument(None, help="Release unit name; omit for all."),
    as_json: bool = typer.Option(False, "--json", help="Output JSON."),
):
    """Show release-unit versions and manifest sync status."""
    ws = workspace()
    statuses = ReleaseService(ws).status(name)
    if as_json:
        payload = []
        for item in statuses:
            payload.append(
                {
                    "name": item.name,
                    "strategy": item.strategy,
                    "version": item.version,
                    "projects": item.projects,
                    "in_sync": item.in_sync,
                    "manifests": [
                        {
                            "path": m.path,
                            "kind": m.kind,
                            "version": m.version,
                            "error": m.error,
                        }
                        for m in item.manifests
                    ],
                }
            )
        typer.echo(json.dumps(payload, indent=2))
        return
    if not statuses:
        typer.echo("No release units configured.")
        return
    for item in statuses:
        state = "ok" if item.in_sync else "drift"
        typer.echo(f"{item.name}\t{item.strategy}\t{item.version or '-'}\t{state}")
        for manifest in item.manifests:
            version = manifest.error or manifest.version or "-"
            marker = "=" if item.version and manifest.version == item.version else "!"
            typer.echo(f"  {marker} {manifest.path}\t{manifest.kind}\t{version}")


@release_app.command("bump")
@checked
def bump(
    name: str = typer.Argument(..., help="Release unit name."),
    part: str = typer.Argument(..., help="Version part: major, minor, or patch."),
):
    """Bump a release unit version and stamp its manifests."""
    ws = workspace()
    _unit, new_version, changes = ReleaseService(ws).bump(name, part)
    typer.echo(f"{name} -> {new_version}")
    if not changes:
        typer.echo("No manifest changes needed.")
        return
    for change in changes:
        old = change.old or "-"
        typer.echo(f"  {change.path}\t{old} -> {change.new}")


@release_app.command("stamp")
@checked
def stamp(
    name: str | None = typer.Argument(None, help="Release unit name; omit for all."),
):
    """Stamp manifests to match the configured release-unit version."""
    ws = workspace()
    changes = ReleaseService(ws).stamp(name)
    if not changes:
        typer.echo("All manifests already in sync.")
        return
    for change in changes:
        old = change.old or "-"
        typer.echo(f"  {change.path}\t{old} -> {change.new}")


@release_app.command("check")
@checked
def check(
    name: str | None = typer.Argument(None, help="Release unit name; omit for all."),
):
    """Fail if any manifest version does not match its release unit."""
    ws = workspace()
    statuses = ReleaseService(ws).check(name)
    drift = [s for s in statuses if not s.in_sync]
    if not statuses:
        typer.echo("No release units configured.")
        return
    for item in statuses:
        state = "ok" if item.in_sync else "drift"
        typer.echo(f"{item.name}\t{state}")
    if drift:
        raise typer.Exit(code=1)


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
