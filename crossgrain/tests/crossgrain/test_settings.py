import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import crossgrain.cli.tasks as cli_tasks
import pytest
from crossgrain.core import CrossgrainError, Workspace, run
from crossgrain.settings import ManifestSettings, resolve_settings
from pydantic import ValidationError
from typer.testing import CliRunner

from crossgrain import cli

DEMO = (
    next(
        p
        for p in Path(__file__).resolve().parents
        if (p / "src" / "crossgrain").is_dir() and (p / "pyproject.toml").is_file()
    )
    / "examples"
    / "demo"
)


@pytest.fixture
def clean_env(monkeypatch):
    for k in (
        "CROSSGRAIN_JOBS",
        "CROSSGRAIN_CACHE",
        "CROSSGRAIN_WATCH_INTERVAL",
        "CROSSGRAIN_WATCH_BACKEND",
        "crossgrain_jobs",
        "crossgrain_cache",
        "crossgrain_watch_interval",
        "crossgrain_watch_backend",
    ):
        monkeypatch.delenv(k, raising=False)


@pytest.fixture
def demo(tmp_path, clean_env):
    shutil.copytree(
        DEMO,
        tmp_path / "demo",
        ignore=shutil.ignore_patterns("generated", ".crossgrain", "__pycache__"),
    )
    return tmp_path / "demo"


def test_precedence_defaults_manifest_environment_and_cli(monkeypatch, clean_env):
    assert resolve_settings(ManifestSettings()).model_dump() == {
        "jobs": 1,
        "cache": True,
        "watch_interval": 1.0,
        "watch_backend": "poll",
    }
    m = ManifestSettings(
        jobs=3, cache=False, watch_interval=2.0, watch_backend="hybrid"
    )
    assert resolve_settings(m).model_dump() == {
        "jobs": 3,
        "cache": False,
        "watch_interval": 2.0,
        "watch_backend": "hybrid",
    }
    monkeypatch.setenv("CROSSGRAIN_JOBS", "7")
    monkeypatch.setenv("CROSSGRAIN_CACHE", "true")
    monkeypatch.setenv("CROSSGRAIN_WATCH_INTERVAL", "0.25")
    monkeypatch.setenv("CROSSGRAIN_WATCH_BACKEND", "native")
    assert resolve_settings(m).model_dump() == {
        "jobs": 7,
        "cache": True,
        "watch_interval": 0.25,
        "watch_backend": "native",
    }
    assert resolve_settings(
        m, jobs=2, cache=False, watch_interval=3.0, watch_backend="poll"
    ).model_dump() == {
        "jobs": 2,
        "cache": False,
        "watch_interval": 3.0,
        "watch_backend": "poll",
    }
    assert resolve_settings(ManifestSettings()).jobs == 7  # no leaked workspace values


def test_legacy_crossgrain_environment_aliases_are_supported(monkeypatch, clean_env):
    monkeypatch.setenv("CROSSGRAIN_JOBS", "5")
    monkeypatch.setenv("CROSSGRAIN_CACHE", "false")
    monkeypatch.setenv("CROSSGRAIN_WATCH_INTERVAL", "0.5")
    monkeypatch.setenv("CROSSGRAIN_WATCH_BACKEND", "hybrid")
    settings = resolve_settings(ManifestSettings())
    assert settings.model_dump() == {
        "jobs": 5,
        "cache": False,
        "watch_interval": 0.5,
        "watch_backend": "hybrid",
    }
    monkeypatch.setenv("CROSSGRAIN_JOBS", "3")
    assert resolve_settings(ManifestSettings()).jobs == 3


def test_invalid_settings_and_unknown_fields(monkeypatch, demo):
    p = demo / "crossgrain.toml"
    p.write_text(p.read_text() + "\n[settings]\njobs = 0\n")
    with pytest.raises(CrossgrainError, match="settings.jobs"):
        Workspace(demo)
    p.write_text(p.read_text().replace("jobs = 0", 'jobs = "4"'))
    with pytest.raises(CrossgrainError, match="settings.jobs"):
        Workspace(demo)
    p.write_text(p.read_text().replace('jobs = "4"', "workers = 4"))
    with pytest.raises(CrossgrainError, match="settings.workers"):
        Workspace(demo)
    p.write_text(p.read_text().replace("workers = 4", "jobs = 4"))
    monkeypatch.setenv("CROSSGRAIN_JOBS", "bogus")
    w = Workspace(demo)
    with pytest.raises(CrossgrainError, match="invalid settings.*jobs"):
        w.effective_settings()
    assert w.effective_settings(jobs=6).jobs == 6  # CLI overrides an invalid env value
    monkeypatch.setenv("CROSSGRAIN_CACHE", "maybe")
    monkeypatch.setenv("CROSSGRAIN_JOBS", "5")
    with pytest.raises(CrossgrainError, match="invalid settings.*cache"):
        w.effective_settings()
    with pytest.raises(ValidationError):
        resolve_settings(ManifestSettings(), watch_interval=float("nan"))


