from __future__ import annotations

import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.workflow_triggers import (
    WorkflowTriggerRequest,
    hook_runtime_environment,
    make_git_hook_request,
    match_git_hook_trigger,
    require_safe_hook_context,
)
from crossgrain.services.workflows import (
    WorkflowValidationError,
    validate_workflow_data,
)


def _workflow(*triggers):
    return validate_workflow_data(
        {
            "schema_version": 1,
            "name": "hook-check",
            "triggers": list(triggers),
            "jobs": {"check": {"steps": [{"task": "marker"}]}},
        }
    )


def _trigger(trigger_id="push", event="git-hook.pre-push", context="working-tree"):
    return {
        "id": trigger_id,
        "type": "git-hook",
        "event": event,
        "context": context,
    }


def test_hook_request_is_immutable_typed_and_retains_ordered_arguments(tmp_path):
    request = make_git_hook_request(
        tmp_path,
        "hook-check",
        "git-hook.pre-push",
        ["origin", "remote url"],
    )
    assert request.source == "git-hook"
    assert request.observed_at.tzinfo is not None
    assert request.context == "working-tree"
    assert request.workspace_identity == tmp_path.resolve().as_posix()
    assert request.arguments == ("origin", "remote url")
    assert "remote url" not in repr(request)
    with pytest.raises((AttributeError, TypeError)):
        request.workflow = "other"


def test_hook_request_validates_event_and_hook_protocol(tmp_path):
    with pytest.raises(CrossgrainError, match="unsupported Git hook event"):
        make_git_hook_request(tmp_path, "hook-check", "git-hook.push")
    with pytest.raises(CrossgrainError, match="remote-name and remote-URL"):
        make_git_hook_request(tmp_path, "hook-check", "git-hook.pre-push", ["origin"])
    with pytest.raises(CrossgrainError, match="exactly one message-file"):
        make_git_hook_request(tmp_path, "hook-check", "git-hook.commit-msg")
    with pytest.raises(CrossgrainError, match="cannot contain NUL"):
        make_git_hook_request(
            tmp_path, "hook-check", "git-hook.commit-msg", ["message\x00file"]
        )


def test_hook_trigger_context_schema_is_closed():
    valid = _workflow(_trigger())
    assert valid.triggers[0].event == "git-hook.pre-push"
    with pytest.raises(WorkflowValidationError):
        _workflow(_trigger(context="git-index"))
    with pytest.raises(WorkflowValidationError):
        _workflow({**_trigger(), "expression": "arbitrary"})


def test_hook_match_requires_one_explicit_compatible_target(tmp_path):
    request = make_git_hook_request(
        tmp_path, "hook-check", "git-hook.pre-push", ["origin", "remote"]
    )
    matched = match_git_hook_trigger(_workflow(_trigger()), request)
    assert matched.id == "push"
    with pytest.raises(CrossgrainError, match="ambiguous.*push, push-again"):
        match_git_hook_trigger(
            _workflow(_trigger("push"), _trigger("push-again")), request
        )
    with pytest.raises(CrossgrainError, match="not 'hook-check'"):
        match_git_hook_trigger(
            _workflow(_trigger()),
            WorkflowTriggerRequest(
                source="git-hook",
                observed_at=request.observed_at,
                workspace_identity=request.workspace_identity,
                workflow="other",
                event=request.event,
                context=request.context,
                arguments=request.arguments,
            ),
        )


def test_pre_commit_requires_verified_index_before_any_dispatch(tmp_path):
    request = make_git_hook_request(tmp_path, "hook-check", "git-hook.pre-commit")
    with pytest.raises(CrossgrainError, match="verified exact staged-index provenance"):
        require_safe_hook_context(request)


def test_hook_environment_is_additive_and_refuses_recursion_or_collisions(tmp_path):
    request = make_git_hook_request(
        tmp_path,
        "hook-check",
        "git-hook.commit-msg",
        ["message with spaces"],
    )
    parent_env = {"GIT_DIR": "/repo/.git", "GIT_WORK_TREE": "/repo"}
    runtime_env = hook_runtime_environment(request, environ=parent_env)
    assert parent_env == {"GIT_DIR": "/repo/.git", "GIT_WORK_TREE": "/repo"}
    assert runtime_env["CROSSGRAIN_HOOK_NAME"] == "commit-msg"
    assert runtime_env["CROSSGRAIN_HOOK_CONTEXT"] == "commit-message"
    assert runtime_env["CROSSGRAIN_HOOK_RUNNING"] == "commit-msg"
    with pytest.raises(CrossgrainError, match="nested workflow hook dispatch"):
        hook_runtime_environment(request, environ={"CROSSGRAIN_HOOK_RUNNING": "push"})
    with pytest.raises(CrossgrainError, match="refusing to overwrite"):
        hook_runtime_environment(request, environ={"CROSSGRAIN_HOOK_NAME": "parent"})
