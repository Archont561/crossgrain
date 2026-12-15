from crossgrain.services.workspace import (
    Workspace,
    WorkspaceBuilder,
    validate_output_overlaps,
)


def _write_workspace(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
name = "demo"
projects = []

[tasks.hello]
command = "echo hi"
"""
    )


def test_builder_loads_workspace_data(tmp_path):
    _write_workspace(tmp_path)

    data = WorkspaceBuilder().load(tmp_path)

    assert data.root == tmp_path.resolve()
    assert data.manifest.workspace.name == "demo"
    assert "hello" in data.tasks
    assert data.projects == {}


def test_workspace_constructor_uses_builder(tmp_path):
    _write_workspace(tmp_path)

    ws = Workspace(tmp_path)

    assert ws.root == tmp_path.resolve()
    assert "hello" in ws.tasks


def test_validate_output_overlaps_accepts_disjoint_tasks(tmp_path):
    _write_workspace(tmp_path)
    ws = Workspace(tmp_path)

    validate_output_overlaps(ws.tasks)
