"""Validate the repository's tox configuration contract."""

import pytest
from jsonschema.exceptions import ValidationError

from tools.scripts.validate_tox_config import ROOT, validate_config


def test_repository_tox_config_matches_schema():
    validate_config()


def test_tox_config_requires_platform_commands(tmp_path):
    config_path = tmp_path / "tox.ini"
    contents = (ROOT / "tox.ini").read_text()
    contents = contents.replace(
        "commands =\n    python -m crossgrain --help\n    python -m pytest -q -c crossgrain/pyproject.toml crossgrain/tests\n",
        "commands =\n",
    )
    config_path.write_text(contents)

    with pytest.raises(ValidationError):
        validate_config(config_path)
