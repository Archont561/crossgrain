"""Commands for explicitly installing and removing native Git hooks."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from narthex import CommandGroup, Option, UsageError

from ..errors import CrossgrainError
from ..services.git_hooks import (
    inspect_hooks,
    install_hooks,
    plan_install_hooks,
    plan_uninstall_hooks,
    uninstall_hooks,
)
from ._app import CrossgrainContext, Text, app

hooks_app = CommandGroup("hooks", help="Inspect and manage native Git hooks.")


def _show(ctx: CrossgrainContext, statuses) -> None:
    for status in statuses:
        suffix = f" — {status.reason}" if status.reason else ""
        ctx.output(Text(f"{status.hook}: {status.state} ({status.path}){suffix}"))


@hooks_app.cmd("status")
def status(ctx: CrossgrainContext) -> None:
    """Inspect the four modeled hook files without changing them."""
    try:
        hooks_dir, statuses, shared = inspect_hooks(Path.cwd())
    except CrossgrainError as exc:
        raise UsageError(str(exc)) from exc
    ctx.output(Text(f"Effective hooks directory: {hooks_dir}"))
    if shared:
        ctx.output(
            Text("Warning: this hooks directory may be shared by linked worktrees.")
        )
    _show(ctx, statuses)


@hooks_app.cmd("install")
def install(
    ctx: CrossgrainContext,
    replace: Annotated[
        bool, Option(help="Explicitly back up and replace reviewed foreign hooks.")
    ] = False,
    shared: Annotated[
        bool, Option(help="Permit modifying a hooks directory shared with worktrees.")
    ] = False,
) -> None:
    """Install all four dispatchers, refusing foreign hooks by default."""
    try:
        if ctx.dry:
            statuses = plan_install_hooks(
                Path.cwd(), replace_foreign=replace, shared=shared
            )
        else:
            statuses = install_hooks(Path.cwd(), replace_foreign=replace, shared=shared)
    except CrossgrainError as exc:
        raise UsageError(str(exc)) from exc
    _show(ctx, statuses)
    if ctx.dry:
        ctx.output(Text("Dry run: no Git hook files were changed."))
    else:
        ctx.output(Text("Crossgrain Git hooks installed."))


@hooks_app.cmd("uninstall")
def uninstall(
    ctx: CrossgrainContext,
    shared: Annotated[
        bool, Option(help="Permit modifying a hooks directory shared with worktrees.")
    ] = False,
) -> None:
    """Restore saved hooks or remove unchanged Crossgrain dispatchers."""
    try:
        if ctx.dry:
            statuses = plan_uninstall_hooks(Path.cwd(), shared=shared)
        else:
            statuses = uninstall_hooks(Path.cwd(), shared=shared)
    except CrossgrainError as exc:
        raise UsageError(str(exc)) from exc
    _show(ctx, statuses)
    if ctx.dry:
        ctx.output(Text("Dry run: no Git hook files were changed."))
    else:
        ctx.output(Text("Crossgrain Git hooks uninstalled."))


app.include(hooks_app)
