from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_report_fails_on_missing_artifact_then_summarizes(
    sample_workspace, monkeypatch
):
    monkeypatch.chdir(sample_workspace)
    runner = NarthexTestRunner()
    missing = runner.invoke(app, ["report", "build", "--role", "tests"])
    assert missing.exit_code == 1 and "missing" in missing.stdout
    (sample_workspace / "results.xml").write_text(
        '<testsuite tests="2" failures="0" errors="0" skipped="0"/>'
    )
    result = runner.invoke(app, ["report", "build", "--role", "tests"])
    assert result.exit_code == 0 and "tests=2" in result.stdout
