from crossgrain import api
from crossgrain.task_context import (
    INPUTS_ENV,
    OUTPUTS_ENV,
    TaskArtifact,
    TaskArtifactNotFound,
    TaskContext,
    TaskContextError,
    TaskContextNotAvailable,
)


def test_api_reexports_canonical_task_context_symbols():
    assert api.TaskContext is TaskContext
    assert api.TaskArtifact is TaskArtifact
    assert api.TaskContextError is TaskContextError
    assert api.TaskContextNotAvailable is TaskContextNotAvailable
    assert api.TaskArtifactNotFound is TaskArtifactNotFound
    assert api.INPUTS_ENV == INPUTS_ENV
    assert api.OUTPUTS_ENV == OUTPUTS_ENV


def test_api_all_matches_reexports():
    expected = {
        "CrossgrainError",
        "GenerationPlan",
        "MutationPlan",
        "PluginCommandGroup",
        "PluginContext",
        "PluginInfo",
        "PluginWorkspaceSnapshot",
        "TemplateRenderer",
        "WorkflowActionContext",
        "WorkflowActionDescriptor",
        "WorkflowActionPort",
        "WorkflowDefinition",
        "WorkflowValidationError",
        "discover_workflows",
        "hookimpl",
        "load_workflow",
        "plan_file_write",
        "safe_load_yaml",
        "validate_workflow_data",
        "INPUTS_ENV",
        "OUTPUTS_ENV",
        "TaskArtifact",
        "TaskArtifactNotFound",
        "TaskContext",
        "TaskContextError",
        "TaskContextNotAvailable",
    }
    assert set(api.__all__) == expected
    assert all(hasattr(api, name) for name in api.__all__)
