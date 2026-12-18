"""Narthex application for repository automation commands."""

from __future__ import annotations

import subprocess
from pathlib import Path

from crossgrain.task_context import TaskContext
from narthex import App, AppContext, CommandGroup, Depends, Option
from pydantic import ValidationError

from crossgrain_tools._utils.environment import CIEnvironment, ReleaseNotesEnvironment
from crossgrain_tools._utils.release_notes import (
    generate_changelog,
    validate_changelog_output,
    validate_distributions,
    validate_release_ref,
)

from .commands.changes import lint_changed
from .commands.isolation import restore_profiles
from .commands.linting import check_links, lint_jinja, lint_repo, prose
from .commands.release_ci import register_release_commands
from .commands.staged import lint_staged
from .commands.validation import CheckResult, backlog_config, json_schemas, tox_config

ROOT = Path(__file__).resolve().parents[3]
app = App(
    "tools",
    help="Repository automation commands orchestrated by Crossgrain.",
    mcp=False,
)
release_ci = CommandGroup(
    "release-ci",
    help="GitHub Actions release operations; publishing is explicitly invoked.",
    mcp=False,
)
register_release_commands(release_ci, ROOT)
app.include(release_ci)


def task_context() -> TaskContext:
    """Read only Crossgrain's declared artifact context for artifact consumers."""
    return TaskContext.from_env()


def ci_environment() -> CIEnvironment:
    """Load the small, typed GitHub event/output inputs for changed-file lint."""
    return CIEnvironment()


def release_settings() -> ReleaseNotesEnvironment:
    """Read the release workflow's narrowly scoped, typed environment inputs."""
    try:
        return ReleaseNotesEnvironment()
    except ValidationError as exc:
        # Pydantic errors may include supplied values; do not echo those values.
        errors = exc.errors()
        if any(error.get("loc") == ("CROSSGRAIN_REHEARSAL",) for error in errors):
            raise SystemExit("CROSSGRAIN_REHEARSAL must be true or false") from exc
        raise SystemExit("invalid release environment") from exc


@app.cmd("restore-isolock-profiles")
def restore_isolock_profiles(
    mode: str = Option(
        "remote",
        help="Use remote Git transport or the local cache: remote or offline.",
    ),
) -> None:
    """Restore the default, docs, release, Gherkin, and Jinja Pixi profiles."""
    restore_profiles(ROOT, mode)


@app.cmd("release-notes")
def release_notes(
    context: TaskContext = Depends(task_context),
) -> str:
    """Validate release inputs and generate the declared changelog artifact."""
    settings = release_settings()
    head = validate_release_ref(ROOT, settings)
    validate_distributions(ROOT, context)
    output = validate_changelog_output(ROOT, context)
    generate_changelog(ROOT, output)
    return f"Generated release notes for {head} (rehearsal={settings.rehearsal})"


@app.cmd("check-pixi-lock")
def check_pixi_lock(
    ctx: AppContext,
    pixi_exe: str | None = Option(
        None, env="PIXI_EXE", help="Pixi executable supplied by the Pixi runtime."
    ),
) -> None:
    """Check Pixi's lock consistency using its injected executable path."""
    if not pixi_exe:
        ctx.console.print("Run this check through Pixi so PIXI_EXE is available.")
        raise SystemExit(1)
    result = subprocess.run([pixi_exe, "lock", "--check"], cwd=ROOT, check=False)
    if result.returncode:
        raise SystemExit(result.returncode)


def _emit_check(ctx: AppContext, result: CheckResult) -> str | None:
    """Preserve a check's text channels and nonzero status through Narthex."""
    if result.code:
        if result.stdout:
            ctx.output(result.stdout.rstrip("\n"))
        if result.stderr:
            ctx.console.print(result.stderr, end="")
        raise SystemExit(result.code)
    return result.stdout.rstrip("\n") or None


@app.cmd("backlog-config-check")
def check_backlog_config(ctx: AppContext) -> str | None:
    """Validate backlog/config.yml and its JSON Schema."""
    return _emit_check(ctx, backlog_config())


@app.cmd("tox-config-check")
def check_tox_config(ctx: AppContext) -> str | None:
    """Validate tox.ini against the repository's focused JSON Schema."""
    return _emit_check(ctx, tox_config())


@app.cmd("lint-repo")
def check_lint_repo(ctx: AppContext) -> str | None:
    """Run the repository's complete lint command set."""
    return _emit_check(ctx, lint_repo())


@app.cmd("lint-changed")
def check_changed_files(
    ctx: AppContext,
    environment: CIEnvironment = Depends(ci_environment),
) -> str | None:
    """Lint CI-changed files and classify successful docs-only changes."""
    return _emit_check(ctx, lint_changed(environment))


@app.cmd("lint-staged")
def check_staged_files(ctx: AppContext) -> str | None:
    """Lint the staged Git index without changing working files."""
    return _emit_check(ctx, lint_staged())


@app.cmd("check-links")
def check_documentation_links(ctx: AppContext) -> str | None:
    """Check maintained Markdown links, including external URLs."""
    return _emit_check(ctx, check_links())


@app.cmd("prose")
def lint_prose(ctx: AppContext) -> str | None:
    """Show prose advice and fail on Vale error-level alerts."""
    return _emit_check(ctx, prose(ctx.cwd))


@app.cmd("lint-jinja")
def check_jinja(ctx: AppContext) -> str | None:
    """Run djLint against repository Jinja templates."""
    return _emit_check(ctx, lint_jinja())


@app.cmd("json-schema-check")
def check_json_schemas(
    ctx: AppContext,
    schema_dir: Path = Option(
        ROOT / ".alint/schemas",
        help="Directory containing *.schema.json files.",
    ),
) -> str | None:
    """Meta-validate JSON Schema definitions in a directory."""
    return _emit_check(ctx, json_schemas(schema_dir))


def main() -> None:
    """Run the repository tools app as a console command."""
    app.run()


if __name__ == "__main__":
    main()
