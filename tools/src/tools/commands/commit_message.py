"""Validate commit messages and preserve the Arena co-author trailer."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_TRAILER = (
    "Co-authored-by: arena-ai-coding-agent[bot] "
    "<298482267+arena-ai-coding-agent[bot]@users.noreply.github.com>"
)
_MAX_MESSAGE_BYTES = 1024 * 1024


def lint_commit_message() -> None:
    """Add the standard co-author trailer to Git's message file, then lint it."""
    raw_arguments = os.environ.get("CROSSGRAIN_HOOK_ARGUMENTS_JSON")
    if raw_arguments is None:
        raise SystemExit("commit-msg task requires Crossgrain hook arguments")
    try:
        arguments = json.loads(raw_arguments)
    except json.JSONDecodeError as exc:
        raise SystemExit("commit-msg task received invalid hook arguments") from exc
    if (
        not isinstance(arguments, list)
        or len(arguments) != 1
        or not isinstance(arguments[0], str)
        or not arguments[0]
    ):
        raise SystemExit("commit-msg task requires exactly one message-file argument")

    message_path = Path(arguments[0])
    if not message_path.is_absolute():
        message_path = Path.cwd() / message_path
    try:
        message_path = message_path.resolve(strict=True)
        if not message_path.is_file():
            raise SystemExit("commit-msg argument is not a regular message file")
        message_file = message_path.read_bytes()
    except OSError as exc:
        raise SystemExit(f"cannot read commit message file: {exc}") from exc

    hook_input = sys.stdin.buffer.read(_MAX_MESSAGE_BYTES + 1)
    if len(hook_input) > _MAX_MESSAGE_BYTES:
        raise SystemExit("commit message exceeds the 1 MiB hook limit")
    if hook_input != message_file:
        raise SystemExit("commit message changed during Crossgrain hook dispatch")

    trailer = _TRAILER.encode("utf-8")
    if trailer not in message_file.split(b"\n"):
        message_file += b"\n" + trailer + b"\n"
        try:
            message_path.write_bytes(message_file)
        except OSError as exc:
            raise SystemExit(f"cannot update commit message file: {exc}") from exc

    result = subprocess.run(
        ["convco", "check", "--from-stdin", "--strip"],
        input=message_file,
        check=False,
    )
    if result.returncode:
        raise SystemExit(result.returncode)
