"""Repository lint command operations for the Narthex tools app."""

from __future__ import annotations

import io
import os
import subprocess
from contextlib import redirect_stdout
from pathlib import Path

from crossgrain_tools._utils import link_command, markdown_files, run_checks
from crossgrain_tools._utils.lint import ShellDiscoveryError, repository_lint_commands

from .validation import CheckResult

ROOT = Path(__file__).resolve().parents[4]
SKIP_DIRS = {
    ".git",
    ".tools",
    ".pixi",
    ".venv",
    ".tox",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    "target",
}


def lint_repo() -> CheckResult:
    """Run the complete repository lint command set."""
    try:
        checks = repository_lint_commands(ROOT)
    except ShellDiscoveryError as error:
        return CheckResult(2, stderr=f"Could not discover shell scripts: {error}\n")
    output = io.StringIO()
    with redirect_stdout(output):
        code = run_checks(checks, cwd=ROOT, verbose=False)
    return CheckResult(code, stdout=output.getvalue())


def check_links() -> CheckResult:
    """Check maintained Markdown links, including external URLs."""
    markdown = markdown_files(ROOT)
    if not markdown:
        return CheckResult(0)
    output = io.StringIO()
    with redirect_stdout(output):
        code = run_checks(
            [link_command(markdown, root=ROOT, offline=False)],
            cwd=ROOT,
            verbose=True,
        )
    return CheckResult(code, stdout=output.getvalue())


def prose(start: Path) -> CheckResult:
    """Show Vale guidance and gate on errors in the invoking workspace."""
    root = next(
        (
            candidate
            for candidate in (start.resolve(), *start.resolve().parents)
            if (candidate / ".vale.ini").is_file()
        ),
        None,
    )
    if root is None:
        return CheckResult(2, stderr=f"Could not find .vale.ini above {start}.\n")
    targets = ["docs/README.md", "docs/src/content"]
    output = io.StringIO()
    with redirect_stdout(output):
        code = run_checks(
            [
                ["vale", "--no-exit", *targets],
                ["vale", "--minAlertLevel=error", *targets],
            ],
            cwd=root,
            verbose=True,
        )
    return CheckResult(code, stdout=output.getvalue())


def find_templates() -> list[Path]:
    """Return Jinja templates, excluding generated and tool-managed directories."""
    templates: list[Path] = []
    for directory, child_dirs, filenames in os.walk(ROOT):
        child_dirs[:] = sorted(name for name in child_dirs if name not in SKIP_DIRS)
        templates.extend(
            Path(directory, filename)
            for filename in filenames
            if filename.endswith(".j2")
        )
    return sorted(templates)


def lint_jinja() -> CheckResult:
    """Run djLint against all maintained Jinja templates."""
    templates = find_templates()
    if not templates:
        return CheckResult(2, stdout="No .j2 Jinja templates found.\n")
    command = [
        "djlint",
        "--profile=jinja",
        *[path.relative_to(ROOT).as_posix() for path in templates],
    ]
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as error:
        return CheckResult(127, stderr=f"Could not run djlint: {error}\n")
    return CheckResult(result.returncode, result.stdout, result.stderr)
