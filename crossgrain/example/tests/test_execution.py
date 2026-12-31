"""Exercise the runnable example as a workspace using Crossgrain services."""

from crossgrain.services.execution import ExecutionService
from crossgrain.services.workspace import WorkspaceService


def test_execution_service_does_not_print_by_default(demo, capsys):
    ws = WorkspaceService().load(demo)
    assert ExecutionService(ws).run(["core:build"], jobs=1, cache_enabled=False)
    assert capsys.readouterr().out == ""
    assert (demo / "packages/core/generated/core.txt").is_file()
