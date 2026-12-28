"""Subprocess worker used by the cross-process cache-lock integration test."""

import sys
import time
from pathlib import Path

from crossgrain.services import execution
from crossgrain.services.cache import CacheService, FileLock, _default_lock_adapter
from crossgrain.services.execution import ExecutionService
from crossgrain.services.workspace import WorkspaceService

worker_id = sys.argv[1]


class CoordinatedLockAdapter:
    """Hold workers at the lock boundary until the parent releases both."""

    def __init__(self):
        self.delegate = _default_lock_adapter()

    def acquire(self, stream, lock_path, deadline):
        Path(f"lock-request-{worker_id}").touch()
        gate_deadline = time.monotonic() + 30
        while not Path("lock-gate").exists():
            if time.monotonic() >= gate_deadline:
                raise SystemExit("lock gate timed out")
            time.sleep(0.01)
        self.delegate.acquire(stream, lock_path, deadline)

    def release(self, stream):
        self.delegate.release(stream)


class CoordinatedCacheService(CacheService):
    def __init__(self, workspace, enabled=True):
        super().__init__(
            workspace,
            enabled,
            file_lock=FileLock(adapter=CoordinatedLockAdapter()),
        )


execution.CacheService = CoordinatedCacheService
workspace = WorkspaceService().load(Path.cwd())
assert ExecutionService(workspace).run(["build"], 1)
