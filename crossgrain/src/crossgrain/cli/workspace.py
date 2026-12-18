"""Workspace inspection and initialization commands."""

from __future__ import annotations

from pathlib import Path

from narthex import Argument, Depends, Option

from ..services.documentation import DocumentationService
from ..services.workspace import Workspace
from ._app import CrossgrainContext, Text, app
from .common import (
    checked,
    get_builtin_documentation_renderer,
    get_documentation_service,
    get_workspace,
    get_workspace_initializer,
)


@app.cmd
@checked
def validate(ctx: CrossgrainContext, ws: Workspace = Depends(get_workspace)) -> None:
    """Validate workspace projects, graph, paths and task declarations."""
    ws.effective_settings()
    ctx.output(Text(f"Valid: {len(ws.projects)} projects, {len(ws.tasks)} tasks"))


@app.cmd
@checked
def ontology(ctx: CrossgrainContext, ws: Workspace = Depends(get_workspace)) -> None:
    """Print the validated workspace ontology and resolved edges as JSON."""
    ontology = ws.ontology()
    if ctx.json:
        ctx.output(ontology.model_dump(mode="json", exclude_none=True))
    else:
        ctx.output(Text(ontology.model_dump_json(indent=2, exclude_none=True)))


@app.cmd
@checked
def settings(ctx: CrossgrainContext, ws: Workspace = Depends(get_workspace)) -> None:
    """Print effective workspace and environment settings as JSON."""
    value = ws.effective_settings()
    if ctx.json:
        ctx.output(value.model_dump(mode="json"))
    else:
        ctx.output(Text(value.model_dump_json(indent=2)))


@app.cmd
def init(
    ctx: CrossgrainContext,
    initializer=Depends(get_workspace_initializer),
    path: list[Path] = Argument(),
) -> None:
    """Create a minimal workspace manifest without overwriting files."""
    if len(path) > 1:
        raise ValueError("init takes at most one path")
    target = path[0] if path else Path(".")
    # Narthex's root dry-run flag must never create a manifest.
    if ctx.dry:
        ctx.output(Text(f"Would create {target / 'crossgrain.toml'}"))
        return
    ctx.output(Text(f"Created {initializer(target)}"))


@app.cmd("workspace-docs")
@checked
def workspace_docs(
    ctx: CrossgrainContext,
    service: DocumentationService = Depends(get_documentation_service),
    document: str = Option(
        "all",
        help="all (readme and agents), readme, agents, contributing, license, security, or code-of-conduct.",
    ),
    readme_template: str | None = Option(
        None, help="Workspace-relative template path or builtin."
    ),
    agents_template: str | None = Option(
        None, help="Workspace-relative template path or builtin."
    ),
    template: str | None = Option(
        None, help="Template for one additional workspace document."
    ),
    force: bool = Option(False, help="Allow replacing existing files."),
) -> None:
    """Generate workspace-root documentation from templates."""
    plan = service.plan(
        None,
        document=document,
        force=force,
        readme_template=readme_template,
        agents_template=agents_template,
        template=template,
    )
    lines = [
        plan.message,
        *(f"{kind} template: {source}" for kind, source in plan.sources),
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


@app.cmd("workspace-template")
@checked
def workspace_template(
    ctx: CrossgrainContext,
    render_builtin=Depends(get_builtin_documentation_renderer),
    document: str = Argument(),
) -> None:
    """Print a built-in workspace Jinja2 template (readme or agents)."""
    ctx.output(Text(render_builtin(document, scope="workspace")))
