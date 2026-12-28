"""CLI inspection and fail-safe scaffolds against the real Crossgrain workspace."""

import subprocess

import pytest
from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def invoke(args):
    return NarthexTestRunner().invoke(app, args)


@pytest.mark.parametrize(
    "args",
    [
        ["release", "plan"],
        ["release", "plan", "crossgrain", "--base", "HEAD"],
        ["release", "prepare", "crossgrain", "--dry-run"],
        ["release", "publish", "crossgrain", "--dry-run"],
    ],
)
def test_scaffolds_fail_without_side_effects(repo, monkeypatch, args):
    paths = [repo / "crossgrain.toml", repo / "packages/crossgrain/crossgrain.toml"]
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


def test_release_units_lists_configured_groups(repo, monkeypatch):
    monkeypatch.chdir(repo)
    result = invoke(["release", "units"])
    assert result.exit_code == 0, result.output
    assert "crossgrain" in result.stdout
    assert "fixed" in result.stdout


def test_release_status_reports_sync(repo, monkeypatch):
    monkeypatch.chdir(repo)
    result = invoke(["release", "status"])
    assert result.exit_code == 0, result.output
    assert "crossgrain" in result.stdout
    assert "ok" in result.stdout
