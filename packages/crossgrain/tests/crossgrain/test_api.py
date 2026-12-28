from crossgrain.task_context import (
    INPUTS_ENV,
    OUTPUTS_ENV,
    TaskArtifact,
    TaskArtifactNotFound,
    TaskContext,
    TaskContextError,
    TaskContextNotAvailable,
)

from crossgrain import api


def test_api_reexports_canonical_task_context_symbols():
    assert api.TaskContext is TaskContext
    assert api.TaskArtifact is TaskArtifact
    assert api.TaskContextError is TaskContextError
    assert api.TaskContextNotAvailable is TaskContextNotAvailable
    assert api.TaskArtifactNotFound is TaskArtifactNotFound
    assert api.INPUTS_ENV == INPUTS_ENV
    assert api.OUTPUTS_ENV == OUTPUTS_ENV


def test_api_all_matches_reexports():
    assert api.__all__ == [
        "INPUTS_ENV",
        "OUTPUTS_ENV",
        "TaskArtifact",
        "TaskArtifactNotFound",
        "TaskContext",
        "TaskContextError",
        "TaskContextNotAvailable",
    ]
