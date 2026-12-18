"""Project-level conservative impact explanation."""

from __future__ import annotations

from narthex import Depends, Option

from ..services.impact import ImpactService
from ._app import CrossgrainContext, Text, app
from .common import checked, get_git_changes, get_impact_service


@app.cmd
@checked
def impact(
    ctx: CrossgrainContext,
    service: ImpactService = Depends(get_impact_service),
    base: str = Option(help="Git revision compared to working tree."),
    changes_reader=Depends(get_git_changes),
) -> None:
    """Explain affected projects, including project and task dependencies."""
    workspace = service.workspace
    changes = changes_reader(workspace.root, base)
    reasons = service.project_reasons(changes)
    projects = [
        {"project": name, "reasons": reasons[name]}
        for name in sorted(reasons)
        if reasons[name]
    ]
    if ctx.json:
        ctx.output({"base": base, "changes": changes, "projects": projects})
    elif not projects:
        ctx.output(Text("No projects affected."))
    else:
        lines = []
        for project in projects:
            lines.append(f"{project['project']}:")
            lines.extend(f"  - {reason}" for reason in project["reasons"])
        ctx.output(Text("\n".join(lines)))
