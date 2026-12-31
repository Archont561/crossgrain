"""Narthex tests for the grouped, non-MCP release automation commands."""

from crossgrain.cli import repository as app_module
from crossgrain.repository.commands import release_ci as release_commands
from narthex.testing import run


def test_release_ci_operations_are_grouped_and_non_mcp(monkeypatch):
    calls = []
    monkeypatch.setattr(
        release_commands.operations,
        "output_commit",
        lambda root: calls.append(root),
    )
    result = run(app_module.app, "release-ci", "output-commit")
    assert result.code == 0, result.err
    assert calls == [app_module.ROOT]
    assert app_module.release_ci.mcp is False


def test_prefix_release_inputs_are_narthex_environment_options(monkeypatch):
    calls = []
    monkeypatch.setattr(
        release_commands.operations,
        "publish_prefix",
        lambda root, **kwargs: calls.append((root, kwargs)),
    )
    result = run(
        app_module.app,
        "release-ci",
        "publish-prefix",
        env={
            "CROSSGRAIN_RELEASE_TAG": "v0.2.0",
            "GITHUB_REPOSITORY": "owner/repo",
        },
    )
    assert result.code == 0, result.err
    assert calls == [
        (
            app_module.ROOT,
            {"release_tag": "v0.2.0", "github_repository": "owner/repo"},
        )
    ]
