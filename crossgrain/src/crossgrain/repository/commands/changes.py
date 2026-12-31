"""Narthex adapter for event-aware changed-file linting."""

from __future__ import annotations

import io
from contextlib import redirect_stdout

from crossgrain.repository._utils import lint_paths
from crossgrain.repository._utils.changes import (
    changed_paths,
    is_docs_only,
    read_ci_event,
    write_docs_only,
)
from crossgrain.repository._utils.environment import CIEnvironment

from .linting import ROOT, lint_repo
from .validation import CheckResult


def lint_changed(environment: CIEnvironment) -> CheckResult:
    """Run changed-file lint with the conservative full-tree fallback."""
    try:
        event = read_ci_event(environment.event_path)
        paths = changed_paths(ROOT, environment.event_name, event)
        docs_only = is_docs_only(paths)
        if paths is None:
            result = lint_repo()
            message = (
                "Change range unavailable; running full repository lint and checks.\n"
            )
            result = CheckResult(
                result.code,
                message + result.stdout,
                result.stderr,
            )
        else:
            skill_paths = [path for path in paths if path.startswith(".agents/skills/")]
            maintained_paths = [path for path in paths if path not in skill_paths]
            output = io.StringIO()
            with redirect_stdout(output):
                if skill_paths:
                    print(
                        f"Skipping style lint for {len(skill_paths)} files pinned by skills-lock.json.",
                        flush=True,
                    )
                print(
                    f"Linting {len(maintained_paths)} changed paths; docs-only={str(docs_only).lower()}",
                    flush=True,
                )
                code = lint_paths(maintained_paths, root=ROOT, label="changed")
            result = CheckResult(code, stdout=output.getvalue())
        if result.code == 0:
            write_docs_only(environment.output, docs_only)
        return result
    except (OSError, ValueError) as error:
        return CheckResult(2, stderr=f"Could not lint changed files: {error}\n")
