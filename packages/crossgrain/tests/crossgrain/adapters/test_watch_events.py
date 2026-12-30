import builtins

import pytest
from crossgrain.adapters.watch_events import (
    WatchdogEventSource,
    WatchEventKind,
    drain_events,
)
from crossgrain.errors import CrossgrainError


def test_drain_events_returns_empty_when_source_has_no_drain():
    assert drain_events(object()) == []


def test_drain_events_returns_empty_for_none_result():
    class Source:
        def drain(self):
            return None

    assert drain_events(Source()) == []


def test_drain_events_returns_overflow_on_drain_error():
    class Broken:
        def drain(self):
            raise RuntimeError("boom")

    events = drain_events(Broken())

    assert len(events) == 1
    assert events[0].kind is WatchEventKind.OVERFLOW
    assert events[0].source == "native"


def test_watchdog_event_source_drains_and_marks_overflow(tmp_path):
    source = WatchdogEventSource(tmp_path)
    source.mark_overflow()
    source.mark_overflow()

    drained = source.drain()

    assert [event.kind for event in drained] == [
        WatchEventKind.OVERFLOW,
        WatchEventKind.OVERFLOW,
    ]
    assert all(event.path is None for event in drained)
    assert source.drain() == []


def test_watchdog_event_source_reports_missing_optional_extra(monkeypatch, tmp_path):
    real_import = builtins.__import__

    def import_without_watchdog(name, *args, **kwargs):
        if name.startswith("watchdog"):
            raise ModuleNotFoundError("No module named 'watchdog'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", import_without_watchdog)
    with pytest.raises(CrossgrainError, match="install crossgrain\\[watch\\]"):
        WatchdogEventSource(tmp_path).start()


def test_watchdog_event_source_starts_and_stops_when_extra_installed(tmp_path):
    pytest.importorskip("watchdog")
    source = WatchdogEventSource(tmp_path)

    source.start()
    source.stop()


def test_watchdog_event_source_stop_is_safe_without_start(tmp_path):
    source = WatchdogEventSource(tmp_path)

    source.stop()
