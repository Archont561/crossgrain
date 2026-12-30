import json
from pathlib import Path

import pytest
from crossgrain.cli import app
from crossgrain.core import CrossgrainError, Workspace
from crossgrain.models import (
    ArtifactDefinition,
    ArtifactInstance,
    ArtifactRef,
    ChangeKind,
    ChangeSet,
    FileChange,
    ProjectManifest,
    ProjectMetadata,
    ReleaseUnit,
    TaskDefinition,
    TaskRef,
    TaskRun,
    TaskRunState,
    WorkspaceManifest,
    WorkspaceOntology,
)
from hypothesis import example, given
from hypothesis import strategies as st
from narthex_cli import NarthexTestRunner
from pydantic import ValidationError

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/crossgrain/crossgrain.toml").is_file()
)


def test_manifest_models_and_defaults():
    manifest = ProjectManifest.model_validate(
        {
            "project": {
                "name": "client",
                "version": "1.2.3",
                "languages": ["typescript"],
                "metadata": {"owner": "platform", "tier": 2},
            },
            "tasks": {
                "build": {
                    "command": "bun build",
                    "outputs": {
                        "bundle": {
                            "path": "generated/index.js",
                            "role": "bundle",
                            "format": "js",
                        },
                        "plain": "generated/plain.txt",
                    },
                }
            },
        }
    )
    assert manifest.project.version == "1.2.3"
    assert manifest.project.sources == ["**/*"]
    assert isinstance(manifest.tasks["build"].outputs["bundle"], ArtifactDefinition)
    assert manifest.tasks["build"].outputs["plain"] == "generated/plain.txt"
    assert manifest.tasks["build"].inputs is None
    assert WorkspaceManifest.model_json_schema()["properties"]["workspace"]
    workspace_manifest = WorkspaceManifest.model_validate(
        {"workspace": {}, "workflows": {"directories": ["automation"]}}
    )
    assert workspace_manifest.workflows.directories == ["automation"]
    with pytest.raises(ValidationError):
        WorkspaceManifest.model_validate(
            {"workspace": {}, "workflows": {"directories": "automation"}}
        )


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(
            {"project": {"name": "x", "language": "python"}},
            id="singular-language-field",
        ),
        pytest.param({"project": {"name": "bad:name"}}, id="colon-in-name"),
        pytest.param(
            {"project": {"name": "x"}, "tasks": {"x": {"command": "  "}}},
            id="blank-task-command",
        ),
        pytest.param(
            {
                "project": {"name": "x"},
                "tasks": {"x": {"command": "true", "cache": "yes"}},
            },
            id="wrong-cache-type",
        ),
        pytest.param(
            {
                "project": {"name": "x"},
                "tasks": {
                    "x": {"command": "true", "outputs": {"a": {"role": "tests"}}}
                },
            },
            id="missing-output-path",
        ),
    ],
)
def test_manifest_rejects_bad_data(data):
    with pytest.raises(ValidationError):
        ProjectManifest.model_validate(data)


def test_workspace_error_reports_file_and_field(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects = []\ntypo = "oops"\n'
    )
    with pytest.raises(
        CrossgrainError,
        match=r"crossgrain\.toml: workspace\.typo: Extra inputs are not permitted",
    ):
        Workspace(tmp_path)


def test_cli_ontology_matches_graph(monkeypatch):
    monkeypatch.chdir(ROOT)
    response = NarthexTestRunner().invoke(app, ["ontology"])
    assert response.exit_code == 0, response.output
    result = json.loads(response.stdout)
    assert result["workspace"]["name"] == "crossgrain-workspace"
    assert [p["metadata"]["name"] for p in result["projects"]] == [
        "crossgrain",
        "crossgrain-github",
        "docs",
    ]
    assert {
        "task": {"project": "crossgrain", "name": "test"},
        "prerequisite": {"project": "crossgrain", "name": "check-boundaries"},
    } in result["task_dependencies"]
    snapshot = WorkspaceOntology.model_validate_json(response.stdout)
    assert len(snapshot.projects) == 3


def test_lifecycle_models_and_json_round_trip():
    ref = TaskRef(project="engine", name="build")
    artifact = ArtifactInstance(
        artifact=ArtifactRef(producer=ref, name="binary"),
        run_id="run-1",
        path=".artifacts/engine",
    )
    run = TaskRun(run_id="run-1", task=ref, state="succeeded", artifacts=[artifact])
    assert run.state == TaskRunState.SUCCEEDED
    assert TaskRun.model_validate_json(run.model_dump_json()) == run
    changes = ChangeSet(
        base_revision="abc",
        changes=[FileChange(kind="renamed", old_path="old", path="new")],
    )
    assert changes.changes[0].kind == ChangeKind.RENAMED
    with pytest.raises(ValidationError):
        FileChange(kind="renamed", path="new")
    with pytest.raises(ValidationError):
        ReleaseUnit(name="empty", projects=[], strategy="fixed")


