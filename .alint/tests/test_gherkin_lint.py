"""Keep the Gherkin feature lint gate in the workspace check task."""

import tomllib
from pathlib import Path

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "crossgrain.toml").is_file()
    and (path / "packages/crossgrain/features").is_dir()
)


def test_gherkin_lint_is_included_in_check():
    manifest = tomllib.loads((ROOT / "crossgrain.toml").read_text())
    tasks = manifest["tasks"]
    task = tasks["gherkin-lint"]
    assert task["command"] == "gherlint lint packages/crossgrain/features"
    assert task["pixi"] == {"environment": "gherkin", "locked": True}
    assert "gherkin-lint" in tasks["check"]["depends"]
    assert task["cache"] is False
