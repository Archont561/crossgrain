"""Check the complete maintained source and documentation tree for CI."""

import sys
from pathlib import Path

from crossgrain_tools._utils import run_checks
from crossgrain_tools._utils.lint import ShellDiscoveryError, repository_lint_commands

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    try:
        checks = repository_lint_commands(ROOT)
    except ShellDiscoveryError as error:
        print(f"Could not discover shell scripts: {error}", file=sys.stderr)
        return 2
    return run_checks(checks, cwd=ROOT, verbose=False)


if __name__ == "__main__":
    raise SystemExit(main())
