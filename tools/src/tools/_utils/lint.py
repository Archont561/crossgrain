"""Shared utilities for repository-owned automation scripts."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

SHELL_EXTENSIONS = {".sh", ".bash"}
# Extensionless executable scripts can use an absolute shell or env with -S.
SHELL_SHEBANG = re.compile(
    rb"^#!\s*(?:/[^\s]*/(?:sh|bash|dash|ksh)|/usr/bin/env\s+(?:-S\s+)?(?:sh|bash|dash|ksh))(?:\s|$)"
)
SKIP_DIRECTORIES = {
    ".git",
    ".pixi",
    ".isolock",
    ".tools",
    ".crossgrain",
    ".tox",
    ".next",
    ".venv",
    ".ruff_cache",
    ".rumdl_cache",
    ".hypothesis",
    ".pytest_cache",
    ".import_linter_cache",
    "node_modules",
    "__pycache__",
    "release-artifacts",
    "dist",
    "build",
    "coverage",
}


def is_shell_script(path: Path) -> bool:
    """Recognize explicit shell extensions and extensionless shell shebangs."""
    if path.suffix in SHELL_EXTENSIONS:
        return True
    if path.suffix or path.is_symlink() or not path.is_file():
        return False
    with path.open("rb") as stream:
        return bool(SHELL_SHEBANG.match(stream.readline(512).rstrip(b"\r\n")))


def shell_scripts(root: Path) -> list[str]:
    """Find source shell scripts without descending into generated directories."""
    found = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [
            name
            for name in dirs
            if name not in SKIP_DIRECTORIES
            and not (Path(directory) / name).is_symlink()
        ]
        for name in files:
            path = Path(directory) / name
            if path.is_symlink():
                if path.suffix in SHELL_EXTENSIONS or not path.suffix:
                    raise ValueError(f"Refusing to lint possible shell symlink: {path}")
                continue
            if is_shell_script(path):
                found.append(path.relative_to(root).as_posix())
    return sorted(found)


def lint_commands(
    *,
    workflows: list[str],
    python: list[str],
    shell: list[str],
    markdown: list[str],
    include_empty: bool = False,
) -> list[list[str]]:
    """Build the same linter invocations for whole-tree and staged checks."""
    checks: list[list[str]] = []
    if workflows or include_empty:
        checks.append(["actionlint", *workflows])
    if python or include_empty:
        checks.extend(
            [
                ["rude", "check", "--config", "rude.toml", *python],
                ["ruff", "check", "--select", "F821,F822,F823,E9", *python],
                ["ruff", "format", "--check", *python],
            ]
        )
    if shell:
        checks.append(["shellcheck", "--norc", *shell])
    if markdown or include_empty:
        checks.extend(
            [
                ["rumdl", "check", *markdown],
                ["vale", "--no-exit", *markdown],
                ["vale", "--minAlertLevel=error", *markdown],
            ]
        )
    return checks


def run_checks(checks: list[list[str]], *, cwd: Path, verbose: bool) -> int:
    """Run every lint command, returning failure if any command fails."""
    failed = False
    for command in checks:
        label = (
            " ".join(command)
            if verbose
            else f"{command[0]} ({len(command) - 1} arguments)"
        )
        print(f"+ {label}", flush=True)
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, check=False
        )
        if result.stdout:
            print(
                result.stdout,
                end="" if result.stdout.endswith("\n") else "\n",
                flush=True,
            )
        if result.stderr:
            print(
                result.stderr,
                end="" if result.stderr.endswith("\n") else "\n",
                flush=True,
            )
        if result.returncode != 0:
            details = (result.stdout or "") + (
                ("\n" + result.stderr) if result.stderr else ""
            )
            detail_lines = [line for line in details.splitlines() if line.strip()]
            error_lines = [line for line in detail_lines if "error" in line.lower()]
            summary_lines = error_lines[-6:] or detail_lines[-6:]
            tail = " | ".join(summary_lines)[:1000]
            message = f"{label} (exit {result.returncode})"
            if tail:
                message = f"{message}: {tail}"
            print(f"::error title=Lint failed::{message}", flush=True)
            failed = True
    return int(failed)


def markdown_files(root: Path) -> list[str]:
    """Find maintained Markdown and MDX for whole-repository checks."""
    bases = [
        "backlog/docs",
        "backlog/tasks",
        "backlog/decisions",
        "crossgrain",
        ".vale",
    ]
    for candidate in ("docs/src/content", "docs/content"):
        if (root / candidate).is_dir():
            bases.append(candidate)
            break
    paths = [
        path.relative_to(root).as_posix()
        for base in bases
        for path in (root / base).rglob("*")
        if path.is_file()
        and path.suffix in {".md", ".mdx"}
        and not any(part in SKIP_DIRECTORIES for part in path.relative_to(root).parts)
    ]
    paths.extend(
        name
        for name in (
            "README.md",
            "AGENTS.md",
            "CONTRIBUTING.md",
            "SECURITY.md",
            "CODE_OF_CONDUCT.md",
            "docs/README.md",
            "docs/AGENTS.md",
        )
        if (root / name).is_file()
    )
    return sorted(paths)


def link_command(markdown: list[str], *, root: Path, offline: bool) -> list[str]:
    """Check Markdown links, including docs-site routes and local anchors."""
    for candidate in ("docs/src/content", "docs/content"):
        site = root / candidate
        if site.is_dir():
            route_root = site
            break
    else:
        route_root = root
    command = [
        "lychee",
        "--config",
        str(root / "lychee.toml"),
        "--root-dir",
        str(route_root),
    ]
    if offline:
        command.append("--offline")
    return [*command, "--", *markdown]


def lint_paths(
    paths: list[str], *, root: Path, label: str, check_links: bool = True
) -> int:
    """Lint specified regular files within a complete snapshot or checkout."""
    relevant = [
        p
        for p in paths
        if p.endswith((".py", ".md", ".mdx", *SHELL_EXTENSIONS))
        or not Path(p).suffix
        or (p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml")))
    ]
    if any(
        (root / p).is_symlink()
        or not (root / p).resolve().is_relative_to(root.resolve())
        for p in relevant
    ):
        raise ValueError(f"Refusing to lint {label} symlink or escaping path")
    python = [f"./{p}" for p in paths if p.endswith(".py") and (root / p).is_file()]
    shell = [
        f"./{p}" for p in paths if (root / p).is_file() and is_shell_script(root / p)
    ]
    workflows = [
        f"./{p}"
        for p in paths
        if p.startswith(".github/workflows/")
        and p.endswith((".yml", ".yaml"))
        and (root / p).is_file()
    ]
    markdown = [
        f"./{p}" for p in paths if p.endswith((".md", ".mdx")) and (root / p).is_file()
    ]
    checks = lint_commands(
        workflows=workflows, python=python, shell=shell, markdown=markdown
    )
    if markdown and check_links:
        checks.append(link_command(markdown, root=root, offline=True))
    return run_checks(checks, cwd=root, verbose=True)


def repository_lint_commands(root: Path) -> list[list[str]]:
    """Discover maintained files and construct full-tree lint commands."""
    python = sorted(
        p.relative_to(root).as_posix()
        for base in (
            "packages/crossgrain/src",
            "packages/crossgrain/tests",
            "example",
            "packages/crossgrain/scripts",
            "packages/crossgrain-github/src",
            "packages/crossgrain-github/tests",
            ".alint/tests",
            "tools",
        )
        for p in (root / base).rglob("*.py")
        if "__pycache__" not in p.parts
    )
    markdown = markdown_files(root)
    workflows = sorted(
        p.relative_to(root).as_posix()
        for p in (root / ".github/workflows").iterdir()
        if p.suffix in {".yml", ".yaml"}
    )
    try:
        shell = [f"./{path}" for path in shell_scripts(root)]
    except (OSError, ValueError) as error:
        raise ShellDiscoveryError(str(error)) from error
    checks = lint_commands(
        workflows=workflows,
        python=python,
        shell=shell,
        markdown=markdown,
        include_empty=True,
    )
    if markdown:
        checks.append(link_command(markdown, root=root, offline=True))
    return checks


class ShellDiscoveryError(Exception):
    """A full-tree shell discovery failure."""