def test_cli_settings_and_run_override(monkeypatch, demo):
    p = demo / "crossgrain.toml"
    p.write_text(
        p.read_text() + "\n[settings]\njobs = 3\ncache = false\nwatch_interval = 2.0\n"
    )
    monkeypatch.chdir(demo)
    monkeypatch.setenv("CROSSGRAIN_JOBS", "7")
    monkeypatch.setenv("CROSSGRAIN_CACHE", "true")
    response = CliRunner().invoke(cli.app, ["settings"])
    assert response.exit_code == 0
    assert json.loads(response.stdout) == {
        "jobs": 7,
        "cache": True,
        "watch_interval": 2.0,
        "watch_backend": "poll",
    }
    calls = []

    def fake(ws, selected, jobs, fresh=False, emit=None, *, cache_enabled=None):
        if hasattr(jobs, "jobs"):
            options = jobs
            calls.append((selected, options.jobs, options.fresh, options.cache_enabled))
        else:
            calls.append((selected, jobs, fresh, cache_enabled))
        return True

    monkeypatch.setattr(cli_tasks, "run", fake)
    response = CliRunner().invoke(
        cli.app, ["run", "app:build", "--jobs", "2", "--no-cache", "--fresh"]
    )
    assert response.exit_code == 0, response.output
    assert calls == [(["app:build"], 2, True, False)]
    calls.clear()
    response = CliRunner().invoke(cli.app, ["run", "app:build"])
    assert response.exit_code == 0 and calls[0][1:] == (7, False, True)
    monkeypatch.setenv("CROSSGRAIN_JOBS", "bad")
    response = CliRunner().invoke(cli.app, ["run", "app:build", "--jobs", "4"])
    assert response.exit_code == 0 and calls[-1][1] == 4
    assert CliRunner().invoke(cli.app, ["settings"]).exit_code != 0


def test_cache_setting_disables_reads_and_writes(demo):
    w = Workspace(demo)
    log = []
    assert run(w, ["app:build"], 1, False, log.append)
    cache_dir = demo / ".crossgrain/cache"
    records = {p.name: p.read_bytes() for p in cache_dir.iterdir()}
    assert records
    log.clear()
    assert run(w, ["app:build"], 1, False, log.append, cache_enabled=False)
    assert not any(line.startswith("cached") for line in log)
    assert {p.name: p.read_bytes() for p in cache_dir.iterdir()} == records
    log.clear()
    assert run(w, ["app:build"], 1, False, log.append, cache_enabled=True)
    assert "cached  app:build" in log


def test_no_cache_does_not_create_cache_directory(demo, monkeypatch):
    monkeypatch.setenv("CROSSGRAIN_CACHE", "false")
    w = Workspace(demo)
    assert run(w, ["core:build"], 1, False, lambda _: None)
    assert not (demo / ".crossgrain").exists()


def test_per_task_cache_false_wins_over_global_cache(demo):
    p = demo / "packages/core/crossgrain.toml"
    p.write_text(
        p.read_text().replace("[tasks.build]\n", "[tasks.build]\ncache = false\n")
    )
    w = Workspace(demo)
    log = []
    assert run(w, ["core:build"], 1, False, log.append, cache_enabled=True)
    log.clear()
    assert run(w, ["core:build"], 1, False, log.append, cache_enabled=True)
    assert "run     core:build" in log and not any(x.startswith("cached") for x in log)


def test_sources_are_isolated_across_threads(clean_env):
    def load(n):
        return resolve_settings(ManifestSettings(jobs=n)).jobs

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(load, range(1, 50))) == list(range(1, 50))


def test_empty_env_is_invalid_and_dotenv_not_loaded(tmp_path, monkeypatch, clean_env):
    (tmp_path / ".env").write_text("CROSSGRAIN_JOBS=99\n")
    monkeypatch.chdir(tmp_path)
    assert resolve_settings(ManifestSettings()).jobs == 1
    monkeypatch.setenv("CROSSGRAIN_JOBS", "")
    with pytest.raises(ValidationError):
        resolve_settings(ManifestSettings())


def test_watch_reloads_settings_and_respects_cli_override(monkeypatch, demo):
    p = demo / "crossgrain.toml"
    p.write_text(
        p.read_text() + "\n[settings]\njobs = 2\ncache = true\nwatch_interval = 0.2\n"
    )
    monkeypatch.chdir(demo)
    calls = []
    sleeps = []

    def fake_run(ws, selected, jobs, fresh=False, emit=None, *, cache_enabled=None):
        if hasattr(jobs, "jobs"):
            options = jobs
            calls.append((options.jobs, options.cache_enabled))
        else:
            calls.append((jobs, cache_enabled))
        return True

    def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 1:
            p.write_text(
                p.read_text()
                .replace("jobs = 2", "jobs = 4")
                .replace("cache = true", "cache = false")
                .replace("watch_interval = 0.2", "watch_interval = 0.3")
            )
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli_tasks, "run", fake_run)
    monkeypatch.setattr(cli_tasks.time, "sleep", fake_sleep)
    response = CliRunner().invoke(
        cli.app, ["run", "app:build", "--watch", "--jobs", "6"]
    )
    assert response.exit_code == 0, response.output
    assert calls == [(6, True), (6, False)]
    assert sleeps == [0.2, 0.3]
    assert "Change detected" in response.stdout


def test_affected_run_uses_resolved_settings(monkeypatch, demo):
    p = demo / "crossgrain.toml"
    p.write_text(p.read_text() + "\n[settings]\njobs = 3\ncache = false\n")
    monkeypatch.chdir(demo)
    monkeypatch.setattr(
        cli_tasks, "git_changes", lambda root, base: ["packages/core/src.txt"]
    )
    calls = []

    def fake(ws, selected, jobs, fresh=False, emit=None, *, cache_enabled=None):
        if hasattr(jobs, "jobs"):
            options = jobs
            calls.append((selected, options.jobs, options.fresh, options.cache_enabled))
        else:
            calls.append((selected, jobs, fresh, cache_enabled))
        return True

    monkeypatch.setattr(cli_tasks, "run", fake)
    response = CliRunner().invoke(
        cli.app,
        ["affected", ":test", "--base", "HEAD", "--run", "--jobs", "4", "--cache"],
    )
    assert response.exit_code == 0, response.output
    assert calls == [(["app:test", "core:test"], 4, False, True)]
