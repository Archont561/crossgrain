"""Shared setup for disposable Git repositories used by repository tests."""

import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def init_git_repo():
    """Initialize a temporary Git repository with deterministic test identity."""

    def initialize(
        root: Path,
        *,
        email: str = "test@example.invalid",
        autocrlf: bool = False,
        empty_commit: str | None = None,
    ) -> Path:
        root.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(
            ["git", "-C", str(root), "config", "core.autocrlf", str(autocrlf).lower()],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(root), "config", "user.name", "Test"], check=True
        )
        subprocess.run(
            ["git", "-C", str(root), "config", "user.email", email], check=True
        )
        if empty_commit is not None:
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "commit",
                    "--allow-empty",
                    "-qm",
                    empty_commit,
                ],
                check=True,
            )
        return root

    return initialize
