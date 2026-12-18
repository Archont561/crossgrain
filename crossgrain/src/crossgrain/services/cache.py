"""Content fingerprints and serialized local cache records for task outputs.

This cache is intentionally local and non-hermetic. See the tasks documentation
for the completeness contract and the `cache = false` escape hatch.
"""

from __future__ import annotations

import errno
import glob
import hashlib
import json
import os
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..domain import Task, WorkspaceView
from ..errors import CrossgrainError
from .graph import GraphService


def hash_path(path: Path) -> str:
    """Hash a file or directory tree for cache comparisons."""
    h = hashlib.sha256()
    if not path.exists():
        return "missing"
    if path.is_file():
        h.update(path.read_bytes())
    elif path.is_dir():
        for child in sorted(path.rglob("*")):
            if child.is_file():
                h.update(str(child.relative_to(path)).encode())
                h.update(child.read_bytes())
    else:
        return "unsupported"
    return h.hexdigest()


@dataclass(frozen=True)
class CacheTicket:
    path: Path
    fingerprint: str


class TaskFingerprintPolicy:
    """Compute cache fingerprints and key paths for tasks."""

    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def fingerprint(self, task: Task) -> str:
        """Return a stable content fingerprint for a task."""
        ws = self.workspace
        files = {}
        for pattern in task.inputs or []:
            for s in sorted(glob.glob(str(task.cwd / pattern), recursive=True)):
                p = Path(s).resolve()
                if not p.is_relative_to(ws.root):
                    raise CrossgrainError(
                        f"{task.key}: input resolves outside workspace: {s}"
                    )
                if p.is_file():
                    files[str(p.relative_to(ws.root))] = hash_path(p)
        project_files = {}
        graph = GraphService(ws)
        manifests = {"crossgrain.toml": hash_path(ws.root / "crossgrain.toml")}
        seen = set()

        def project_sources(name):
            if name in seen:
                return
            seen.add(name)
            project = ws.projects[name]
            manifest = project.path / "crossgrain.toml"
            manifests[manifest.relative_to(ws.root).as_posix()] = hash_path(manifest)
            for dep in graph.project_prerequisites(name):
                project_sources(dep)
            exclusions = [
                out["absolute"]
                for item in ws.tasks.values()
                for out in item.outputs.values()
            ]
            for pattern in project.sources:
                for s in glob.glob(str(project.path / pattern), recursive=True):
                    p = Path(s).resolve()
                    if not p.is_relative_to(ws.root):
                        raise CrossgrainError(
                            f"{name}: source resolves outside workspace: {s}"
                        )
                    if not p.is_file() or any(
                        part
                        in (
                            ".git",
                            ".crossgrain",
                            "node_modules",
                            ".pixi",
                            "__pycache__",
                        )
                        for part in p.parts
                    ):
                        continue
                    if any(p == x or p.is_relative_to(x) for x in exclusions):
                        continue
                    project_files[str(p.relative_to(ws.root))] = hash_path(p)

        if task.project:
            project_sources(task.project)

        def output_info(output):
            return {
                "path": output["absolute"].relative_to(ws.root).as_posix(),
                "role": output.get("role"),
                "format": output.get("format"),
            }

        deps = {
            dep: {
                name: {**output_info(out), "digest": hash_path(out["absolute"])}
                for name, out in ws.tasks[dep].outputs.items()
            }
            for dep in task.deps
        }
        payload = {
            "version": 3,
            "key": task.key,
            "command": task.command,
            "cwd": str(task.cwd.relative_to(ws.root)),
            "patterns": task.inputs,
            "files": files,
            "manifests": manifests,
            "project_sources": project_files,
            "env": task.env,
            "require_env": task.definition.require_env,
            "pixi": (
                task.definition.pixi.model_dump()
                if task.definition.pixi is not None
                else None
            ),
            "outputs": {
                name: output_info(value) for name, value in task.outputs.items()
            },
            "deps": deps,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    @staticmethod
    def key_path(directory: Path, task: Task) -> Path:
        """Return the cache record path for a task key."""
        return directory / (hashlib.sha256(task.key.encode()).hexdigest() + ".json")


def fingerprint(ws: WorkspaceView, t: Task) -> str:
    """Return a stable content fingerprint for a task."""
    return TaskFingerprintPolicy(ws).fingerprint(t)


class CacheRecordStore:
    """Persist and read local cache records."""

    def __init__(self, directory: Path, fingerprint_policy: TaskFingerprintPolicy):
        self.directory = directory
        self._fingerprints = fingerprint_policy

    @staticmethod
    def output_hashes(task: Task) -> dict[str, str]:
        return {
            name: hash_path(output["absolute"]) for name, output in task.outputs.items()
        }

    def read(self, ticket: CacheTicket) -> dict | None:
        try:
            return json.loads(ticket.path.read_text())
        except (OSError, ValueError):
            return None

    def hit(self, ticket: CacheTicket, task: Task) -> bool:
        prior = self.read(ticket)
        if prior is None:
            return False
        outputs = self.output_hashes(task)
        return (
            prior.get("fingerprint") == ticket.fingerprint
            and prior.get("outputs") == outputs
            and all(value != "missing" for value in outputs.values())
        )

    def invalidate(self, ticket: CacheTicket) -> None:
        ticket.path.unlink(missing_ok=True)

    def store(self, ticket: CacheTicket, task: Task) -> bool:
        """Atomically replace a record only if inputs stayed stable during execution."""
        if self._fingerprints.fingerprint(task) != ticket.fingerprint:
            return False
        payload = json.dumps(
            {
                "fingerprint": ticket.fingerprint,
                "outputs": self.output_hashes(task),
            },
            sort_keys=True,
        )
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{ticket.path.name}.", suffix=".tmp", dir=self.directory
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            if self._fingerprints.fingerprint(task) != ticket.fingerprint:
                return False
            os.replace(temporary, ticket.path)
            return True
        finally:
            temporary.unlink(missing_ok=True)


class LockAdapter(Protocol):
    """Platform lock primitive for an open lock file."""

    def acquire(self, stream, lock_path: Path, deadline: float) -> None:
        """Acquire the lock or raise on timeout/error."""

    def release(self, stream) -> None:
        """Release the lock."""


class PosixLockAdapter:
    """fcntl-based file lock adapter."""

    def acquire(self, stream, lock_path: Path, deadline: float) -> None:
        import fcntl

        while True:
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except OSError as error:
                if not _lock_contention(error):
                    raise
                if time.monotonic() >= deadline:
                    raise CrossgrainError(
                        f"timed out waiting for task cache lock: {lock_path}"
                    ) from error
                time.sleep(0.05)

    def release(self, stream) -> None:
        import fcntl

        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


class WindowsLockAdapter:
    """msvcrt-based file lock adapter."""

    def acquire(self, stream, lock_path: Path, deadline: float) -> None:
        import msvcrt

        while True:
            try:
                stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError as error:
                if not _lock_contention(error):
                    raise
                if time.monotonic() >= deadline:
                    raise CrossgrainError(
                        f"timed out waiting for task cache lock: {lock_path}"
                    ) from error
                time.sleep(0.05)

    def release(self, stream) -> None:
        import msvcrt

        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def _default_lock_adapter() -> LockAdapter:
    if os.name == "nt":
        return WindowsLockAdapter()
    return PosixLockAdapter()


class FileLock:
    """Serialize work across processes with a portable lock file."""

    def __init__(
        self,
        timeout_seconds: float = 60.0,
        adapter: LockAdapter | None = None,
    ):
        self.timeout_seconds = timeout_seconds
        self._adapter = adapter or _default_lock_adapter()

    @contextmanager
    def locked(self, path: Path) -> Iterator[None]:
        """Serialize identical cacheable tasks across processes; OS releases on exit."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)
        with path.open("r+b") as stream:
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                # The sentinel makes byte-range locking well-defined on Windows.
                # Concurrent initializers write the same byte at offset zero.
                stream.write(b"\0")
                stream.flush()
            deadline = time.monotonic() + self.timeout_seconds
            self._adapter.acquire(stream, path, deadline)
            try:
                yield
            finally:
                self._adapter.release(stream)


class CacheService:
    """Manage local cache records and portable cross-process task locks."""

    LOCK_TIMEOUT_SECONDS = 60.0

    def __init__(
        self,
        workspace: WorkspaceView,
        enabled: bool = True,
        *,
        fingerprint_policy: TaskFingerprintPolicy | None = None,
        store: CacheRecordStore | None = None,
        file_lock: FileLock | None = None,
    ):
        self.workspace = workspace
        self.enabled = enabled
        self.directory = workspace.root / ".crossgrain" / "cache"
        self._fingerprints = fingerprint_policy or TaskFingerprintPolicy(workspace)
        self._store = store or CacheRecordStore(self.directory, self._fingerprints)
        self._lock = file_lock or FileLock(self.LOCK_TIMEOUT_SECONDS)
        if enabled:
            self.directory.mkdir(parents=True, exist_ok=True)

    def ticket(
        self, task: Task, *, compute_fingerprint: bool = True
    ) -> CacheTicket | None:
        if not (
            self.enabled
            and task.cache
            and task.inputs is not None
            and bool(task.outputs)
            and all(self.workspace.tasks[d].outputs for d in task.deps)
        ):
            return None
        path = self._fingerprints.key_path(self.directory, task)
        fp = self._fingerprints.fingerprint(task) if compute_fingerprint else ""
        return CacheTicket(path, fp)

    @staticmethod
    def output_hashes(task: Task) -> dict[str, str]:
        return CacheRecordStore.output_hashes(task)

    @contextmanager
    def locked(self, ticket: CacheTicket) -> Iterator[None]:
        """Serialize identical cacheable tasks across processes; OS releases on exit."""
        lock_path = ticket.path.with_suffix(ticket.path.suffix + ".lock")
        with self._lock.locked(lock_path):
            yield

    @staticmethod
    def refresh(
        ticket: CacheTicket, task: Task, workspace: WorkspaceView
    ) -> CacheTicket:
        """Recompute after waiting for a lock so queued invocations see fresh inputs."""
        return CacheTicket(ticket.path, fingerprint(workspace, task))

    def hit(self, ticket: CacheTicket, task: Task) -> bool:
        return self._store.hit(ticket, task)

    def invalidate(self, ticket: CacheTicket) -> None:
        self._store.invalidate(ticket)

    def store(self, ticket: CacheTicket, task: Task) -> bool:
        """Atomically replace a record only if inputs stayed stable during execution."""
        return self._store.store(ticket, task)


def _lock_contention(error: OSError) -> bool:
    return error.errno in {
        errno.EACCES,
        errno.EAGAIN,
        errno.EDEADLK,
        13,  # Windows reports lock contention with errno 13 on some runtimes.
    } or getattr(error, "winerror", None) in {32, 33, 36}
