"""Exercise the Pixi lock check through Pixi's injected executable path."""

import subprocess

from scripts import check_pixi_lock


def test_pixi_lock_check_uses_injected_pixi_executable(monkeypatch, tmp_path):
    pixi = tmp_path / "pixi executable"
    monkeypatch.setenv("PIXI_EXE", str(pixi))
    calls = []

    def run(args, *, cwd, check):
        calls.append((args, cwd, check))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(check_pixi_lock.subprocess, "run", run)

    assert check_pixi_lock.main() == 0
    assert calls == [([str(pixi), "lock", "--check"], check_pixi_lock.ROOT, False)]


def test_pixi_lock_check_requires_active_pixi_context(monkeypatch, capsys):
    monkeypatch.delenv("PIXI_EXE", raising=False)

    assert check_pixi_lock.main() == 1
    assert "Run this check through Pixi" in capsys.readouterr().err
