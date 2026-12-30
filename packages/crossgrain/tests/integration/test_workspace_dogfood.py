"""Exercise Crossgrain's actual workspace and project without recursively running pytest."""

import subprocess
import sys
from pathlib import Path

from crossgrain.cli import app
from crossgrain.services.planning import PlanningService
from crossgrain.services.workspace import Workspace, WorkspaceService
from narthex_cli import NarthexTestRunner

PROJECT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "src" / "crossgrain").is_dir() and (p / "pyproject.toml").is_file()
)
ROOT = PROJECT.parent.parent


def workspace_copy(target):
    (target / "crossgrain.toml").write_bytes((ROOT / "crossgrain.toml").read_bytes())
    project = target / "packages/crossgrain"
    project.mkdir(parents=True)
    (project / "crossgrain.toml").write_bytes(
        (PROJECT / "crossgrain.toml").read_bytes()
    )
    github = target / "packages/crossgrain-github"
    github.mkdir(parents=True)
    (github / "crossgrain.toml").write_bytes(
        (ROOT / "packages/crossgrain-github/crossgrain.toml").read_bytes()
    )
    docs = target / "docs"
    docs.mkdir()
    (docs / "crossgrain.toml").write_bytes((ROOT / "docs/crossgrain.toml").read_bytes())
    return project


def test_dogfood_workspace_plan_and_task_contracts():
    workspace = WorkspaceService().load(PROJECT)
    assert workspace.root == ROOT
    assert workspace.manifest.workspace.name == "crossgrain-workspace"
    assert set(workspace.projects) == {"crossgrain", "crossgrain-github", "docs"}
    assert workspace.projects["crossgrain"].path == PROJECT
    assert PlanningService(workspace).plan("check").order == (
        "repo-policy-test",
        "json-schema-check",
        "repo-check",
        "pixi-lock-check",
        "pyproject-check",
        "github-pyproject-check",
        "dependency-check",
        "lint-repo",
        "devcontainer-lint",
        "gherkin-lint",
        "jinja-lint",
        "backlog-config-check",
        "isolock-config-check",
        "tox-config-check",
        "docs:typecheck",
        "docs:css-test",
        "crossgrain:check-boundaries",
        "crossgrain:test",
        "crossgrain-github:check-boundaries",
        "crossgrain-github:test",
        "test",
        "check",
    )
    assert PlanningService(workspace).plan("crossgrain:test").order == (
        "crossgrain:check-boundaries",
        "crossgrain:test",
    )
    assert workspace.select(":test") == ["crossgrain-github:test", "crossgrain:test"]
    assert PlanningService(workspace).plan(":test-fast", ["non-slow"]).order == (
        "crossgrain:check-boundaries",
        "crossgrain:test-fast",
    )
    for name in (
        "json-schema-check",
        "repo-check",
        "pixi-lock-check",
        "pyproject-check",
        "github-pyproject-check",
        "dependency-check",
        "lint-repo",
        "devcontainer-lint",
        "gherkin-lint",
        "jinja-lint",
        "backlog-config-check",
        "isolock-config-check",
        "tox-config-check",
        "docs:typecheck",
        "docs:css-test",
        "crossgrain:check-boundaries",
        "crossgrain:test",
        "crossgrain-github:check-boundaries",
        "crossgrain-github:test",
        "test",
        "check",
    ):
        assert not workspace.tasks[name].cache
    assert (
        workspace.tasks["crossgrain:check-boundaries"].command
        == "lint-imports .importlinter"
    )
    assert (
        workspace.tasks["crossgrain:test"].command
        == "cd ../.. && python -m pytest -q -c packages/crossgrain/pyproject.toml packages/crossgrain/tests packages/crossgrain/scripts/tests tools/tests --cov=packages/crossgrain/src/crossgrain --cov=tools/src --cov-config=packages/crossgrain/pyproject.toml --cov-report=term --cov-report=xml:coverage/python.xml"
    )
    assert "src/**/*.j2" in workspace.tasks["crossgrain:test"].inputs
    assert "tests/**/*.py" in workspace.tasks["crossgrain:test"].inputs
    coverage = workspace.tasks["crossgrain:test"].outputs["coverage"]
    assert coverage["absolute"] == ROOT / "coverage/python.xml"
    assert (coverage["role"], coverage["format"]) == ("coverage", "cobertura")


