"""Narthex command tests for repository lint adapters."""

from types import SimpleNamespace

from crossgrain_tools import app as app_module
from crossgrain_tools.commands import linting as linting_module
from crossgrain_tools.commands.validation import CheckResult
from narthex.testing import run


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


def test_prose_lint_uses_invoking_workspace_from_narthex_context(monkeypatch, tmp_path):
    (tmp_path / ".vale.ini").write_text("StylesPath = .vale/styles\\n")
    project = tmp_path / "docs"
    project.mkdir()
    calls = []
    monkeypatch.setattr(
        linting_module,
        "run_checks",
        lambda checks, *, cwd, verbose: calls.append((checks, cwd, verbose)) or 0,
    )

    result = run(app_module.app, "prose", cwd=project)

    assert result.code == 0, result.err
    assert calls == [
        (
            [
                ["vale", "--no-exit", "docs/README.md", "docs/src/content"],
                ["vale", "--minAlertLevel=error", "docs/README.md", "docs/src/content"],
            ],
            tmp_path,
            True,
        )
    ]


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
