"""Exercise the Pixi lock check through Pixi's injected executable path."""

import importlib.util
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "tools/scripts/check_pixi_lock.py"
SPEC = importlib.util.spec_from_file_location("check_pixi_lock", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
check_pixi_lock = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_pixi_lock)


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
