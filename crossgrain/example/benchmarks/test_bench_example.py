"""Non-gating benchmark of task ordering for the bundled example workspace."""

from pathlib import Path

import pytest
from crossgrain.services.workspace import WorkspaceService

EXAMPLE = Path(__file__).resolve().parents[1]


@pytest.fixture
def example_workspace():
    """Load the checked-in example workspace for repeatable planning runs."""
    return WorkspaceService().load(EXAMPLE)


def test_bench_example_app_build_order(benchmark, example_workspace):
    task_order = benchmark(example_workspace.order, ["app:build"])
    assert task_order == ["core:build", "app:build"]
