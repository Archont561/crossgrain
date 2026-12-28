"""CLI inspection and fail-safe scaffolds against the real Crossgrain workspace."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from crossgrain.cli import app
from narthex_cli import NarthexTestRunner

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/crossgrain/crossgrain.toml").is_file()
)


@pytest.fixture
def repo(monkeypatch):
    monkeypatch.chdir(ROOT)
    return ROOT


def invoke(args):
    return NarthexTestRunner().invoke(app, args)


@pytest.mark.parametrize(
    "args", [[], ["project"], ["graph"], ["artifact"], ["check"], ["release"]]
)
def test_help_lists_groups_and_scaffolds(repo, args):
    result = invoke([*args, "--help"])
    assert result.exit_code == 0, result.output
    if args == ["release"]:
        assert "[Scaffold]" in result.output
    if args == ["check"]:
        assert "configured" in result.output


def test_entrypoints_work(repo):
    for args in (
        [sys.executable, "-m", "crossgrain", "project", "list", "--json"],
        [sys.executable, "-m", "crossgrain.cli", "graph", "projects", "--json"],
    ):
        result = subprocess.run(
            args,
            check=False,
            cwd=repo,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)
