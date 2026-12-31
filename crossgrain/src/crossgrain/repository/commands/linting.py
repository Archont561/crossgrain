"""Repository lint operations exposed by the Crossgrain CLI."""

from __future__ import annotations

import io
import os
import subprocess
from contextlib import redirect_stdout
from pathlib import Path

from crossgrain.repository._utils import link_command, markdown_files, run_checks
from crossgrain.repository._utils.lint import (
    ShellDiscoveryError,
    repository_lint_commands,
)

from .validation import CheckResult

ROOT = Path(__file__).resolve().parents[5]
SKIP_DIRS = {
    ".git",
    ".tools",
    ".pixi",
    ".isolock",
    ".venv",
    ".tox",
    ".ruff_cache",
    ".rumdl_cache",
    ".hypothesis",
    ".pytest_cache",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    "target",
    "coverage",
    "release-artifacts",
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