def test_dogfood_cli_validate_and_plan_are_nonrecursive(monkeypatch):
    monkeypatch.chdir(ROOT)
    runner = NarthexTestRunner()
    valid = runner.invoke(app, ["validate"])
    assert valid.exit_code == 0, valid.output
    assert "3 projects" in valid.stdout
    planned = runner.invoke(app, ["plan", "check"])
    assert planned.exit_code == 0, planned.output
    assert (
        planned.stdout.index("crossgrain:check-boundaries")
        < planned.stdout.index("crossgrain:test")
        < planned.stdout.rindex("check")
    )
    result = runner.invoke(app, ["project", "show", "crossgrain", "--json"])
    assert result.exit_code == 0 and "crossgrain" in result.stdout
    # Never invoke run test here; that would recursively start pytest.


def test_dogfood_module_entrypoint():
    process = subprocess.run(
        [sys.executable, "-m", "crossgrain", "plan", "check"],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert process.returncode == 0, process.stderr
    assert (
        "crossgrain:check-boundaries" in process.stdout
        and "crossgrain:test" in process.stdout
    )


def test_dogfood_watch_tracks_sources_and_feature_files(tmp_path):
    from crossgrain.services.watch import WatchService

    project = workspace_copy(tmp_path)
    for name in (
        "src/crossgrain/templates/README.md.j2",
        "tests/test_sample.py",
        "features/example.feature",
    ):
        file = project / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("original")
    ws = Workspace(tmp_path)
    initial = WatchService.snapshot(ws, "crossgrain:test", None)
    (project / "src/crossgrain/templates/README.md.j2").write_text("changed")
    updated = WatchService.snapshot(ws, "crossgrain:test", None)
    assert initial["crossgrain:test"] != updated["crossgrain:test"]
    fast_before = WatchService.snapshot(ws, "crossgrain:test-fast", None)
    (project / "features/example.feature").write_text("changed")
    assert (
        fast_before["crossgrain:test-fast"]
        != WatchService.snapshot(ws, "crossgrain:test-fast", None)[
            "crossgrain:test-fast"
        ]
    )
    assert (
        updated["crossgrain:test"]
        != WatchService.snapshot(ws, "crossgrain:test", None)["crossgrain:test"]
    )


def test_watch_tracks_shared_script_utility_package(tmp_path):
    from crossgrain.services.watch import WatchService

    workspace_copy(tmp_path)
    utility = tmp_path / "tools/src/tools/_utils/changes.py"
    utility.parent.mkdir(parents=True)
    utility.write_text("original")
    ws = Workspace(tmp_path)
    tasks = (
        "lint-staged",
        "lint-changed",
        "links",
        "release-build",
        "release-ci-build",
        "release-ci-verify",
        "release-ci-publish-github",
    )
    initial = {task: WatchService.snapshot(ws, task, None) for task in tasks}
    utility.write_text("modified")
    for task in tasks:
        assert initial[task][task] != WatchService.snapshot(ws, task, None)[task]


def test_dogfood_check_invokes_actual_manifest_dag_without_recursion(
    tmp_path, monkeypatch
):
    from crossgrain.services import execution

    project = workspace_copy(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PIXI_EXE", "/test/pixi")
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "default")
    commands = []

    def fake_shell(command, *, cwd, env):
        commands.append((command, cwd))
        if "--cov-report=xml:coverage/python.xml" in command:
            report = tmp_path / "coverage/python.xml"
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text("<coverage />")
        return 0

    monkeypatch.setattr(execution, "run_shell", fake_shell)
    result = NarthexTestRunner().invoke(app, ["check"])
    assert result.exit_code == 0, result.output
    assert [command for command, _ in commands] == [
        "python -m pytest -q -c packages/crossgrain/pyproject.toml .alint/tests",
        "python -m tools json-schema-check",
        "alint check",
        "pixi lock --check",
        "validate-pyproject packages/crossgrain/pyproject.toml",
        "validate-pyproject packages/crossgrain-github/pyproject.toml",
        "deptry packages/crossgrain/src --config packages/crossgrain/pyproject.toml --package-module-name-map PyYAML=yaml && deptry packages/crossgrain-github/src --config packages/crossgrain-github/pyproject.toml && deptry tools/src --config tools/pyproject.toml --package-module-name-map PyYAML=yaml",
        "python -m tools lint-repo",
        "hadolint .devcontainer/Dockerfile",
        "/test/pixi run --locked --environment=gherkin -- gherlint lint packages/crossgrain/features",
        "python -m tools lint-jinja",
        "python -m tools backlog-config-check",
        "isolock config check",
        "python -m tools tox-config-check",
        "/test/pixi run --locked --environment=docs -- bun run typecheck",
        "/test/pixi run --locked --environment=docs -- bun run test",
        "lint-imports .importlinter",
        "cd ../.. && python -m pytest -q -c packages/crossgrain/pyproject.toml packages/crossgrain/tests packages/crossgrain/scripts/tests tools/tests --cov=packages/crossgrain/src/crossgrain --cov=tools/src --cov-config=packages/crossgrain/pyproject.toml --cov-report=term --cov-report=xml:coverage/python.xml",
        "lint-imports .importlinter",
        "python -m pytest -q",
        "python -c \"print('Tests complete')\"",
        "python -c \"print('Crossgrain checks complete')\"",
    ]
    assert [cwd for _, cwd in commands] == [
        *(tmp_path for _ in range(14)),
        tmp_path / "docs",
        tmp_path / "docs",
        project,
        project,
        tmp_path / "packages/crossgrain-github",
        tmp_path / "packages/crossgrain-github",
        tmp_path,
        tmp_path,
    ]
    assert not (tmp_path / ".crossgrain/cache").exists()


def test_dogfood_check_failure_blocks_test_and_aggregate(tmp_path, monkeypatch):
    from crossgrain.services import execution

    workspace_copy(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PIXI_EXE", "/test/pixi")
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "default")
    commands = []

    def fail_boundary(command, *, cwd, env):
        commands.append(command)
        return 2 if command == "lint-imports .importlinter" else 0

    monkeypatch.setattr(execution, "run_shell", fail_boundary)
    result = NarthexTestRunner().invoke(app, ["check"])
    assert result.exit_code == 1
    assert commands == [
        "python -m pytest -q -c packages/crossgrain/pyproject.toml .alint/tests",
        "python -m tools json-schema-check",
        "alint check",
        "pixi lock --check",
        "validate-pyproject packages/crossgrain/pyproject.toml",
        "validate-pyproject packages/crossgrain-github/pyproject.toml",
        "deptry packages/crossgrain/src --config packages/crossgrain/pyproject.toml --package-module-name-map PyYAML=yaml && deptry packages/crossgrain-github/src --config packages/crossgrain-github/pyproject.toml && deptry tools/src --config tools/pyproject.toml --package-module-name-map PyYAML=yaml",
        "python -m tools lint-repo",
        "hadolint .devcontainer/Dockerfile",
        "/test/pixi run --locked --environment=gherkin -- gherlint lint packages/crossgrain/features",
        "python -m tools lint-jinja",
        "python -m tools backlog-config-check",
        "isolock config check",
        "python -m tools tox-config-check",
        "/test/pixi run --locked --environment=docs -- bun run typecheck",
        "/test/pixi run --locked --environment=docs -- bun run test",
        "lint-imports .importlinter",
        "lint-imports .importlinter",
    ]
    assert (
        "blocked crossgrain:test" in result.output and "blocked check" in result.output
    )


def test_documentation_scaffold_is_separate_and_planned():
    import json
    import tomllib

    workspace = Workspace(ROOT)
    assert PlanningService(workspace).plan("docs-build").order == (
        "docs:typecheck",
        "docs:build",
        "docs-build",
    )
    assert not workspace.tasks["docs-build"].cache
    assert workspace.tasks["docs-build"].cwd == ROOT
    assert (ROOT / "docs/src/content/docs/index.mdx").is_file()
    assert (ROOT / "docs/src/app/api/search/route.ts").is_file()
    assert (ROOT / "bun.lock").is_file()
    workspace_package = json.loads((ROOT / "package.json").read_text())
    assert "docs" in workspace_package["workspaces"]
    docs_package = json.loads((ROOT / "docs/package.json").read_text())
    assert {"fumadocs-core", "fumadocs-mdx", "fumadocs-ui"} <= docs_package[
        "dependencies"
    ].keys()
    pixi = tomllib.loads((ROOT / "pixi.toml").read_text())
    assert (
        pixi["feature"]["python"]["pypi-dependencies"]["crossgrain"]["path"]
        == "packages/crossgrain"
    )
    assert "nodejs" in pixi["feature"]["docs"]["dependencies"]
    assert "bun" in pixi["feature"]["docs"]["dependencies"]
    pyproject = tomllib.loads((PROJECT / "pyproject.toml").read_text())
    assert not any(
        "fumadocs" in dep.lower() for dep in pyproject["project"]["dependencies"]
    )


def test_dogfood_policy_failure_blocks_check(tmp_path, monkeypatch):
    from crossgrain.services import execution

    workspace_copy(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PIXI_EXE", "/test/pixi")
    monkeypatch.setenv("PIXI_ENVIRONMENT_NAME", "default")
    commands = []

    def fail_policy(command, *, cwd, env):
        commands.append(command)
        return 2 if command == "alint check" else 0

    monkeypatch.setattr(execution, "run_shell", fail_policy)
    result = NarthexTestRunner().invoke(app, ["check"])
    assert result.exit_code == 1
    assert "alint check" in commands
    assert "blocked check" in result.output
    assert "Crossgrain checks complete" not in result.output


def test_watch_tracks_project_build_utilities(tmp_path):
    from crossgrain.services.watch import WatchService

    workspace_copy(tmp_path)
    utility = tmp_path / "packages/crossgrain/scripts/_utils/build.py"
    utility.parent.mkdir(parents=True)
    utility.write_text("original")
    ws = Workspace(tmp_path)
    before = WatchService.snapshot(ws, "crossgrain:build", None)
    utility.write_text("modified")
    after = WatchService.snapshot(ws, "crossgrain:build", None)
    assert before["crossgrain:build"] != after["crossgrain:build"]


def test_watch_tracks_separate_tool_configs(tmp_path):
    from crossgrain.services.watch import WatchService

    workspace_copy(tmp_path)
    configs = {
        "lychee.toml": ("lint-staged", "lint-changed", "links"),
        "packages/crossgrain/.importlinter": (
            "crossgrain:check-boundaries",
            "crossgrain:test-fast",
        ),
    }
    for name, tasks in configs.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("original")
        ws = Workspace(tmp_path)
        snapshots = {task: WatchService.snapshot(ws, task, None) for task in tasks}
        path.write_text("changed")
        for task in tasks:
            assert snapshots[task][task] != WatchService.snapshot(ws, task, None)[task]


def test_pixi_named_environments_compose_the_expected_features():
    import tomllib

    pixi = tomllib.loads((ROOT / "pixi.toml").read_text())
    assert set(pixi["environments"]) == {
        "default",
        "docs",
        "release",
        "gherkin",
        "jinja",
    }
    assert set(pixi["environments"]["default"]) == {"python", "policy"}
    assert set(pixi["environments"]["docs"]) == {"python", "policy", "docs"}
    assert set(pixi["environments"]["release"]) == {"python", "policy", "release"}
    assert set(pixi["environments"]["gherkin"]) == {"gherkin"}
    assert set(pixi["environments"]["jinja"]) == {"jinja"}
    assert "djlint" in pixi["feature"]["jinja"]["pypi-dependencies"]
    assert "gherlint" in pixi["feature"]["gherkin"]["pypi-dependencies"]
    assert "nodejs" in pixi["feature"]["docs"]["dependencies"]
    assert {"bun"} <= pixi["feature"]["docs"]["dependencies"].keys()
    assert {"python-build", "hatchling"} <= pixi["feature"]["release"][
        "dependencies"
    ].keys()
