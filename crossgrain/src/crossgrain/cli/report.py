"""Summarize declared artifacts that exist on disk."""

from __future__ import annotations

from narthex import Argument, Depends, Option

from ..services.reports import ReportService
from ._app import CrossgrainContext, Text, app
from .common import checked, get_report_service


@app.cmd
@checked
def report(
    ctx: CrossgrainContext,
    service: ReportService = Depends(get_report_service),
    selector: str = Argument(),
    role: str = Option(help="coverage, diagnostics, or tests"),
) -> None:
    """Summarize declared artifacts that exist on disk; does not run tasks."""
    result = service.summarize(selector, role)
    ctx.output(
        Text(
            "\n".join(
                [
                    *(item.message for item in result.items),
                    "Note: files are read as-is; freshness and cross-file merging are not verified.",
                ]
            )
        )
    )
    if result.has_errors:
        raise SystemExit(1)
