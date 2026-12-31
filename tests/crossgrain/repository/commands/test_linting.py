"""Narthex command tests for repository lint adapters."""

from types import SimpleNamespace

from narthex.testing import run
from crossgrain.repository.commands.validation import CheckResult

from crossgrain.cli import repository as app_module
from crossgrain.repository.commands import linting


def test_jinja_discovery_skips_isolock_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(linting, "ROOT", tmp_path)
    maintained = tmp_path / "templates/maintained.j2"
    maintained.parent.mkdir(parents=True)
    maintained.write_text("<p>maintained</p>")
    cached = tmp_path / ".isolock/cache/template.j2"
    cached.parent.mkdir(parents=True)
    cached.write_text("<p>generated cache</p>")

    assert linting.find_templates() == [maintained]


def test_lint_repo_command_returns_captured_check_output(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "lint_repo",
        lambda: CheckResult(0, stdout="+ ruff check\nAll clean\n"),
    )
    result = run(app_module.app, "lint-repo")
    assert result.code == 0, result.err
    assert "+ ruff check" in result.out
    assert "All clean" in result.out


def test_changed_file_lint_uses_overridable_typed_ci_environment(monkeypatch):
    environment = SimpleNamespace(
        event_name="pull_request", event_path=None, output=None
    )
    seen = []
    monkeypatch.setattr(
        app_module,
        "lint_changed",
        lambda supplied: seen.append(supplied) or CheckResult(0, stdout="linted\n"),
    )
    result = run(
        app_module.app,
        "lint-changed",
        replace={app_module.ci_environment: lambda: environment},
    )
    assert result.code == 0, result.err
    assert "linted" in result.out
    assert seen == [environment]


def test_staged_lint_command_preserves_its_status_and_output(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "lint_staged",
        lambda: CheckResult(0, stdout="linted index snapshot\n"),
    )
    result = run(app_module.app, "lint-staged")
    assert result.code == 0, result.err
    assert "linted index snapshot" in result.out


def test_failed_check_preserves_output_error_channel_and_exit_status(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "check_links",
        lambda: CheckResult(2, stdout="checked 3 files\n", stderr="link failure\n"),
    )
    result = run(app_module.app, "check-links")
    assert result.code == 2
    assert "checked 3 files" in result.out
    assert "link failure" in result.err
