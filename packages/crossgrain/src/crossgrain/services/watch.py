"""Watch orchestration for task reruns.

Crossgrain owns event observation, coalescing, and task selection.
Policy semantics remain in configured tasks/checkers; this module only
decides when to rerun the selected task scope.
"""

from __future__ import annotations

import hashlib
import time as _time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from ..adapters.watch_events import (
    EventSource,
    WatchdogEventSource,
    WatchEvent,
    WatchEventKind,
    drain_events,
)
from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .cache import fingerprint
from .planning import PlanningService

# Backoff bounds for repeated reload/backend failures.
_MIN_BACKOFF_SECONDS = 0.1
_MAX_BACKOFF_SECONDS = 5.0
_DEFAULT_DEBOUNCE_SECONDS = 0.2


@dataclass(frozen=True)
class WatchOptions:
    """Execution options for a watch session."""

    jobs: int = 1
    cache: bool | None = None
    watch_interval: float = 1.0
    watch_backend: str = "poll"
    fresh: bool = False

    @property
    def cache_enabled(self) -> bool | None:
        """Alias for cache (matches execution option naming)."""
        return self.cache

    @classmethod
    def from_settings(cls, settings: Any, *, fresh: bool = False) -> WatchOptions:
        """Build watch options from resolved workspace settings."""
        return cls(
            jobs=settings.jobs,
            cache=settings.cache,
            watch_interval=settings.watch_interval,
            watch_backend=settings.watch_backend,
            fresh=fresh,
        )


__all__ = [
    "EventSource",
    "EventWatchRunner",
    "PollWatchRunner",
    "WatchEvent",
    "WatchEventKind",
    "WatchOptions",
    "WatchService",
    "WatchdogEventSource",
    "coalesce_events",
    "select_watch_runner",
]


def coalesce_events(events: list[WatchEvent]) -> dict[str, Any]:
    """Coalesce a burst of events into a rerun decision.

    Overflow means the watcher lost precision; callers must trigger a
    conservative rerun and must not treat overflow as \"no change\".
    """
    overflow = any(event.kind == WatchEventKind.OVERFLOW for event in events)
    paths = sorted(
        {
            path
            for event in events
            if event.kind != WatchEventKind.OVERFLOW
            for path in (event.old_path, event.path)
            if path is not None
        }
    )
    return {
        "changed": bool(events),
        "overflow": overflow,
        "paths": paths,
        "count": len(events),
    }


