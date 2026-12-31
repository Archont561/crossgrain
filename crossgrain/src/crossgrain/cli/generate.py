"""Explicit generation of workspace-owned helper files."""

from __future__ import annotations

from narthex import CommandGroup, Depends, Option

from ..services.script_utils import ScriptUtilsService
from ._app import CrossgrainContext, Text, app
from .common import checked, get_script_utils_service

generate_app = CommandGroup(
    "generate", help="Generate explicit workspace helper files."
)
app.include(generate_app)


@generate_app.cmd("script-utils")
@checked
def generate_script_utils(
    ctx: CrossgrainContext,
    service: ScriptUtilsService = Depends(get_script_utils_service),
    dir: str = Option(help="Workspace-relative directory for generated helper files."),
    lang: str = Option(
        "all", help="Helper language to generate: all, python, or shell."
    ),
    force: bool = Option(False, help="Allow replacing existing files."),
) -> None:
    """Generate versioned Crossgrain task-script helper utilities."""
    plan = service.plan(directory=dir, lang=lang, force=force)
    lines = [plan.message, *(f"{kind} helper: {path}" for kind, path in plan.files)]
    if ctx.dry:
        lines.append("Dry run; no workspace files changed.")
        if plan.requires_force:
            lines.append("Requires --force to write: " + ", ".join(plan.requires_force))
        diff = plan.diff()
        if diff:
            lines.append(diff.rstrip("\n"))
    else:
        plan.apply()
        lines.append("Applied.")
    ctx.output(Text("\n".join(lines)))
