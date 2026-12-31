from __future__ import annotations

from collections.abc import Mapping

import pytest
from crossgrain.workflow_actions import (
    RegisteredWorkflowAction,
    WorkflowActionContext,
    WorkflowActionDescriptor,
    WorkflowActionPort,
)


def _descriptor(**overrides: object) -> WorkflowActionDescriptor:
    values: dict[str, object] = {
        "action_id": "example-action",
        "version": "1.2.3",
        "inputs": {"message": WorkflowActionPort("string")},
        "outputs": {"result": WorkflowActionPort("string")},
        "platforms": ("linux-64",),
        "effects": ("workspace-read",),
        "run": lambda _context, _inputs: {"result": "ok"},
    }
    values.update(overrides)
    return WorkflowActionDescriptor(**values)  # type: ignore[arg-type]


def test_workflow_action_ports_validate_and_freeze_path_defaults() -> None:
    port = WorkflowActionPort("paths", required=False, default=["src", "tests"])

    assert port.default == ("src", "tests")
    assert WorkflowActionPort("enum", values=("fast", "full")).values == (
        "fast",
        "full",
    )


@pytest.mark.parametrize(
    "factory",
    [
        lambda: WorkflowActionPort("enum"),
        lambda: WorkflowActionPort("integer", values=("1",)),
        lambda: WorkflowActionPort("boolean", required=True, default=True),
        lambda: WorkflowActionPort("integer", required=False, default=True),
        lambda: WorkflowActionPort("paths", required=False, default=["src", 1]),
    ],
)
def test_workflow_action_ports_reject_invalid_declarations(factory) -> None:
    with pytest.raises((TypeError, ValueError)):
        factory()


def test_workflow_action_descriptor_freezes_declarations_and_runs() -> None:
    inputs = {"message": WorkflowActionPort("string")}
    descriptor = _descriptor(inputs=inputs)
    inputs["extra"] = WorkflowActionPort("boolean")
    context = WorkflowActionContext(
        plugin=object(), workflow="build", job="compile", step="action"
    )

    assert isinstance(descriptor.inputs, Mapping)
    assert tuple(descriptor.inputs) == ("message",)
    assert descriptor.run(context, {"message": "hello"}) == {"result": "ok"}
    with pytest.raises(TypeError):
        descriptor.inputs["other"] = WorkflowActionPort("string")  # type: ignore[index]


def test_workflow_action_descriptor_rejects_invalid_metadata_and_ports() -> None:
    for override, error in (
        ({"action_id": "Not-valid"}, ValueError),
        ({"version": "1.2"}, ValueError),
        ({"platforms": ("unknown",)}, ValueError),
        ({"effects": ("unknown",)}, ValueError),
        ({"cache_policy": "enabled"}, ValueError),
        (
            {"outputs": {"result": WorkflowActionPort("string", required=False)}},
            ValueError,
        ),
        ({"inputs": {"bad name": WorkflowActionPort("string")}}, ValueError),
        ({"run": None}, TypeError),
    ):
        with pytest.raises(error):
            _descriptor(**override)


def test_registered_workflow_action_keeps_plugin_binding() -> None:
    context = WorkflowActionContext(
        plugin=object(), workflow="build", job="compile", step="action"
    )
    descriptor = _descriptor()
    registered = RegisteredWorkflowAction("plugin-example", 1, context, descriptor)

    assert registered.context is context
    assert registered.descriptor is descriptor
