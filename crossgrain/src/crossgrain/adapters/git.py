"""Read changed paths from Git without changing repository state."""

import os
import subprocess
from pathlib import Path

from ..errors import CrossgrainError


def git_capture(root: Path, *args: str) -> bytes:
    """Run one read-only Git command and return stdout bytes."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, check=False
        )
    except OSError as exc:
        raise CrossgrainError(f"git: {exc}") from exc
    if result.returncode:
        raise CrossgrainError("git: " + result.stderr.decode(errors="replace").strip())
    return result.stdout


def git_changes(root: Path, base: str) -> list[str]:
    def run(args, cwd=root):
        return git_capture(cwd, *args)

    repo = Path(
        run(["rev-parse", "--show-toplevel"]).decode(errors="surrogateescape").strip()
    ).resolve()
    # Resolve to a tree before passing it to diff: a ref that begins with '-' must
    # never be interpreted as a diff option (e.g. --output=...).
    revision = (
        run(["rev-parse", "--verify", "--end-of-options", f"{base}^{{tree}}"], cwd=repo)
        .decode("ascii", errors="strict")
        .strip()
    )

    def paths(args):
        return run(args, cwd=repo).decode(errors="surrogateescape").split("\0")[:-1]

    changed = set(
        paths(["diff", "--name-only", "-z", "--no-renames", revision, "--"])
        + paths(["ls-files", "--others", "--exclude-standard", "-z"])
    )
    # Keep outside-workspace changes as ../ paths so they trigger conservative selection.
    return sorted(
        Path(os.path.relpath(repo / path, root)).as_posix() for path in changed
    )
