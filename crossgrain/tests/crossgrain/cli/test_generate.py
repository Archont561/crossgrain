from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_generate_script_utils_dry_run_and_force(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nname = "demo"\n', encoding="utf-8"
    )
    runner = NarthexTestRunner()

    result = runner.invoke(
        app, ["generate", "script-utils", "--dir", "scripts/crossgrain", "--dry-run"]
    )
    assert result.exit_code == 0, result.output
    assert "python helper: scripts/crossgrain/task_context.py" in result.output
    assert "shell helper: scripts/crossgrain/task_context.sh" in result.output
    assert "Dry run; no workspace files changed." in result.output
    assert not (tmp_path / "scripts/crossgrain/task_context.py").exists()

    result = runner.invoke(
        app,
        ["generate", "script-utils", "--dir", "scripts/crossgrain", "--lang", "python"],
    )
    assert result.exit_code == 0, result.output
    assert (tmp_path / "scripts/crossgrain/task_context.py").is_file()
    assert not (tmp_path / "scripts/crossgrain/task_context.sh").exists()

    result = runner.invoke(
        app,
        ["generate", "script-utils", "--dir", "scripts/crossgrain", "--lang", "python"],
    )
    assert result.exit_code == 1
    assert "require --force" in result.output

    result = runner.invoke(
        app,
        [
            "generate",
            "script-utils",
            "--dir",
            "scripts/crossgrain",
            "--lang",
            "python",
            "--force",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Applied." in result.output


def test_generate_script_utils_rejects_bad_input(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nname = "demo"\n', encoding="utf-8"
    )
    runner = NarthexTestRunner()

    result = runner.invoke(
        app,
        ["generate", "script-utils", "--dir", "../escape", "--lang", "python"],
    )
    assert result.exit_code == 1
    assert "inside the workspace" in result.output

    result = runner.invoke(
        app,
        ["generate", "script-utils", "--dir", "scripts/crossgrain", "--lang", "ruby"],
    )
    assert result.exit_code == 1
    assert "lang must be one of" in result.output
