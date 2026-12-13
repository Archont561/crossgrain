import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.artifacts import ArtifactService
from crossgrain.services.workspace import Workspace


def test_artifact_metadata_tracks_existence(sample_workspace):
    service = ArtifactService(Workspace(sample_workspace))
    info = service.show("build:report")
    assert info.path == "results.xml" and info.role == "tests" and not info.exists
    (sample_workspace / "results.xml").write_text("<testsuite/>")
    assert service.show("build:report").exists
    assert [x.reference for x in service.list("build")] == ["build:report"]
    with pytest.raises(CrossgrainError, match="unknown artifact"):
        service.show("build:missing")
