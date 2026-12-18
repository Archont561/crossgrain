"""Validate the repository's tox configuration contract."""

import shutil

from crossgrain_tools.commands import validation


def _temporary_tox_tree(tmp_path, monkeypatch, contents):
    original_root = validation.ROOT
    root = tmp_path / "repo"
    root.mkdir()
    schema_dir = root / ".alint/schemas"
    schema_dir.mkdir(parents=True)
    shutil.copy(
        original_root / ".alint/schemas/tox-config.schema.json",
        schema_dir / "tox-config.schema.json",
    )
    (root / "tox.ini").write_text(contents)
    monkeypatch.setattr(validation, "ROOT", root)


def test_repository_tox_config_matches_schema():
    result = validation.tox_config()
    assert result.code == 0, result.stderr
    assert "tox.ini is valid" in result.stdout


def test_tox_config_requires_platform_commands(tmp_path, monkeypatch):
    contents = (validation.ROOT / "tox.ini").read_text()
    contents = contents.replace(
        "commands =\n    python -m crossgrain --help\n    python -m pytest -q -c crossgrain/pyproject.toml crossgrain/tests\n",
        "commands =\n",
    )
    _temporary_tox_tree(tmp_path, monkeypatch, contents)

    result = validation.tox_config()
    assert result.code == 1
