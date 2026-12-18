"""Shared lint helpers retain command arguments and failure behavior."""

import importlib
import subprocess
from pathlib import Path

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain" / "crossgrain.toml").is_file()
)


@pytest.fixture
def utils(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "tools/src"))
    return importlib.import_module("crossgrain_tools._utils")


def test_shared_lint_commands_keep_groups_and_filenames(utils):
    checks = utils.lint_commands(
        workflows=["./.github/workflows/a.yml"],
        python=["./a space.py"],
        shell=["./script.sh"],
        markdown=["./readme.md"],
    )
    assert checks == [
        ["actionlint", "./.github/workflows/a.yml"],
        ["rude", "check", "--config", "rude.toml", "./a space.py"],
        ["ruff", "check", "--select", "F821,F822,F823,E9", "./a space.py"],
        ["ruff", "format", "--check", "./a space.py"],
        ["shellcheck", "--norc", "./script.sh"],
        ["rumdl", "check", "./readme.md"],
        ["vale", "--no-exit", "./readme.md"],
        ["vale", "--minAlertLevel=error", "./readme.md"],
    ]
    assert utils.lint_commands(workflows=[], python=[], shell=[], markdown=[]) == []
    assert [
        cmd[0]
        for cmd in utils.lint_commands(
            workflows=[], python=[], shell=[], markdown=[], include_empty=True
        )
    ] == ["actionlint", "rude", "ruff", "ruff", "rumdl", "vale", "vale"]


def test_shared_runner_runs_all_checks_and_reports_failures(
    utils, monkeypatch, tmp_path
):
    calls = []

    def run(command, *, cwd, **kwargs):
        calls.append((command, cwd))
        return subprocess.CompletedProcess(
            command, 1 if command[0] == "bad" else 0, "", ""
        )

    monkeypatch.setattr(utils.lint.subprocess, "run", run)
    checks = [["bad", "a space"], ["good", "b"]]
    assert utils.run_checks(checks, cwd=tmp_path, verbose=True) == 1
    assert calls == [(["bad", "a space"], tmp_path), (["good", "b"], tmp_path)]
    assert utils.run_checks([], cwd=tmp_path, verbose=False) == 0
