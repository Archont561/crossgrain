import os
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

import pytest
from crossgrain.api import CrossgrainError, PluginContext, PluginWorkspaceSnapshot
from crossgrain_github.plugin import crossgrain_cli_commands
from crossgrain_github.service import (
    GITHUB_TEMPLATES,
    GitHubTemplatesService,
)
from narthex import App, AppContext, CommandGroup
from narthex.testing import run as run_cli


@dataclass(frozen=True)
class CLIResult:
    code: int
    out: str
    err: str

    @property
    def exit_code(self):
        return self.code

    @property
    def stdout(self):
        return self.out

    @property
    def output(self):
        return self.out + self.err


def run(repo, *args):
    context = PluginContext("github", load(repo), MappingProxyType({}))
    contributions = crossgrain_cli_commands(context)
    app = App("crossgrain", ctx=AppContext)
    generate = CommandGroup("generate")
    app.include(generate)
    for contribution in contributions:
        target = generate if contribution.parent == ("generate",) else app
        target.include(contribution.group)
    result = run_cli(
        app,
        *args,
        cwd=Path.cwd(),
        env=os.environ.copy(),
        width=160,
    )
    return CLIResult(result.code, result.out, result.err)


def contents(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file()
    }


def load(repo):
    return PluginWorkspaceSnapshot(
        root=repo,
        metadata=MappingProxyType(
            {
                "name": "Harbor",
                "description": None,
                "version": None,
                "metadata": MappingProxyType({"team": "Mariners"}),
                "projects": (),
                "project_excludes": (),
            }
        ),
        projects=(),
        tasks=(),
        macro_dirs=(),
    )


def test_builtin_all_dry_run_and_apply(repo):
    before = contents(repo)
    result = run(repo, "generate", "github-templates", "--all", "--dry-run")
    assert result.exit_code == 0, result.output
    assert (
        "bug-report template: builtin -> .github/ISSUE_TEMPLATE/bug-report.yml"
        in result.stdout
    )
    assert (
        "config template: builtin -> .github/ISSUE_TEMPLATE/config.yml" in result.stdout
    )
    assert (
        "pull-request template: builtin -> .github/pull_request_template.md"
        in result.stdout
    )
    assert "Dry run; no workspace files changed." in result.stdout
    assert "+name: Bug report" in result.stdout
    assert contents(repo) == before

    result = run(repo, "generate", "github-templates", "--all")
    assert result.exit_code == 0, result.output
    assert (repo / ".github/ISSUE_TEMPLATE/bug-report.yml").is_file()
    assert (repo / ".github/ISSUE_TEMPLATE/feature-request.yml").is_file()
    assert (repo / ".github/ISSUE_TEMPLATE/config.yml").is_file()
    assert (repo / ".github/pull_request_template.md").is_file()
    bug = (repo / ".github/ISSUE_TEMPLATE/bug-report.yml").read_text()
    config = (repo / ".github/ISSUE_TEMPLATE/config.yml").read_text()
    pr = (repo / ".github/pull_request_template.md").read_text()
    assert "name: Bug report" in bug
    assert "description: Report a problem in Harbor" in bug
    assert "blank_issues_enabled: false" in config
    assert "## Summary" in pr


def test_single_template_selection(repo):
    result = run(repo, "generate", "github-templates", "--template", "pull-request")
    assert result.exit_code == 0, result.output
    assert (repo / ".github/pull_request_template.md").is_file()
    assert not (repo / ".github/ISSUE_TEMPLATE/bug-report.yml").exists()

    bad = run(repo, "generate", "github-templates", "--template", "nope")
    assert bad.exit_code == 1
    assert "unknown GitHub template" in bad.output


def test_selection_is_explicit(repo):
    missing = run(repo, "generate", "github-templates")
    assert missing.exit_code == 1
    assert "select exactly one" in missing.output

    both = run(repo, "generate", "github-templates", "--all", "--template", "config")
    assert both.exit_code == 1
    assert "select exactly one" in both.output


def test_existing_files_require_force_and_preview(repo):
    target = repo / ".github/ISSUE_TEMPLATE/config.yml"
    target.parent.mkdir(parents=True)
    target.write_text("blank_issues_enabled: true\ncontact_links: []\n")
    before = contents(repo)

    preview = run(
        repo, "generate", "github-templates", "--template", "config", "--dry-run"
    )
    assert preview.exit_code == 0, preview.output
    assert (
        "Requires --force to write: .github/ISSUE_TEMPLATE/config.yml" in preview.stdout
    )
    assert "-blank_issues_enabled: true" in preview.stdout
    assert "+blank_issues_enabled: false" in preview.stdout
    assert contents(repo) == before

    failed = run(repo, "generate", "github-templates", "--template", "config")
    assert failed.exit_code == 1
    assert "require --force" in failed.output
    assert contents(repo) == before

    applied = run(
        repo, "generate", "github-templates", "--template", "config", "--force"
    )
    assert applied.exit_code == 0, applied.output
    assert "blank_issues_enabled: false" in target.read_text()


