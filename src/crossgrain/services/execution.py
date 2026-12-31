"""Run task DAGs using the process adapter and cache service."""

from __future__ import annotations

import concurrent.futures
import json
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Any

from ..adapters.processes import run_shell, shell_quote
from ..domain import Task, WorkspaceView
from ..domain_utils import token
from ..errors import CrossgrainError
from .cache import CacheService
from .graph import GraphService
from .planning import PlanningService
from .settings import effective_settings


class TaskCommandInvoker:
    """Build and execute a task command (shell or Pixi-wrapped)."""

    def command_for(self, task: Task) -> str:
        command = task.command
        pixi_options = task.definition.pixi
        if (
            pixi_options is not None
            and os.environ.get("PIXI_ENVIRONMENT_NAME") != pixi_options.environment
        ):
            pixi_executable = shell_quote(os.environ["PIXI_EXE"])
            environment_option = shell_quote(
                "--environment=" + pixi_options.environment
            )
            locked_option = " --locked" if pixi_options.locked else ""
            command = (
                f"{pixi_executable} run{locked_option} "
                f"{environment_option} -- {command}"
            )
        return command

    def run(
        self,
        command: str,
        *,
        cwd,
        env: dict[str, str],
        stdin: bytes | None = None,
    ) -> int:
        if stdin is None:
            return run_shell(command, cwd=cwd, env=env)
        return run_shell(command, cwd=cwd, env=env, stdin=stdin)


@dataclass(frozen=True)
class TaskInvocation:
    """A ready-to-run task command with its resolved environment."""

    task: Task
    command: str
    env: dict[str, str]

    @property
    def key(self) -> str:
        return self.task.key

    @property
    def cwd(self) -> Path:
        return self.task.cwd


class TaskInvocationBuilder:
    """Build task invocations (command + environment) for execution."""

    def __init__(
        self, workspace: WorkspaceView, invoker: TaskCommandInvoker | None = None
    ):
        self.workspace = workspace
        self.invoker = invoker or TaskCommandInvoker()

    def build(
        self, task: Task, runtime_env: dict[str, str] | None = None
    ) -> TaskInvocation:
        """Build a runnable invocation for one task."""
        return TaskInvocation(
            task=task,
            command=self.invoker.command_for(task),
            env=self.task_env(task, runtime_env),
        )

    def task_env(
        self, task: Task, runtime_env: dict[str, str] | None
    ) -> dict[str, str]:
        """Build the process environment for one task invocation."""
        ws = self.workspace
        env = os.environ.copy()
        env.update(task.env)
        env.update(runtime_env or {})
        for name, out in task.outputs.items():
            env["CROSSGRAIN_OUTPUT_" + token(name)] = str(out["absolute"])
        inputs = {}
        for dep in task.deps:
            for name, out in ws.tasks[dep].outputs.items():
                value = str(out["absolute"])
                env["CROSSGRAIN_INPUT_" + token(name)] = value
                inputs[name] = {
                    "path": value,
                    "producer": dep,
                    "role": out.get("role"),
                    "format": out.get("format"),
                }
        env["CROSSGRAIN_INPUTS_JSON"] = json.dumps(inputs)
        env["CROSSGRAIN_OUTPUTS_JSON"] = json.dumps(
            {
                name: {
                    "path": str(out["absolute"]),
                    "role": out.get("role"),
                    "format": out.get("format"),
                }
                for name, out in task.outputs.items()
            }
        )
        return env


class TaskEventKind(str, Enum):
    """Structured execution lifecycle events."""

    RUN = "run"
    CACHED = "cached"
    DONE = "done"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class TaskEvent:
    """A structured task event with optional run timing metadata.

    ``task`` is the stable full task key. ``started_at`` is an aware UTC
    timestamp. Terminal run and cache-hit events report ``duration_ms`` as
    elapsed wall time in milliseconds, measured with a monotonic clock from
    the start of task handling (including cache lookup). A RUN event carries
    the same start timestamp and leaves duration unset.
    """

    kind: TaskEventKind
    task: str
    exit_code: int | None = None
    missing_outputs: tuple[str, ...] = ()
    error: str | None = None
    started_at: datetime | None = None
    duration_ms: float | None = None


