"""Run repository linters on exact Git-index snapshots, without changing files."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from crossgrain_tools._utils import (
    checked_output,
    link_command,
    lint_paths,
    markdown_files,
    run_checks,
    staged_link_target_changes,
    staged_paths,
)


def index_markdown(snapshot: Path) -> list[str]:
    """List safe maintained Markdown in an index snapshot; reject symlink paths."""
    root = snapshot.resolve()
    paths = markdown_files(snapshot)
    for name in paths:
        path = snapshot / name
        cursor = snapshot
        for part in Path(name).parts:
            cursor /= part
            if cursor.is_symlink():
                raise ValueError(f"Refusing to follow indexed Markdown symlink: {name}")
        if not path.resolve().is_relative_to(root):
            raise ValueError(f"Indexed Markdown escapes the snapshot: {name}")
    return paths


def run() -> int:
    try:
        root = Path(
            checked_output("git", "rev-parse", "--show-toplevel").decode().strip()
        )
        paths = staged_paths()
        deleted_or_renamed = staged_link_target_changes()
        with tempfile.TemporaryDirectory(prefix="crossgrain-index-") as directory:
            snapshot = Path(directory)
            subprocess.run(
                [
                    "git",
                    "checkout-index",
                    "--all",
                    "--prefix",
                    snapshot.as_posix() + "/",
                ],
                cwd=root,
                check=True,
            )
            result = lint_paths(
                paths,
                root=snapshot,
                label="staged",
                check_links=not deleted_or_renamed,
            )
            if deleted_or_renamed:
                markdown = sorted(
                    set(index_markdown(snapshot))
                    | {
                        path
                        for path in paths
                        if path.endswith((".md", ".mdx"))
                        and (snapshot / path).is_file()
                    }
                )
                if markdown:
                    result |= run_checks(
                        [link_command(markdown, root=snapshot, offline=True)],
                        cwd=snapshot,
                        verbose=True,
                    )
            return result
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        print(f"Could not lint the Git index: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
