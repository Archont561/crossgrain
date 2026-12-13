import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from crossgrain.cli import app
from crossgrain.errors import CrossgrainError
from crossgrain.services.documentation import DocumentationService
from crossgrain.services.workspace import Workspace


def run(*args):
    return CliRunner().invoke(app, list(args))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "crossgrain.toml").write_text("""[workspace]
name = "Harbor"
projects = ["packages/*"]
[workspace.metadata]
team = "Mariners"
""")
    project = tmp_path / "packages" / "client"
    project.mkdir(parents=True)
    (project / "crossgrain.toml").write_text("""[project]
name = "client"
description = "Client toolkit."
version = "1.2"
kind = "library"
languages = ["python", "typescript"]
[project.metadata]
owner = "the team"
[tasks.test]
command = "echo test"
inputs = ["src/**/*"]
[tasks.test.env]
SECRET_TOKEN = "do-not-publish"
[tasks.build]
command = "echo build"
""")
    return tmp_path


def contents(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file()
    }


def test_builtin_both_dry_run_and_create(repo):
    before = contents(repo)
    result = run("project", "docs", "client", "--dry-run")
    assert result.exit_code == 0, result.output
    assert "readme template: builtin" in result.stdout
    assert "agents template: builtin" in result.stdout
    assert (
        "+# client" in result.stdout and "+# Agent guidance for client" in result.stdout
    )
    assert contents(repo) == before
    result = run("project", "docs", "client")
    assert result.exit_code == 0, result.output
    readme = (repo / "packages/client/README.md").read_text()
    agents = (repo / "packages/client/AGENTS.md").read_text()
    assert (
        "# client" in readme
        and "Client toolkit." in readme
        and "packages/client" in readme
    )
    assert "- Languages: `python`, `typescript`\n" in readme and "1.2" in readme
    assert readme.index("`build`") < readme.index("`test`")
    assert "Agent guidance for client" in agents and "`build`" in agents
    assert "do-not-publish" not in agents + readme
    assert "No project tasks" not in agents + readme
    assert not (repo / "src").exists()


def test_existing_files_are_protected_and_preview_possible(repo):
    project = repo / "packages/client"
    (project / "README.md").write_text("Hand written README\n")
    before = contents(repo)
    preview = run("project", "docs", "client", "--dry-run")
    assert preview.exit_code == 0, preview.output
    assert "Requires --force to write: packages/client/README.md" in preview.output
    assert "-Hand written README" in preview.stdout
    assert contents(repo) == before
    failed = run("project", "docs", "client")
    assert failed.exit_code == 1 and "require --force" in failed.output
    assert contents(repo) == before and not (project / "AGENTS.md").exists()
    applied = run("project", "docs", "client", "--force")
    assert applied.exit_code == 0, applied.output
    assert (project / "README.md").read_text().startswith("# client")
    assert (project / "AGENTS.md").is_file()
    assert run("project", "docs", "client", "--document", "readme").exit_code == 1
    assert (
        run("project", "docs", "client", "--document", "readme", "--force").exit_code
        == 0
    )


def test_select_single_document_and_force_is_not_needed_for_other(repo):
    p = repo / "packages/client"
    (p / "AGENTS.md").write_text("human instructions")
    result = run("project", "docs", "client", "--document", "readme")
    assert result.exit_code == 0, result.output
    assert (p / "AGENTS.md").read_text() == "human instructions"
    assert (p / "README.md").exists()
    assert run("project", "docs", "client", "--document", "bad").exit_code == 1
    assert run("project", "docs", "missing").exit_code == 1
    assert (
        run(
            "project",
            "docs",
            "client",
            "--document",
            "readme",
            "--agents-template",
            "builtin",
        ).exit_code
        == 1
    )


