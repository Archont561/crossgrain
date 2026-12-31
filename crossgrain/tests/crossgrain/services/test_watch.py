import subprocess


def test_watch_reruns_on_source_change(demo):
    import signal
    import sys
    import time

    p = subprocess.Popen(
        [
            sys.executable,
            "-u",
            "-m",
            "crossgrain",
            "run",
            "app:build",
            "--watch",
            "--interval",
            "0.1",
        ],
        cwd=demo,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        deadline = time.monotonic() + 10
        while (
            not (demo / "packages/app/generated/app.txt").exists()
            and time.monotonic() < deadline
        ):
            time.sleep(0.05)
        assert (demo / "packages/app/generated/app.txt").exists()
        # Give the watch loop time to take its baseline snapshot.
        time.sleep(0.4)
        (demo / "packages/core/src.txt").write_text("watch-update\n")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if "watch-update" in (demo / "packages/app/generated/app.txt").read_text():
                break
            time.sleep(0.1)
        assert "watch-update" in (demo / "packages/app/generated/app.txt").read_text()
    finally:
        if sys.platform == "win32":
            p.terminate()
        else:
            p.send_signal(signal.SIGINT)
        output, _ = p.communicate(timeout=5)
    assert "Change detected; rerunning." in output


def test_coalesce_events_reports_overflow_and_paths():
    from crossgrain.services.watch import WatchEvent, WatchEventKind, coalesce_events

    decision = coalesce_events(
        [
            WatchEvent(WatchEventKind.MODIFIED, "src/a.py", 1.0, "native"),
            WatchEvent(WatchEventKind.MODIFIED, "src/a.py", 1.1, "native"),
            WatchEvent(WatchEventKind.DELETED, "src/b.py", 1.2, "native"),
        ]
    )
    assert decision["changed"] is True
    assert decision["overflow"] is False
    assert decision["paths"] == ["src/a.py", "src/b.py"]
    assert decision["count"] == 3


def test_coalesce_events_overflow_forces_conservative_rerun():
    from crossgrain.services.watch import WatchEvent, WatchEventKind, coalesce_events

    decision = coalesce_events(
        [WatchEvent(WatchEventKind.OVERFLOW, None, 1.0, "native")]
    )
    assert decision["changed"] is True
    assert decision["overflow"] is True
    assert decision["paths"] == []


def test_watchdog_adapter_preserves_both_rename_names(tmp_path):
    from types import SimpleNamespace

    from crossgrain.adapters.watch_events import WatchdogEventSource, WatchEventKind

    source = WatchdogEventSource(tmp_path)
    source._handle(
        SimpleNamespace(
            event_type="moved",
            src_path=str(tmp_path / "src/old.py"),
            dest_path=str(tmp_path / "src/new.py"),
        )
    )
    event = source.drain()[0]
    assert event.kind == WatchEventKind.RENAMED
    assert event.path == "src/new.py"
    assert event.old_path == "src/old.py"

    source._handle(
        SimpleNamespace(
            event_type="moved",
            src_path=str(tmp_path / "src/outgoing.py"),
            dest_path=str(tmp_path.parent / "outside.py"),
        )
    )
    moved_out = source.drain()[0]
    assert moved_out.kind == WatchEventKind.DELETED
    assert moved_out.path == "src/outgoing.py"


def test_normalize_watch_path_and_ignore():
    from crossgrain.adapters.watch_events import _is_ignored_path, _normalize_watch_path

    root = __import__("pathlib").Path("/tmp/demo").resolve()
    assert _normalize_watch_path(root, str(root / "src/app.py")) == "src/app.py"
    assert _normalize_watch_path(root, "/tmp/other/x.py") is None
    assert _is_ignored_path(".git/config") is True
    assert _is_ignored_path(".crossgrain/cache/x") is True
    assert _is_ignored_path("src/app.py") is False
    assert _is_ignored_path(None) is False


class _FakeSource:
    def __init__(self, batches):
        self._batches = list(batches)
        self.started = 0
        self.stopped = 0

    def start(self):
        self.started += 1

    def stop(self):
        self.stopped += 1

    def drain(self):
        if self._batches:
            return self._batches.pop(0)
        return []


def _make_workspace(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
name = "demo"
projects = []

[tasks.hello]
command = "echo hi"
inputs = ["in.txt"]
outputs.out = "out.txt"
"""
    )
    in_file = tmp_path / "in.txt"
    if not in_file.exists():
        in_file.write_text("v1\n")
    from crossgrain.services.workspace import Workspace

    return Workspace(tmp_path)


def test_hybrid_backend_uses_native_events_and_reruns(tmp_path):
    """Hybrid mode: native event triggers rerun after fingerprint change."""
    from crossgrain.services.watch import WatchEvent, WatchEventKind, WatchService

    ws = _make_workspace(tmp_path)
    config = type(
        "C",
        (),
        {
            "watch_interval": 0.01,
            "watch_backend": "hybrid",
            "jobs": 1,
            "cache": False,
        },
    )()
    events = []
    warnings = []
    runs = []
    state = {"changed": False}

    batches = [
        [WatchEvent(WatchEventKind.MODIFIED, "in.txt", 1.0, "native")],
        [],
        [],
    ]

    def execute(_ws, selected, jobs, fresh, emit, cache_enabled=True):
        runs.append(list(selected))
        emit("ran")
        return True

    def load():
        if state["changed"]:
            (tmp_path / "in.txt").write_text("v2\\n")
        return _make_workspace(tmp_path)

    def resolve(_ws):
        return config

    sleeps = {"n": 0}

    def fake_sleep(_seconds):
        sleeps["n"] += 1
        if sleeps["n"] == 1:
            state["changed"] = True
        if sleeps["n"] > 6:
            raise KeyboardInterrupt()

    svc = WatchService(
        load=load,
        execute=execute,
        sleep=fake_sleep,
        emit=events.append,
        warn=warnings.append,
        event_source_factory=lambda _root: _FakeSource(batches),
        debounce_seconds=0.0,
        reconcile_interval=1000.0,  # avoid reconcile-driven rerun in this test
        now=lambda: 0.0,
    )

    ok = svc.watch(ws, "hello", None, config, resolve, True, False)
    assert ok is True
    assert any("Change detected; rerunning." == e for e in events)
    assert runs
    assert warnings == []


def test_overflow_triggers_conservative_rerun_even_without_fingerprint_change(tmp_path):
    from crossgrain.services.watch import WatchEvent, WatchEventKind, WatchService

    ws = _make_workspace(tmp_path)
    config = type(
        "C",
        (),
        {"watch_interval": 0.01, "watch_backend": "hybrid", "jobs": 1, "cache": False},
    )()
    events = []
    warnings = []
    runs = []

    # Overflow event but no actual file/fingerprint change.
    batches = [[WatchEvent(WatchEventKind.OVERFLOW, None, 1.0, "native")]]

    def execute(_ws, selected, jobs, fresh, emit, cache_enabled=True):
        runs.append(list(selected))
        return True

    sleeps = {"n": 0}

    def fake_sleep(_seconds):
        sleeps["n"] += 1
        if sleeps["n"] > 4:
            raise KeyboardInterrupt()

    svc = WatchService(
        load=lambda: ws,
        execute=execute,
        sleep=fake_sleep,
        emit=events.append,
        warn=warnings.append,
        event_source_factory=lambda _root: _FakeSource(batches),
        debounce_seconds=0.0,
        reconcile_interval=1000.0,
        now=lambda: 0.0,
    )

    ok = svc.watch(ws, "hello", None, config, lambda _ws: config, True, False)
    assert ok is True
    assert any("overflow" in w.lower() for w in warnings)
    assert any("Change detected; rerunning." == e for e in events)
    assert runs, "overflow must trigger conservative rerun"


def test_native_backend_falls_back_to_poll_when_watch_extra_is_missing(
    tmp_path, monkeypatch
):
    import builtins

    from crossgrain.services.watch import WatchService

    real_import = builtins.__import__

    def import_without_watchdog(name, *args, **kwargs):
        if name.startswith("watchdog"):
            raise ModuleNotFoundError("No module named 'watchdog'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", import_without_watchdog)
    ws = _make_workspace(tmp_path)
    config = type(
        "C",
        (),
        {"watch_interval": 0.01, "watch_backend": "native", "jobs": 1, "cache": False},
    )()
    events = []
    warnings = []

    sleeps = {"n": 0}

    def fake_sleep(_seconds):
        sleeps["n"] += 1
        if sleeps["n"] > 2:
            raise KeyboardInterrupt()

    svc = WatchService(
        load=lambda: ws,
        execute=lambda *a, **k: True,
        sleep=fake_sleep,
        emit=events.append,
        warn=warnings.append,
    )
    ok = svc.watch(ws, "hello", None, config, lambda _ws: config, True, False)
    assert ok is True
    assert any("falling back to polling" in w for w in warnings)
    assert any("crossgrain[watch]" in w for w in warnings)


def test_poll_backend_parity_reruns_on_change(tmp_path):
    """Poll backend remains the baseline and reruns on fingerprint change."""
    from crossgrain.services.watch import WatchService

    ws = _make_workspace(tmp_path)
    config = type(
        "C",
        (),
        {"watch_interval": 0.01, "watch_backend": "poll", "jobs": 1, "cache": False},
    )()
    events = []
    runs = []
    states = {"changed": False}

    def load():
        if states["changed"]:
            (tmp_path / "in.txt").write_text("v2\n")
        return _make_workspace(tmp_path)

    def execute(_ws, selected, jobs, fresh, emit, cache_enabled=True):
        runs.append(list(selected))
        return True

    sleeps = {"n": 0}

    def fake_sleep(_seconds):
        sleeps["n"] += 1
        if sleeps["n"] == 1:
            states["changed"] = True
        if sleeps["n"] > 4:
            raise KeyboardInterrupt()

    svc = WatchService(
        load=load,
        execute=execute,
        sleep=fake_sleep,
        emit=events.append,
        warn=lambda _m: None,
    )
    ok = svc.watch(ws, "hello", None, config, lambda _ws: config, True, False)
    assert ok is True
    assert any("Change detected; rerunning." == e for e in events)
    assert runs


def test_watch_backend_unknown_falls_back_to_poll(tmp_path):
    from crossgrain.services.watch import WatchService

    ws = _make_workspace(tmp_path)
    config = type(
        "C",
        (),
        {"watch_interval": 0.01, "watch_backend": "bogus", "jobs": 1, "cache": False},
    )()
    warnings = []
    sleeps = {"n": 0}

    def fake_sleep(_seconds):
        sleeps["n"] += 1
        if sleeps["n"] > 2:
            raise KeyboardInterrupt()

    svc = WatchService(
        load=lambda: ws,
        execute=lambda *a, **k: True,
        sleep=fake_sleep,
        emit=lambda _m: None,
        warn=warnings.append,
    )
    ok = svc.watch(ws, "hello", None, config, lambda _ws: config, True, False)
    assert ok is True
    assert any("unknown backend" in w and "poll" in w for w in warnings)


# Bench notes (manual / portability):
# - Poll baseline: rerun latency is bounded below by watch_interval and one full
#   fingerprint snapshot per interval (see services/cache.py + test above).
# - Hybrid/native: event-to-rerun latency is bounded by watch_interval/debounce
#   plus fingerprint snapshot on the rerun path; native delivery depends on the
#   OS backend (inotify/FSEvents/ReadDirectoryChangesW via watchdog when
#   installed). Overflow/loss is handled by conservative rerun (hybrid also
#   reconciles periodically).
# - Portability: this prototype keeps poll as the portable default; native
#   backend is optional and falls back to polling with a warning when watchdog
#   is unavailable. Linux CI exercises the poll path; native watcher behavior
#   should be validated on macOS/Windows when watchdog is present.


def test_workflow_path_watch_coalesces_bursts_and_records_rename_delete(tmp_path):
    from crossgrain.services.watch import WatchEvent, WatchEventKind, WatchService

    root = tmp_path
    (root / "src").mkdir()
    old = root / "src/old.py"
    deleted = root / "src/deleted.py"
    new = root / "src/new.py"
    old.write_text("old")
    deleted.write_text("gone")
    events = [
        WatchEvent(WatchEventKind.RENAMED, "src/new.py", 1.0, "native", "src/old.py"),
        WatchEvent(WatchEventKind.DELETED, "src/deleted.py", 1.1, "native"),
        WatchEvent(WatchEventKind.MODIFIED, "src/new.py", 1.2, "native"),
        WatchEvent(WatchEventKind.MODIFIED, "src/new.py", 1.3, "native"),
    ]
    batches = [events]
    source = _FakeSource(batches)
    calls = []
    sleeps = {"count": 0}

    def sleep(_seconds):
        sleeps["count"] += 1
        if sleeps["count"] == 1:
            old.rename(new)
            deleted.unlink()
        if sleeps["count"] > 2:
            raise KeyboardInterrupt

    config = type("C", (), {"watch_interval": 0.01, "watch_backend": "hybrid"})()
    service = WatchService(
        load=lambda: None,
        execute=lambda *a, **k: True,
        sleep=sleep,
        emit=lambda _message: None,
        warn=lambda _message: None,
        event_source_factory=lambda _root: source,
        debounce_seconds=0.0,
        reconcile_interval=1000.0,
        now=lambda: 0.0,
    )
    ok = service.watch_files(
        type("W", (), {"root": root})(),
        ["src/**/*.py"],
        [],
        config,
        lambda paths, full: calls.append((paths, full)) or True,
    )
    assert ok is False  # cancellation is never reported as success
    assert len(calls) == 2  # initial dispatch plus one coalesced burst
    assert calls[1] == (["src/deleted.py", "src/new.py", "src/old.py"], False)
    assert source.stopped == 1


def test_workflow_path_watch_overflow_forces_full_dispatch(tmp_path):
    from crossgrain.services.watch import WatchEvent, WatchEventKind, WatchService

    (tmp_path / "src").mkdir()
    source = _FakeSource([[WatchEvent(WatchEventKind.OVERFLOW, None, 1.0, "native")]])
    sleeps = {"count": 0}

    def sleep(_seconds):
        sleeps["count"] += 1
        if sleeps["count"] > 2:
            raise KeyboardInterrupt

    config = type("C", (), {"watch_interval": 0.01, "watch_backend": "hybrid"})()
    warnings, calls = [], []
    service = WatchService(
        load=lambda: None,
        execute=lambda *a, **k: True,
        sleep=sleep,
        emit=lambda _message: None,
        warn=warnings.append,
        event_source_factory=lambda _root: source,
        debounce_seconds=0.0,
        reconcile_interval=1000.0,
        now=lambda: 0.0,
    )
    ok = service.watch_files(
        type("W", (), {"root": tmp_path})(),
        ["src/*.py"],
        [],
        config,
        lambda paths, full: calls.append((paths, full)) or True,
    )
    assert ok is False
    assert calls == [([], True), ([], True)]
    assert any("overflow" in warning for warning in warnings)


def test_workflow_path_watch_retains_changes_during_serial_run(tmp_path):
    from crossgrain.services.watch import WatchEvent, WatchEventKind, WatchService

    (tmp_path / "src").mkdir()
    target = tmp_path / "src/input.txt"
    target.write_text("before")
    source = _FakeSource(
        [
            [WatchEvent(WatchEventKind.MODIFIED, "src/input.txt", 1.0, "native")],
            [WatchEvent(WatchEventKind.MODIFIED, "src/input.txt", 2.0, "native")],
        ]
    )
    sleep_count, active, max_active, calls = {"n": 0}, {"v": False}, {"v": 0}, []

    def sleep(_seconds):
        sleep_count["n"] += 1
        if sleep_count["n"] > 4:
            raise KeyboardInterrupt

    def dispatch(paths, full):
        assert not active["v"]
        active["v"] = True
        max_active["v"] = max(max_active["v"], int(active["v"]))
        calls.append((paths, full))
        if len(calls) == 1:
            target.write_text("during initial execution")
        active["v"] = False
        return True

    config = type("C", (), {"watch_interval": 0.01, "watch_backend": "hybrid"})()
    service = WatchService(
        load=lambda: None,
        execute=lambda *a, **k: True,
        sleep=sleep,
        emit=lambda _message: None,
        warn=lambda _message: None,
        event_source_factory=lambda _root: source,
        debounce_seconds=0.0,
        reconcile_interval=1000.0,
        now=lambda: 0.0,
    )
    result = service.watch_files(
        type("W", (), {"root": tmp_path})(), ["src/*.txt"], [], config, dispatch
    )
    assert result is False
    assert len(calls) >= 2
    assert calls[1][0] == ["src/input.txt"]
    assert max_active["v"] == 1


def test_workflow_path_watch_cancellation_during_dispatch_is_failure(tmp_path):
    from crossgrain.services.watch import WatchService

    source = _FakeSource([])
    config = type("C", (), {"watch_interval": 0.01, "watch_backend": "hybrid"})()
    service = WatchService(
        load=lambda: None,
        execute=lambda *a, **k: True,
        sleep=lambda _seconds: None,
        emit=lambda _message: None,
        warn=lambda _message: None,
        event_source_factory=lambda _root: source,
    )

    def cancelled(_paths, _full):
        raise KeyboardInterrupt

    result = service.watch_files(
        type("W", (), {"root": tmp_path})(), ["src/*.py"], [], config, cancelled
    )
    assert result is False
    assert source.stopped == 1


def test_workflow_path_watch_polls_for_during_run_mutations(tmp_path):
    from crossgrain.services.watch import WatchService

    (tmp_path / "src").mkdir()
    target = tmp_path / "src/input.txt"
    target.write_text("v1")
    config = type("C", (), {"watch_interval": 0.01, "watch_backend": "poll"})()
    ticks, calls = {"n": 0}, []

    def sleep(_seconds):
        ticks["n"] += 1
        if ticks["n"] == 1:
            target.write_text("v2")
        if ticks["n"] > 2:
            raise KeyboardInterrupt

    service = WatchService(
        load=lambda: None,
        execute=lambda *a, **k: True,
        sleep=sleep,
        emit=lambda _message: None,
        warn=lambda _message: None,
    )
    result = service.watch_files(
        type("W", (), {"root": tmp_path})(),
        ["src/*.txt"],
        [],
        config,
        lambda paths, full: calls.append((paths, full)) or True,
    )
    assert result is False
    assert calls[:2] == [([], True), (["src/input.txt"], False)]


def test_watch_options_from_settings():
    from crossgrain.services.watch import WatchOptions

    settings = type(
        "S",
        (),
        {"jobs": 2, "cache": False, "watch_interval": 0.5, "watch_backend": "hybrid"},
    )()
    options = WatchOptions.from_settings(settings, fresh=True)

    assert options.jobs == 2
    assert options.cache is False
    assert options.watch_interval == 0.5
    assert options.watch_backend == "hybrid"
    assert options.fresh is True


def test_watch_options_cache_enabled_alias_matches_cache():
    from crossgrain.services.watch import WatchOptions

    options = WatchOptions(cache=False)
    assert options.cache_enabled is False