class WatchService:
    """Run selected tasks and rerun when watched inputs change."""

    def __init__(
        self,
        load: Callable[[], WorkspaceView],
        execute: Callable[..., bool],
        sleep: Callable[[float], None],
        emit: Callable[[str], Any],
        warn: Callable[[str], Any],
        *,
        event_source_factory: Callable[[Path], Any] | None = None,
        debounce_seconds: float = _DEFAULT_DEBOUNCE_SECONDS,
        reconcile_interval: float | None = None,
        max_backoff_seconds: float = _MAX_BACKOFF_SECONDS,
        now: Callable[[], float] | None = None,
        planning: Callable[[WorkspaceView], PlanningService] | None = None,
    ):
        self.load = load
        self.execute = execute
        self.sleep = sleep
        self.emit = emit
        self.warn = warn
        self._event_source_factory = event_source_factory
        self._debounce_seconds = debounce_seconds
        self._reconcile_interval = reconcile_interval
        self._max_backoff_seconds = max_backoff_seconds
        self._now = now or _time.monotonic
        self._planning = planning or PlanningService

    @staticmethod
    def snapshot(
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        *,
        planning: Callable[[WorkspaceView], PlanningService] | None = None,
    ) -> dict[str, str]:
        """Fingerprint the selected task plan."""
        plan_service = planning or PlanningService
        return {
            key: fingerprint(workspace, workspace.tasks[key])
            for key in plan_service(workspace).plan(selector, tags).order
        }

    def _run_selected(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        fresh: bool | None = None,
    ) -> bool:
        if fresh is None:
            fresh = bool(getattr(config, "fresh", False))
        selected = list(self._planning(workspace).plan(selector, tags).selected)
        return self.execute(
            workspace,
            selected,
            config.jobs,
            fresh,
            self.emit,
            cache_enabled=config.cache,
        )

    def watch(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool | None = None,
    ) -> bool:
        """Watch and rerun selected tasks until interrupted."""
        fresh = bool(getattr(config, "fresh", False)) if fresh is None else fresh
        _backend, runner = select_watch_runner(self, config)
        return runner.run(workspace, selector, tags, config, resolve, initial_ok, fresh)

    def watch_files(
        self,
        workspace: WorkspaceView,
        include: list[str],
        exclude: list[str],
        config: Any,
        dispatch: Callable[[list[str], bool], bool],
    ) -> bool:
        """Watch structural workspace-relative paths and serialize workflow dispatch.

        The initial full dispatch occurs after the adapter starts. Snapshots are
        captured before every dispatch, so changes made during execution remain
        visible to the next iteration instead of being folded into its baseline.
        """
        if not include:
            raise CrossgrainError("workflow watch requires at least one include path")
        backend, _runner = select_watch_runner(self, config)
        return _PathWatchRunner(self, backend).run(
            workspace, include, exclude, config, dispatch
        )

    def _watch_poll(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool | None = None,
    ) -> bool:
        fresh = bool(getattr(config, "fresh", False)) if fresh is None else fresh
        return PollWatchRunner(self).run(
            workspace, selector, tags, config, resolve, initial_ok, fresh
        )

    def _watch_events(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool | None = None,
        *,
        backend: str,
    ) -> bool:
        fresh = bool(getattr(config, "fresh", False)) if fresh is None else fresh
        return EventWatchRunner(self, backend=backend).run(
            workspace, selector, tags, config, resolve, initial_ok, fresh
        )

    def _make_event_source(self, root: Path, backend: str) -> Any | None:
        return _make_event_source(self, root, backend)

    def _reconcile_interval_for(self, backend: str, config: Any) -> float:
        """Return the reconciliation interval for the selected backend."""
        return _reconcile_interval_for(self, backend, config)

    def _rerun(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        fresh: bool,
    ) -> tuple[bool, dict[str, str]]:
        ok = self._run_selected(workspace, selector, tags, config, fresh)
        return ok, self.snapshot(workspace, selector, tags, planning=self._planning)

    @staticmethod
    def _overflow_warning(changed: bool) -> str:
        return _overflow_warning(changed)


def select_watch_runner(service: WatchService, config: Any) -> tuple[str, object]:
    """Select a watch runner from config, preserving backend fallback semantics."""
    backend = getattr(config, "watch_backend", "poll")
    if backend not in ("poll", "hybrid", "native"):
        service.warn(f"watch: unknown backend {backend!r}; using poll.")
        return "poll", PollWatchRunner(service)
    if backend == "poll":
        return "poll", PollWatchRunner(service)
    return backend, EventWatchRunner(service, backend=backend)


class PollWatchRunner:
    """Polling watch strategy."""

    def __init__(self, service: WatchService):
        self.service = service

    def run(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool | None = None,
    ) -> bool:
        """Watch by polling fingerprint snapshots."""
        fresh = bool(getattr(config, "fresh", False)) if fresh is None else fresh
        service = self.service
        previous = service.snapshot(
            workspace, selector, tags, planning=service._planning
        )
        ok = initial_ok
        backoff = _MIN_BACKOFF_SECONDS
        try:
            while True:
                service.sleep(config.watch_interval)
                try:
                    updated = service.load()
                    new_config = resolve(updated)
                    current = service.snapshot(
                        updated, selector, tags, planning=service._planning
                    )
                    if current != previous:
                        service.emit("Change detected; rerunning.")
                        workspace, config = updated, new_config
                        ok = service._run_selected(
                            workspace, selector, tags, config, fresh
                        )
                        previous = service.snapshot(
                            workspace, selector, tags, planning=service._planning
                        )
                    else:
                        config = new_config
                    backoff = _MIN_BACKOFF_SECONDS
                except CrossgrainError as e:
                    service.warn(f"watch: {e}")
                    service.sleep(backoff)
                    backoff = min(backoff * 2, service._max_backoff_seconds)
        except KeyboardInterrupt:
            service.emit("\nStopped watching.")
            return ok


