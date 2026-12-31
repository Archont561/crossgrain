"""Built-in GitHub contribution-template commands."""

from __future__ import annotations

from narthex import Argument, CommandGroup, Depends, Option

from ..services.github_templates import GitHubTemplatesPlan, GitHubTemplatesService
from ..services.workspace import Workspace
from ._app import CrossgrainContext, Text, app
from .common import checked, get_workspace
from .generate import generate_app


def get_github_templates_service(
    workspace: Workspace = Depends(get_workspace),
) -> GitHubTemplatesService:
    """Compose the GitHub template service from the active workspace."""
    return GitHubTemplatesService(workspace)


def _apply_or_preview(ctx: CrossgrainContext, plan: GitHubTemplatesPlan) -> Text:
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
    return Text("\n".join(lines))


github_app = CommandGroup(
    "github", help="Generate and inspect GitHub contribution templates."
)
app.include(github_app)


def _register_templates(group: CommandGroup, name: str) -> None:
    @group.cmd(name)
    @checked
    def templates(
        ctx: CrossgrainContext,
        service: GitHubTemplatesService = Depends(get_github_templates_service),
        template: str | None = Option(
            None,
            help="Template name: bug-report, feature-request, config, or pull-request.",
        ),
        all: bool = Option(False, help="Generate all allowlisted GitHub templates."),
        force: bool = Option(False, help="Allow replacing existing files."),
    ) -> Text:
        """Plan and generate GitHub contribution templates explicitly."""
        plan = service.plan(template=template, all_templates=all, force=force)
        return _apply_or_preview(ctx, plan)


def _register_template(group: CommandGroup, name: str) -> None:
    @group.cmd(name)
    @checked
    def template(
        ctx: CrossgrainContext,
        template_name: str = Argument(help="Allowlisted built-in template name."),
        service: GitHubTemplatesService = Depends(get_github_templates_service),
    ) -> Text:
        """Print one built-in GitHub template for review."""
        return Text(service.builtin(template_name))


def _register_commands() -> None:
    _register_templates(github_app, "templates")
    _register_template(github_app, "template")
    _register_templates(generate_app, "github-templates")
    _register_template(generate_app, "github-template")


_register_commands()
