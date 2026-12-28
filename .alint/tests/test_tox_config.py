"""Validate the repository's tox configuration contract."""

from tools.commands import validation


def test_repository_tox_config_matches_schema():
    result = validation.tox_config()
    assert result.code == 0, result.stderr
    assert "tox.ini is valid" in result.stdout


def test_tox_config_requires_platform_commands(validation_tree):
    contents = (validation.ROOT / "tox.ini").read_text()
    contents = contents.replace(
        "commands =\n    python -m crossgrain --help\n    python -m pytest -q -c packages/crossgrain/pyproject.toml packages/crossgrain/tests\n",
        "commands =\n",
    )
    validation_tree(
        validation,
        schema_name="tox-config.schema.json",
        config_path="tox.ini",
        contents=contents,
    )

    result = validation.tox_config()
    assert result.code == 1