class EventWatchRunner:
    """Native/hybrid event-driven watch strategy with reconciliation."""

    def __init__(self, service: WatchService, *, backend: str):
        self.service = service
        self.backend = backend

    def run(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool | None = None,
    ) -> bool:
        """Watch using an event source with optional reconciliation."""
        fresh = bool(getattr(config, "fresh", False)) if fresh is None else fresh
        service = self.service
        source = _make_event_source(service, workspace.root, self.backend)
        if source is None:
            return PollWatchRunner(service).run(
                workspace, selector, tags, config, resolve, initial_ok, fresh
            )

        previous = service.snapshot(
            workspace, selector, tags, planning=service._planning
        )
        ok = initial_ok
        backoff = _MIN_BACKOFF_SECONDS
        reconcile_interval = _reconcile_interval_for(service, self.backend, config)
        last_reconcile = service._now()
        pending: list[WatchEvent] = []
        try:
            while True:
                service.sleep(
                    min(float(config.watch_interval), service._debounce_seconds)
                )
                pending.extend(drain_events(source))

                now = service._now()
                should_reconcile = (now - last_reconcile) >= reconcile_interval
                if pending and not should_reconcile:
                    service.sleep(service._debounce_seconds)
                    pending.extend(drain_events(source))

                decision = coalesce_events(pending)
                pending = []
                if not decision["changed"] and not should_reconcile:
                    continue

                try:
                    updated = service.load()
                    new_config = resolve(updated)
                    current = service.snapshot(
                        updated, selector, tags, planning=service._planning
                    )
                    changed = current != previous
                    overflow = decision["overflow"]

                    if overflow or changed:
                        if overflow:
                            service.warn(_overflow_warning(changed))
                        service.emit("Change detected; rerunning.")
                        workspace, config = updated, new_config
                        ok = service._run_selected(
                            workspace, selector, tags, config, fresh
                        )
                        previous = service.snapshot(
                            workspace, selector, tags, planning=service._planning
                        )
                    else:
                        # Event noise (ignored path, duplicate, or non-input change).
                        config = new_config
                    backoff = _MIN_BACKOFF_SECONDS
                except CrossgrainError as e:
                    service.warn(f"watch: {e}")
                    service.sleep(backoff)
                    backoff = min(backoff * 2, service._max_backoff_seconds)

                if should_reconcile:
                    last_reconcile = service._now()
        except KeyboardInterrupt:
            service.emit("\nStopped watching.")
            return ok
        finally:
            try:
                source.stop()
            except Exception:  # noqa: BLE001
                service.warn("watch: failed to stop native event source")


class _PathWatchRunner:
    """Watch a declared set of workspace-relative paths without a second scheduler."""

    def __init__(self, service: WatchService, backend: str):
        self.service = service
        self.backend = backend

    def run(self, workspace, include, exclude, config, dispatch):
        service = self.service
        source = (
            None
            if self.backend == "poll"
            else _make_event_source(service, workspace.root, self.backend)
        )
        if source is None:
            effective_backend = "poll"
        else:
            effective_backend = self.backend
        baseline = _path_snapshot(workspace.root, include, exclude)
        reconcile_interval = (
            float(config.watch_interval)
            if effective_backend == "poll"
            else (
                service._reconcile_interval
                if service._reconcile_interval is not None
                else max(float(config.watch_interval), 1.0)
            )
        )
        last_reconcile = service._now()
        pending: list[WatchEvent] = []
        try:
            # Match task watch: an explicitly requested watch performs one initial run.
            dispatch([], True)
            while True:
                service.sleep(float(config.watch_interval))
                if source is not None:
                    pending.extend(drain_events(source))
                now = service._now()
                reconcile = (now - last_reconcile) >= reconcile_interval
                if pending and not reconcile:
                    service.sleep(service._debounce_seconds)
                    pending.extend(drain_events(source))
                decision = coalesce_events(pending)
                pending = []
                if source is not None and not decision["changed"] and not reconcile:
                    continue

                current = _path_snapshot(workspace.root, include, exclude)
                changed_paths = set(baseline) ^ set(current)
                changed_paths.update(
                    path
                    for path in set(baseline) & set(current)
                    if baseline[path] != current[path]
                )
                event_paths = {
                    path
                    for path in decision["paths"]
                    if _matches_watch_path(path, include, exclude)
                }
                records = sorted(changed_paths | event_paths)
                overflow = bool(decision["overflow"])
                # Move the baseline before dispatch. Any mutation during dispatch
                # is therefore observed as a fresh delta in the next loop.
                baseline = current
                if overflow or records:
                    if overflow:
                        service.warn(_overflow_warning(bool(records)))
                    service.emit("Change detected; rerunning workflow.")
                    dispatch(records, overflow)
                if reconcile:
                    last_reconcile = service._now()
        except KeyboardInterrupt:
            service.emit("\nStopped watching.")
            return False
        except CrossgrainError as exc:
            service.warn(f"workflow watch: {exc}")
            return False
        finally:
            if source is not None:
                try:
                    source.stop()
                except Exception:  # noqa: BLE001
                    service.warn("workflow watch: failed to stop native event source")