def test_init_uses_canonical_name(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = NarthexTestRunner().invoke(app, ["init"])
    assert result.exit_code == 0
    assert (tmp_path / "crossgrain.toml").is_file()
    assert NarthexTestRunner().invoke(app, ["validate"]).exit_code == 0


def setup_cache_workspace(tmp_path):
    (tmp_path / "crossgrain.toml").write_text('[workspace]\nprojects=["crossgrain"]\n')
    project = tmp_path / "crossgrain"
    project.mkdir(parents=True)
    (project / "crossgrain.toml").write_text(
        '[project]\nname = "crossgrain"\nkind = "application"\n\n'
        '[tasks.test]\ncommand = "python -c \\"print(1)\\""\n'
    )
    return project


def test_metadata_manifest_is_cache_input(tmp_path):
    from crossgrain.core import fingerprint

    project = setup_cache_workspace(tmp_path)
    before = fingerprint(
        Workspace(tmp_path), Workspace(tmp_path).tasks["crossgrain:test"]
    )
    manifest = project / "crossgrain.toml"
    manifest.write_text(
        manifest.read_text().replace('kind = "application"', 'kind = "library"')
    )
    ws = Workspace(tmp_path)
    assert fingerprint(ws, ws.tasks["crossgrain:test"]) != before


def test_output_metadata_and_paths_are_cache_inputs(tmp_path):
    from crossgrain.core import fingerprint

    project = setup_cache_workspace(tmp_path)
    p = project / "crossgrain.toml"
    p.write_text(
        p.read_text() + '\n[tasks.test.outputs.log]\npath = "out.log"\nrole = "tests"\n'
    )
    ws = Workspace(tmp_path)
    before = fingerprint(ws, ws.tasks["crossgrain:test"])
    p.write_text(p.read_text().replace('role = "tests"', 'role = "report"'))
    ws = Workspace(tmp_path)
    assert fingerprint(ws, ws.tasks["crossgrain:test"]) != before


def test_pixi_environment_requirement_schema_and_validation():
    task = TaskDefinition.model_validate({"command": "echo ok", "require-env": "docs"})
    assert task.require_env == "docs"
    assert task.model_dump(by_alias=True)["require-env"] == "docs"
    assert "require-env" in TaskDefinition.model_json_schema()["properties"]


def test_task_pixi_options_are_typed_and_cannot_conflict_with_require_env():
    task = TaskDefinition.model_validate(
        {
            "command": "echo ok",
            "pixi": {"environment": "gherkin", "locked": True},
        }
    )
    assert task.pixi.environment == "gherkin"
    assert task.pixi.locked is True
    assert task.model_dump(by_alias=True)["pixi"] == {
        "environment": "gherkin",
        "locked": True,
    }
    assert "pixi" in TaskDefinition.model_json_schema()["properties"]
    assert (
        TaskDefinition.model_validate_json(task.model_dump_json(by_alias=True)) == task
    )
    with pytest.raises(ValidationError, match="cannot be combined"):
        TaskDefinition.model_validate(
            {
                "command": "echo ok",
                "require-env": "default",
                "pixi": {"environment": "gherkin"},
            }
        )


@given(
    st.text(
        alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.",
        min_size=1,
        max_size=40,
    )
)
@example("docs")
def test_pixi_environment_names_round_trip(name):
    task = TaskDefinition.model_validate({"command": "echo ok", "require-env": name})
    assert task.require_env == name
    assert (
        TaskDefinition.model_validate_json(task.model_dump_json(by_alias=True)) == task
    )


@given(
    st.one_of(
        st.just(""),
        st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=20).map(
            lambda name: " " + name
        ),
        st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=20).map(
            lambda name: name + "\n"
        ),
        st.integers(),
    )
)
@example("")
@example(" docs")
@example("docs\nname")
@example(42)
def test_pixi_environment_rejects_invalid_names(invalid):
    with pytest.raises(ValidationError):
        TaskDefinition.model_validate({"command": "echo ok", "require-env": invalid})


@given(st.text(), st.text())
def test_project_names_with_colons_are_rejected(before, after):
    with pytest.raises(ValidationError, match="colon"):
        ProjectMetadata(name=before + ":" + after)


@given(st.text(alphabet=" \t\n\r", min_size=1, max_size=40))
def test_blank_task_commands_are_rejected(command):
    with pytest.raises(ValidationError, match="command cannot be blank"):
        TaskDefinition(command=command)


@given(
    kind=st.sampled_from(list(ChangeKind)),
    path=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789/._-", min_size=1, max_size=30
    ),
    old_path=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789/._-", min_size=1, max_size=30
    ),
)
def test_file_change_old_path_is_allowed_exactly_for_renames(kind, path, old_path):
    if kind == ChangeKind.RENAMED:
        change = FileChange(kind=kind, path=path, old_path=old_path)
        assert FileChange.model_validate_json(change.model_dump_json()) == change
        with pytest.raises(ValidationError, match="require old_path"):
            FileChange(kind=kind, path=path)
    else:
        assert FileChange(kind=kind, path=path).old_path is None
        with pytest.raises(ValidationError, match="only valid for renamed"):
            FileChange(kind=kind, path=path, old_path=old_path)
