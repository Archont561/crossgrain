"""CLI inspection and fail-safe scaffolds against the real Crossgrain workspace."""

import json

from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def invoke(args):
    return NarthexTestRunner().invoke(app, args)


def test_root_task_artifact_reference(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects=[]\n[tasks.example]\ncommand="echo hi"\n[tasks.example.outputs.log]\npath="out.log"\n'
    )
    result = invoke(["artifact", "show", "example:log", "--json"])
    assert result.exit_code == 0 and json.loads(result.stdout)["producer"] == "example"
    assert invoke(["artifact", "show", "missing"]).exit_code == 1
