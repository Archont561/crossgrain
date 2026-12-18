import tomllib

import pytest
from crossgrain.cli import app
from crossgrain.errors import CrossgrainError
from crossgrain.services.project_mutation import ProjectMutationService
from crossgrain.services.workspace import Workspace
from narthex_cli import NarthexTestRunner


def invoke(*args):
    return NarthexTestRunner().invoke(app, list(args))


def files(root):
    return {
        str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()
    }


def test_create_plan_apply_and_preserves_comments(repo):
    before = files(repo)
    result = invoke(
        "project",
        "create",
        "gamma",
        "--template",
        "minimal",
        "--language",
        "python",
        "--kind",
        "library",
        "--dry-run",
    )
    assert result.exit_code == 0, result.output
    assert "Dry run" in result.stdout and '+name = "gamma"' in result.stdout
    assert files(repo) == before
    result = invoke(
        "project",
        "create",
        "gamma",
        "--template",
        "minimal",
        "--language",
        "python",
        "--kind",
        "library",
    )
    assert result.exit_code == 0, result.output
    ws = Workspace(repo)
    assert ws.projects["gamma"].metadata.languages == ["python"]
    assert ws.projects["gamma"].metadata.kind == "library"
    assert "# root comment" in (repo / "crossgrain.toml").read_text()
    assert "# existing project glob" in (repo / "crossgrain.toml").read_text()
    assert not (repo / "packages/gamma/src").exists()
    assert invoke("project", "create", "gamma", "--template", "minimal").exit_code == 1
    assert invoke("project", "create", "../bad", "--template", "minimal").exit_code == 1
    assert invoke("project", "create", "new", "--template", "unknown").exit_code == 1
    assert (
        invoke(
            "project", "create", "new", "--template", "minimal", "--path", "../escape"
        ).exit_code
        == 1
    )
    assert invoke("project", "create", "no-template").exit_code != 0


def test_remove_and_add_glob_project_without_touching_its_files(repo):
    original = (repo / "packages/alpha/crossgrain.toml").read_bytes()
    before = files(repo)
    result = invoke("project", "remove", "alpha", "--dry-run")
    assert result.exit_code == 0, result.output
    assert "project_excludes" in result.stdout and files(repo) == before
    result = invoke("project", "remove", "alpha")
    assert result.exit_code == 0, result.output
    assert set(Workspace(repo).projects) == {"beta"}
    assert (repo / "packages/alpha/crossgrain.toml").read_bytes() == original
    root = (repo / "crossgrain.toml").read_text()
    assert "packages/*" in root and "# existing project glob" in root
    result = invoke("project", "add", "packages/alpha", "--dry-run")
    assert result.exit_code == 0, result.output
    assert set(Workspace(repo).projects) == {"beta"}
    result = invoke("project", "add", "packages/alpha")
    assert result.exit_code == 0, result.output
    assert set(Workspace(repo).projects) == {"alpha", "beta"}
    assert invoke("project", "add", "packages/alpha").exit_code == 1


def test_add_project_outside_glob_and_manifest_validation(repo):
    path = repo / "other/gamma"
    path.mkdir(parents=True)
    (path / "crossgrain.toml").write_text('[project]\nname="gamma"\n')
    result = invoke("project", "add", "other/gamma")
    assert result.exit_code == 0, result.output
    assert "gamma" in Workspace(repo).projects
    duplicate = repo / "other/duplicate"
    duplicate.mkdir()
    (duplicate / "crossgrain.toml").write_text('[project]\nname="gamma"\n')
    before = files(repo)
    result = invoke("project", "add", "other/duplicate")
    assert result.exit_code == 1 and "duplicate" in result.output
    assert files(repo) == before
    assert invoke("project", "add", "../outside").exit_code == 1


def test_link_unlink_cycle_and_invalid_removal_are_atomic(repo):
    before = files(repo)
    result = invoke("project", "link", "alpha", "beta", "--dry-run")
    assert result.exit_code == 0 and files(repo) == before
    assert invoke("project", "link", "alpha", "beta").exit_code == 0
    assert Workspace(repo).projects["alpha"].dependencies == ["beta"]
    assert "# alpha comment" in (repo / "packages/alpha/crossgrain.toml").read_text()
    before = files(repo)
    result = invoke("project", "link", "beta", "alpha")
    assert result.exit_code == 1 and "cycle" in result.output
    assert files(repo) == before
    result = invoke("project", "remove", "beta")
    assert result.exit_code == 1 and "unknown project dependency" in result.output
    assert files(repo) == before
    assert invoke("project", "unlink", "alpha", "beta", "--dry-run").exit_code == 0
    assert files(repo) == before
    assert invoke("project", "unlink", "alpha", "beta").exit_code == 0
    assert Workspace(repo).projects["alpha"].dependencies == []
    assert invoke("project", "unlink", "alpha", "beta").exit_code == 1
    assert invoke("project", "link", "alpha", "missing").exit_code == 1
    assert invoke("project", "link", "alpha", "alpha").exit_code == 1


def test_remove_rejects_task_references(repo):
    with (repo / "crossgrain.toml").open("a") as f:
        f.write('\n[tasks.ci]\ncommand="true"\ndepends=["alpha:test"]\n')
    with (repo / "packages/alpha/crossgrain.toml").open("a") as f:
        f.write('\n[tasks.test]\ncommand="true"\n')
    before = files(repo)
    result = invoke("project", "remove", "alpha")
    assert result.exit_code == 1 and "unknown prerequisite" in result.output
    assert files(repo) == before


def test_plan_refuses_concurrent_modification(repo):
    plan = ProjectMutationService(Workspace(repo)).link("alpha", "beta")
    file = repo / "packages/alpha/crossgrain.toml"
    file.write_text(file.read_text() + "# concurrent edit\n")
    with pytest.raises(CrossgrainError, match="changed since planning"):
        plan.apply()
    assert "# concurrent edit" in file.read_text()


def test_exclusion_validation(repo):
    with (repo / "crossgrain.toml").open("a") as f:
        f.write('project_excludes = ["../outside"]\n')
    with pytest.raises(CrossgrainError, match="escapes"):
        Workspace(repo)


def test_multifile_failure_rolls_back(repo, monkeypatch):
    import crossgrain.services.project_mutation as mutation

    before = files(repo)
    real_write = mutation._atomic_write

    def fail_root(path, text, **kwargs):
        if path == repo / "crossgrain.toml":
            raise OSError("simulated write error")
        return real_write(path, text, **kwargs)

    monkeypatch.setattr(mutation, "_atomic_write", fail_root)
    result = invoke("project", "create", "gamma", "--template", "minimal")
    assert result.exit_code == 1 and "simulated write error" in result.output
    assert files(repo) == before
    assert not (repo / "packages/gamma").exists()


def test_remove_no_project_file_and_readd_explicit(repo):
    result = invoke("project", "remove", "alpha")
    assert result.exit_code == 0, result.output
    manifest = tomllib.loads((repo / "crossgrain.toml").read_text())
    assert manifest["workspace"]["project_excludes"] == ["packages/alpha"]
    assert invoke("project", "add", "packages/alpha").exit_code == 0
    manifest = tomllib.loads((repo / "crossgrain.toml").read_text())
    assert manifest["workspace"]["project_excludes"] == []
    assert "packages/alpha" in manifest["workspace"]["projects"]
