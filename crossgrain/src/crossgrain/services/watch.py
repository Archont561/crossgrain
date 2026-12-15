"""Watch orchestration for task reruns.

Crossgrain owns event observation, coalescing, and task selection.
Policy semantics remain in configured tasks/checkers; this module only
decides when to rerun the selected task scope.
"""

from __future__ import annotations

import threading
import time as _time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .cache import fingerprint
from .planning import PlanningService

# Backoff bounds for repeated reload/backend failures.
_MIN_BACKOFF_SECONDS = 0.1
_MAX_BACKOFF_SECONDS = 5.0
_DEFAULT_DEBOUNCE_SECONDS = 0.2


class WatchEventKind(str, Enum):
    """Normalized filesystem event kinds."""

    CREATED = "created"
    MODIFIED = "modified"
    DELETED = "deleted"
    RENAMED = "renamed"
    OVERFLOW = "overflow"


@dataclass(frozen=True)
class WatchEvent:
    """A normalized file-change event."""

    kind: WatchEventKind
    path: str | None = None  # workspace-relative when known
    time: float = 0.0
    source: str = "poll"


def coalesce_events(events: list[WatchEvent]) -> dict[str, Any]:
    """Coalesce a burst of events into a rerun decision.

    Overflow means the watcher lost precision; callers must trigger a
    conservative rerun and must not treat overflow as "no change".
    """
    overflow = any(event.kind == WatchEventKind.OVERFLOW for event in events)
    paths = sorted(
        {
            event.path
            for event in events
            if event.path is not None and event.kind != WatchEventKind.OVERFLOW
        }
    )
    return {
        "changed": bool(events),
        "overflow": overflow,
        "paths": paths,
        "count": len(events),
    }


def _normalize_watch_path(root: Path, raw: str | None) -> str | None:
    if raw is None:
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = (root / path).resolve()
    else:
        path = path.resolve()
    try:
        rel = path.relative_to(root.resolve())
    except ValueError:
        return None
    return rel.as_posix()


def _is_ignored_path(path: str | None) -> bool:
    if path is None:
        return False
    parts = Path(path).parts
    return ".git" in parts or ".crossgrain" in parts


class WatchdogEventSource:
    """Native event source backed by watchdog when available."""

    def __init__(self, root: Path, *, now: Callable[[], float] | None = None):
        self.root = root.resolve()
        self._now = now or _time.monotonic
        self._events: list[WatchEvent] = []
        self._lock = threading.Lock()
        self._observer: Any = None

    def _push(self, event: WatchEvent) -> None:
        with self._lock:
            self._events.append(event)

    def _handle(self, event: Any) -> None:
        kind_map = {
            "created": WatchEventKind.CREATED,
            "deleted": WatchEventKind.DELETED,
            "modified": WatchEventKind.MODIFIED,
            "moved": WatchEventKind.RENAMED,
        }
        event_type = getattr(event, "event_type", None)
        kind = kind_map.get(str(event_type))
        if kind is None:
            return
        raw_path = getattr(event, "dest_path", None) or getattr(event, "src_path", None)
        path = _normalize_watch_path(self.root, raw_path)
        if path is None:
            # Outside workspace: ignore.
            return
        if _is_ignored_path(path):
            return
        self._push(WatchEvent(kind=kind, path=path, time=self._now(), source="native"))

    def start(self) -> None:
        """Start the native observer."""
        try:
            from watchdog.events import FileSystemEventHandler
            from watchdog.observers import Observer
        except Exception as exc:
            raise CrossgrainError(f"native watch backend unavailable: {exc}") from exc

        source = self

        class Handler(FileSystemEventHandler):
            def on_any_event(self, event: Any) -> None:
                source._handle(event)

        observer = Observer()
        observer.schedule(Handler(), str(self.root), recursive=True)
        observer.start()
        self._observer = observer

    def stop(self) -> None:
        """Stop the native observer."""
        observer = self._observer
        if observer is None:
            return
        self._observer = None
        try:
            observer.stop()
            observer.join(timeout=5)
        except Exception:  # noqa: BLE001
            # Best effort; watcher loss is handled by reconciliation.
            return

    def drain(self) -> list[WatchEvent]:
        """Return and clear queued events."""
        with self._lock:
            events = list(self._events)
            self._events.clear()
        return events

    def mark_overflow(self) -> None:
        """Record an overflow/conservative-rerun signal."""
        self._push(
            WatchEvent(
                kind=WatchEventKind.OVERFLOW,
                path=None,
                time=self._now(),
                source="native",
            )
        )


