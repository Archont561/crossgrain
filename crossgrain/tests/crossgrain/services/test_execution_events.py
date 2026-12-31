from datetime import datetime, timedelta

from crossgrain.core import Workspace
from crossgrain.services.execution import (
    CallbackReporter,
    ExecutionService,
    RunOptions,
    TaskEvent,
    TaskEventKind,
    TaskInvocationBuilder,
    format_task_event,
)


def _assert_timing(event, *, started_at=None, terminal=True):
    assert isinstance(event.started_at, datetime)
    assert event.started_at.utcoffset() == timedelta(0)
    if started_at is not None:
        assert event.started_at == started_at
    if terminal:
        assert event.duration_ms is not None and event.duration_ms >= 0
    else:
        assert event.duration_ms is None


def test_task_invocation_builder_builds_command_and_env(demo):
    ws = Workspace(demo)
    builder = TaskInvocationBuilder(ws)
    task = ws.tasks["app:build"]

    invocation = builder.build(task, runtime_env={"EXTRA": "1"})

    assert invocation.key == "app:build"
    assert invocation.cwd == task.cwd
    assert invocation.command == task.command
    assert invocation.env["EXTRA"] == "1"
    assert invocation.env["CROSSGRAIN_OUTPUT_APP_BUNDLE"] == str(
        task.outputs["app_bundle"]["absolute"]
    )
    assert "CROSSGRAIN_INPUTS_JSON" in invocation.env
    assert "CROSSGRAIN_OUTPUTS_JSON" in invocation.env


def test_format_task_event_preserves_cli_text():
    assert (
        format_task_event(TaskEvent(TaskEventKind.RUN, "pkg:build"))
        == "run     pkg:build"
    )
    assert (
        format_task_event(TaskEvent(TaskEventKind.CACHED, "pkg:build"))
        == "cached  pkg:build"
    )
    assert (
        format_task_event(TaskEvent(TaskEventKind.DONE, "pkg:build"))
        == "done    pkg:build"
    )
    assert (
        format_task_event(TaskEvent(TaskEventKind.BLOCKED, "pkg:build"))
        == "blocked pkg:build"
    )
    assert (
        format_task_event(TaskEvent(TaskEventKind.FAILED, "pkg:build", exit_code=2))
        == "failed  pkg:build (exit 2)"
    )
    assert (
        format_task_event(
            TaskEvent(
                TaskEventKind.FAILED,
                "pkg:build",
                missing_outputs=("dist/app", "dist/lib"),
            )
        )
        == "failed  pkg:build (missing declared outputs: dist/app, dist/lib)"
    )
    assert (
        format_task_event(
            TaskEvent(TaskEventKind.FAILED, "pkg:build", error="RuntimeError: boom")
        )
        == "failed  pkg:build: RuntimeError: boom"
    )


def test_callback_reporter_adapts_structured_events():
    messages = []
    reporter = CallbackReporter(messages.append)

    reporter.report(TaskEvent(TaskEventKind.RUN, "pkg:build"))
    reporter.report(TaskEvent(TaskEventKind.DONE, "pkg:build"))

    assert messages == ["run     pkg:build", "done    pkg:build"]


def test_execution_service_accepts_structured_reporter(demo):
    ws = Workspace(demo)
    events = []

    class Recorder:
        def report(self, event):
            events.append(event)

    ok = ExecutionService(ws).run(["app:build"], 2, reporter=Recorder())

    assert ok is True
    assert [(e.kind, e.task) for e in events] == [
        (TaskEventKind.RUN, "core:build"),
        (TaskEventKind.DONE, "core:build"),
        (TaskEventKind.RUN, "app:build"),
        (TaskEventKind.DONE, "app:build"),
    ]
    for run_event, done_event in zip(events[::2], events[1::2], strict=True):
        _assert_timing(run_event, terminal=False)
        _assert_timing(done_event, started_at=run_event.started_at)


def test_exception_failure_event_includes_timing(demo):
    class ExplodingInvoker:
        def command_for(self, task):
            return task.command

        def run(self, _command, *, cwd, env):
            raise RuntimeError("invocation failed")

    events = []

    class Recorder:
        def report(self, event):
            events.append(event)

    assert not ExecutionService(Workspace(demo), invoker=ExplodingInvoker()).run(
        ["core:build"], reporter=Recorder()
    )

    run_event = next(event for event in events if event.kind is TaskEventKind.RUN)
    failed_event = next(event for event in events if event.kind is TaskEventKind.FAILED)
    assert failed_event.error == "RuntimeError: invocation failed"
    _assert_timing(run_event, terminal=False)
    _assert_timing(failed_event, started_at=run_event.started_at)


def test_cache_hit_event_includes_timing(demo):
    ws = Workspace(demo)
    events = []

    class Recorder:
        def report(self, event):
            events.append(event)

    service = ExecutionService(ws)
    assert service.run(["app:build"], fresh=True, reporter=Recorder())
    events.clear()

    assert service.run(["app:build"], reporter=Recorder())

    assert [(event.kind, event.task) for event in events] == [
        (TaskEventKind.CACHED, "core:build"),
        (TaskEventKind.CACHED, "app:build"),
    ]
    for event in events:
        _assert_timing(event)


def test_failed_task_event_includes_timing(demo, set_project_task_command):
    set_project_task_command("core", "build", 'python -c "raise SystemExit(7)"')
    events = []

    class Recorder:
        def report(self, event):
            events.append(event)

    assert not ExecutionService(Workspace(demo)).run(
        ["core:build"], reporter=Recorder()
    )

    run_event = next(event for event in events if event.kind is TaskEventKind.RUN)
    failed_event = next(event for event in events if event.kind is TaskEventKind.FAILED)
    assert failed_event.exit_code == 7
    _assert_timing(run_event, terminal=False)
    _assert_timing(failed_event, started_at=run_event.started_at)


def test_run_options_from_settings():
    settings = type("S", (), {"jobs": 4, "cache": False})()
    options = RunOptions.from_settings(settings, fresh=True)

    assert options.jobs == 4
    assert options.cache_enabled is False
    assert options.fresh is True


def test_execution_service_accepts_run_options(demo):
    ws = Workspace(demo)
    messages = []

    ok = ExecutionService(ws).run(
        ["app:build"], RunOptions(jobs=2), emit=messages.append
    )

    assert ok is True
    assert "done    app:build" in messages


def test_run_options_cache_alias_matches_cache_enabled():
    from crossgrain.services.execution import RunOptions

    options = RunOptions(jobs=1, cache_enabled=False)
    assert options.cache is False
