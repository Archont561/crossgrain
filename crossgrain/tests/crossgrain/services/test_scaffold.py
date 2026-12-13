import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.scaffold import init_workspace, scaffold_script
from crossgrain.services.workspace import Workspace


def test_init_refuses_to_overwrite_workspace(tmp_path):
    manifest = init_workspace(tmp_path)
    before = manifest.read_bytes()
    with pytest.raises(CrossgrainError, match="already exists"):
        init_workspace(tmp_path)
    assert manifest.read_bytes() == before


def test_script_scaffold_creates_requested_language_and_protects_existing(tmp_path):
    init_workspace(tmp_path)
    ws = Workspace(tmp_path)
    result = scaffold_script(ws, "lint", "python")
    assert result.interpreter == "python" and result.script.is_file()
    with pytest.raises(CrossgrainError, match="already exists"):
        scaffold_script(ws, "lint", "python")
    with pytest.raises(CrossgrainError, match="name must"):
        scaffold_script(ws, "../escape", "python")
