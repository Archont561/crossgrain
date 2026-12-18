"""Show documentation prose advice and gate on Vale error-level alerts."""

from pathlib import Path

from crossgrain_tools._utils import run_checks

ROOT = Path(__file__).resolve().parents[2]
TARGETS = ["docs/README.md", "docs/src/content"]


def main() -> int:
    checks = [
        ["vale", "--no-exit", *TARGETS],
        ["vale", "--minAlertLevel=error", *TARGETS],
    ]
    return run_checks(checks, cwd=ROOT, verbose=True)


if __name__ == "__main__":
    raise SystemExit(main())
