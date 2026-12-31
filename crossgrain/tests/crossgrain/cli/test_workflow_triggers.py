from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import tomlkit
import yaml
from crossgrain.cli import app
from narthex_cli import NarthexTestRunner

_HOOK_ENVIRONMENT_NAMES = (
    "CROSSGRAIN_HOOK_NAME",
    "CROSSGRAIN_HOOK_CONTEXT",
    "CROSSGRAIN_HOOK_ARGUMENTS_JSON",
    "CROSSGRAIN_HOOK_RUNNING",
)


def _clear_hook_environment(monkeypatch):
    """Model a fresh dispatch while tests themselves may run inside a hook."""
    for name in _HOOK_ENVIRONMENT_NAMES:
        monkeypatch.delenv(name, raising=False)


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
    # Exercise a fresh dispatch, not the outer hook environment if the test suite
    # itself is running as a hook task.
    _clear_hook_environment(monkeypatch)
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


def test_nested_git_hook_dispatch_fails_before_execution(demo, monkeypatch):
    _clear_hook_environment(monkeypatch)
    _hook_workflow(demo, event="git-hook.commit-msg", context="commit-message")
    monkeypatch.chdir(demo)
    monkeypatch.setenv("CROSSGRAIN_HOOK_RUNNING", "pre-push")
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
            "git-hook.commit-msg",
            "--hook-arg",
            "message-file",
        ],
    )
    assert result.exit_code != 0
    assert "nested workflow hook dispatch is not permitted" in result.err
    assert calls == []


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


@pytest.mark.parametrize(
    ("event", "context", "hook_args", "payload"),
    [
        (
            "git-hook.commit-msg",
            "commit-message",
            [".git/COMMIT_EDITMSG with spaces"],
            b"feat: caf\xc3\xa9\n\nBody\xc2\xa3\n",
        ),
        (
            "git-hook.pre-push",
            "working-tree",
            ["origin", "file:///tmp/remote.git"],
            b"refs/heads/main " + b"a" * 40 + b" refs/heads/main " + b"b" * 40 + b"\n",
        ),
    ],
)
def test_hook_dispatch_preserves_protocol_stdin_and_ordered_arguments(
    demo, monkeypatch, event, context, hook_args, payload
):
    """Exercise the real CLI/task subprocess path, including inherited stdin.

    For commit-msg, opening the Git message file as CLI stdin models Git's
    protocol while the opted-in task reads the original message-file argument.
    For pre-push, input is a Git ref-record stream consumed by the opted-in task.
    """
    # These cases model a fresh parent invocation; nested-dispatch refusal is
    # covered separately above.
    _clear_hook_environment(monkeypatch)
    _hook_workflow(demo, event=event, context=context)
    manifest_path = demo / "crossgrain.toml"
    manifest = tomlkit.parse(manifest_path.read_text(encoding="utf-8"))
    manifest["tasks"]["hook-marker"]["command"] = "python capture_hook.py"
    manifest_path.write_text(tomlkit.dumps(manifest), encoding="utf-8")
    (demo / "capture_hook.py").write_text(
        """import os\nimport pathlib\nimport sys\npathlib.Path('captured-hook-stdin.bin').write_bytes(sys.stdin.buffer.read())\npathlib.Path('captured-hook-arguments.json').write_text(\n    os.environ['CROSSGRAIN_HOOK_ARGUMENTS_JSON'], encoding='utf-8'\n)\n""",
        encoding="utf-8",
    )

    argv = [
        sys.executable,
        "-m",
        "crossgrain",
        "workflow",
        "dispatch",
        "hook-check",
        "--event",
        event,
    ]
    for argument in hook_args:
        argv.extend(["--hook-arg", argument])

    if event == "git-hook.commit-msg":
        message_file = demo / ".git/COMMIT_EDITMSG with spaces"
        message_file.parent.mkdir(parents=True, exist_ok=True)
        message_file.write_bytes(payload)
        with message_file.open("rb") as message_stream:
            result = subprocess.run(
                argv,
                cwd=demo,
                stdin=message_stream,
                capture_output=True,
                check=False,
            )
    else:
        result = subprocess.run(
            argv,
            cwd=demo,
            input=payload,
            capture_output=True,
            check=False,
        )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert (demo / "captured-hook-stdin.bin").read_bytes() == payload
    assert (
        json.loads((demo / "captured-hook-arguments.json").read_text(encoding="utf-8"))
        == hook_args
    )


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


def test_native_hooks_own_local_dispatch_and_ci_uses_crossgrain_workflow():
    repo = next(
        p for p in Path(__file__).resolve().parents if (p / "pixi.toml").is_file()
    )
    assert not (repo / "lefthook.yml").exists()
    workflow = yaml.safe_load((repo / ".github/workflows/ci.yml").read_text())
    assert [
        step.get("run") for step in workflow["jobs"]["check"]["steps"] if "run" in step
    ] == ["pixi run --locked crossgrain workflow run continuous-integration"]
    manifest = yaml.safe_load(
        (repo / ".crossgrain/workflows/ci.yaml").read_text(encoding="utf-8")
    )
    assert [step["task"] for step in manifest["jobs"]["check"]["steps"]] == [
        "release-ci-install-docs-deps",
        "lint-changed",
        "secrets-history",
        "check",
    ]

    manifest = tomlkit.parse((repo / "crossgrain.toml").read_text(encoding="utf-8"))
    assert manifest["tasks"]["lint-staged"]["triggers"] == [
        {"type": "git-hook", "event": "git-hook.pre-commit", "context": "git-index"}
    ]
    assert manifest["tasks"]["secrets-staged"]["triggers"] == [
        {"type": "git-hook", "event": "git-hook.pre-commit", "context": "git-index"}
    ]
    assert manifest["tasks"]["lint-commit-message"]["triggers"] == [
        {
            "type": "git-hook",
            "event": "git-hook.commit-msg",
            "context": "commit-message",
        }
    ]
    assert manifest["tasks"]["lint-commit-message"]["hook-stdin"] is True
