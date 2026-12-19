"""Shared domain-level path and naming helpers."""

import re
from pathlib import Path

from .errors import CrossgrainError


def token(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "_", name).upper()


def safe_path(base: Path, text: str, root: Path) -> Path:
    p = (base / text).resolve()
    if not p.is_relative_to(root.resolve()):
        raise CrossgrainError(f"path escapes workspace: {text}")
    return p


def string_list(value, label):
    if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
        raise CrossgrainError(f"{label} must be an array of strings")
    return value
