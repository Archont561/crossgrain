from crossgrain.errors import CrossgrainError
from crossgrain.services.workspace import Workspace

from crossgrain import core


def test_compatibility_facade_exports_domain_and_services():
    assert core.Workspace is Workspace
    assert core.CrossgrainError is CrossgrainError
    assert {"Workspace", "run", "fingerprint", "git_changes", "RunOptions"} <= set(
        core.__all__
    )


def test_compatibility_run_passes_all_arguments(monkeypatch):
    seen = []

    def fake(*args, **kwargs):
        seen.append((args, kwargs))
        return True

    monkeypatch.setattr(core, "_run", fake)
    ws = object()
    assert core.run(ws, ["task"], 2, True, None, cache_enabled=False)
    assert seen == [((ws, ["task"], 2, True, None), {"cache_enabled": False})]


def test_compatibility_run_accepts_run_options(monkeypatch):
    seen = []

    def fake(*args, **kwargs):
        seen.append((args, kwargs))
        return "ok"

    monkeypatch.setattr(core, "_run", fake)
    ws = object()
    options = core.RunOptions(jobs=3, fresh=True, cache_enabled=False)
    assert core.run(ws, ["task"], options, emit="emit") == "ok"
    assert seen == [((ws, ["task"], options, False, "emit"), {"cache_enabled": None})]