def _drain_events(source: Any) -> list[WatchEvent]:
    drain = getattr(source, "drain", None)
    if drain is None:
        return []
    try:
        events = drain()
    except Exception:  # noqa: BLE001
        return [WatchEvent(kind=WatchEventKind.OVERFLOW, source="native")]
    if events is None:
        return []
    return list(events)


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
        fresh: bool,
    ) -> bool:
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
        fresh: bool,
    ) -> bool:
        """Watch and rerun selected tasks until interrupted."""
        backend = getattr(config, "watch_backend", "poll")
        if backend not in ("poll", "hybrid", "native"):
            self.warn(f"watch: unknown backend {backend!r}; using poll.")
            backend = "poll"
        if backend == "poll":
            return self._watch_poll(
                workspace, selector, tags, config, resolve, initial_ok, fresh
            )
        return self._watch_events(
            workspace,
            selector,
            tags,
            config,
            resolve,
            initial_ok,
            fresh,
            backend=backend,
        )

    def _watch_poll(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool,
    ) -> bool:
        previous = self.snapshot(workspace, selector, tags, planning=self._planning)
        ok = initial_ok
        backoff = _MIN_BACKOFF_SECONDS
        try:
            while True:
                self.sleep(config.watch_interval)
                try:
                    updated = self.load()
                    new_config = resolve(updated)
                    current = self.snapshot(
                        updated, selector, tags, planning=self._planning
                    )
                    if current != previous:
                        self.emit("Change detected; rerunning.")
                        workspace, config = updated, new_config
                        ok = self._run_selected(
                            workspace, selector, tags, config, fresh
                        )
                        previous = self.snapshot(
                            workspace, selector, tags, planning=self._planning
                        )
                    else:
                        config = new_config
                    backoff = _MIN_BACKOFF_SECONDS
                except CrossgrainError as e:
                    self.warn(f"watch: {e}")
                    self.sleep(backoff)
                    backoff = min(backoff * 2, self._max_backoff_seconds)
        except KeyboardInterrupt:
            self.emit("\nStopped watching.")
            return ok

    def _make_event_source(self, root: Path, backend: str) -> Any | None:
        factory = self._event_source_factory
        try:
            source = factory(root) if factory is not None else WatchdogEventSource(root)
            start = getattr(source, "start", None)
            if start is not None:
                start()
            return source
        except Exception as exc:  # noqa: BLE001
            if backend == "native":
                self.warn(
                    f"watch: native backend unavailable ({exc}); "
                    "falling back to polling."
                )
            else:
                self.warn(
                    f"watch: hybrid native watcher unavailable ({exc}); "
                    "falling back to polling reconciliation only."
                )
            return None

    def _reconcile_interval_for(self, backend: str, config: Any) -> float:
        """Return the reconciliation interval for the selected backend."""
        if self._reconcile_interval is not None:
            return self._reconcile_interval
        if backend == "hybrid":
            return max(float(config.watch_interval), 1.0)
        # native: rely on OS events; overflow still forces rerun.
        return float("inf")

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
        if changed:
            return "watch: event overflow; running conservative rerun."
        return "watch: event overflow or watcher loss; running conservative rerun."

    def _watch_events(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config: Any,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool,
        *,
        backend: str,
    ) -> bool:
        source = self._make_event_source(workspace.root, backend)
        if source is None:
            return self._watch_poll(
                workspace, selector, tags, config, resolve, initial_ok, fresh
            )

        previous = self.snapshot(workspace, selector, tags, planning=self._planning)
        ok = initial_ok
        backoff = _MIN_BACKOFF_SECONDS
        reconcile_interval = self._reconcile_interval_for(backend, config)
        last_reconcile = self._now()
        pending: list[WatchEvent] = []
        try:
            while True:
                self.sleep(min(float(config.watch_interval), self._debounce_seconds))
                pending.extend(_drain_events(source))

                now = self._now()
                should_reconcile = (now - last_reconcile) >= reconcile_interval
                if pending and not should_reconcile:
                    self.sleep(self._debounce_seconds)
                    pending.extend(_drain_events(source))

                decision = coalesce_events(pending)
                pending = []
                if not decision["changed"] and not should_reconcile:
                    continue

                try:
                    updated = self.load()
                    new_config = resolve(updated)
                    current = self.snapshot(
                        updated, selector, tags, planning=self._planning
                    )
                    changed = current != previous
                    overflow = decision["overflow"]

                    if overflow or changed:
                        if overflow:
                            self.warn(self._overflow_warning(changed))
                        self.emit("Change detected; rerunning.")
                        workspace, config = updated, new_config
                        ok, previous = self._rerun(
                            workspace, selector, tags, config, fresh
                        )
                    else:
                        # Event noise (ignored path, duplicate, or non-input change).
                        config = new_config
                    backoff = _MIN_BACKOFF_SECONDS
                except CrossgrainError as e:
                    self.warn(f"watch: {e}")
                    self.sleep(backoff)
                    backoff = min(backoff * 2, self._max_backoff_seconds)

                if should_reconcile:
                    last_reconcile = self._now()
        except KeyboardInterrupt:
            self.emit("\nStopped watching.")
            return ok
        finally:
            try:
                source.stop()
            except Exception:  # noqa: BLE001
                self.warn("watch: failed to stop native event source")
