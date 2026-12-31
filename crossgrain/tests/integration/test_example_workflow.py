from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_cli_validates_runs_and_reports_demo_test_artifacts(demo, monkeypatch):
    runner = NarthexTestRunner()
    monkeypatch.chdir(demo)

    assert runner.invoke(app, ["validate"]).exit_code == 0
    assert runner.invoke(app, ["run", ":test", "--jobs", "2"]).exit_code == 0

    result = runner.invoke(app, ["report", ":test", "--role", "tests"])

    assert result.exit_code == 0
    assert "tests=1" in result.stdout


def test_cli_scaffold_lint_creates_script_and_refuses_overwrite(demo, monkeypatch):
    runner = NarthexTestRunner()
    monkeypatch.chdir(demo)
    args = ["scaffold", "lint", "--language", "typescript", "--project", "app"]

    result = runner.invoke(app, args)

    assert result.exit_code == 0
    assert (demo / "packages/app/scripts/lint.ts").exists()

    result = runner.invoke(app, args)

    assert result.exit_code != 0


def test_cli_init_creates_valid_workspace_and_refuses_existing_one(
    tmp_path, monkeypatch
):
    runner = NarthexTestRunner()
    monkeypatch.chdir(tmp_path)

    assert runner.invoke(app, ["init"]).exit_code == 0
    assert runner.invoke(app, ["validate"]).exit_code == 0

    assert runner.invoke(app, ["init"]).exit_code != 0
