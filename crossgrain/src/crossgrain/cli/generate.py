"""Explicit generation of workspace-owned helper files."""

from __future__ import annotations

from narthex import Argument, CommandGroup, Depends, Option

from ..services.github_templates import GitHubTemplatesService
from ..services.script_utils import ScriptUtilsService
from ._app import CrossgrainContext, Text, app
from .common import checked, get_github_templates_service, get_script_utils_service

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


@generate_app.cmd("github-templates")
@checked
def generate_github_templates(
    ctx: CrossgrainContext,
    service: GitHubTemplatesService = Depends(get_github_templates_service),
    template: str | None = Option(
        None,
        help="Template name: bug-report, feature-request, config, or pull-request.",
    ),
    all: bool = Option(False, help="Generate all allowlisted GitHub templates."),
    force: bool = Option(False, help="Allow replacing existing files."),
) -> None:
    """Generate allowlisted GitHub contribution templates under .github/."""
    plan = service.plan(template=template, all_templates=all, force=force)
    lines = [
        plan.message,
        *(
            f"{name} template: {source} -> {destination}"
            for name, destination, source in plan.sources
        ),
    ]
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


@generate_app.cmd("github-template")
@checked
def github_template(
    ctx: CrossgrainContext,
    service: GitHubTemplatesService = Depends(get_github_templates_service),
    name: str = Argument(),
) -> None:
    """Print a built-in GitHub template for review/customization."""
    ctx.output(Text(service.builtin(name)))