def format_task_event(event: TaskEvent) -> str:
    """Render a task event using the stable CLI text format."""
    if event.kind is TaskEventKind.RUN:
        return f"run     {event.task}"
    if event.kind is TaskEventKind.CACHED:
        return f"cached  {event.task}"
    if event.kind is TaskEventKind.DONE:
        return f"done    {event.task}"
    if event.kind is TaskEventKind.BLOCKED:
        return f"blocked {event.task}"
    if event.missing_outputs:
        return (
            f"failed  {event.task} "
            f"(missing declared outputs: {', '.join(event.missing_outputs)})"
        )
    if event.exit_code is not None:
        return f"failed  {event.task} (exit {event.exit_code})"
    if event.error:
        return f"failed  {event.task}: {event.error}"
    return f"failed  {event.task}"


class ExecutionReporter:
    """Receives structured execution events."""

    def report(self, event: TaskEvent) -> None:
        raise NotImplementedError


class NullReporter(ExecutionReporter):
    """Drops execution events."""

    def report(self, _event: TaskEvent) -> None:
        return None


class CallbackReporter(ExecutionReporter):
    """Adapts structured events to the legacy string callback."""

    def __init__(self, emit: Callable[[str], Any]):
        self._emit = emit

    def report(self, event: TaskEvent) -> None:
        self._emit(format_task_event(event))


@dataclass(frozen=True)
class RunOptions:
    """Execution options for a task run."""

    jobs: int = 1
    fresh: bool = False
    cache_enabled: bool | None = None

    @property
    def cache(self) -> bool | None:
        """Alias for cache_enabled (matches settings/watch config naming)."""
        return self.cache_enabled

    @classmethod
    def from_settings(cls, settings: Any, *, fresh: bool = False) -> RunOptions:
        """Build run options from resolved workspace settings."""
        return cls(jobs=settings.jobs, fresh=fresh, cache_enabled=settings.cache)


