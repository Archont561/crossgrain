from __future__ import annotations

import json
from pathlib import Path

import pytest
import tomlkit
import yaml
from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def _hook_workflow(demo: Path, *, event: str, context: str, duplicates: int = 1):
    manifest_path = demo / "crossgrain.toml"
    manifest = tomlkit.parse(manifest_path.read_text(encoding="utf-8"))
    manifest["tasks"]["hook-marker"] = {"command": 'python -c "pass"'}
    manifest_path.write_text(tomlkit.dumps(manifest), encoding="utf-8")
    workflow_path = demo / ".crossgrain/workflows/hook-check.yaml"
    workflow_path.parent.mkdir(parents=True, exist_ok=True)
    triggers = "\n".join(
        f"  - id: hook-{index}\n    type: git-hook\n    event: {event}\n    context: {context}"
        for index in range(duplicates)
    )
    workflow_path.write_text(
        f"""schema_version: 1
name: hook-check
triggers:
{triggers}
jobs:
  check:
    steps:
      - task: hook-marker
""",
        encoding="utf-8",
    )
    return workflow_path


def test_git_hook_dispatch_is_explicit_and_passes_closed_context(demo, monkeypatch):
    _hook_workflow(demo, event="git-hook.commit-msg", context="commit-message")
    monkeypatch.chdir(demo)
    captured = {}

    def execute(compiled, options, *, emit=None, runtime_env=None):
        captured["compiled"] = compiled
        captured["runtime_env"] = runtime_env
        return True

    from crossgrain.cli import workflows as workflow_cli

    monkeypatch.setattr(workflow_cli, "execute_workflow", execute)
    result = NarthexTestRunner().invoke(
        app,
        [
            "workflow",
            "dispatch",
            "hook-check",
            "--event",
            "git-hook.commit-msg",
            "--hook-arg",
            "message path with spaces",
        ],
    )
    assert result.exit_code == 0, result.err
    env = captured["runtime_env"]
    assert env["CROSSGRAIN_HOOK_NAME"] == "commit-msg"
    assert env["CROSSGRAIN_HOOK_CONTEXT"] == "commit-message"
    assert json.loads(env["CROSSGRAIN_HOOK_ARGUMENTS_JSON"]) == [
        "message path with spaces"
    ]
    assert env["CROSSGRAIN_HOOK_RUNNING"] == "commit-msg"
    assert captured["compiled"].workflow.name == "hook-check"


def test_workflow_discovery_plan_and_dry_dispatch_do_not_execute(demo, monkeypatch):
    _hook_workflow(demo, event="git-hook.pre-push", context="working-tree")
    monkeypatch.chdir(demo)
    from crossgrain.cli import workflows as workflow_cli

    calls = []
    monkeypatch.setattr(
        workflow_cli,
        "execute_workflow",
        lambda *args, **kwargs: calls.append((args, kwargs)) or True,
    )
    runner = NarthexTestRunner()
    listed = runner.invoke(app, ["workflow", "list"])
    assert listed.exit_code == 0, listed.err
    assert "git-hook.pre-push" in listed.stdout
    plan = runner.invoke(app, ["workflow", "plan", "hook-check"])
    assert plan.exit_code == 0, plan.err
    dry = runner.invoke(
        app,
        [
            "--dry-run",
            "workflow",
            "dispatch",
            "hook-check",
            "--event",
            "git-hook.pre-push",
            "--hook-arg",
            "origin",
            "--hook-arg",
            "https://example.invalid/repo.git",
        ],
    )
    assert dry.exit_code == 0, dry.err
    assert calls == []


def test_pre_commit_dispatch_fails_closed_without_verified_index(demo, monkeypatch):
    _hook_workflow(demo, event="git-hook.pre-commit", context="git-index")
    monkeypatch.chdir(demo)
    from crossgrain.cli import workflows as workflow_cli

    calls = []
    monkeypatch.setattr(
        workflow_cli,
        "execute_workflow",
        lambda *args, **kwargs: calls.append((args, kwargs)) or True,
    )
    result = NarthexTestRunner().invoke(
        app,
        [
            "workflow",
            "dispatch",
            "hook-check",
            "--event",
            "git-hook.pre-commit",
        ],
    )
    assert result.exit_code != 0
    assert "verified exact staged-index provenance" in result.err
    assert "Keep the existing staged checker" in result.err
    assert calls == []


