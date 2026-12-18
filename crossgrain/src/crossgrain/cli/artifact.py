"""Inspect declared artifacts without executing tasks."""

from __future__ import annotations

from narthex import Argument, CommandGroup, Depends

from ..services.artifacts import ArtifactService
from ._app import CrossgrainContext, Text, app
from .common import checked, get_artifact_service

artifact_app = CommandGroup(
    "artifact", help="Inspect declared task outputs; no freshness is implied."
)
app.include(artifact_app)


@artifact_app.cmd("list")
@checked
def list_artifacts(
    ctx: CrossgrainContext,
    service: ArtifactService = Depends(get_artifact_service),
    selector: list[str] = Argument(
        help="Optional task selector; includes its prerequisites."
    ),
) -> None:
    """List declared outputs (read-only; existence does not imply freshness)."""
    if len(selector) > 1:
        raise ValueError("artifact list takes at most one selector")
    artifacts = [
        item.model_dump(mode="json")
        for item in service.list(selector[0] if selector else None)
    ]
    if ctx.json:
        ctx.output(artifacts, shape=list[dict])
    else:
        lines = [
            f"{item['reference']}\t{item['path']}\t{item['role'] or '-'}\t{item['format'] or '-'}\t{'present' if item['exists'] else 'missing'}"
            for item in artifacts
        ]
        ctx.output(Text("\n".join(lines)))


@artifact_app.cmd("show")
@checked
def show_artifact(
    ctx: CrossgrainContext,
    service: ArtifactService = Depends(get_artifact_service),
    reference: str = Argument(),
) -> None:
    """Show TASK:OUTPUT or PROJECT:TASK:OUTPUT (read-only)."""
    data = service.show(reference).model_dump(mode="json")
    if ctx.json:
        ctx.output(data)
    else:
        ctx.output(
            Text(
                "\n".join(
                    f"{key}: {value if value is not None else '-'}"
                    for key, value in data.items()
                )
            )
        )
