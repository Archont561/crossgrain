"""Lint a CI checkout's changed files and expose a conservative docs-only flag."""

import sys
from pathlib import Path

from crossgrain_tools._utils import changed_paths, is_docs_only
from crossgrain_tools._utils.changes import (
    lint_changed_files,
    read_ci_event,
    write_docs_only,
)
from crossgrain_tools._utils.environment import CIEnvironment

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    try:
        settings = CIEnvironment()
        event = read_ci_event(settings.event_path)
        paths = changed_paths(ROOT, settings.event_name, event)
        docs_only = is_docs_only(paths)
        result = lint_changed_files(ROOT, paths, docs_only)
        if result:
            return result
        write_docs_only(settings.output, docs_only)
        return 0
    except (OSError, ValueError) as error:
        print(f"Could not lint changed files: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
