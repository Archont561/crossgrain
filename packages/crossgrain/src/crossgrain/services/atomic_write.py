"""Shared atomic replacement for cache records and workspace mutations."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from pathlib import Path


def atomic_write_bytes(
    path: Path,
    content: bytes,
    *,
    prefix: str,
    suffix: str = "",
    mode: int | None = None,
    must_create: bool = False,
    commit_check: Callable[[], bool] | None = None,
) -> bool:
    """Write and sync a same-directory temporary file before replacing the target.

    ``must_create`` uses a hard link so the final path is never overwritten. If
    ``commit_check`` returns false after the temporary content is synced, the
    replacement is skipped and the temporary file is removed.
    """
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=prefix, suffix=suffix, dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        try:
            stream = os.fdopen(descriptor, "wb")
        except BaseException:
            os.close(descriptor)
            raise
        with stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if mode is not None:
            os.chmod(temporary, mode)
        if commit_check is not None and not commit_check():
            return False
        if must_create:
            os.link(temporary, path)
        else:
            os.replace(temporary, path)
        return True
    finally:
        temporary.unlink(missing_ok=True)
