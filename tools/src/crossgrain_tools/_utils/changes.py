"""Determine changed files and classify documentation-only changes."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from .lint import lint_paths

SHA = re.compile(r"[0-9a-fA-F]{40}")


def changed_paths(root: Path, event_name: str, event: dict) -> list[str] | None:
    """Use the PR base or push-before commit; None means use full checks."""
    if event_name == "pull_request":
        pull_request = event.get("pull_request")
        pr_base = pull_request.get("base") if isinstance(pull_request, dict) else None
        base = pr_base.get("sha") if isinstance(pr_base, dict) else None
    elif event_name == "push":
        base = event.get("before")
        # A deleted branch or a new branch cannot be compared safely.
        if event.get("deleted"):
            return None
    else:
        return None
    if not isinstance(base, str) or not SHA.fullmatch(base) or int(base, 16) == 0:
        return None
    try:
        result = subprocess.run(
            ["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--"],
            cwd=root,
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    paths = [
        part.decode("utf-8", "surrogateescape")
        for part in result.stdout.split(b"\0")
        if part
    ]
    return paths or None


def is_docs_only(paths: list[str] | None) -> bool:
    """Only docs/**/*.mdx changes can bypass the Python suite."""
    return bool(paths) and all(
        path.startswith("docs/") and path.endswith(".mdx") for path in paths
    )


def read_ci_event(path: Path | None) -> dict:
    """Read the event payload conservatively; malformed input means full checks."""
    try:
        event = json.loads(path.read_text()) if path else {}
    except (OSError, ValueError):
        return {}
    return event if isinstance(event, dict) else {}


def lint_changed_files(root: Path, paths: list[str] | None, docs_only: bool) -> int:
    """Run changed-file lint or the whole-tree fallback when the diff is unknown."""
    if paths is None:
        print(
            "Change range unavailable; running full repository lint and checks.",
            flush=True,
        )
        return subprocess.run(
            [sys.executable, str(root / "tools/scripts/lint_repo.py")],
            cwd=root,
            check=False,
        ).returncode
    skill_paths = [path for path in paths if path.startswith(".agents/skills/")]
    maintained_paths = [path for path in paths if path not in skill_paths]
    if skill_paths:
        print(
            f"Skipping style lint for {len(skill_paths)} files pinned by skills-lock.json.",
            flush=True,
        )
    print(
        f"Linting {len(maintained_paths)} changed paths; docs-only={str(docs_only).lower()}",
        flush=True,
    )
    return lint_paths(maintained_paths, root=root, label="changed")


def write_docs_only(output: Path | None, docs_only: bool) -> None:
    """Expose a successful classification to GitHub Actions when requested."""
    if output:
        with output.open("a", encoding="utf-8") as stream:
            stream.write(f"docs_only={str(docs_only).lower()}\n")
