import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
from crossgrain.core import Workspace, fingerprint
from crossgrain.services.cache import CacheService
from hypothesis import given, settings
from hypothesis import strategies as st


def test_source_deletion_changes_fingerprint(demo):
    w = Workspace(demo)
    old = fingerprint(w, w.tasks["app:build"])
    (demo / "packages/core/src.txt").unlink()
    assert fingerprint(w, w.tasks["app:build"]) != old


@settings(max_examples=40, deadline=None)
@given(st.binary(max_size=128))
def test_declared_input_content_changes_fingerprint(content):
    # Create a fresh workspace per example so generated cases never share state.
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        (root / "crossgrain.toml").write_text(
            '[workspace]\nprojects=[]\n[tasks.build]\ncommand="true"\ninputs=["data.bin"]\n'
        )
        input_file = root / "data.bin"
        input_file.write_bytes(content)
        workspace = Workspace(root)
        task = workspace.tasks["build"]
        before = fingerprint(workspace, task)
        assert fingerprint(workspace, task) == before
        input_file.write_bytes(content + b"\x00")
        assert fingerprint(workspace, task) != before
        input_file.write_bytes(content)
        assert fingerprint(workspace, task) == before


def test_failed_atomic_cache_replace_preserves_previous_record(tmp_path, monkeypatch):
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects=[]\n[tasks.build]\ncommand="true"\ninputs=["input.txt"]\n'
        '[tasks.build.outputs.result]\npath="result.txt"\n'
    )
    (tmp_path / "input.txt").write_text("stable input")
    (tmp_path / "result.txt").write_text("first output")
    workspace = Workspace(tmp_path)
    task = workspace.tasks["build"]
    cache = CacheService(workspace)
    ticket = cache.ticket(task)
    assert ticket is not None and cache.store(ticket, task)
    prior = ticket.path.read_bytes()

    (tmp_path / "result.txt").write_text("second output")

    def interrupted_replace(*_args):
        raise OSError("simulated interrupted record replacement")

    monkeypatch.setattr("crossgrain.services.cache.os.replace", interrupted_replace)
    with pytest.raises(OSError, match="interrupted"):
        cache.store(ticket, task)
    assert ticket.path.read_bytes() == prior
    assert list(cache.directory.glob("*.tmp")) == []


def test_cache_contract_disables_untracked_task_and_global_no_cache(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects=[]\n[tasks.build]\ncommand="true"\ninputs=[]\n'
        'cache=false\n[tasks.build.outputs.result]\npath="result.txt"\n'
    )
    workspace = Workspace(tmp_path)
    task = workspace.tasks["build"]
    disabled = CacheService(workspace, enabled=False)
    assert disabled.ticket(task) is None
    assert not disabled.directory.exists()
    assert CacheService(workspace, enabled=True).ticket(task) is None


def test_cache_lock_is_held_until_process_exit_and_second_run_hits_cache(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects=[]\n[tasks.build]\ncommand="python writer.py"\n'
        'inputs=["writer.py"]\n[tasks.build.outputs.result]\npath="result.txt"\n'
    )
    (tmp_path / "writer.py").write_text(
        "from pathlib import Path\nimport time\n"
        "with Path('runs.log').open('a') as stream: stream.write('run\\n')\n"
        "time.sleep(0.6)\nPath('result.txt').write_text('complete')\n"
    )
    package_root = Path(__file__).resolve().parents[3] / "src"
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(package_root), env.get("PYTHONPATH", "")) if part
    )
    worker = (
        "from pathlib import Path; "
        "from crossgrain.services.workspace import WorkspaceService; "
        "from crossgrain.services.execution import ExecutionService; "
        "workspace = WorkspaceService().load(Path.cwd()); "
        "assert ExecutionService(workspace).run(['build'], 1)"
    )
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", worker],
            cwd=tmp_path,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for _ in range(2)
    ]
    results = [process.communicate(timeout=30) for process in processes]
    assert [process.returncode for process in processes] == [0, 0], results
    assert (tmp_path / "runs.log").read_text().splitlines() == ["run"]
    assert (tmp_path / "result.txt").read_text() == "complete"


def test_inputs_changed_during_execution_are_not_cached(tmp_path):
    import threading

    from crossgrain.services.execution import ExecutionService

    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects=[]\n[tasks.build]\ncommand="python writer.py"\n'
        'inputs=["writer.py", "input.txt"]\n'
        '[tasks.build.outputs.result]\npath="result.txt"\n'
    )
    (tmp_path / "input.txt").write_text("before")
    (tmp_path / "writer.py").write_text(
        "from pathlib import Path\nimport time\n"
        "with Path('runs.log').open('a') as stream: stream.write('run\\n')\n"
        "Path('started').touch()\ntime.sleep(0.4)\n"
        "Path('result.txt').write_text(Path('input.txt').read_text())\n"
    )
    workspace = Workspace(tmp_path)
    messages = []
    runner = threading.Thread(
        target=lambda: ExecutionService(workspace).run(
            ["build"], 1, emit=messages.append
        )
    )
    runner.start()
    deadline = time.monotonic() + 10
    while not (tmp_path / "started").exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert (tmp_path / "started").exists()
    (tmp_path / "input.txt").write_text("after")
    runner.join(timeout=10)
    assert not runner.is_alive()
    assert "done    build" in messages
    assert not any((tmp_path / ".crossgrain/cache").glob("*.json"))

    messages.clear()
    assert ExecutionService(workspace).run(["build"], 1, emit=messages.append)
    assert "run     build" in messages and "cached  build" not in messages
    assert (tmp_path / "result.txt").read_text() == "after"


def test_deferred_ticket_fingerprint_is_fail_closed_until_refreshed(tmp_path):
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects=[]\n[tasks.build]\ncommand="true"\ninputs=["input.txt"]\n'
        '[tasks.build.outputs.result]\npath="result.txt"\n'
    )
    (tmp_path / "input.txt").write_text("stable input")
    (tmp_path / "result.txt").write_text("output")
    workspace = Workspace(tmp_path)
    task = workspace.tasks["build"]
    cache = CacheService(workspace)

    deferred = cache.ticket(task, compute_fingerprint=False)
    assert deferred is not None
    assert deferred.path == cache.ticket(task).path
    assert deferred.fingerprint == ""
    assert not cache.hit(deferred, task)
    assert not cache.store(deferred, task)

    refreshed = cache.refresh(deferred, task, workspace)
    assert refreshed.fingerprint == fingerprint(workspace, task)
    assert cache.store(refreshed, task)
    assert cache.hit(refreshed, task)
