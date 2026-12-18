from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_cli_report_scaffold_and_init(demo, tmp_path, monkeypatch):
    runner = NarthexTestRunner()
    monkeypatch.chdir(demo)
    assert runner.invoke(app, ["validate"]).exit_code == 0
    assert runner.invoke(app, ["run", ":test", "--jobs", "2"]).exit_code == 0
    result = runner.invoke(app, ["report", ":test", "--role", "tests"])
    assert result.exit_code == 0 and "tests=1" in result.stdout
    result = runner.invoke(
        app, ["scaffold", "lint", "--language", "typescript", "--project", "app"]
    )
    assert result.exit_code == 0 and (demo / "packages/app/scripts/lint.ts").exists()
    assert (
        runner.invoke(
            app, ["scaffold", "lint", "--language", "typescript", "--project", "app"]
        ).exit_code
        != 0
    )
    monkeypatch.chdir(tmp_path)
    assert runner.invoke(app, ["init"]).exit_code == 0
    assert runner.invoke(app, ["validate"]).exit_code == 0
    assert runner.invoke(app, ["init"]).exit_code != 0
