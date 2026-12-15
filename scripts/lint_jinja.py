"""Run djLint against Jinja template sources in the workspace."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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


def find_templates() -> list[Path]:
    """Return all .j2 files, excluding generated and tool-managed trees."""
    templates = []
    for directory, child_dirs, filenames in os.walk(ROOT):
        child_dirs[:] = sorted(name for name in child_dirs if name not in SKIP_DIRS)
        templates.extend(
            Path(directory, filename)
            for filename in filenames
            if filename.endswith(".j2")
        )
    return sorted(templates)


def main() -> int:
    templates = find_templates()
    if not templates:
        print("No .j2 Jinja templates found.")
        return 2
    command = [
        "djlint",
        "--profile=jinja",
        *[path.relative_to(ROOT).as_posix() for path in templates],
    ]
    return subprocess.run(command, cwd=ROOT, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
