"""CLI inspection and fail-safe scaffolds against the real Crossgrain workspace."""

import json

from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def invoke(args):
    return NarthexTestRunner().invoke(app, args)


def test_project_list_show_json(repo):
    result = invoke(["project", "list", "--json"])
    assert result.exit_code == 0, result.output
    projects = {p["metadata"]["name"]: p for p in json.loads(result.stdout)}
    assert set(projects) == {"crossgrain", "docs"}
    assert projects["crossgrain"]["root"] == "crossgrain"
    result = invoke(["project", "show", "crossgrain", "--json"])
    assert result.exit_code == 0, result.output
    assert set(json.loads(result.stdout)["tasks"]) == {
        "build",
        "check-boundaries",
        "generate-project-docs",
        "generate-workspace-docs",
        "test",
        "test-fast",
        "test-example",
        "bench-example",
    }
    assert invoke(["project", "show", "missing"]).exit_code == 1
    assert "Languages: python" in invoke(["project", "show", "crossgrain"]).stdout
