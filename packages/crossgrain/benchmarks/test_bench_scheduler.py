"""Non-gating micro-benchmarks for cache-aware DAG scheduling hot paths.

Run explicitly (not collected by default testpaths):
    python -m pytest packages/crossgrain/benchmarks --benchmark-only -q
"""

from __future__ import annotations

from pathlib import Path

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


def test_bench_plan_fan_out(benchmark, tmp_path):
    ws = _fan_out_workspace(tmp_path)
    planning = PlanningService(ws, GraphService(ws))
    selected = list(ws.tasks)
    result = benchmark(planning.plan_selected, selected)
    assert result.order[0] == "root"
    assert len(result.order) == len(ws.tasks)


def test_bench_fingerprint(benchmark, tmp_path):
    ws = _fan_out_workspace(tmp_path, leaves=2)
    task = ws.tasks["root"]
    digest = benchmark(fingerprint, ws, task)
    assert len(digest) == 64


def test_bench_cache_hit_path(benchmark, tmp_path):
    ws = _fan_out_workspace(tmp_path)
    cache = CacheService(ws, True)
    task = ws.tasks["root"]
    task.outputs["out"]["absolute"].write_text("root\n", encoding="utf-8")
    ticket = cache.refresh(cache.ticket(task, compute_fingerprint=False), task, ws)
    assert cache.store(ticket, task)

    def hit_path():
        refreshed = cache.refresh(
            cache.ticket(task, compute_fingerprint=False), task, ws
        )
        return cache.hit(refreshed, task)

    assert benchmark(hit_path) is True


def test_bench_warm_all_hits(benchmark, tmp_path):
    ws = _fan_out_workspace(tmp_path)
    selected = list(ws.tasks)
    ExecutionService(ws).run(selected, 1, False, lambda _: None, cache_enabled=True)

    def warm_run():
        ok = ExecutionService(ws).run(
            selected, 1, False, lambda _: None, cache_enabled=True
        )
        assert ok

    benchmark(warm_run)
