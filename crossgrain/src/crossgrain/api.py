"""Stable public API re-exports for Crossgrain workflows and task context."""

from .errors import CrossgrainError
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
    "TaskArtifact",
    "TaskArtifactNotFound",
    "TaskContext",
    "TaskContextError",
    "TaskContextNotAvailable",
    "TemplateRenderer",
    "WorkflowDefinition",
    "WorkflowValidationError",
    "discover_workflows",
    "load_workflow",
    "plan_file_write",
    "safe_load_yaml",
    "validate_workflow_data",
]
