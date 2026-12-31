from __future__ import annotations

from pathlib import Path

import pytest
from crossgrain.services.workflows import (
    WorkflowValidationError,
    discover_workflows,
    load_workflow,
    validate_workflow_data,
)


def write_workflow(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_validate_minimal_task_workflow():
    workflow = validate_workflow_data(
        {
            "schema_version": 1,
            "name": "verify",
            "jobs": {"checks": {"steps": [{"task": "docs:typecheck"}]}},
        }
    )

    assert workflow.name == "verify"
    assert workflow.jobs["checks"].steps[0].task == "docs:typecheck"


def test_validates_typed_inputs_and_job_output_bindings():
    workflow = validate_workflow_data(
        {
            "schema_version": 1,
            "name": "typed",
            "inputs": {
                "profile": {
                    "type": "enum",
                    "values": ["fast", "full"],
                    "default": "fast",
                }
            },
            "jobs": {
                "build": {
                    "steps": [{"task": "core:build"}],
                    "outputs": {
                        "artifact": {
                            "type": "path",
                            "from": {"task": "core:build", "output": "bundle"},
                        }
                    },
                },
                "consume": {
                    "needs": ["build"],
                    "inputs": {
                        "bundle": {
                            "type": "path",
                            "from": {"needs": "build", "output": "artifact"},
                        }
                    },
                    "steps": [
                        {
                            "id": "show",
                            "shell": "sh",
                            "run": "printf '%s' \"$BUNDLE\"",
                            "env": {"BUNDLE": {"job_input": "bundle"}},
                        }
                    ],
                },
            },
        }
    )

    assert workflow.inputs["profile"].default == "fast"
    assert workflow.jobs["consume"].inputs["bundle"].type == "path"


def test_rejects_unknown_and_hosted_fields_with_json_path():
    with pytest.raises(WorkflowValidationError, match=r"\$\.jobs\.build\.runs-on"):
        validate_workflow_data(
            {
                "schema_version": 1,
                "name": "verify",
                "jobs": {
                    "build": {"steps": [{"task": "core:build"}], "runs-on": "ubuntu"}
                },
            }
        )


def test_rejects_plugin_and_hosted_action_steps():
    for step in (
        {"id": "format", "plugin": "tools", "action": "format"},
        {"id": "format", "uses": "owner/action@v1"},
    ):
        with pytest.raises(WorkflowValidationError):
            validate_workflow_data(
                {
                    "schema_version": 1,
                    "name": "verify",
                    "jobs": {"checks": {"steps": [step]}},
                }
            )


def test_rejects_invalid_job_graph_and_duplicate_step_ids():
    invalid_workflows = [
        {
            "schema_version": 1,
            "name": "cycle",
            "jobs": {
                "a": {"needs": ["b"], "steps": [{"task": "a"}]},
                "b": {"needs": ["a"], "steps": [{"task": "b"}]},
            },
        },
        {
            "schema_version": 1,
            "name": "duplicate",
            "jobs": {
                "build": {
                    "steps": [
                        {"id": "same", "shell": "sh", "run": "true"},
                        {"id": "same", "shell": "bash", "run": "true"},
                    ]
                }
            },
        },
    ]
    for invalid in invalid_workflows:
        with pytest.raises(WorkflowValidationError):
            validate_workflow_data(invalid)


def test_rejects_invalid_enum_defaults_and_workflow_expressions():
    invalid_enum = {
        "schema_version": 1,
        "name": "typed",
        "inputs": {"profile": {"type": "enum", "values": ["fast"], "default": "full"}},
        "jobs": {"build": {"steps": [{"task": "core:build"}]}},
    }
    with pytest.raises(WorkflowValidationError):
        validate_workflow_data(invalid_enum)

    expression = {
        "schema_version": 1,
        "name": "shell",
        "jobs": {
            "build": {
                "steps": [{"id": "run", "shell": "sh", "run": "echo ${{ inputs.x }}"}]
            }
        },
    }
    with pytest.raises(WorkflowValidationError, match="workflow expressions"):
        validate_workflow_data(expression)


def test_rejects_duplicate_task_ownership_across_jobs():
    invalid = {
        "schema_version": 1,
        "name": "duplicate-task",
        "jobs": {
            "first": {"steps": [{"task": "core:build"}]},
            "second": {"steps": [{"task": "core:build"}]},
        },
    }
    with pytest.raises(WorkflowValidationError, match="referenced by both"):
        validate_workflow_data(invalid)


def test_rejects_type_mismatch_and_unknown_job_input():
    base = {
        "schema_version": 1,
        "name": "typed",
        "inputs": {"flag": {"type": "boolean"}},
        "jobs": {
            "build": {
                "inputs": {"value": {"type": "string", "from": {"workflow": "flag"}}},
                "steps": [{"task": "core:build"}],
            }
        },
    }
    with pytest.raises(WorkflowValidationError, match="source has type"):
        validate_workflow_data(base)

    base["jobs"]["build"]["inputs"]["value"]["from"] = {"workflow": "missing"}
    with pytest.raises(WorkflowValidationError, match="unknown workflow input"):
        validate_workflow_data(base)


def test_load_workflow_uses_duplicate_key_rejecting_safe_loader(tmp_path: Path):
    path = write_workflow(
        tmp_path / "workflow.yml",
        "schema_version: 1\nname: first\nname: second\njobs:\n  build:\n    steps:\n      - task: core:build\n",
    )
    with pytest.raises(
        WorkflowValidationError, match=r"(?s)invalid YAML.*duplicate key"
    ):
        load_workflow(path)


def test_discovery_is_sorted_additive_and_side_effect_free(tmp_path: Path):
    default_root = tmp_path / ".crossgrain" / "workflows"
    configured_root = tmp_path / "automation"
    write_workflow(
        default_root / "z.yml",
        "schema_version: 1\nname: zeta\njobs:\n  build:\n    steps:\n      - task: core:build\n",
    )
    write_workflow(
        default_root / "a.yaml",
        "schema_version: 1\nname: alpha\njobs:\n  build:\n    steps:\n      - task: core:build\n",
    )
    sentinel = tmp_path / "must-not-run"
    write_workflow(
        configured_root / "manual.yml",
        f"schema_version: 1\nname: manual\njobs:\n  build:\n    steps:\n      - id: no-run\n        shell: sh\n        run: touch {sentinel}\n",
    )
    (tmp_path / "crossgrain.toml").write_text(
        '[workflows]\ndirectories = ["automation"]\n', encoding="utf-8"
    )

    workflows = discover_workflows(tmp_path)

    assert list(workflows) == ["alpha", "zeta", "manual"]
    assert not sentinel.exists()


def test_discovery_rejects_duplicate_names_and_reports_both_sources(tmp_path: Path):
    first = write_workflow(
        tmp_path / ".crossgrain" / "workflows" / "one.yml",
        "schema_version: 1\nname: duplicate\njobs:\n  build:\n    steps:\n      - task: core:build\n",
    )
    second = write_workflow(
        tmp_path / "other" / "two.yaml",
        "schema_version: 1\nname: duplicate\njobs:\n  build:\n    steps:\n      - task: core:build\n",
    )

    with pytest.raises(WorkflowValidationError) as error:
        discover_workflows(tmp_path, directories=["other"])

    assert str(first) in str(error.value)
    assert str(second) in str(error.value)


def test_discovery_rejects_escaping_configured_root(tmp_path: Path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    with pytest.raises(WorkflowValidationError, match="inside workspace"):
        discover_workflows(tmp_path, directories=[str(outside)])


def test_discovery_reads_configured_directories_from_root_manifest(tmp_path: Path):
    workflow = write_workflow(
        tmp_path / "ci" / "verify.yml",
        "schema_version: 1\nname: verify\njobs:\n  checks:\n    steps:\n      - task: docs:typecheck\n",
    )
    (tmp_path / "crossgrain.toml").write_text(
        '[workflows]\ndirectories = ["ci"]\n', encoding="utf-8"
    )

    assert list(discover_workflows(tmp_path)) == ["verify"]
    assert workflow.exists()


def test_configured_root_must_exist(tmp_path: Path):
    with pytest.raises(WorkflowValidationError, match="does not exist"):
        discover_workflows(tmp_path, directories=["missing"])


def test_discovery_rejects_escaping_working_directory_and_path_default(tmp_path: Path):
    unsafe_documents = [
        "schema_version: 1\nname: unsafe\ninputs:\n  output:\n    type: path\n    default: ../outside\njobs:\n  build:\n    steps:\n      - task: core:build\n",
        "schema_version: 1\nname: unsafe\njobs:\n  build:\n    steps:\n      - id: run\n        shell: sh\n        working-directory: ../outside\n        run: pwd\n",
    ]
    for index, document in enumerate(unsafe_documents):
        path = write_workflow(
            tmp_path / ".crossgrain" / "workflows" / f"unsafe-{index}.yml", document
        )
        with pytest.raises(WorkflowValidationError, match="inside the workspace"):
            discover_workflows(tmp_path)
        path.unlink()


def test_discovery_rejects_symlinked_workflow_file_outside_workspace(tmp_path: Path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside.yml"
    outside.write_text(
        "schema_version: 1\nname: outside\njobs:\n  build:\n    steps:\n      - task: core:build\n",
        encoding="utf-8",
    )
    root = tmp_path / ".crossgrain" / "workflows"
    root.mkdir(parents=True)
    link = root / "outside.yml"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable")

    with pytest.raises(WorkflowValidationError, match="inside workspace"):
        discover_workflows(tmp_path)


def test_manifest_workflow_directories_are_strictly_validated(tmp_path: Path):
    (tmp_path / "crossgrain.toml").write_text(
        '[workflows]\ndirectories = "ci"\n', encoding="utf-8"
    )
    with pytest.raises(
        WorkflowValidationError, match="invalid \\[workflows\\] configuration"
    ):
        discover_workflows(tmp_path)
