"""Exercise reusable services on Crossgrain's own workspace."""

from pathlib import Path
import shutil
import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.artifacts import ArtifactService
from crossgrain.services.execution import ExecutionService
from crossgrain.services.graph import GraphService
from crossgrain.services.planning import PlanningService
from crossgrain.services.projects import ProjectService
from crossgrain.services.workspace import WorkspaceService

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain" / "crossgrain.toml").is_file()
)
DEMO = ROOT / "crossgrain/examples/demo"


def test_project_and_artifact_services():
    ws = WorkspaceService().load(ROOT)
    assert ProjectService(ws).show("crossgrain").metadata.languages == ["python"]
    with pytest.raises(CrossgrainError, match="unknown project"):
        ProjectService(ws).show("missing")
    coverage = ArtifactService(ws).list("crossgrain:test")
    assert len(coverage) == 1
    assert coverage[0].reference == "crossgrain:test:coverage"
    assert coverage[0].path == "coverage/python.xml"
    assert coverage[0].role == "coverage" and coverage[0].format == "cobertura"