def _matches_watch_path(path: str, include: list[str], exclude: list[str]) -> bool:
    """Apply deterministic POSIX glob matching to normalized workspace paths."""
    normalized = PurePosixPath(path)

    def matches(pattern: str) -> bool:
        # pathlib's **/ pattern requires at least one directory. Try each
        # zero-directory projection as well, preserving component boundaries.
        pending = [pattern]
        seen: set[str] = set()
        while pending:
            current = pending.pop()
            if current in seen:
                continue
            seen.add(current)
            if normalized.match(current):
                return True
            marker = current.find("**/")
            if marker >= 0:
                pending.append(current[:marker] + current[marker + 3 :])
        return False

    return any(matches(pattern) for pattern in include) and not any(
        matches(pattern) for pattern in exclude
    )


def _path_snapshot(
    root: Path, include: list[str], exclude: list[str]
) -> dict[str, str]:
    """Hash included files; missing/deleted files remain explicit path records."""
    result: dict[str, str] = {}
    resolved_root = root.resolve()
    for pattern in include:
        for candidate in sorted(root.glob(pattern)):
            try:
                resolved = candidate.resolve(strict=False)
                relative = resolved.relative_to(resolved_root).as_posix()
            except ValueError as exc:
                raise CrossgrainError(
                    f"watched path {candidate} resolves outside the workspace"
                ) from exc
            except (OSError, RuntimeError):
                continue
            if (
                not candidate.is_file()
                or any(
                    part in {".git", ".crossgrain"}
                    for part in PurePosixPath(relative).parts
                )
                or not _matches_watch_path(relative, include, exclude)
            ):
                continue
            try:
                result[relative] = hashlib.sha256(candidate.read_bytes()).hexdigest()
            except OSError as exc:
                # Unreadable state must not be mistaken for an empty delta.
                raise CrossgrainError(
                    f"cannot reconcile watched path {relative!r}: {exc}"
                ) from exc
    return result


def _make_event_source(service: WatchService, root: Path, backend: str) -> Any | None:
    """Create and start an event source, falling back with a warning on failure."""
    factory = service._event_source_factory
    try:
        source = factory(root) if factory is not None else WatchdogEventSource(root)
        start = getattr(source, "start", None)
        if start is not None:
            start()
        return source
    except Exception as exc:  # noqa: BLE001
        if backend == "native":
            service.warn(
                f"watch: native backend unavailable ({exc}); falling back to polling."
            )
        else:
            service.warn(
                f"watch: hybrid native watcher unavailable ({exc}); "
                "falling back to polling reconciliation only."
            )
        return None


def _reconcile_interval_for(service: WatchService, backend: str, config: Any) -> float:
    """Return the reconciliation interval for the selected backend."""
    if service._reconcile_interval is not None:
        return service._reconcile_interval
    if backend == "hybrid":
        return max(float(config.watch_interval), 1.0)
    # native: rely on OS events; overflow still forces rerun.
    return float("inf")


def _overflow_warning(changed: bool) -> str:
    if changed:
        return "watch: event overflow; running conservative rerun."
    return "watch: event overflow or watcher loss; running conservative rerun."
