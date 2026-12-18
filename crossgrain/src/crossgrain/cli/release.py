"""Release groups, version bumps, and manifest stamping."""

from __future__ import annotations

from narthex import Argument, CommandGroup, Depends, Option

from ..services.release import ReleaseService
from ._app import CrossgrainContext, Text, app
from .common import checked, get_release_service, not_implemented

release_app = CommandGroup("release", help="Release groups and version management.")
app.include(release_app)


@release_app.cmd("units")
@checked
def units(
    ctx: CrossgrainContext, service: ReleaseService = Depends(get_release_service)
) -> None:
    """List configured release units/groups."""
    items = service.units()
    if ctx.json:
        ctx.output(
            [u.model_dump(mode="json", exclude_none=True) for u in items],
            shape=list[dict],
        )
    elif not items:
        ctx.output(Text("No release units configured."))
    else:
        ctx.output(
            Text(
                "\n".join(
                    f"{u.name}\t{u.strategy}\t{u.version or '-'}\t{','.join(u.projects) if u.projects else '-'}"
                    for u in items
                )
            )
        )


@release_app.cmd("status")
@checked
def status(
    ctx: CrossgrainContext,
    service: ReleaseService = Depends(get_release_service),
    name: list[str] = Argument(help="Optional release unit name; omit for all."),
) -> None:
    """Show release-unit versions and manifest sync status."""
    if len(name) > 1:
        raise ValueError("status takes at most one release unit")
    items = service.status(name[0] if name else None)
    data = [
        {
            "name": item.name,
            "strategy": item.strategy,
            "version": item.version,
            "projects": item.projects,
            "in_sync": item.in_sync,
            "manifests": [
                {"path": m.path, "kind": m.kind, "version": m.version, "error": m.error}
                for m in item.manifests
            ],
        }
        for item in items
    ]
    if ctx.json:
        ctx.output(data, shape=list[dict])
    elif not items:
        ctx.output(Text("No release units configured."))
    else:
        lines = []
        for item in items:
            lines.append(
                f"{item.name}\t{item.strategy}\t{item.version or '-'}\t{'ok' if item.in_sync else 'drift'}"
            )
            for manifest in item.manifests:
                version = manifest.error or manifest.version or "-"
                marker = (
                    "=" if item.version and manifest.version == item.version else "!"
                )
                lines.append(f"  {marker} {manifest.path}\t{manifest.kind}\t{version}")
        ctx.output(Text("\n".join(lines)))


@release_app.cmd("bump")
@checked
def bump(
    ctx: CrossgrainContext,
    service: ReleaseService = Depends(get_release_service),
    name: str = Argument(help="Release unit name."),
    part: str = Argument(help="Version part: major, minor, or patch."),
) -> None:
    """Bump a release unit version and stamp its manifests."""
    if ctx.dry:
        ctx.output(Text(f"Would bump {name} ({part})"))
        return
    _unit, version, changes = service.bump(name, part)
    lines = [f"{name} -> {version}"]
    if changes:
        lines.extend(
            f"  {change.path}\t{change.old or '-'} -> {change.new}"
            for change in changes
        )
    else:
        lines.append("No manifest changes needed.")
    ctx.output(Text("\n".join(lines)))


@release_app.cmd("stamp")
@checked
def stamp(
    ctx: CrossgrainContext,
    service: ReleaseService = Depends(get_release_service),
    name: list[str] = Argument(help="Optional release unit name; omit for all."),
) -> None:
    """Stamp manifests to match the configured release-unit version."""
    if len(name) > 1:
        raise ValueError("stamp takes at most one release unit")
    if ctx.dry:
        ctx.output(Text("Would stamp release manifests"))
        return
    changes = service.stamp(name[0] if name else None)
    ctx.output(
        Text("All manifests already in sync.")
        if not changes
        else Text("\n".join(f"  {c.path}\t{c.old or '-'} -> {c.new}" for c in changes))
    )


@release_app.cmd("check")
@checked
def check(
    ctx: CrossgrainContext,
    service: ReleaseService = Depends(get_release_service),
    name: list[str] = Argument(help="Optional release unit name; omit for all."),
) -> None:
    """Fail if any manifest version does not match its release unit."""
    if len(name) > 1:
        raise ValueError("check takes at most one release unit")
    statuses = service.check(name[0] if name else None)
    data = [
        {"name": item.name, "state": "ok" if item.in_sync else "drift"}
        for item in statuses
    ]
    ctx.output(data, shape=list[dict])
    if any(not item.in_sync for item in statuses):
        raise SystemExit(1)


@release_app.cmd("plan")
def plan(
    unit: list[str] = Argument(help="Optional release unit."),
    base: str | None = Option(None),
) -> None:
    """[Scaffold] Produce a read-only release proposal; not implemented."""
    if len(unit) > 1:
        raise ValueError("plan takes at most one release unit")
    not_implemented("release plan")


@release_app.cmd("prepare")
def prepare(unit: str = Argument()) -> None:
    """[Scaffold] Prepare a release via a designated backend; not implemented."""
    not_implemented("release prepare")


@release_app.cmd("publish")
def publish(unit: str = Argument()) -> None:
    """[Scaffold] Publish an approved release; not implemented."""
    not_implemented("release publish")
