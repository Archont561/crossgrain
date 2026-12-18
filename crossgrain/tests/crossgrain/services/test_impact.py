import json
import subprocess

from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def invoke(*args):
    return NarthexTestRunner().invoke(app, list(args))


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True
    )


def test_impact_no_tasks_reverse_dependents_and_unknown(repo):
    with (repo / "packages/alpha/crossgrain.toml").open("a") as f:
        f.write('dependencies = ["beta"]\n')
    git(repo, "init", "-q")
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "config", "user.email", "crossgrain@example.invalid")
    git(repo, "config", "user.name", "Crossgrain Test")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "initial")
    clean = invoke("impact", "--base", "HEAD", "--json")
    assert clean.exit_code == 0 and json.loads(clean.stdout)["projects"] == []
    (repo / "packages/beta/new.txt").write_text("change", newline="\n")
    result = invoke("impact", "--base", "HEAD", "--json")
    assert result.exit_code == 0, result.output
    items = {p["project"]: p["reasons"] for p in json.loads(result.stdout)["projects"]}
    assert set(items) == {"alpha", "beta"}
    assert "dependency beta is affected" in items["alpha"]
    (repo / "outside.txt").write_text("change", newline="\n")
    result = invoke("impact", "--base", "HEAD")
    assert result.exit_code == 0 and "workspace/unknown change" in result.stdout
    assert invoke("impact", "--base", "not-a-revision").exit_code == 1


def test_impact_includes_cross_project_task_edges_and_inputs(repo):
    # No project dependency connects alpha to beta, but alpha's task reads beta.
    with (repo / "packages/alpha/crossgrain.toml").open("a") as f:
        f.write('\n[tasks.test]\ncommand="echo ok"\ninputs=["../beta/schema.txt"]\n')
    child = repo / "packages/child"
    child.mkdir()
    (child / "crossgrain.toml").write_text(
        '[project]\nname="child"\ndependencies=["alpha"]\n', newline="\n"
    )
    git(repo, "init", "-q")
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "config", "user.email", "crossgrain@example.invalid")
    git(repo, "config", "user.name", "Crossgrain Test")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "initial")
    (repo / "packages/beta/schema.txt").write_text("change", newline="\n")
    result = invoke("impact", "--base", "HEAD", "--json")
    assert result.exit_code == 0, result.output
    reasons = {
        item["project"]: item["reasons"]
        for item in json.loads(result.stdout)["projects"]
    }
    assert set(reasons) == {"alpha", "beta", "child"}
    assert any("alpha:test" in reason for reason in reasons["alpha"])
    assert "dependency alpha is affected" in reasons["child"]


def test_impact_git_ref_is_not_interpreted_as_option(repo):
    git(repo, "init", "-q")
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "config", "user.email", "crossgrain@example.invalid")
    git(repo, "config", "user.name", "Crossgrain Test")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "initial")
    result = invoke("impact", "--base=--output=created-by-git")
    assert result.exit_code == 1
    assert not (repo / "created-by-git").exists()
