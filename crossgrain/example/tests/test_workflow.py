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


def test_release_task_runs_toml_tasks_through_a_crossgrain_workflow(demo, monkeypatch):
    runner = NarthexTestRunner()
    monkeypatch.chdir(demo)

    result = runner.invoke(app, ["run", "release"])

    assert result.exit_code == 0, result.output
    assert (demo / "packages/core/generated/core.txt").read_text() == "core-v1\n"
    assert (
        demo / "packages/app/generated/app.txt"
    ).read_text() == "app-v1 using core-v1\n"
    assert (demo / "packages/core/generated/tests.xml").is_file()
    assert (demo / "packages/app/generated/tests.xml").is_file()
    assert (demo / ".crossgrain/workflows/release.yml").is_file()
    assert not list(demo.rglob("scripts"))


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
