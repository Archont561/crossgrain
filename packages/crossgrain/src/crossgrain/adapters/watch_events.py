"""Filesystem watch event adapters and normalized event types."""

from __future__ import annotations

import threading
import time as _time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Protocol

from ..errors import CrossgrainError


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
    old_path: str | None = None  # prior workspace-relative name for renames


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


class EventSource(Protocol):
    """Adapter protocol for watch event sources."""

    def start(self) -> None:
        """Start delivering events."""

    def drain(self) -> list[WatchEvent]:
        """Return and clear queued events."""

    def stop(self) -> None:
        """Stop delivering events."""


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
        old_path = (
            _normalize_watch_path(self.root, getattr(event, "src_path", None))
            if kind == WatchEventKind.RENAMED
            else None
        )
        if old_path is not None and _is_ignored_path(old_path):
            old_path = None
        if path is None and kind == WatchEventKind.RENAMED and old_path is not None:
            # A move out of the workspace is a deletion of its old in-workspace name.
            path, old_path, kind = old_path, None, WatchEventKind.DELETED
        if path is None or _is_ignored_path(path):
            # Outside workspace or excluded internal state: ignore.
            return
        if old_path is not None and _is_ignored_path(old_path):
            old_path = None
        self._push(
            WatchEvent(
                kind=kind,
                path=path,
                old_path=old_path,
                time=self._now(),
                source="native",
            )
        )

    def start(self) -> None:
        """Start the native observer."""
        try:
            from watchdog.events import FileSystemEventHandler
            from watchdog.observers import Observer
        except ImportError as exc:
            raise CrossgrainError(
                "native watch backend requires the optional 'watch' extra; "
                "install crossgrain[watch]"
            ) from exc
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


def drain_events(source: Any) -> list[WatchEvent]:
    """Drain a source, treating drain errors as overflow."""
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
