"""Exercise JSON Schema meta-validation through Crossgrain's repository commands."""

from pathlib import Path

from crossgrain.repository.commands.validation import json_schemas

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "crossgrain.toml").is_file()
    and (path / "crossgrain/src/crossgrain/repository").is_dir()
)


def test_validator_accepts_repository_schemas():
    result = json_schemas(ROOT / ".alint/schemas")
    assert result.code == 0, result.stderr
    assert "Validated" in result.stdout


def test_validator_rejects_invalid_schema_definitions(tmp_path):
    schema = tmp_path / "broken.schema.json"
    schema.write_text(
        '{"$schema":"https://json-schema.org/draft/2020-12/schema","type":"not-a-json-type"}'
    )
    result = json_schemas(tmp_path)
    assert result.code != 0
    assert "broken.schema.json" in result.stderr
