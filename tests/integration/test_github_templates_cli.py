"""End-to-end checks for built-in GitHub template commands."""

from __future__ import annotations

import subprocess
import sys


def _workspace(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nname = "github-e2e"\nprojects = []\n',
        encoding="utf-8",
    )


def _invoke(tmp_path, *args):
    return subprocess.run(
        [sys.executable, "-c", "from crossgrain.cli import main; main()", *args],
        cwd=tmp_path,
        capture_output=True,
        check=False,
        text=True,
    )


def test_github_templates_are_builtin_core_commands(tmp_path):
    _workspace(tmp_path)
    result = _invoke(tmp_path, "--help")
    assert result.returncode == 0, result.stderr
    assert "github" in result.stdout
    assert "generate" in result.stdout


def test_builtin_github_templates_work_through_local_cli(tmp_path):
    _workspace(tmp_path)

    dry_run = _invoke(tmp_path, "generate", "github-templates", "--all", "--dry-run")
    assert dry_run.returncode == 0, dry_run.stderr
    assert "Dry run; no workspace files changed." in dry_run.stdout
    assert not (tmp_path / ".github").exists()

    generated = _invoke(tmp_path, "generate", "github-templates", "--all")
    assert generated.returncode == 0, generated.stderr
    assert "Applied." in generated.stdout
    destinations = (
        ".github/ISSUE_TEMPLATE/bug-report.yml",
        ".github/ISSUE_TEMPLATE/feature-request.yml",
        ".github/ISSUE_TEMPLATE/config.yml",
        ".github/pull_request_template.md",
    )
    assert all((tmp_path / path).is_file() for path in destinations)

    namespaced = _invoke(tmp_path, "github", "template", "pull-request")
    assert namespaced.returncode == 0, namespaced.stderr
    assert "## Summary" in namespaced.stdout

    overwrite = _invoke(tmp_path, "generate", "github-templates", "--all")
    assert overwrite.returncode != 0
    assert "require --force" in overwrite.stderr

    forced = _invoke(tmp_path, "generate", "github-templates", "--all", "--force")
    assert forced.returncode == 0, forced.stderr
    assert "Applied." in forced.stdout
