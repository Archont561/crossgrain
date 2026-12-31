"""Commands for restoring the repository's locked Isolock environments."""

from __future__ import annotations

import subprocess
from pathlib import Path

PROFILES = ("docs", "release", "gherkin", "jinja")
PLATFORM = "linux-64"


def _run(command: list[str], root: Path) -> None:
    """Run one restoration step and preserve its exit status in the app."""
    result = subprocess.run(command, cwd=root, check=False)
    if result.returncode:
        raise SystemExit(result.returncode)


def restore_profiles(root: Path, mode: str) -> None:
    """Restore all five supported profiles using the requested Git transport."""
    if mode not in {"remote", "offline"}:
        raise SystemExit("mode must be 'remote' or 'offline'")

    bootstrap = root / ".isolock/bootstrap.sh"
    _run(
        [
            "sh",
            str(bootstrap),
            "--profile",
            "default",
            "--platform",
            PLATFORM,
            f"--{mode}",
        ],
        root,
    )
    isolock = root / ".isolock/bin/isolock"
    if not isolock.is_file() or not isolock.stat().st_mode & 0o111:
        raise SystemExit("Isolock seed launcher was not provisioned.")

    for profile in PROFILES:
        if mode == "remote":
            _run(
                [str(isolock), "fetch", "--profile", profile, "--platform", PLATFORM],
                root,
            )
        _run(
            [
                str(isolock),
                "sync",
                "--profile",
                profile,
                "--platform",
                PLATFORM,
                "--locked",
                "--offline",
            ],
            root,
        )

    print(
        "All five Pixi profiles were restored for linux-64. Isolock used the Git "
        "storage ref for transport; profile materialization ran offline."
    )
