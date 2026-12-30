"""Pluggy hooks for the optional GitHub contribution-template capability."""

from __future__ import annotations

from functools import wraps
from typing import Any

from crossgrain.api import (
    CrossgrainError,
    PluginCommandGroup,
    PluginContext,
    PluginInfo,
    hookimpl,
)
from narthex import AppContext, Argument, CommandGroup, NarthexError, Option

from .service import GitHubTemplatesService

PLUGIN_ID = "github"


def _checked(function):
    """Render Crossgrain domain failures through Narthex's public error type."""

    @wraps(function)
    def invoke(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except CrossgrainError as exc:
            raise NarthexError(str(exc)) from exc

    return invoke


def _apply_or_preview(ctx: AppContext[Any], plan) -> str:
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
    return "\n".join(lines)


def _templates_group(context: PluginContext, *, name: str, command_name: str):
    group = CommandGroup(
        name, help="Generate allowlisted GitHub contribution templates."
    )

    @_checked
    def templates(
        ctx: AppContext[Any],
        *,
        template: str | None = Option(
            None,
            help="Template name: bug-report, feature-request, config, or pull-request.",
        ),
        all: bool = Option(False, help="Generate all allowlisted GitHub templates."),
        force: bool = Option(False, help="Allow replacing existing files."),
    ) -> str:
        service = GitHubTemplatesService(context.workspace)
        plan = service.plan(template=template, all_templates=all, force=force)
        return _apply_or_preview(ctx, plan)

    group.cmd(command_name)(templates)
    return group


def _template_group(context: PluginContext, *, name: str, command_name: str):
    group = CommandGroup(name, help="Print a built-in GitHub template for review.")

    @_checked
    def template(ctx: AppContext[Any], name: str = Argument()) -> str:
        return GitHubTemplatesService(context.workspace).builtin(name)

    group.cmd(command_name)(template)
    return group


@hookimpl
def crossgrain_plugin_info() -> PluginInfo:
    return PluginInfo(plugin_id=PLUGIN_ID, api_major=1)


@hookimpl
def crossgrain_cli_commands(context: PluginContext) -> list[PluginCommandGroup]:
    if context.plugin_id != PLUGIN_ID:
        raise CrossgrainError("GitHub plugin received a mismatched PluginContext")
    root = CommandGroup(PLUGIN_ID, help="GitHub contribution-template capabilities.")
    root.include(_templates_group(context, name="templates", command_name=""))
    root.include(_template_group(context, name="template", command_name=""))
    return [
        PluginCommandGroup(root),
        PluginCommandGroup(
            _templates_group(context, name="github-templates", command_name=""),
            parent=("generate",),
            compatibility_alias=True,
        ),
        PluginCommandGroup(
            _template_group(context, name="github-template", command_name=""),
            parent=("generate",),
            compatibility_alias=True,
        ),
    ]