def test_unchanged_file_not_rewritten(repo, monkeypatch):
    result = run(repo, "generate", "github-templates", "--template", "config")
    assert result.exit_code == 0, result.output
    target = repo / ".github/ISSUE_TEMPLATE/config.yml"
    before = target.read_text()

    writes = []
    real = Path.write_text

    def spy(self, *args, **kwargs):
        writes.append(self)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", spy)
    result = run(
        repo, "generate", "github-templates", "--template", "config", "--force"
    )
    assert result.exit_code == 0, result.output
    assert target.read_text() == before
    assert not any(p == target for p in writes)
    assert (
        "(no file changes)" in result.stdout
        or "Generate GitHub contribution templates" in result.stdout
    )


def test_dry_run_fails_on_invalid_rendered_yaml(repo, monkeypatch):
    svc = GitHubTemplatesService(load(repo))
    real = svc.builtin

    def broken(name):
        if name == "config":
            return "blank_issues_enabled: [\n"
        return real(name)

    monkeypatch.setattr(GitHubTemplatesService, "builtin", staticmethod(broken))
    before = contents(repo)
    with pytest.raises(CrossgrainError, match="invalid YAML"):
        svc.plan(template="config")
    assert contents(repo) == before


def test_invalid_issue_form_structure_fails(repo, monkeypatch):
    def broken(_name):
        return "name: Missing body\n"

    monkeypatch.setattr(GitHubTemplatesService, "builtin", staticmethod(broken))
    with pytest.raises(CrossgrainError, match="missing required field 'description'"):
        GitHubTemplatesService(load(repo)).plan(template="bug-report")


def test_invalid_config_structure_fails(repo, monkeypatch):
    def broken(_name):
        return "blank_issues_enabled: maybe\n"

    monkeypatch.setattr(GitHubTemplatesService, "builtin", staticmethod(broken))
    with pytest.raises(CrossgrainError, match="must be a boolean"):
        GitHubTemplatesService(load(repo)).plan(template="config")


def test_duplicate_yaml_keys_are_rejected_before_template_validation(repo, monkeypatch):
    def duplicated(_name):
        return "blank_issues_enabled: false\nblank_issues_enabled: true\n"

    monkeypatch.setattr(GitHubTemplatesService, "builtin", staticmethod(duplicated))
    with pytest.raises(CrossgrainError, match="(?s)invalid YAML:.*duplicate key"):
        GitHubTemplatesService(load(repo)).plan(template="config")


def test_cli_dry_run_fails_on_invalid_rendered_output(repo, monkeypatch):
    real = GitHubTemplatesService.builtin

    def broken(name):
        if name == "pull-request":
            return ""
        return real(name)

    monkeypatch.setattr(GitHubTemplatesService, "builtin", staticmethod(broken))
    before = contents(repo)
    result = run(
        repo, "generate", "github-templates", "--template", "pull-request", "--dry-run"
    )
    assert result.exit_code == 1
    assert "rendered template is empty" in result.output
    assert contents(repo) == before


def test_symlink_output_is_rejected(repo):
    github = repo / ".github" / "ISSUE_TEMPLATE"
    github.mkdir(parents=True)
    outside = repo.parent / "outside.yml"
    outside.write_text("blank_issues_enabled: true\ncontact_links: []\n")
    (github / "config.yml").symlink_to(outside)
    before = outside.read_text()

    result = run(
        repo, "generate", "github-templates", "--template", "config", "--force"
    )
    assert result.exit_code == 1
    assert (
        "unsafe output path" in result.output
        or "destination must be under .github/" in result.output
    )
    assert outside.read_text() == before


def test_destination_must_stay_under_github_allowlist(repo, monkeypatch):
    svc = GitHubTemplatesService(load(repo))
    spec = GITHUB_TEMPLATES["config"]
    bad = spec.__class__(
        name=spec.name,
        destination=".github/workflows/pwn.yml",
        kind=spec.kind,
        builtin=spec.builtin,
    )
    monkeypatch.setitem(GITHUB_TEMPLATES, "config", bad)
    with pytest.raises(
        CrossgrainError, match="non-allowlisted GitHub template destination"
    ):
        svc.plan(template="config")

    # also reject non-.github destinations
    svc = GitHubTemplatesService(load(repo))
    spec = GITHUB_TEMPLATES["pull-request"]
    bad = spec.__class__(
        name=spec.name,
        destination="README.md",
        kind=spec.kind,
        builtin=spec.builtin,
    )
    monkeypatch.setitem(GITHUB_TEMPLATES, "pull-request", bad)
    with pytest.raises(
        CrossgrainError, match="non-allowlisted GitHub template destination"
    ):
        svc.plan(template="pull-request")


def test_print_builtin_template(repo):
    result = run(repo, "generate", "github-template", "pull-request")
    assert result.exit_code == 0, result.output
    assert "## Summary" in result.stdout


def test_namespaced_plugin_command_is_available(repo):
    result = run(repo, "github", "template", "pull-request")
    assert result.exit_code == 0, result.output
    assert "## Summary" in result.stdout
