"""Subprocess worker used by the cross-process cache-lock integration test."""

import sys
import time
from pathlib import Path

from crossgrain.services import execution
from crossgrain.services.cache import CacheService, FileLock
from crossgrain.services.execution import ExecutionService
from crossgrain.services.workspace import WorkspaceService

worker_id = sys.argv[1]


def coordinate_before_acquire(lock_path):
    """Hold workers at the lock boundary until the parent releases both."""
    Path(f"lock-request-{worker_id}").touch()
    gate_deadline = time.monotonic() + 30
    while not Path("lock-gate").exists():
        if time.monotonic() >= gate_deadline:
            raise SystemExit("lock gate timed out")
        time.sleep(0.01)


class CoordinatedCacheService(CacheService):
    def __init__(self, workspace, enabled=True):
        super().__init__(
            workspace,
            enabled,
            file_lock=FileLock(before_acquire=coordinate_before_acquire),
        )


execution.CacheService = CoordinatedCacheService
workspace = WorkspaceService().load(Path.cwd())
assert ExecutionService(workspace).run(["build"], 1)
