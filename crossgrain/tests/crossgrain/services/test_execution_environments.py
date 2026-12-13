from crossgrain.core import Workspace, run


def test_task_runs_in_its_declared_pixi_environment_without_requiring_graph_env(
    tmp_path, monkeypatch
):
    import crossgrain.services.execution as execution

    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
projects=[]
[tasks.lint]
command="echo lint"
cache=false
[tasks.lint.pixi]
environment="gherkin"
locked=true
"""
    )
    commands = []
    monkeypatch.setattr(
        execution,
        "run_shell",
        lambda command, *, cwd, env: commands.append((command, cwd)) or 0,
    )
    monkeypatch.setenv("PIXI_EXE", "/opt/pixi")
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "default")

    assert run(Workspace(tmp_path), ["lint"], 1, False)
    assert commands == [
        ("/opt/pixi run --locked --environment=gherkin -- echo lint", tmp_path)
    ]

    (tmp_path / "crossgrain.toml").write_text(
        (tmp_path / "crossgrain.toml")
        .read_text()
        .replace("locked=true", "locked=false")
    )
    commands.clear()
    assert run(Workspace(tmp_path), ["lint"], 1, False)
    assert commands == [("/opt/pixi run --environment=gherkin -- echo lint", tmp_path)]

    commands.clear()
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "gherkin")
    monkeypatch.delenv("PIXI_EXE")
    assert run(Workspace(tmp_path), ["lint"], 1, False)
    assert commands == [("echo lint", tmp_path)]


def test_task_environment_switch_requires_pixis_injected_executable_before_running(
    tmp_path, monkeypatch
):
    import pytest
    from crossgrain.errors import CrossgrainError
    import crossgrain.services.execution as execution

    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
projects=[]
[tasks.lint]
command="echo lint"
cache=false
[tasks.lint.pixi]
environment="gherkin"
locked=true
"""
    )
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "default")
    monkeypatch.delenv("PIXI_EXE", raising=False)
    commands = []
    monkeypatch.setattr(
        execution,
        "run_shell",
        lambda command, *, cwd, env: commands.append(command) or 0,
    )

    with pytest.raises(CrossgrainError, match="PIXI_EXE is not set"):
        run(Workspace(tmp_path), ["lint"], 1, False)
    assert not commands
