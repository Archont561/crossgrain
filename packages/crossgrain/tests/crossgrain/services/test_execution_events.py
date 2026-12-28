from crossgrain.core import Workspace
from crossgrain.services.execution import (
    CallbackReporter,
    ExecutionService,
    TaskEvent,
    TaskEventKind,
    TaskInvocationBuilder,
    format_task_event,
)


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


from crossgrain.services.execution import RunOptions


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
