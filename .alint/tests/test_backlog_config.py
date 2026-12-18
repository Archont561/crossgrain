"""Validate the project-owned backlog configuration contract."""

import shutil

import yaml

from crossgrain_tools.commands import validation


def _temporary_backlog_tree(tmp_path, monkeypatch, config):
    original_root = validation.ROOT
    root = tmp_path / "repo"
    (root / "backlog").mkdir(parents=True)
    schema_dir = root / ".alint/schemas"
    schema_dir.mkdir(parents=True)
    shutil.copy(
        original_root / ".alint/schemas/backlog-config.schema.json",
        schema_dir / "backlog-config.schema.json",
    )
    (root / "backlog/config.yml").write_text(yaml.safe_dump(config))
    monkeypatch.setattr(validation, "ROOT", root)
    return root


def test_repository_backlog_config_is_valid():
    result = validation.backlog_config()
    assert result.code == 0, result.stderr
    assert "backlog/config.yml is valid" in result.stdout


def test_default_status_must_be_declared(tmp_path, monkeypatch):
    config = yaml.safe_load((validation.ROOT / "backlog/config.yml").read_text())
    config["default_status"] = "Unknown"
    _temporary_backlog_tree(tmp_path, monkeypatch, config)

    result = validation.backlog_config()
    assert result.code == 1
    assert "default_status must be one of statuses" in result.stderr


def test_backlog_config_schema_rejects_wrong_types(tmp_path, monkeypatch):
    config = yaml.safe_load((validation.ROOT / "backlog/config.yml").read_text())
    config["auto_commit"] = "yes"
    _temporary_backlog_tree(tmp_path, monkeypatch, config)

    result = validation.backlog_config()
    assert result.code == 1
    assert "is not of type 'boolean'" in result.stderr
