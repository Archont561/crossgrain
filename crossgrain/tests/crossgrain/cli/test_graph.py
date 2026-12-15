"""CLI inspection and fail-safe scaffolds against the real Crossgrain workspace."""

import json

from crossgrain.cli import app
from typer.testing import CliRunner


def invoke(args):
    return CliRunner().invoke(app, args)


def test_graph_json_and_text(repo):
    graph = json.loads(invoke(["graph", "projects", "--json"]).stdout)
    assert "crossgrain" in graph["nodes"]
    graph = json.loads(invoke(["graph", "tasks", "--json"]).stdout)
    assert {
        "task": "crossgrain:test",
        "prerequisite": "crossgrain:check-boundaries",
    } in graph["edges"]
    assert "crossgrain" in invoke(["graph", "projects"]).stdout
