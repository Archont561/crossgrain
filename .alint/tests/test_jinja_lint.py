"""Keep the Jinja template lint gate in the workspace check task."""

import tomllib
from pathlib import Path

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "crossgrain.toml").is_file() and (path / "templates").is_dir()
)


def test_jinja_lint_is_included_in_check():
    manifest = tomllib.loads((ROOT / "crossgrain.toml").read_text())
    tasks = manifest["tasks"]
    assert tasks["jinja-lint"]["command"] == "python scripts/lint_jinja.py"
    assert tasks["jinja-lint"]["pixi"] == {"environment": "jinja", "locked": True}
    assert "jinja-lint" in tasks["check"]["depends"]
    assert tasks["jinja-lint"]["cache"] is False


def test_jinja_templates_have_a_dedicated_locked_environment():
    pixi = tomllib.loads((ROOT / "pixi.toml").read_text())
    assert pixi["environments"]["jinja"] == ["jinja"]
    assert "djlint" in pixi["feature"]["jinja"]["pypi-dependencies"]