def test_workspace_project_cli_template_precedence_and_context(repo):
    templates = repo / "templates"
    templates.mkdir()
    (templates / "root.j2").write_text("ROOT {{ workspace.name }} {{ project.name }}\n")
    (templates / "project.j2").write_text(
        "PROJECT {{ project.metadata.owner }} {{ workspace.metadata.team }} {% for task in tasks %}{{ task.selector }}={{ task.command }} {% endfor %}\n"
    )
    (templates / "agent.j2").write_text("AGENT {{ document }} {{ project.root }}\n")
    (templates / "cli.j2").write_text("CLI {{ project.name }}\n")
    with (repo / "crossgrain.toml").open("a") as f:
        f.write(
            '\n[documentation]\nreadme_template = "templates/root.j2"\nagents_template = "templates/agent.j2"\n'
        )
    with (repo / "packages/client/crossgrain.toml").open("a") as f:
        f.write('\n[documentation]\nreadme_template = "templates/project.j2"\n')
    result = run("project", "docs", "client")
    assert result.exit_code == 0, result.output
    readme = (repo / "packages/client/README.md").read_text()
    assert readme.startswith("PROJECT the team Mariners")
    assert "client:build=echo build" in readme and "client:test=echo test" in readme
    assert "do-not-publish" not in readme
    assert (
        repo / "packages/client/AGENTS.md"
    ).read_text() == "AGENT agents packages/client\n"
    result = run(
        "project",
        "docs",
        "client",
        "--document",
        "readme",
        "--readme-template",
        "templates/cli.j2",
        "--force",
    )
    assert result.exit_code == 0, result.output
    assert (repo / "packages/client/README.md").read_text() == "CLI client\n"
    result = run(
        "project",
        "docs",
        "client",
        "--document",
        "readme",
        "--readme-template",
        "builtin",
        "--force",
    )
    assert result.exit_code == 0 and (
        repo / "packages/client/README.md"
    ).read_text().startswith("# client")


def test_workspace_template_used_when_project_not_set(repo):
    (repo / "one.j2").write_text("WORKSPACE {{ project.name }}\n")
    with (repo / "crossgrain.toml").open("a") as f:
        f.write('\n[documentation]\nreadme_template="one.j2"\n')
    result = run("project", "docs", "client", "--document", "readme")
    assert result.exit_code == 0, result.output
    assert (repo / "packages/client/README.md").read_text() == "WORKSPACE client\n"


@pytest.mark.parametrize(
    "template",
    [
        "{{ missing.attribute }}",
        "{% if %}",
        '{% include "x" %}',
        "{{ tasks[0].env.SECRET_TOKEN }}",
    ],
)
def test_template_failures_never_write_either_file(repo, template):
    (repo / "bad.j2").write_text(template)
    before = contents(repo)
    result = run("project", "docs", "client", "--agents-template", "bad.j2")
    assert result.exit_code == 1, result.output
    assert "template" in result.output
    assert contents(repo) == before


