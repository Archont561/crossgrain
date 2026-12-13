"""CLI inspection and fail-safe scaffolds against the real Crossgrain workspace."""

import subprocess
import pytest
from typer.testing import CliRunner
from crossgrain.cli import app


def invoke(args):
    return CliRunner().invoke(app, args)


@pytest.mark.parametrize(
    "args",
    [
        ["release", "units"],
        ["release", "plan"],
        ["release", "plan", "crossgrain", "--base", "HEAD"],
        ["release", "prepare", "crossgrain", "--dry-run"],
        ["release", "publish", "crossgrain", "--dry-run"],
    ],
)
def test_scaffolds_fail_without_side_effects(repo, monkeypatch, args):
    paths = [repo / "crossgrain.toml", repo / "crossgrain/crossgrain.toml"]
    before = [p.read_bytes() for p in paths]

    def forbid(*a, **kw):
        raise AssertionError("a scaffold must not spawn subprocesses")

    monkeypatch.setattr(subprocess, "Popen", forbid)
    result = invoke(args)
    assert result.exit_code == 1, result.output
    assert (
        "not implemented" in result.output and "no changes were made" in result.output
    )
    assert [p.read_bytes() for p in paths] == before
