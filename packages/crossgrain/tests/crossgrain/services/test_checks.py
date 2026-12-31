import json
import os
import sys

from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def invoke(*args):
    return NarthexTestRunner().invoke(app, list(args))


def test_checks_delegate_fail_propagation_and_commit_base(repo):
    py = json.dumps(sys.executable)
    runner = repo / "check_script.py"
    runner.write_text(
        "import os, pathlib\npathlib.Path('check-base.txt').write_text(os.environ['CROSSGRAIN_CHECK_BASE'])\n"
    )
    with (repo / "crossgrain.toml").open("a") as f:
        f.write(
            f"""\n[tasks.check]\ncommand = {json.dumps(f'{py} -c "print(123)"')}\n[tasks.check-boundaries]\ncommand = {json.dumps(f'{py} -c "import sys; sys.exit(7)"')}\n[tasks.check-commits]\ncommand = {json.dumps(f"{py} check_script.py")}\ninputs=["check_script.py"]\n[tasks.check-commits.outputs.marker]\npath="check-base.txt"\n"""
        )
    all_check = invoke("check")
    assert all_check.exit_code == 0, all_check.output
    failed = invoke("check", "boundaries")
    assert failed.exit_code == 1 and "failed" in failed.stdout
    os.environ["CROSSGRAIN_CHECK_BASE"] = "stale"
    try:
        commits = invoke("check", "commits", "--base", "hello;not-a-command")
        assert commits.exit_code == 0, commits.output
        assert (repo / "check-base.txt").read_text() == "hello;not-a-command"
        assert os.environ["CROSSGRAIN_CHECK_BASE"] == "stale"
        assert invoke("check", "commits").exit_code == 0
        assert (repo / "check-base.txt").read_text() == ""
    finally:
        del os.environ["CROSSGRAIN_CHECK_BASE"]
    assert not (repo / ".crossgrain/cache").exists()


def test_check_unconfigured_fails(repo):
    for args in [("check",), ("check", "boundaries"), ("check", "commits")]:
        result = invoke(*args)
        assert result.exit_code == 1 and "not configured" in result.output


def test_default_check_validates_workflow_task_references_before_check_tasks(repo):
    workflow_dir = repo / ".crossgrain" / "workflows"
    workflow_dir.mkdir(parents=True)
    (workflow_dir / "unknown.yml").write_text(
        "schema_version: 1\nname: unknown\njobs:\n  check:\n    steps:\n"
        "      - task: :missing-task\n",
        encoding="utf-8",
    )
    marker = repo / "check-ran.txt"
    command = json.dumps(
        f"{sys.executable} -c \"from pathlib import Path; Path('check-ran.txt').write_text('ran')\""
    )
    with (repo / "crossgrain.toml").open("a", encoding="utf-8") as manifest:
        manifest.write(f"\n[tasks.check]\ncommand = {command}\n")

    result = invoke("check")

    assert result.exit_code == 1
    assert "unknown task" in result.output
    assert not marker.exists()


def test_default_check_validates_lua_before_running_check_tasks(repo):
    workflow_dir = repo / ".crossgrain" / "workflows"
    workflow_dir.mkdir(parents=True)
    (repo / "bad.lua").write_text("not valid Lua !", encoding="utf-8")
    (workflow_dir / "bad.yml").write_text(
        "schema_version: 1\nname: bad\njobs:\n  check:\n    steps:\n"
        "      - id: invalid\n        lua:\n          script: bad.lua\n",
        encoding="utf-8",
    )
    marker = repo / "check-ran.txt"
    command = json.dumps(
        f"{sys.executable} -c \"from pathlib import Path; Path('check-ran.txt').write_text('ran')\""
    )
    with (repo / "crossgrain.toml").open("a", encoding="utf-8") as manifest:
        manifest.write(f"\n[tasks.check]\ncommand = {command}\n")

    result = invoke("check")

    assert result.exit_code == 1
    assert "invalid Lua syntax" in result.output
    assert not marker.exists()
