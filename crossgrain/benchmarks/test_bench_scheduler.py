"""Non-gating micro-benchmarks for cache-aware DAG scheduling hot paths.

Run explicitly (not collected by default testpaths):
    python -m pytest ./benchmarks --benchmark-only -q
"""

from __future__ import annotations

from pathlib import Path

import pytest
from crossgrain.domain import Task
from crossgrain.models import TaskDefinition
from crossgrain.services.cache import CacheService, fingerprint
from crossgrain.services.execution import ExecutionService
from crossgrain.services.graph import GraphService
from crossgrain.services.planning import PlanningService
from crossgrain.settings import ManifestSettings


class _Workspace:
    def __init__(self, root: Path, tasks: dict[str, Task]):
        self.root = root
        self.projects = {}
        self.manifest = type("Manifest", (), {})()
        self.manifest.settings = ManifestSettings()
        self.tasks = tasks

    def effective_settings(self, **cli_overrides):
        from crossgrain.services.settings import effective_settings

        return effective_settings(self.manifest.settings, **cli_overrides)


def _make_task(root: Path, name: str, deps: list[str]) -> Task:
    out = root / "out" / f"{name}.txt"
    inp = root / "in" / f"{name}.in"
    out.parent.mkdir(exist_ok=True)
    inp.parent.mkdir(exist_ok=True)
    inp.write_text(f"input-{name}\n", encoding="utf-8")
    td = TaskDefinition(
        command=f"python3 -c \"import pathlib; pathlib.Path('{out.as_posix()}').write_text('{name}\\n')\"",
        depends=list(deps),
        inputs=[f"in/{name}.in"],
        outputs={"out": f"out/{name}.txt"},
    )
    return Task(
        key=name,
        name=name,
        project=None,
        cwd=root,
        command=td.command,
        depends=list(deps),
        inputs=list(td.inputs or []),
        outputs={
            "out": {
                "path": f"out/{name}.txt",
                "absolute": out,
                "role": None,
                "format": None,
            }
        },
        tags=[],
        env={},
        cache=True,
        definition=td,
        deps=list(deps),
    )


def _fan_out_workspace(tmp_path: Path, leaves: int = 8) -> _Workspace:
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nname="bench"\n', encoding="utf-8"
    )
    spec = {"root": [], **{f"leaf{i}": ["root"] for i in range(leaves)}}
    tasks = {name: _make_task(tmp_path, name, deps) for name, deps in spec.items()}
    return _Workspace(tmp_path, tasks)


@pytest.fixture
def fan_out_workspace(tmp_path):
    """Arrange a root task and eight dependent leaves for scheduling benchmarks."""
    return _fan_out_workspace(tmp_path)


@pytest.fixture
def small_workspace(tmp_path):
    """Arrange a small workspace for isolated fingerprint timing."""
    return _fan_out_workspace(tmp_path, leaves=2)


@pytest.fixture
def cache_hit_path(fan_out_workspace):
    """Prepare one cached task and return its cache-hit operation."""
    workspace = fan_out_workspace
    cache = CacheService(workspace, True)
    task = workspace.tasks["root"]
    task.outputs["out"]["absolute"].write_text("root\n", encoding="utf-8")
    ticket = cache.refresh(
        cache.ticket(task, compute_fingerprint=False), task, workspace
    )
    assert cache.store(ticket, task)

    def hit_path():
        refreshed = cache.refresh(
            cache.ticket(task, compute_fingerprint=False), task, workspace
        )
        return cache.hit(refreshed, task)

    return hit_path


@pytest.fixture
def warm_run(fan_out_workspace):
    """Warm all task outputs and return the repeated cached execution operation."""
    workspace = fan_out_workspace
    selected = list(workspace.tasks)
    initial_run_succeeded = ExecutionService(workspace).run(
        selected, 1, False, lambda _: None, cache_enabled=True
    )
    assert initial_run_succeeded

    def run():
        return ExecutionService(workspace).run(
            selected, 1, False, lambda _: None, cache_enabled=True
        )

    return run


def test_bench_plan_fan_out(benchmark, fan_out_workspace):
    # Arrange
    planning = PlanningService(fan_out_workspace, GraphService(fan_out_workspace))
    selected = list(fan_out_workspace.tasks)

    # Act
    result = benchmark(planning.plan_selected, selected)

    # Assert
    assert result.order[0] == "root"
    assert len(result.order) == len(fan_out_workspace.tasks)


def test_bench_fingerprint(benchmark, small_workspace):
    # Arrange
    task = small_workspace.tasks["root"]

    # Act
    digest = benchmark(fingerprint, small_workspace, task)

    # Assert
    assert len(digest) == 64


def test_bench_cache_hit_path(benchmark, cache_hit_path):
    # Arrange: the fixture stores a completed output in the cache.

    # Act
    is_cache_hit = benchmark(cache_hit_path)

    # Assert
    assert is_cache_hit is True


def test_bench_warm_all_hits(benchmark, warm_run):
    # Arrange: the fixture runs the task graph once to warm every cache entry.

    # Act
    succeeded = benchmark(warm_run)

    # Assert
    assert succeeded is True
