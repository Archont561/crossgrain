from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_missing_configured_check_is_error(sample_workspace, monkeypatch):
    monkeypatch.chdir(sample_workspace)
    result = NarthexTestRunner().invoke(app, ["check"])
    assert result.exit_code == 1
    assert "not configured" in result.output
