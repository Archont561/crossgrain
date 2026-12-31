import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
from crossgrain.core import Workspace, fingerprint
from crossgrain.errors import CrossgrainError
from crossgrain.services.cache import CacheService, FileLock
from hypothesis import given, settings
from hypothesis import strategies as st


@pytest.fixture
def task_workspace_factory(workspace_factory):
    """Build isolated single-task workspaces from only scenario-specific details."""

    def build(
        *, command="true", inputs=(), output="result.txt", cache=None, files=None
    ):
        task = {"command": command, "inputs": list(inputs)}
        if cache is not None:
            task["cache"] = cache
        if output is not None:
            task["outputs"] = {"result": {"path": output}}
        return workspace_factory(tasks={"build": task}, files=files)

    return build


def _blocking_writer_script(result_statement):
    """Create a worker script that pauses at a parent-controlled release file."""
    return (
        "from pathlib import Path\nimport time\n"
        "with Path('runs.log').open('a') as stream: stream.write('run\\n')\n"
        "Path('started').touch()\n"
        "deadline = time.monotonic() + 30\n"
        "while not Path('release').exists():\n"
        "    if time.monotonic() >= deadline: raise SystemExit('release timed out')\n"
        "    time.sleep(0.01)\n"
        f"{result_statement}\n"
    )


def _wait_for_files(*paths: Path, timeout: float = 10) -> bool:
    """Wait for explicit test-process handshakes, with a bounded failure time."""
    deadline = time.monotonic() + timeout
    while not all(path.exists() for path in paths):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.01)
    return True


def test_source_deletion_changes_fingerprint(demo):
    workspace = Workspace(demo)
    old = fingerprint(workspace, workspace.tasks["app:build"])

    (demo / "packages/core/src.txt").unlink()

    assert fingerprint(workspace, workspace.tasks["app:build"]) != old


@settings(max_examples=40, deadline=None)
@given(st.binary(max_size=128))
def test_declared_input_content_changes_fingerprint(content):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "crossgrain.toml").write_text(
            '[workspace]\nprojects=[]\n[tasks.build]\ncommand="true"\ninputs=["data.bin"]\n'
        )
        input_file = root / "data.bin"
        input_file.write_bytes(content)
        workspace = Workspace(root)
        task = workspace.tasks["build"]
        before = fingerprint(workspace, task)

        assert fingerprint(workspace, task) == before

        input_file = workspace.root / "data.bin"
        input_file.write_bytes(content + b"\x00")
        assert fingerprint(workspace, task) != before
        input_file.write_bytes(content)
        assert fingerprint(workspace, task) == before


def test_failed_atomic_cache_replace_preserves_previous_record(
    tmp_path, task_workspace_factory, monkeypatch
):
    workspace = task_workspace_factory(
        inputs=("input.txt",),
        files={"input.txt": "stable input", "result.txt": "first output"},
    )
    task = workspace.tasks["build"]
    cache = CacheService(workspace)
    ticket = cache.ticket(task)
    assert ticket is not None and cache.store(ticket, task)
    prior = ticket.path.read_bytes()

    (tmp_path / "result.txt").write_text("second output")

    def interrupted_replace(*_args):
        raise OSError("simulated interrupted record replacement")

    monkeypatch.setattr(
        "crossgrain.services.atomic_write.os.replace", interrupted_replace
    )
    with pytest.raises(OSError, match="interrupted"):
        cache.store(ticket, task)

    assert ticket.path.read_bytes() == prior
    assert list(cache.directory.glob("*.tmp")) == []


