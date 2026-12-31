"""Closed local workflow trigger requests and explicit Git-hook matching."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from ..errors import CrossgrainError
from .workflows import GitHookContext, GitHookEvent, GitHookTrigger, WorkflowDefinition

_HOOK_CONTEXTS: dict[GitHookEvent, GitHookContext] = {
    "git-hook.pre-commit": "git-index",
    "git-hook.prepare-commit-msg": "commit-message",
    "git-hook.commit-msg": "commit-message",
    "git-hook.pre-push": "working-tree",
}


@dataclass(frozen=True)
class WorkflowTriggerRequest:
    """Immutable, explicitly targeted local trigger request.

    Hook arguments are hidden from repr/log formatting because they may contain
    local paths or other sensitive values.
    """

    source: Literal["git-hook"]
    observed_at: datetime
    workspace_identity: str
    workflow: str | None
    event: GitHookEvent
    context: GitHookContext
    arguments: tuple[str, ...] = field(repr=False)


def make_git_hook_request(
    workspace_root: Path,
    workflow: str | None,
    event: str,
    arguments: list[str] | tuple[str, ...] = (),
    *,
    observed_at: datetime | None = None,
) -> WorkflowTriggerRequest:
    """Validate Git's closed hook protocol and create one targeted request."""
    if event not in _HOOK_CONTEXTS:
        raise CrossgrainError(f"unsupported Git hook event {event!r}")
    hook_event = event  # narrowed by membership above
    if hook_event == "git-hook.pre-commit" and arguments:
        raise CrossgrainError("git-hook.pre-commit does not accept hook arguments")
    if hook_event in {"git-hook.commit-msg"} and len(arguments) != 1:
        raise CrossgrainError(
            "git-hook.commit-msg requires exactly one message-file argument"
        )
    if hook_event == "git-hook.prepare-commit-msg" and not 1 <= len(arguments) <= 3:
        raise CrossgrainError(
            "git-hook.prepare-commit-msg requires one to three hook arguments"
        )
    if hook_event == "git-hook.pre-push" and len(arguments) != 2:
        raise CrossgrainError(
            "git-hook.pre-push requires remote-name and remote-URL arguments"
        )
    if any("\x00" in argument for argument in arguments):
        raise CrossgrainError("Git hook arguments cannot contain NUL characters")
    root = workspace_root.resolve(strict=True)
    timestamp = observed_at or datetime.now(UTC)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise CrossgrainError("trigger observation time must be timezone-aware")
    return WorkflowTriggerRequest(
        source="git-hook",
        observed_at=timestamp.astimezone(UTC),
        workspace_identity=root.as_posix(),
        workflow=workflow,
        event=hook_event,
        context=_HOOK_CONTEXTS[hook_event],
        arguments=tuple(arguments),
    )


def match_git_hook_trigger(
    workflow: WorkflowDefinition, request: WorkflowTriggerRequest
) -> GitHookTrigger:
    """Require exactly one compatible declaration on the explicit target."""
    if request.workflow is not None and workflow.name != request.workflow:
        raise CrossgrainError(
            f"trigger request targets {request.workflow!r}, not {workflow.name!r}"
        )
    matches = [
        trigger
        for trigger in workflow.triggers
        if isinstance(trigger, GitHookTrigger)
        and trigger.event == request.event
        and trigger.context == request.context
    ]
    if not matches:
        raise CrossgrainError(
            f"workflow {workflow.name!r} does not declare trigger {request.event!r} "
            f"with context {request.context!r}"
        )
    if len(matches) != 1:
        identities = ", ".join(sorted(trigger.id for trigger in matches))
        raise CrossgrainError(
            f"workflow {workflow.name!r} has ambiguous {request.event!r} triggers: "
            f"{identities}"
        )
    return matches[0]


def require_safe_hook_context(request: WorkflowTriggerRequest) -> None:
    """Fail closed when exact staged-index provenance is not available."""
    if request.event == "git-hook.pre-commit":
        raise CrossgrainError(
            "pre-commit workflow dispatch requires verified exact staged-index "
            "provenance, including partial staging; this dispatcher cannot provide "
            "that context. Keep the existing staged checker; no workflow steps ran."
        )


def hook_runtime_environment(
    request: WorkflowTriggerRequest,
    *,
    environ: dict[str, str] | None = None,
    stdin_opt_in: bool = False,
) -> dict[str, str]:
    """Return additive, redacted-by-default hook metadata for child processes."""
    current = os.environ if environ is None else environ
    if current.get("CROSSGRAIN_HOOK_RUNNING") is not None:
        raise CrossgrainError("nested workflow hook dispatch is not permitted")
    values = {
        "CROSSGRAIN_HOOK_NAME": request.event.removeprefix("git-hook."),
        "CROSSGRAIN_HOOK_CONTEXT": request.context,
        "CROSSGRAIN_HOOK_ARGUMENTS_JSON": json.dumps(
            list(request.arguments), ensure_ascii=False
        ),
        "CROSSGRAIN_HOOK_RUNNING": request.event.removeprefix("git-hook."),
    }
    if stdin_opt_in:
        values["CROSSGRAIN_HOOK_STDIN_POLICY"] = "opt-in"
    collisions = sorted(set(values) & set(current))
    if collisions:
        raise CrossgrainError(
            "refusing to overwrite existing hook environment variable(s): "
            + ", ".join(collisions)
        )
    return values


__all__ = [
    "WorkflowTriggerRequest",
    "hook_runtime_environment",
    "make_git_hook_request",
    "match_git_hook_trigger",
    "require_safe_hook_context",
]
