import json

from crossgrain.cli import app
from typer.testing import CliRunner


def test_impact_json_uses_changed_paths_and_project_reasons(
    sample_workspace, monkeypatch
):
    import crossgrain.cli.impact as impact_cli

    monkeypatch.chdir(sample_workspace)
    monkeypatch.setattr(impact_cli, "git_changes", lambda root, base: ["README.md"])
    result = CliRunner().invoke(app, ["impact", "--base", "HEAD", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {
        "base": "HEAD",
        "changes": ["README.md"],
        "projects": [],
    }