def test_file_lock_times_out_and_releases_after_exception(tmp_path):
    lock_path = tmp_path / "task.lock"
    lock = FileLock(timeout_seconds=0.2)

    with pytest.raises(RuntimeError, match="task failed"), lock.locked(lock_path):
        raise RuntimeError("task failed")

    with lock.locked(lock_path):
        pass
    assert lock_path.exists()

    ready = tmp_path / "lock-ready"
    release = tmp_path / "lock-release"
    worker_script = """
import sys
import time
from pathlib import Path
from crossgrain.services.cache import FileLock

lock_path, ready, release = map(Path, sys.argv[1:])
with FileLock().locked(lock_path):
    ready.touch()
    deadline = time.monotonic() + 10
    while not release.exists():
        if time.monotonic() >= deadline:
            raise SystemExit(2)
        time.sleep(0.01)
"""
    worker = subprocess.Popen(
        [
            sys.executable,
            "-c",
            worker_script,
            str(lock_path),
            str(ready),
            str(release),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert _wait_for_files(ready)
        with pytest.raises(
            CrossgrainError, match="timed out waiting for task cache lock"
        ):
            with FileLock(timeout_seconds=0.02).locked(lock_path):
                pytest.fail(
                    "a second process must time out while the first holds the lock"
                )
    finally:
        release.touch()
        stdout, stderr = worker.communicate(timeout=10)

    assert worker.returncode == 0, (stdout, stderr)


def test_cache_disabled_globally_does_not_create_cache_directory(
    tmp_path, task_workspace_factory
):
    workspace = task_workspace_factory()
    task = workspace.tasks["build"]

    cache = CacheService(workspace, enabled=False)

    assert cache.ticket(task) is None
    assert not cache.directory.exists()


def test_task_with_cache_false_has_no_cache_ticket(task_workspace_factory):
    workspace = task_workspace_factory(cache=False)

    ticket = CacheService(workspace, enabled=True).ticket(workspace.tasks["build"])

    assert ticket is None


def test_cache_lock_is_held_until_process_exit_and_second_run_hits_cache(
    tmp_path, task_workspace_factory
):
    task_workspace_factory(
        command="python writer.py",
        inputs=("writer.py",),
        files={
            "writer.py": _blocking_writer_script(
                "Path('result.txt').write_text('complete')"
            )
        },
    )
    package_root = Path(__file__).resolve().parents[3] / "src"
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(package_root), env.get("PYTHONPATH", "")) if part
    )
    worker_script = Path(__file__).with_name("cache_lock_worker.py")
    processes = [
        subprocess.Popen(
            [sys.executable, str(worker_script), str(index)],
            cwd=tmp_path,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for index in range(2)
    ]

    try:
        assert _wait_for_files(tmp_path / "lock-request-0", tmp_path / "lock-request-1")
        (tmp_path / "lock-gate").touch()
        assert _wait_for_files(tmp_path / "started")
    finally:
        (tmp_path / "lock-gate").touch()
        (tmp_path / "release").touch()
    results = [process.communicate(timeout=30) for process in processes]

    assert [process.returncode for process in processes] == [0, 0], results
    assert (tmp_path / "runs.log").read_text().splitlines() == ["run"]
    assert (tmp_path / "result.txt").read_text() == "complete"


def test_inputs_changed_during_execution_are_not_cached(
    tmp_path, task_workspace_factory
):
    from concurrent.futures import ThreadPoolExecutor

    from crossgrain.services.execution import ExecutionService

    workspace = task_workspace_factory(
        command="python writer.py",
        inputs=("writer.py", "input.txt"),
        files={
            "input.txt": "before",
            "writer.py": _blocking_writer_script(
                "Path('result.txt').write_text(Path('input.txt').read_text())"
            ),
        },
    )
    messages = []
    release = tmp_path / "release"

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(
            ExecutionService(workspace).run, ["build"], 1, emit=messages.append
        )
        try:
            assert _wait_for_files(tmp_path / "started")
            (tmp_path / "input.txt").write_text("after")
        finally:
            release.touch()
        assert future.result(timeout=10)

    assert "done    build" in messages
    assert not any((tmp_path / ".crossgrain/cache").glob("*.json"))

    messages.clear()
    assert ExecutionService(workspace).run(["build"], 1, emit=messages.append)
    assert "run     build" in messages and "cached  build" not in messages
    assert (tmp_path / "result.txt").read_text() == "after"


def test_deferred_ticket_fingerprint_is_fail_closed_until_refreshed(
    tmp_path, task_workspace_factory
):
    workspace = task_workspace_factory(
        inputs=("input.txt",),
        files={"input.txt": "stable input", "result.txt": "output"},
    )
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
