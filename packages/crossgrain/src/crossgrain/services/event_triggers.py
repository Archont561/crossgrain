"""Resolve event-triggered tasks and workflows into the normal task DAG."""

from __future__ import annotations

import copy
import itertools
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from ..domain import TaskKey, WorkspaceView
from ..errors import CrossgrainError
from .workflow_triggers import WorkflowTriggerRequest
from .workflows import GitHookTrigger, WorkflowDefinition


@dataclass(frozen=True)
class HookEventSelection:
    """One event's matched subscriptions and merged workspace task graph."""

    workspace: WorkspaceView
    selected: tuple[str, ...]
    workflows: tuple[str, ...]


def select_hook_event(
    workspace: WorkspaceView,
    workflows: dict[str, WorkflowDefinition],
    request: WorkflowTriggerRequest,
) -> HookEventSelection:
    """Collect every task/workflow subscriber and preserve workflow task edges.

    Git-hook workflows must currently be task-only and have no required runtime
    inputs. This lets all subscribers share one prerequisite-first Crossgrain
    task graph instead of creating a second workflow scheduler.
    """
    direct = {
        key
        for key, task in workspace.tasks.items()
        if any(
            trigger.event == request.event and trigger.context == request.context
            for trigger in task.definition.triggers
        )
    }
    selected = set(direct)
    matched_workflows: list[str] = []
    added_edges: dict[str, set[str]] = {}

    for name, workflow in sorted(workflows.items()):
        matches = [
            trigger
            for trigger in workflow.triggers
            if isinstance(trigger, GitHookTrigger)
            and trigger.event == request.event
            and trigger.context == request.context
        ]
        if not matches:
            continue
        if len(matches) != 1:
            identities = ", ".join(sorted(trigger.id for trigger in matches))
            raise CrossgrainError(
                f"workflow {name!r} has ambiguous {request.event!r} triggers: {identities}"
            )
        if workflow.inputs:
            raise CrossgrainError(
                f"workflow {name!r} has workflow inputs and cannot be dispatched "
                "without explicit hook input bindings"
            )

        jobs: dict[str, list[str]] = {}
        for job_name, job in workflow.jobs.items():
            if job.inputs or job.outputs:
                raise CrossgrainError(
                    f"workflow {name!r} job {job_name!r} has input/output bindings; "
                    "hook fan-out currently accepts task-only jobs"
                )
            task_keys: list[str] = []
            for step in job.steps:
                if step.task is None:
                    raise CrossgrainError(
                        f"workflow {name!r} job {job_name!r} contains a shell step; "
                        "hook fan-out currently accepts task-only workflows"
                    )
                key = TaskKey.parse(step.task).value
                if key not in workspace.tasks:
                    raise CrossgrainError(
                        f"workflow {name!r} references unknown task {step.task!r}"
                    )
                task_keys.append(key)
            jobs[job_name] = task_keys

        for job_name, job in workflow.jobs.items():
            current = jobs[job_name]
            for previous, task_key in itertools.pairwise(current):
                added_edges.setdefault(task_key, set()).add(previous)
            for dependency in job.needs:
                for task_key in current:
                    added_edges.setdefault(task_key, set()).update(jobs[dependency])
            selected.update(current)
        matched_workflows.append(name)

    if request.event == "git-hook.pre-commit" and selected:
        for key in sorted(selected):
            task = workspace.tasks[key]
            if not any(
                trigger.event == request.event and trigger.context == request.context
                for trigger in task.definition.triggers
            ):
                raise CrossgrainError(
                    f"pre-commit subscriber task {key!r} does not declare the "
                    "git-index context; refusing to run without staged-content provenance"
                )

    if not selected:
        return HookEventSelection(workspace, (), ())

    merged = copy.copy(workspace)
    merged.tasks = {key: copy.copy(task) for key, task in workspace.tasks.items()}
    for key, task in merged.tasks.items():
        task.workflow_deps = list(getattr(task, "workflow_deps", []))
        task.workflow_deps.extend(sorted(added_edges.get(key, set())))
    return HookEventSelection(
        merged,
        tuple(sorted(selected)),
        tuple(matched_workflows),
    )


_MAX_HOOK_STDIN = 1_048_576


def _read_bounded(stream: BinaryIO, limit: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    while size <= limit:
        chunk = stream.read(min(64 * 1024, limit + 1 - size))
        if not chunk:
            break
        chunks.append(chunk)
        size += len(chunk)
    return b"".join(chunks)


def hook_stdin_payload(
    request: WorkflowTriggerRequest,
    selected_workspace: WorkspaceView,
    selected: tuple[str, ...],
    *,
    stdin: BinaryIO,
    root: Path,
) -> bytes | None:
    """Read hook input once for opted-in tasks, with a bounded replay payload."""
    opted_in = any(
        selected_workspace.tasks[key].definition.hook_stdin for key in selected
    )
    if not opted_in:
        return None

    if request.event in {
        "git-hook.prepare-commit-msg",
        "git-hook.commit-msg",
    }:
        if not request.arguments:
            raise CrossgrainError(f"{request.event} has no message-file argument")
        message_path = Path(request.arguments[0])
        if not message_path.is_absolute():
            message_path = root / message_path
        try:
            resolved = message_path.resolve(strict=True)
            if not resolved.is_file():
                raise CrossgrainError(
                    "commit-message hook argument is not a regular file"
                )
            with resolved.open("rb") as message:
                payload = message.read(_MAX_HOOK_STDIN + 1)
        except OSError as exc:
            raise CrossgrainError(
                f"cannot read commit-message hook file: {exc}"
            ) from exc
    else:
        try:
            payload = _read_bounded(stdin, _MAX_HOOK_STDIN)
        except OSError as exc:
            raise CrossgrainError(f"cannot read Git hook stdin: {exc}") from exc

    if len(payload) > _MAX_HOOK_STDIN:
        raise CrossgrainError(
            f"hook stdin exceeds the {_MAX_HOOK_STDIN}-byte replay limit"
        )
    return payload


__all__ = ["HookEventSelection", "hook_stdin_payload", "select_hook_event"]