def test_template_path_safety(repo, tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-external.j2")
    outside.write_text("outside")
    try:
        assert (
            run(
                "project", "docs", "client", "--readme-template", str(outside)
            ).exit_code
            == 1
        )
        assert (
            run(
                "project", "docs", "client", "--readme-template", "../" + outside.name
            ).exit_code
            == 1
        )
        assert run("project", "docs", "client", "--readme-template", "").exit_code == 1
        assert (
            run(
                "project", "docs", "client", "--readme-template", "missing.j2"
            ).exit_code
            == 1
        )
        link = repo / "external.j2"
        try:
            link.symlink_to(outside)
        except OSError:
            pytest.skip("symlinks not supported")
        assert (
            run(
                "project", "docs", "client", "--readme-template", "external.j2"
            ).exit_code
            == 1
        )
    finally:
        outside.unlink(missing_ok=True)


def test_symlink_output_refused_even_when_forced(repo, tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-outside.txt")
    outside.write_text("original")
    try:
        output = repo / "packages/client/README.md"
        try:
            output.symlink_to(outside)
        except OSError:
            pytest.skip("symlinks not supported")
        result = run("project", "docs", "client", "--force")
        assert result.exit_code == 1 and "unsafe output" in result.output
        assert outside.read_text() == "original"
        assert not (repo / "packages/client/AGENTS.md").exists()
    finally:
        outside.unlink(missing_ok=True)


def test_conflict_between_plan_and_apply_does_not_overwrite(repo):
    plan = DocumentationService(Workspace(repo)).plan("client", document="readme")
    (repo / "packages/client/README.md").write_text("concurrent change")
    with pytest.raises(CrossgrainError, match="already exists"):
        plan.apply()
    assert (repo / "packages/client/README.md").read_text() == "concurrent change"


def test_preview_plan_cannot_bypass_force(repo):
    p = repo / "packages/client/README.md"
    p.write_text("original")
    plan = DocumentationService(Workspace(repo)).plan("client", document="readme")
    assert "original" in plan.diff()
    with pytest.raises(CrossgrainError, match="require --force"):
        plan.apply()
    assert p.read_text() == "original"


def test_builtin_template_dump_does_not_require_workspace(repo, monkeypatch):
    monkeypatch.chdir(repo.parent)
    result = run("project", "template", "readme")
    assert result.exit_code == 0 and "{{ project.name | markdown }}" in result.stdout
    assert run("project", "template", "unknown").exit_code == 1


def test_no_project_tasks_does_not_invent_them(repo):
    (repo / "packages/client/crossgrain.toml").write_text('[project]\nname="client"\n')
    result = run("project", "docs", "client")
    assert result.exit_code == 0, result.output
    for name in ("README.md", "AGENTS.md"):
        assert (
            "No project tasks are declared"
            in (repo / "packages/client" / name).read_text()
        )


def test_second_write_failure_rolls_back_first(repo, monkeypatch):
    import crossgrain.services.project_mutation as mutation

    original = mutation._atomic_write

    def fail_agents(path, text, **kwargs):
        if path.name == "AGENTS.md":
            raise OSError("simulated disk error")
        return original(path, text, **kwargs)

    monkeypatch.setattr(mutation, "_atomic_write", fail_agents)
    before = contents(repo)
    result = run("project", "docs", "client")
    assert result.exit_code == 1 and "simulated disk error" in result.output
    assert contents(repo) == before


def test_builtin_formats_adjacent_list_fields(repo):
    other = repo / "packages/core"
    other.mkdir()
    (other / "crossgrain.toml").write_text('[project]\nname="core"\n')
    p = repo / "packages/client/crossgrain.toml"
    p.write_text(
        p.read_text().replace(
            'languages = ["python", "typescript"]',
            'languages = ["python", "typescript"]\ndependencies = ["core"]',
        )
    )
    result = run("project", "docs", "client", "--document", "readme")
    assert result.exit_code == 0, result.output
    text = (repo / "packages/client/README.md").read_text()
    assert (
        "- Languages: `python`, `typescript`\n- Project dependencies: `core`\n" in text
    )


def test_force_write_failure_restores_original(repo, monkeypatch):
    import crossgrain.services.project_mutation as mutation

    p = repo / "packages/client"
    (p / "README.md").write_text("original readme\n")
    (p / "AGENTS.md").write_text("original agent notes\n")
    before = contents(repo)
    real_write = mutation._atomic_write

    def fail_agents(path, text, **kwargs):
        if path.name == "AGENTS.md":
            raise OSError("simulated error")
        return real_write(path, text, **kwargs)

    monkeypatch.setattr(mutation, "_atomic_write", fail_agents)
    result = run("project", "docs", "client", "--force")
    assert result.exit_code == 1
    assert contents(repo) == before


def test_generation_does_not_run_tasks(repo):
    manifest = repo / "packages/client/crossgrain.toml"
    manifest.write_text(
        manifest.read_text().replace(
            'command = "echo build"', 'command = "touch SHOULD_NOT_EXIST"'
        )
    )
    result = run("project", "docs", "client")
    assert result.exit_code == 0, result.output
    assert not (repo / "packages/client/SHOULD_NOT_EXIST").exists()


def test_builtin_escapes_special_project_names(repo):
    manifest = repo / "packages/client/crossgrain.toml"
    manifest.write_text('[project]\nname="hello # [team]"\n')
    result = run("project", "docs", "hello # [team]", "--document", "readme")
    assert result.exit_code == 0, result.output
    text = (repo / "packages/client/README.md").read_text()
    assert r"hello \# \[team\]" in text


def test_bad_documentation_manifest_is_rejected(repo):
    with (repo / "crossgrain.toml").open("a") as f:
        f.write('\n[documentation]\nunknown = "file"\n')
    result = run("project", "docs", "client", "--dry-run")
    assert result.exit_code == 1 and "unknown" in result.output


def test_workspace_docs_preview_create_and_protect(repo):
    root_readme = repo / "README.md"
    root_readme.write_text("Existing workspace README\n")
    before = contents(repo)
    preview = run("workspace-docs", "--dry-run")
    assert preview.exit_code == 0, preview.output
    assert "Requires --force to write: README.md" in preview.output
    assert "+# Agent guidance for Harbor" in preview.output
    assert contents(repo) == before
    failed = run("workspace-docs")
    assert failed.exit_code == 1 and not (repo / "AGENTS.md").exists()
    created = run("workspace-docs", "--document", "agents")
    assert created.exit_code == 0, created.output
    assert root_readme.read_text() == "Existing workspace README\n"
    agents = (repo / "AGENTS.md").read_text()
    assert "client" in agents and "packages/client" in agents
    assert "do-not-publish" not in agents
    assert run("workspace-docs", "--document", "agents").exit_code == 1
    assert run("workspace-docs", "--document", "agents", "--force").exit_code == 0


def test_workspace_docs_custom_templates_and_root_task_context(repo):
    with (repo / "crossgrain.toml").open("a") as f:
        f.write(
            '\n[tasks.check]\ncommand = "echo check"\n[tasks.check.env]\nSECRET = "root-secret"\n'
        )
        f.write('\n[documentation]\nagents_template = "project-only.j2"\n')
    (repo / "project-only.j2").write_text("{{ project.name }}")
    (repo / "workspace.j2").write_text(
        "{{ workspace.name }} {% for project in projects %}{{ project.name }} "
        "{% endfor %}{% for task in tasks %}{{ task.selector }} {% endfor %}{{ document }}\n"
    )
    builtin = run("workspace-template", "agents")
    assert builtin.exit_code == 0 and "workspace.name" in builtin.stdout
    result = run(
        "workspace-docs", "--document", "agents", "--agents-template", "workspace.j2"
    )
    assert result.exit_code == 0, result.output
    assert (repo / "AGENTS.md").read_text() == "Harbor client check agents\n"
    assert "root-secret" not in result.output
    assert (
        run(
            "workspace-docs",
            "--document",
            "readme",
            "--agents-template",
            "workspace.j2",
        ).exit_code
        == 1
    )


def test_workspace_docs_reject_unsafe_destinations_and_templates(repo, tmp_path):
    try:
        (repo / "AGENTS.md").symlink_to(repo / "crossgrain.toml")
    except OSError:
        pytest.skip("symlinks not supported")
    result = run("workspace-docs", "--document", "agents", "--force")
    assert result.exit_code == 1 and "unsafe output" in result.output
    (repo / "AGENTS.md").unlink()
    result = run(
        "workspace-docs", "--document", "agents", "--agents-template", "../outside.j2"
    )
    assert result.exit_code == 1 and "inside the workspace" in result.output


def test_workspace_manifest_template_is_independent_from_project_defaults(repo):
    with (repo / "crossgrain.toml").open("a") as f:
        f.write(
            '\n[documentation]\nreadme_template = "project.j2"\n'
            'workspace_readme_template = "workspace.j2"\n'
        )
    (repo / "project.j2").write_text("PROJECT {{ project.name }}\n")
    (repo / "workspace.j2").write_text("WORKSPACE {{ workspace.name }}\n")
    result = run("workspace-docs", "--document", "readme")
    assert result.exit_code == 0, result.output
    assert "readme template: workspace.j2" in result.output
    assert (repo / "README.md").read_text() == "WORKSPACE Harbor\n"
    result = run("project", "docs", "client", "--document", "readme")
    assert result.exit_code == 0, result.output
    assert (repo / "packages/client/README.md").read_text() == "PROJECT client\n"
    result = run(
        "workspace-docs",
        "--document",
        "readme",
        "--readme-template",
        "builtin",
        "--force",
    )
    assert result.exit_code == 0, result.output
    assert (repo / "README.md").read_text().startswith("# Harbor\n")


def test_workspace_config_missing_template_fails_without_changes(repo):
    with (repo / "crossgrain.toml").open("a") as f:
        f.write('\n[documentation]\nworkspace_agents_template = "missing.j2"\n')
    before = contents(repo)
    result = run("workspace-docs")
    assert result.exit_code == 1 and "template not found" in result.output
    assert contents(repo) == before


def test_additional_workspace_documents_require_explicit_templates(repo):
    missing = run("workspace-docs", "--document", "license")
    assert missing.exit_code == 1 and "explicit workspace template" in missing.output
    assert not (repo / "LICENSE").exists()
    (repo / "mit.j2").write_text("LICENSE FOR {{ workspace.name }}\n")
    with (repo / "crossgrain.toml").open("a") as f:
        f.write('\n[documentation.workspace_templates]\nlicense="mit.j2"\n')
    preview = run("workspace-docs", "--document", "license", "--dry-run")
    assert preview.exit_code == 0 and "+LICENSE FOR Harbor" in preview.output
    assert not (repo / "LICENSE").exists()
    created = run("workspace-docs", "--document", "license")
    assert created.exit_code == 0, created.output
    assert (repo / "LICENSE").read_text() == "LICENSE FOR Harbor\n"
    assert run("workspace-docs", "--document", "license").exit_code == 1
    (repo / "other.j2").write_text("ALTERNATIVE\n")
    overridden = run(
        "workspace-docs", "--document", "license", "--template", "other.j2", "--force"
    )
    assert overridden.exit_code == 0, overridden.output
    assert (repo / "LICENSE").read_text() == "ALTERNATIVE\n"
    assert run("project", "docs", "client", "--document", "license").exit_code == 1