class ExecutionService:
    """Execute a plan and send status messages to a caller-owned callback."""

    def __init__(
        self, workspace: WorkspaceView, invoker: TaskCommandInvoker | None = None
    ):
        self.workspace = workspace
        self.invoker = invoker or TaskCommandInvoker()
        self._builder = TaskInvocationBuilder(workspace, self.invoker)

    def run(
        self,
        selected: list[str],
        jobs: int | RunOptions = 1,
        fresh: bool = False,
        emit=None,
        *,
        cache_enabled: bool | None = None,
        runtime_env: dict[str, str] | None = None,
        hook_stdin: bytes | None = None,
        reporter: ExecutionReporter | None = None,
    ) -> bool:
        if isinstance(jobs, RunOptions):
            options = jobs
            jobs = options.jobs
            fresh = options.fresh
            cache_enabled = options.cache_enabled
        ws = self.workspace
        if reporter is None:
            reporter = CallbackReporter(emit) if emit is not None else NullReporter()
        if runtime_env:
            cache_enabled = (
                False  # runtime overrides are not part of cache fingerprints
            )
        graph = GraphService(ws)
        order = list(PlanningService(ws, graph).plan_selected(selected).order)
        self._validate_runtime(order, selected, runtime_env)

        states = {}
        if cache_enabled is None:
            cache_enabled = effective_settings(ws.manifest.settings).cache
        cache = CacheService(ws, cache_enabled)
        lock = threading.Lock()

        def report(event: TaskEvent) -> None:
            with lock:
                reporter.report(event)

        def duration_since(started_ns: int) -> float:
            return (time.perf_counter_ns() - started_ns) / 1_000_000

        def run_task(t, ticket, started_at, started_ns):
            k = t.key
            invocation = self._builder.build(t, runtime_env)
            report(TaskEvent(TaskEventKind.RUN, k, started_at=started_at))
            hook_dispatch = (runtime_env or {}).get(
                "CROSSGRAIN_HOOK_STDIN_POLICY"
            ) == "opt-in"
            if hook_dispatch:
                task_stdin = hook_stdin if t.definition.hook_stdin else b""
            else:
                task_stdin = hook_stdin if t.definition.hook_stdin else None
            run_kwargs = {"cwd": invocation.cwd, "env": invocation.env}
            if task_stdin is None:
                code = self.invoker.run(invocation.command, **run_kwargs)
            else:
                code = self.invoker.run(
                    invocation.command, **run_kwargs, stdin=task_stdin
                )
            if code:
                report(
                    TaskEvent(
                        TaskEventKind.FAILED,
                        k,
                        exit_code=code,
                        started_at=started_at,
                        duration_ms=duration_since(started_ns),
                    )
                )
                return False
            absent = [n for n, o in t.outputs.items() if not o["absolute"].exists()]
            if absent:
                report(
                    TaskEvent(
                        TaskEventKind.FAILED,
                        k,
                        missing_outputs=tuple(absent),
                        started_at=started_at,
                        duration_ms=duration_since(started_ns),
                    )
                )
                return False
            if ticket:
                cache.store(ticket, t)
            report(
                TaskEvent(
                    TaskEventKind.DONE,
                    k,
                    started_at=started_at,
                    duration_ms=duration_since(started_ns),
                )
            )
            return True

        def execute(k):
            started_at = datetime.now(UTC)
            started_ns = time.perf_counter_ns()
            t = ws.tasks[k]
            try:
                ticket = cache.ticket(t, compute_fingerprint=False)
                if ticket is None:
                    return run_task(t, None, started_at, started_ns)
                with cache.locked(ticket):
                    # Another process may have completed or inputs may have changed
                    # while this invocation waited for the per-task lock.
                    ticket = cache.refresh(ticket, t, ws)
                    if not fresh and cache.hit(ticket, t):
                        report(
                            TaskEvent(
                                TaskEventKind.CACHED,
                                k,
                                started_at=started_at,
                                duration_ms=duration_since(started_ns),
                            )
                        )
                        return True
                    # Failed or stale executions must never leave a reusable record.
                    cache.invalidate(ticket)
                    return run_task(t, ticket, started_at, started_ns)
            except Exception as error:  # noqa: BLE001 - task failures become events
                report(
                    TaskEvent(
                        TaskEventKind.FAILED,
                        k,
                        error=f"{type(error).__name__}: {error}",
                        started_at=started_at,
                        duration_ms=duration_since(started_ns),
                    )
                )
                return False

        pending = set(order)
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            try:
                running = {}
                while pending or running:
                    for k in order:
                        if k not in pending:
                            continue
                        deps = graph.task_prerequisites(k)
                        if any(states.get(d) in ("failed", "blocked") for d in deps):
                            states[k] = "blocked"
                            pending.remove(k)
                            report(TaskEvent(TaskEventKind.BLOCKED, k))
                            continue
                        if (
                            all(states.get(d) == "success" for d in deps)
                            and len(running) < jobs
                        ):
                            pending.remove(k)
                            running[pool.submit(execute, k)] = k
                    if running:
                        done, _ = concurrent.futures.wait(
                            running, return_when=concurrent.futures.FIRST_COMPLETED
                        )
                        for f in done:
                            k = running.pop(f)
                            try:
                                states[k] = "success" if f.result() else "failed"
                            except Exception as e:  # noqa: BLE001
                                report(
                                    TaskEvent(
                                        TaskEventKind.FAILED,
                                        k,
                                        error=f"{type(e).__name__}: {e}",
                                    )
                                )
                                states[k] = "failed"
                    elif pending:
                        raise CrossgrainError("scheduler stalled")
            except KeyboardInterrupt:
                cancel = getattr(self.invoker, "cancel", None)
                if callable(cancel):
                    cancel()
                raise
        return all(v == "success" for v in states.values())

    def _validate_runtime(
        self,
        order: list[str],
        selected: list[str],
        runtime_env: dict[str, str] | None,
    ) -> None:
        self._validate_require_env(order, selected, runtime_env)
        self._validate_pixi_task_options(order, runtime_env)

    def _validate_require_env(
        self,
        order: list[str],
        selected: list[str],
        runtime_env: dict[str, str] | None,
    ) -> None:
        ws = self.workspace
        required = {}
        for key in order:
            task = ws.tasks[key]
            expected = task.definition.require_env
            if expected is not None:
                required.setdefault(expected, []).append(key)
        if len(required) > 1:
            details = "; ".join(
                f"{name!r}: {', '.join(keys)}" for name, keys in required.items()
            )
            raise CrossgrainError(
                "incompatible Pixi environment requirements in task graph: "
                + details
                + ". Run separate compatible task graphs."
            )
        if required:
            expected, keys = next(iter(required.items()))
            actual = os.environ.get("PIXI_ENVIRONMENT_NAME")
            if actual != expected:
                selector = (
                    shell_quote(selected[0]) if len(selected) == 1 else "<selector>"
                )
                environment_option = shell_quote("--environment=" + expected)
                raise CrossgrainError(
                    f"{', '.join(keys)} require Pixi environment {expected!r}; "
                    f"current environment is {actual!r}. "
                    f"Run: pixi run --locked {environment_option} crossgrain run {selector}"
                )
            for key in order:
                task = ws.tasks[key]
                if task.definition.require_env is not None:
                    for overrides in (task.env, runtime_env or {}):
                        if (
                            "PIXI_ENVIRONMENT_NAME" in overrides
                            and overrides["PIXI_ENVIRONMENT_NAME"] != expected
                        ):
                            raise CrossgrainError(
                                f"{key}: task or runtime environment cannot override the required PIXI_ENVIRONMENT_NAME"
                            )

    def _validate_pixi_task_options(
        self, order: list[str], runtime_env: dict[str, str] | None
    ) -> None:
        ws = self.workspace
        actual_environment = os.environ.get("PIXI_ENVIRONMENT_NAME")
        for key in order:
            task = ws.tasks[key]
            target_environment = (
                task.definition.pixi.environment
                if task.definition.pixi is not None
                else None
            )
            if target_environment is not None:
                for overrides in (task.env, runtime_env or {}):
                    if (
                        "PIXI_ENVIRONMENT_NAME" in overrides
                        and overrides["PIXI_ENVIRONMENT_NAME"] != target_environment
                    ):
                        raise CrossgrainError(
                            f"{key}: task or runtime environment cannot override the target PIXI_ENVIRONMENT_NAME"
                        )
        alternate_environment_tasks = [
            key
            for key in order
            if ws.tasks[key].definition.pixi is not None
            and ws.tasks[key].definition.pixi.environment != actual_environment
        ]
        if alternate_environment_tasks and not os.environ.get("PIXI_EXE"):
            required_environment = ws.tasks[
                alternate_environment_tasks[0]
            ].definition.pixi.environment
            raise CrossgrainError(
                f"tasks require Pixi environment {required_environment!r}, but PIXI_EXE is not set; "
                "run Crossgrain from a Pixi-managed environment"
            )


def run(
    ws: WorkspaceView,
    selected: list[str],
    jobs: int | RunOptions,
    fresh: bool = False,
    emit=None,
    *,
    cache_enabled: bool | None = None,
    runtime_env: dict[str, str] | None = None,
    hook_stdin: bytes | None = None,
) -> bool:
    """Functional service entry point for callers and the compatibility facade."""
    return ExecutionService(ws).run(
        selected,
        jobs,
        fresh,
        emit,
        cache_enabled=cache_enabled,
        runtime_env=runtime_env,
        hook_stdin=hook_stdin,
    )
