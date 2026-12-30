"""End-to-end checks through the consuming workspace's Crossgrain CLI."""

from __future__ import annotations

import subprocess
import sys


def test_core_cli_is_available_without_plugin_activation(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        '''[workspace]
name = "core-only"
projects = []
''',
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "-c", "from crossgrain.cli import main; main()", "--help"],
        cwd=tmp_path,
        capture_output=True,
        check=False,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "workspace-docs" in result.stdout
    assert "sub-apps:" in result.stdout
    assert "github" not in result.stdout


def test_enabled_github_plugin_generates_templates_through_cli(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        '''[workspace]
name = "plugin-e2e"
projects = []

[plugins]
enabled = ["github"]

[plugins.github]
''',
        encoding="utf-8",
    )

    def invoke(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", "from crossgrain.cli import main; main()", *args],
            cwd=tmp_path,
            capture_output=True,
            check=False,
            text=True,
        )

    dry_run = invoke("generate", "github-templates", "--all", "--dry-run")
    assert dry_run.returncode == 0, dry_run.stderr
    assert "Dry run; no workspace files changed." in dry_run.stdout
    assert not (tmp_path / ".github").exists()

    generated = invoke("generate", "github-templates", "--all")
    assert generated.returncode == 0, generated.stderr
    assert "Applied." in generated.stdout
    destinations = (
        ".github/ISSUE_TEMPLATE/bug-report.yml",
        ".github/ISSUE_TEMPLATE/feature-request.yml",
        ".github/ISSUE_TEMPLATE/config.yml",
        ".github/pull_request_template.md",
    )
    assert all((tmp_path / path).is_file() for path in destinations)

    namespaced = invoke("github", "template", "pull-request")
    assert namespaced.returncode == 0, namespaced.stderr
    assert "## Summary" in namespaced.stdout

    overwrite = invoke("generate", "github-templates", "--all")
    assert overwrite.returncode != 0
    assert "require --force" in overwrite.stderr

    forced = invoke("generate", "github-templates", "--all", "--force")
    assert forced.returncode == 0, forced.stderr
    assert "Applied." in forced.stdout

    single_template_alias = invoke("generate", "github-template", "pull-request")
    assert single_template_alias.returncode == 0, single_template_alias.stderr
    assert "## Summary" in single_template_alias.stdout
