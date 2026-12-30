from __future__ import annotations

import io

import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.event_triggers import hook_stdin_payload, select_hook_event
from crossgrain.services.planning import PlanningService
from crossgrain.services.workflow_triggers import make_git_hook_request
from crossgrain.services.workflows import validate_workflow_data


def test_event_fanout_merges_workflow_edges_into_normal_task_plan(
    workspace_factory,
) -> None:
    workspace = workspace_factory(
        tasks={
            "alpha": {
                "command": "python -c 'print(1)'",
                "triggers": [
                    {
                        "type": "git-hook",
                        "event": "git-hook.pre-push",
                        "context": "working-tree",
                    }
                ],
            },
            "beta": {"command": "python -c 'print(2)'"},
            "omega": {"command": "python -c 'print(3)'"},
        }
    )
    workflow = validate_workflow_data(
        {
            "schema_version": 1,
            "name": "push-checks",
            "triggers": [
                {
                    "id": "push",
                    "type": "git-hook",
                    "event": "git-hook.pre-push",
                    "context": "working-tree",
                }
            ],
            "jobs": {
                "first": {"steps": [{"task": "beta"}]},
                "second": {
                    "needs": ["first"],
                    "steps": [{"task": "omega"}],
                },
            },
        }
    )
    request = make_git_hook_request(
        workspace.root,
        None,
        "git-hook.pre-push",
        ["origin", "ssh://example/repo"],
    )
    selected = select_hook_event(workspace, {workflow.name: workflow}, request)
    plan = PlanningService(selected.workspace).plan_selected(list(selected.selected))

    assert set(selected.selected) == {"alpha", "beta", "omega"}
    assert selected.workflows == ("push-checks",)
    assert plan.order.index("beta") < plan.order.index("omega")
    assert set(plan.order) == {"alpha", "beta", "omega"}


def test_event_selection_rejects_workflow_shell_steps(workspace_factory) -> None:
    workspace = workspace_factory(tasks={"known": {"command": "true"}})
    workflow = validate_workflow_data(
        {
            "schema_version": 1,
            "name": "push-shell",
            "triggers": [
                {
                    "id": "push",
                    "type": "git-hook",
                    "event": "git-hook.pre-push",
                    "context": "working-tree",
                }
            ],
            "jobs": {
                "first": {
                    "steps": [{"id": "unsafe", "shell": "sh", "run": "echo unsafe"}]
                }
            },
        }
    )
    request = make_git_hook_request(
        workspace.root, None, "git-hook.pre-push", ["origin", "url"]
    )

    with pytest.raises(CrossgrainError, match="shell step"):
        select_hook_event(workspace, {workflow.name: workflow}, request)


def test_hook_stdin_replay_is_bounded_and_commit_message_reads_file(
    workspace_factory,
) -> None:
    workspace = workspace_factory(
        tasks={
            "message": {
                "command": "cat",
                "triggers": [
                    {
                        "type": "git-hook",
                        "event": "git-hook.commit-msg",
                        "context": "commit-message",
                    }
                ],
                "hook-stdin": True,
            }
        }
    )
    task = workspace.tasks["message"]
    message = workspace.root / "message with spaces.txt"
    message.write_bytes(b"feat: safely preserve\x00bytes\n")
    request = make_git_hook_request(
        workspace.root, None, "git-hook.commit-msg", [str(message)]
    )
    payload = hook_stdin_payload(
        request,
        workspace,
        ("message",),
        stdin=io.BytesIO(b"not the message"),
        root=workspace.root,
    )
    assert payload == b"feat: safely preserve\x00bytes\n"
    assert task.definition.hook_stdin is True

    oversized = make_git_hook_request(
        workspace.root, None, "git-hook.pre-push", ["origin", "url"]
    )
    with pytest.raises(CrossgrainError, match="replay limit"):
        hook_stdin_payload(
            oversized,
            workspace,
            ("message",),
            stdin=io.BytesIO(b"x" * (1_048_576 + 1)),
            root=workspace.root,
        )


def test_precommit_workflow_requires_explicit_git_index_subscribers(
    workspace_factory,
) -> None:
    workspace = workspace_factory(tasks={"not-staged-safe": {"command": "cat"}})
    workflow = validate_workflow_data(
        {
            "schema_version": 1,
            "name": "unsafe-precommit",
            "triggers": [
                {
                    "id": "precommit",
                    "type": "git-hook",
                    "event": "git-hook.pre-commit",
                    "context": "git-index",
                }
            ],
            "jobs": {
                "first": {"steps": [{"task": "not-staged-safe"}]},
            },
        }
    )
    request = make_git_hook_request(workspace.root, None, "git-hook.pre-commit")
    with pytest.raises(CrossgrainError, match="git-index context"):
        select_hook_event(workspace, {workflow.name: workflow}, request)
