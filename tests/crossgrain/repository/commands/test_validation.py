"""Narthex command tests for repository configuration and schema checks."""

import json

from crossgrain.cli import repository as app_module
from narthex.testing import run


def test_backlog_and_tox_validators_run_as_narthex_commands():
    backlog = run(app_module.app, "backlog-config-check")
    tox = run(app_module.app, "tox-config-check")
    assert backlog.code == 0, backlog.err
    assert "backlog/config.yml is valid" in backlog.out
    assert tox.code == 0, tox.err
    assert "tox.ini is valid" in tox.out


def test_json_schema_check_accepts_an_explicit_directory(tmp_path):
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    (schema_dir / "sample.schema.json").write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object",
            }
        ),
        encoding="utf-8",
    )
    result = run(app_module.app, "json-schema-check", "--schema-dir", str(schema_dir))
    assert result.code == 0, result.err
    assert "valid   sample.schema.json" in result.out
    assert "Validated 1 JSON Schema definition(s)." in result.out


def test_json_schema_check_reports_missing_directory_content(tmp_path):
    result = run(app_module.app, "json-schema-check", "--schema-dir", str(tmp_path))
    assert result.code == 1
    assert "No *.schema.json files found" in result.err
