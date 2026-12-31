"""Named aliases for explicitly configured root check tasks."""

from __future__ import annotations

from narthex import CommandGroup, Depends, Option

from ..plugins import registered_workflow_actions
from ..services.checks import CheckService
from ._app import CrossgrainContext, Text, app
from .common import checked, get_check_service

check_app = CommandGroup(
    "check", help="Run explicitly configured workspace check tasks."
)
app.include(check_app)


def _run(
    ctx: CrossgrainContext, service: CheckService, kind: str, base: str | None = None
) -> None:
    if not service.run(
        kind,
        base=base,
        emit=lambda line: ctx.output(Text(line)),
        actions=registered_workflow_actions(app),
    ):
        raise SystemExit(1)


@check_app.cmd("")
@checked
def check_default(
    ctx: CrossgrainContext, service: CheckService = Depends(get_check_service)
) -> None:
    """Run the configured root check task."""
    _run(ctx, service, "all")


@check_app.cmd("boundaries")
@checked
def boundaries(
    ctx: CrossgrainContext, service: CheckService = Depends(get_check_service)
) -> None:
    """Run the configured boundary checker task."""
    _run(ctx, service, "boundaries")


@check_app.cmd("commits")
@checked
def commits(
    ctx: CrossgrainContext,
    service: CheckService = Depends(get_check_service),
    base: str | None = Option(
        None, help="Passed to the check task as CROSSGRAIN_CHECK_BASE."
    ),
) -> None:
    """Run the configured commit checker task."""
    _run(ctx, service, "commits", base)
