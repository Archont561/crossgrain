"""Narthex adapters for explicitly named release workflow operations."""

from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path
from typing import Callable

from narthex import AppContext, CommandGroup, Option

from crossgrain.repository._utils import release_ci as operations


def invoke_release_operation(
    ctx: AppContext,
    root: Path,
    operation: Callable[..., object],
    *args: object,
    **kwargs: object,
) -> str | None:
    """Capture Python output and retain intentional SystemExit messages."""
    output = io.StringIO()
    try:
        with redirect_stdout(output):
            operation(root, *args, **kwargs)
    except SystemExit as exc:
        text = output.getvalue()
        if text:
            ctx.output(text.rstrip("\n"))
        if isinstance(exc.code, str) and exc.code:
            ctx.console.print(exc.code)
            raise SystemExit(1) from exc
        raise
    text = output.getvalue().rstrip("\n")
    return text or None


def register_release_commands(group: CommandGroup, root: Path) -> None:
    """Register the named release operations on one Narthex command group."""

    @group.cmd("output-commit")
    def output_commit(ctx: AppContext) -> str | None:
        """Write the current commit SHA to the GitHub Actions output file."""
        return invoke_release_operation(ctx, root, operations.output_commit)

    @group.cmd("verify")
    def verify(ctx: AppContext) -> str | None:
        """Verify release metadata, tag identity, and built distributions."""
        return invoke_release_operation(ctx, root, operations.verify)

    @group.cmd("publish-github")
    def publish_github(ctx: AppContext) -> str | None:
        """Publish verified release artifacts to GitHub Releases."""
        return invoke_release_operation(ctx, root, operations.publish_github)

    @group.cmd("conda-build")
    def conda_build(ctx: AppContext) -> str | None:
        """Build and checksum the release Conda package."""
        return invoke_release_operation(ctx, root, operations.conda_build)

    @group.cmd("smoke")
    def smoke(ctx: AppContext) -> str | None:
        """Install the built wheel in a clean environment and smoke-test it."""
        return invoke_release_operation(ctx, root, operations.smoke)

    @group.cmd("publish-prefix")
    def publish_prefix(
        ctx: AppContext,
        release_tag: str | None = Option(
            None, env="CROSSGRAIN_RELEASE_TAG", help="Stable release tag."
        ),
        github_repository: str | None = Option(
            None, env="GITHUB_REPOSITORY", help="owner/repository name."
        ),
    ) -> str | None:
        """Upload the release Conda package to the configured Prefix channel."""
        return invoke_release_operation(
            ctx,
            root,
            operations.publish_prefix,
            release_tag=release_tag,
            github_repository=github_repository,
        )
