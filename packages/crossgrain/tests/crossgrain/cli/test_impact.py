import json

from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_impact_json_uses_changed_paths_and_project_reasons(
    sample_workspace, monkeypatch
):

    monkeypatch.chdir(sample_workspace)
    from crossgrain.cli.common import get_git_changes

    monkeypatch.setitem(
        app.dependency_overrides,
        get_git_changes,
        lambda: lambda root, base: ["README.md"],
    )
    result = NarthexTestRunner().invoke(app, ["impact", "--base", "HEAD", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {
        "base": "HEAD",
        "changes": ["README.md"],
        "projects": [],
    }
