"""Polling watch orchestration with caller-supplied I/O and status callbacks."""

from __future__ import annotations
from collections.abc import Callable
from typing import Any
from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .cache import fingerprint
from .planning import PlanningService


class WatchService:
    def __init__(
        self,
        load: Callable[[], WorkspaceView],
        execute: Callable[..., bool],
        sleep: Callable[[float], None],
        emit: Callable[[str], Any],
        warn: Callable[[str], Any],
    ):
        self.load, self.execute, self.sleep, self.emit, self.warn = (
            load,
            execute,
            sleep,
            emit,
            warn,
        )

    @staticmethod
    def snapshot(
        workspace: WorkspaceView, selector: str, tags: list[str] | None
    ) -> dict[str, str]:
        return {
            k: fingerprint(workspace, workspace.tasks[k])
            for k in PlanningService(workspace).plan(selector, tags).order
        }

    def watch(
        self,
        workspace: WorkspaceView,
        selector: str,
        tags: list[str] | None,
        config,
        resolve: Callable[[WorkspaceView], Any],
        initial_ok: bool,
        fresh: bool,
    ) -> bool:
        previous = self.snapshot(workspace, selector, tags)
        ok = initial_ok
        try:
            while True:
                self.sleep(config.watch_interval)
                try:
                    updated = self.load()
                    new_config = resolve(updated)
                    current = self.snapshot(updated, selector, tags)
                    if current != previous:
                        self.emit("Change detected; rerunning.")
                        workspace, config = updated, new_config
                        selected = list(
                            PlanningService(workspace).plan(selector, tags).selected
                        )
                        ok = self.execute(
                            workspace,
                            selected,
                            config.jobs,
                            fresh,
                            self.emit,
                            cache_enabled=config.cache,
                        )
                        previous = self.snapshot(workspace, selector, tags)
                    else:
                        config = new_config
                except CrossgrainError as e:
                    self.warn(f"watch: {e}")
        except KeyboardInterrupt:
            self.emit("\nStopped watching.")
            return ok
