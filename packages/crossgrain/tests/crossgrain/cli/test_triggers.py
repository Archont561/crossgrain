from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path


def _python_command() -> str:
    if os.name == "nt":
        return subprocess.list2cmdline([sys.executable])
    return shlex.quote(sys.executable)


def test_trigger_event_replays_stdin_only_to_opted_in_tasks(tmp_path: Path) -> None:
    root = tmp_path / "event workspace"
    root.mkdir()
    opted = root / "opted.bin"
    closed = root / "closed.bin"
    script = root / "capture.py"
    script.write_text(
        "import os, pathlib, sys\n"
        "pathlib.Path(os.environ['CAPTURE']).write_bytes(sys.stdin.buffer.read())\n",
        encoding="utf-8",
    )
    command = f"{_python_command()} capture.py"
    trigger = (
        '{ type = "git-hook", event = "git-hook.pre-push", context = "working-tree" }'
    )
    manifest = f"""[workspace]
name = "hook-test"
projects = []

[tasks.opted]
command = {json.dumps(command)}
triggers = [{trigger}]
hook-stdin = true
inputs = ["capture.py"]
cache = false

[tasks.opted.env]
CAPTURE = {json.dumps(str(opted))}

[tasks.closed]
command = {json.dumps(command)}
triggers = [{trigger}]
inputs = ["capture.py"]
cache = false

[tasks.closed.env]
CAPTURE = {json.dumps(str(closed))}
"""
    (root / "crossgrain.toml").write_text(manifest, encoding="utf-8")

    package_src = Path(__file__).resolve().parents[3] / "src"
    env = {
        **os.environ,
        "PYTHONPATH": str(package_src) + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
    for key in (
        "CROSSGRAIN_HOOK_RUNNING",
        "CROSSGRAIN_HOOK_NAME",
        "CROSSGRAIN_HOOK_CONTEXT",
        "CROSSGRAIN_HOOK_ARGUMENTS_JSON",
        "CROSSGRAIN_HOOK_STDIN_POLICY",
    ):
        env.pop(key, None)
    payload = b"refs/heads/main 123 refs/heads/main 456\n"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "crossgrain",
            "trigger",
            "git-hook.pre-push",
            "--hook-arg",
            "origin",
            "--hook-arg",
            "ssh://host/repo with spaces",
        ],
        cwd=root,
        env=env,
        input=payload,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert opted.read_bytes() == payload
    assert closed.read_bytes() == b""


def test_precommit_refuses_unscoped_prerequisite_before_running_any_task(
    tmp_path: Path,
) -> None:
    root = tmp_path / "unsafe precommit"
    root.mkdir()
    marker = root / "ran.txt"
    script = root / "mark.py"
    script.write_text(
        f"import pathlib\npathlib.Path({str(marker)!r}).write_text('ran')\n",
        encoding="utf-8",
    )
    command = f"{_python_command()} mark.py"
    (root / "crossgrain.toml").write_text(
        f"""[workspace]
name = "unsafe-precommit"
projects = []

[tasks.unsafe]
command = {json.dumps(command)}
cache = false

[tasks.staged]
command = {json.dumps(command)}
depends = ["unsafe"]
triggers = [{{ type = "git-hook", event = "git-hook.pre-commit", context = "git-index" }}]
cache = false
""",
        encoding="utf-8",
    )
    package_src = Path(__file__).resolve().parents[3] / "src"
    env = {
        **os.environ,
        "PYTHONPATH": str(package_src) + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
    env.pop("CROSSGRAIN_HOOK_RUNNING", None)
    result = subprocess.run(
        [sys.executable, "-m", "crossgrain", "trigger", "git-hook.pre-commit"],
        cwd=root,
        env=env,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert b"git-index" in result.stdout + result.stderr
    assert b"staged-content provenance" in result.stdout + result.stderr
    assert not marker.exists()
