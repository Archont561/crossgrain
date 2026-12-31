"""Validate the project-owned backlog configuration contract."""

import yaml

from crossgrain.repository.commands import validation


def test_repository_backlog_config_is_valid():
    result = validation.backlog_config()
    assert result.code == 0, result.stderr
    assert "backlog/config.yml is valid" in result.stdout


def test_default_status_must_be_declared(validation_tree):
    config = yaml.safe_load((validation.ROOT / "backlog/config.yml").read_text())
    config["default_status"] = "Unknown"
    validation_tree(
        validation,
        schema_name="backlog-config.schema.json",
        config_path="backlog/config.yml",
        contents=yaml.safe_dump(config),
    )

    result = validation.backlog_config()
    assert result.code == 1
    assert "default_status must be one of statuses" in result.stderr


def test_backlog_config_schema_rejects_wrong_types(validation_tree):
    config = yaml.safe_load((validation.ROOT / "backlog/config.yml").read_text())
    config["auto_commit"] = "yes"
    validation_tree(
        validation,
        schema_name="backlog-config.schema.json",
        config_path="backlog/config.yml",
        contents=yaml.safe_dump(config),
    )

    result = validation.backlog_config()
    assert result.code == 1
    assert "is not of type 'boolean'" in result.stderr
