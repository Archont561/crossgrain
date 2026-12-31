"""Isolock restoration uses Git remote fetch before locked offline sync."""

import subprocess
import sys

import pytest

from crossgrain.repository.commands import isolation


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Isolock bootstrap profiles are Linux-only",
)
def test_remote_restore_fetches_every_profile_before_offline_sync(
    monkeypatch, tmp_path
):
    seed = tmp_path / ".isolock/bin/isolock"
    seed.parent.mkdir(parents=True)
    seed.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    seed.chmod(0o755)
    bootstrap = tmp_path / ".isolock/bootstrap.sh"
    bootstrap.parent.mkdir(parents=True, exist_ok=True)
    bootstrap.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(isolation.subprocess, "run", fake_run)
    isolation.restore_profiles(tmp_path, "remote")
    assert calls[0] == [
        "sh",
        str(bootstrap),
        "--profile",
        "default",
        "--platform",
        "linux-64",
        "--remote",
    ]
    assert [command[1] for command in calls[1:]] == [
        action for _ in isolation.PROFILES for action in ("fetch", "sync")
    ]
    assert all(command[-1] == "--offline" for command in calls[2::2])
