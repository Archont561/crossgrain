"""Stable public API re-exports for Crossgrain integrations."""

from .errors import CrossgrainError
from .plugins import (
    PluginCommandGroup,
    PluginContext,
    PluginInfo,
    PluginWorkspaceSnapshot,
    WorkflowActionContext,
    WorkflowActionDescriptor,
    WorkflowActionPort,
    hookimpl,
)
from .services.generation import GenerationPlan, plan_file_write
from .services.project_mutation import MutationPlan
from .services.template_engine import TemplateRenderer
from .services.workflows import (
    WorkflowDefinition,
    WorkflowValidationError,
    discover_workflows,
    load_workflow,
    validate_workflow_data,
)
from .services.yaml_loader import safe_load as safe_load_yaml
from .task_context import (
    INPUTS_ENV,
    OUTPUTS_ENV,
    TaskArtifact,
    TaskArtifactNotFound,
    TaskContext,
    TaskContextError,
    TaskContextNotAvailable,
)

__all__ = [
    "INPUTS_ENV",
    "OUTPUTS_ENV",
    "CrossgrainError",
    "GenerationPlan",
    "MutationPlan",
    "PluginCommandGroup",
    "PluginContext",
    "PluginInfo",
    "PluginWorkspaceSnapshot",
    "TaskArtifact",
    "TaskArtifactNotFound",
    "TaskContext",
    "TaskContextError",
    "TaskContextNotAvailable",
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
]
