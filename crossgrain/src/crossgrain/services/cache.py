"""Content fingerprints and serialized local cache records for task outputs.

This cache is intentionally local and non-hermetic. See the tasks documentation
for the completeness contract and the `cache = false` escape hatch.
"""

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

from ..domain import Task, WorkspaceView
from ..errors import CrossgrainError
from .graph import GraphService


def hash_path(path: Path) -> str:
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


def fingerprint(ws: WorkspaceView, t: Task) -> str:
    files = {}
    for pattern in t.inputs or []:
        for s in sorted(glob.glob(str(t.cwd / pattern), recursive=True)):
            p = Path(s).resolve()
            if not p.is_relative_to(ws.root):
                raise CrossgrainError(f"{t.key}: input resolves outside workspace: {s}")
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
            for task in ws.tasks.values()
            for out in task.outputs.values()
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
                    in (".git", ".crossgrain", "node_modules", ".pixi", "__pycache__")
                    for part in p.parts
                ):
                    continue
                if any(p == x or p.is_relative_to(x) for x in exclusions):
                    continue
                project_files[str(p.relative_to(ws.root))] = hash_path(p)

    if t.project:
        project_sources(t.project)

    def output_info(output):
        return {
            "path": output["absolute"].relative_to(ws.root).as_posix(),
            "role": output.get("role"),
            "format": output.get("format"),
        }

    deps = {
        d: {
            n: {**output_info(o), "digest": hash_path(o["absolute"])}
            for n, o in ws.tasks[d].outputs.items()
        }
        for d in t.deps
    }
    payload = {
        "version": 3,
        "key": t.key,
        "command": t.command,
        "cwd": str(t.cwd.relative_to(ws.root)),
        "patterns": t.inputs,
        "files": files,
        "manifests": manifests,
        "project_sources": project_files,
        "env": t.env,
        "require_env": t.definition.require_env,
        "pixi": (
            t.definition.pixi.model_dump() if t.definition.pixi is not None else None
        ),
        "outputs": {n: output_info(v) for n, v in t.outputs.items()},
        "deps": deps,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class CacheTicket:
    path: Path
    fingerprint: str


class CacheService:
    """Manage local cache records and portable cross-process task locks."""

    LOCK_TIMEOUT_SECONDS = 60.0

    def __init__(self, workspace: WorkspaceView, enabled: bool = True):
        self.workspace = workspace
        self.enabled = enabled
        self.directory = workspace.root / ".crossgrain" / "cache"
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
        path = self.directory / (
            hashlib.sha256(task.key.encode()).hexdigest() + ".json"
        )
        fp = fingerprint(self.workspace, task) if compute_fingerprint else ""
        return CacheTicket(path, fp)

    @staticmethod
    def output_hashes(task: Task) -> dict[str, str]:
        return {
            name: hash_path(output["absolute"]) for name, output in task.outputs.items()
        }

    @contextmanager
    def locked(self, ticket: CacheTicket) -> Iterator[None]:
        """Serialize identical cacheable tasks across processes; OS releases on exit."""
        lock_path = ticket.path.with_suffix(ticket.path.suffix + ".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a+b") as stream:
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b"\0")
                stream.flush()
            deadline = time.monotonic() + self.LOCK_TIMEOUT_SECONDS
            acquired = False
            if os.name == "nt":
                import msvcrt

                while not acquired:
                    try:
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                        acquired = True
                    except OSError as error:
                        if not _lock_contention(error):
                            raise
                        if time.monotonic() >= deadline:
                            raise CrossgrainError(
                                f"timed out waiting for task cache lock: {lock_path}"
                            ) from error
                        time.sleep(0.05)
            else:
                import fcntl

                while not acquired:
                    try:
                        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                        acquired = True
                    except OSError as error:
                        if not _lock_contention(error):
                            raise
                        if time.monotonic() >= deadline:
                            raise CrossgrainError(
                                f"timed out waiting for task cache lock: {lock_path}"
                            ) from error
                        time.sleep(0.05)
            try:
                yield
            finally:
                if os.name == "nt":
                    import msvcrt

                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def refresh(
        ticket: CacheTicket, task: Task, workspace: WorkspaceView
    ) -> CacheTicket:
        """Recompute after waiting for a lock so queued invocations see fresh inputs."""
        return CacheTicket(ticket.path, fingerprint(workspace, task))

    def hit(self, ticket: CacheTicket, task: Task) -> bool:
        try:
            prior = json.loads(ticket.path.read_text())
        except (OSError, ValueError):
            return False
        outputs = self.output_hashes(task)
        return (
            prior.get("fingerprint") == ticket.fingerprint
            and prior.get("outputs") == outputs
            and all(x != "missing" for x in outputs.values())
        )

    def invalidate(self, ticket: CacheTicket) -> None:
        ticket.path.unlink(missing_ok=True)

    def store(self, ticket: CacheTicket, task: Task) -> bool:
        """Atomically replace a record only if inputs stayed stable during execution."""
        if fingerprint(self.workspace, task) != ticket.fingerprint:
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
            if fingerprint(self.workspace, task) != ticket.fingerprint:
                return False
            os.replace(temporary, ticket.path)
            return True
        finally:
            temporary.unlink(missing_ok=True)


def _lock_contention(error: OSError) -> bool:
    return error.errno in {
        errno.EACCES,
        errno.EAGAIN,
        errno.EDEADLK,
        13,  # Windows reports lock contention with errno 13 on some runtimes.
    } or getattr(error, "winerror", None) in {33, 36}
