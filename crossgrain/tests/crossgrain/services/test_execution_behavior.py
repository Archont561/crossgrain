"""Exercise reusable services on Crossgrain's own workspace."""

import shutil
from pathlib import Path

from crossgrain.services.execution import ExecutionService
from crossgrain.services.workspace import WorkspaceService

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain" / "crossgrain.toml").is_file()
)
DEMO = ROOT / "crossgrain/examples/demo"


def test_execution_service_does_not_print_by_default(tmp_path, capsys):
    target = tmp_path / "demo"
    shutil.copytree(
        DEMO,
        target,
        ignore=shutil.ignore_patterns("generated", ".crossgrain", "__pycache__"),
    )
    ws = WorkspaceService().load(target)
    assert ExecutionService(ws).run(["core:build"], jobs=1, cache_enabled=False)
    assert capsys.readouterr().out == ""
    assert (target / "packages/core/generated/core.txt").is_file()