def test_hook_event_mismatch_and_ambiguous_matches_fail_preflight(demo, monkeypatch):
    _hook_workflow(
        demo, event="git-hook.commit-msg", context="commit-message", duplicates=2
    )
    monkeypatch.chdir(demo)
    from crossgrain.cli import workflows as workflow_cli

    calls = []
    monkeypatch.setattr(
        workflow_cli,
        "execute_workflow",
        lambda *args, **kwargs: calls.append((args, kwargs)) or True,
    )
    runner = NarthexTestRunner()
    mismatch = runner.invoke(
        app,
        [
            "workflow",
            "dispatch",
            "hook-check",
            "--event",
            "git-hook.pre-push",
            "--hook-arg",
            "origin",
            "--hook-arg",
            "remote-url",
        ],
    )
    assert mismatch.exit_code != 0
    assert "does not declare trigger" in mismatch.err

    ambiguous = runner.invoke(
        app,
        [
            "workflow",
            "dispatch",
            "hook-check",
            "--event",
            "git-hook.commit-msg",
            "--hook-arg",
            "message-file",
        ],
    )
    assert ambiguous.exit_code != 0
    assert "ambiguous" in ambiguous.err
    assert calls == []


def test_hook_failure_propagates_nonzero_exit(demo, monkeypatch):
    _hook_workflow(demo, event="git-hook.commit-msg", context="commit-message")
    monkeypatch.chdir(demo)
    from crossgrain.cli import workflows as workflow_cli

    monkeypatch.setattr(workflow_cli, "execute_workflow", lambda *args, **kwargs: False)
    result = NarthexTestRunner().invoke(
        app,
        [
            "workflow",
            "dispatch",
            "hook-check",
            "--event",
            "git-hook.commit-msg",
            "--hook-arg",
            "message-file",
        ],
    )
    assert result.exit_code == 1


def test_git_hook_trigger_schema_is_closed_and_context_typed():
    from crossgrain.services.workflows import (
        WorkflowValidationError,
        validate_workflow_data,
    )

    base = {
        "schema_version": 1,
        "name": "hook-schema",
        "triggers": [
            {
                "id": "pre-push",
                "type": "git-hook",
                "event": "git-hook.pre-push",
                "context": "working-tree",
            }
        ],
        "jobs": {"check": {"steps": [{"task": "hook-marker"}]}},
    }
    assert validate_workflow_data(base).triggers[0].type == "git-hook"
    invalid = [
        {
            **base,
            "triggers": [
                {
                    "id": "pre-push",
                    "type": "git-hook",
                    "event": "git-hook.pre-push",
                    "context": "git-index",
                }
            ],
        },
        {
            **base,
            "triggers": [
                {
                    **base["triggers"][0],
                    "match": "arbitrary expression",
                }
            ],
        },
    ]
    for data in invalid:
        with pytest.raises(WorkflowValidationError):
            validate_workflow_data(data)


def test_existing_lefthook_callers_and_order_remain_unchanged():
    repo = Path(__file__).resolve().parents[5]
    config = yaml.safe_load((repo / "lefthook.yml").read_text(encoding="utf-8"))
    assert [job["name"] for job in config["pre-commit"]["jobs"]] == [
        "lint-staged",
        "secrets-staged",
    ]
    assert [job["name"] for job in config["commit-msg"]["jobs"]] == ["convco"]
    assert [job["name"] for job in config["pre-push"]["jobs"]] == [
        "non-slow-tests",
        "non-slow-repo-policy-tests",
    ]
    assert [job["name"] for job in config["ci"]["jobs"]] == ["lint-changed"]


def test_git_hook_request_validates_protocol_and_env_collision(tmp_path):
    from crossgrain.errors import CrossgrainError
    from crossgrain.services.workflow_triggers import (
        hook_runtime_environment,
        make_git_hook_request,
    )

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
    assert "remote url" not in repr(request)
    with pytest.raises(CrossgrainError, match="remote-name and remote-URL"):
        make_git_hook_request(tmp_path, "hook-check", "git-hook.pre-push", ["origin"])
    with pytest.raises(CrossgrainError, match="refusing to overwrite"):
        hook_runtime_environment(
            request, environ={"CROSSGRAIN_HOOK_NAME": "parent-value"}
        )
