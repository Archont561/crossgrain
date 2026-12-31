"""Typed workflow value declarations used by local Lua steps."""

import pytest

from crossgrain.workflow_values import WorkflowPort, WorkflowStepContext


def test_workflow_port_normalizes_enum_and_path_defaults():
    enum = WorkflowPort("enum", required=False, values=("fast", "full"), default="fast")
    paths = WorkflowPort("paths", required=False, default=["src", "tests"])
    assert enum.values == ("fast", "full")
    assert paths.default == ("src", "tests")


@pytest.mark.parametrize(
    "factory",
    [
        lambda: WorkflowPort("enum"),
        lambda: WorkflowPort("enum", required=False, values=("fast", "fast")),
        lambda: WorkflowPort("integer", required=False, default=True),
        lambda: WorkflowPort("string", default="required-value"),
        lambda: WorkflowPort("paths", required=False, default=["src", 1]),
    ],
)
def test_workflow_port_rejects_invalid_declarations(factory):
    with pytest.raises((TypeError, ValueError)):
        factory()


def test_workflow_step_context_is_just_local_step_identity():
    context = WorkflowStepContext("build", "compile", "validate")
    assert (context.workflow, context.job, context.step) == (
        "build",
        "compile",
        "validate",
    )
