"""Executable specifications against Crossgrain's real workspace, without recursive tests."""

import json
from pathlib import Path

from crossgrain.cli import app
from crossgrain.services.workspace import Workspace
from narthex_cli import NarthexTestRunner
from pytest_bdd import given, parsers, scenarios, then, when

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/crossgrain/crossgrain.toml").is_file()
)
scenarios(str(ROOT / "packages/crossgrain/features/dogfood.feature"))


@given("the Crossgrain repository workspace", target_fixture="state")
def workspace(monkeypatch):
    monkeypatch.chdir(ROOT)
    return {"before": (ROOT / "packages/crossgrain/README.md").read_bytes()}


@when("I validate the workspace")
def validate(state):
    state["result"] = NarthexTestRunner().invoke(app, ["validate"])


@then("validation succeeds and discovers the Crossgrain project")
def valid(state):
    assert state["result"].exit_code == 0, state["result"].output
    assert "3 projects" in state["result"].stdout
    assert set(Workspace(ROOT).projects) == {"crossgrain", "crossgrain-github", "docs"}


@when("I plan the check task")
def plan(state):
    state["result"] = NarthexTestRunner().invoke(app, ["plan", "check"])


@then("the plan includes repository policy, import boundaries, and project tests")
def expected_plan(state):
    assert state["result"].exit_code == 0, state["result"].output
    assert all(
        name in state["result"].stdout
        for name in (
            "repo-check",
            "crossgrain:check-boundaries",
            "crossgrain:test",
            "check",
        )
    )


@then("the test task follows the import-boundary task")
def order(state):
    result = state["result"].stdout
    assert result.index("crossgrain:check-boundaries") < result.index("crossgrain:test")


@when(parsers.parse('I inspect project "{name}"'))
def inspect(state, name):
    state["result"] = NarthexTestRunner().invoke(
        app, ["project", "show", name, "--json"]
    )


@then(parsers.parse('its project root is "{path}"'))
def project_root(state, path):
    assert state["result"].exit_code == 0, state["result"].output
    assert json.loads(state["result"].stdout)["root"] == path


@when("I select all project test tasks")
def select(state):
    state["selected"] = Workspace(ROOT).select(":test")


@then(parsers.parse('the selected tasks are "{selectors}"'))
def selected(state, selectors):
    assert state["selected"] == selectors.split(", ")


@when("I preview the existing project README")
def docs_preview(state):
    state["result"] = NarthexTestRunner().invoke(
        app, ["project", "docs", "crossgrain", "--document", "readme", "--dry-run"]
    )


@then("the preview succeeds without modifying the README")
def safe_preview(state):
    assert state["result"].exit_code == 0, state["result"].output
    assert (ROOT / "packages/crossgrain/README.md").read_bytes() == state["before"]
