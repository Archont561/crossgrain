"""Content fingerprints and serialized local cache records for task outputs.

This cache is intentionally local and non-hermetic. See the tasks documentation
for the completeness contract and the `cache = false` escape hatch.
"""

from __future__ import annotations

import glob
import hashlib
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ..domain import Task, WorkspaceView
from ..errors import CrossgrainError
from .atomic_write import atomic_write_bytes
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
        return atomic_write_bytes(
            ticket.path,
            payload.encode("utf-8"),
            prefix=f".{ticket.path.name}.",
            suffix=".tmp",
            commit_check=lambda: (
                self._fingerprints.fingerprint(task) == ticket.fingerprint
            ),
        )


class FileLock:
    """Serialize work across processes with filelock's portable OS lock."""

    def __init__(
        self,
        timeout_seconds: float = 60.0,
        *,
        before_acquire: Callable[[Path], None] | None = None,
    ):
        self.timeout_seconds = timeout_seconds
        self._before_acquire = before_acquire

    @contextmanager
    def locked(self, path: Path) -> Iterator[None]:
        """Serialize identical cacheable tasks across processes."""
        from filelock import FileLock as OSFileLock
        from filelock import Timeout

        path.parent.mkdir(parents=True, exist_ok=True)
        if self._before_acquire is not None:
            self._before_acquire(path)
        lock = OSFileLock(str(path), preserve_lock_file=True)
        try:
            lock.acquire(timeout=self.timeout_seconds)
        except Timeout as error:
            raise CrossgrainError(
                f"timed out waiting for task cache lock: {path}"
            ) from error
        try:
            yield
        finally:
            lock.release()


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
