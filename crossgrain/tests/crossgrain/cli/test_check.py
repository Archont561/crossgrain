from crossgrain.cli import app
from typer.testing import CliRunner


def test_missing_configured_check_is_error(sample_workspace, monkeypatch):
    monkeypatch.chdir(sample_workspace)
    result = CliRunner().invoke(app, ["check"])
    assert result.exit_code == 1
    assert "not configured" in result.output
