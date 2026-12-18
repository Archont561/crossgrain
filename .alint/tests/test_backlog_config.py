"""Validate the project-owned backlog configuration contract."""

import pytest
import yaml
from jsonschema.exceptions import ValidationError

from tools.scripts.validate_backlog_config import ROOT, validate_config


def test_repository_backlog_config_is_valid():
    validate_config()


def test_default_status_must_be_declared(tmp_path):
    config_path = tmp_path / "config.yml"
    config = yaml.safe_load((ROOT / "backlog/config.yml").read_text())
    config["default_status"] = "Unknown"
    config_path.write_text(yaml.safe_dump(config))

    with pytest.raises(ValueError, match="default_status must be one of statuses"):
        validate_config(config_path)


def test_backlog_config_schema_rejects_wrong_types(tmp_path):
    config_path = tmp_path / "config.yml"
    config = yaml.safe_load((ROOT / "backlog/config.yml").read_text())
    config["auto_commit"] = "yes"
    config_path.write_text(yaml.safe_dump(config))

    with pytest.raises(ValidationError, match="is not of type 'boolean'"):
        validate_config(config_path)
