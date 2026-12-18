"""Exercise the repository's standalone JSON Schema meta-validator."""

import subprocess
import sys
from pathlib import Path

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "crossgrain.toml").is_file() and (path / "tools/scripts").is_dir()
)
VALIDATOR = ROOT / "tools/scripts/validate_json_schemas.py"


def test_validator_accepts_repository_schemas():
    result = subprocess.run(
        [sys.executable, str(VALIDATOR)],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Validated" in result.stdout


def test_validator_rejects_invalid_schema_definitions(tmp_path):
    schema = tmp_path / "broken.schema.json"
    schema.write_text(
        '{"$schema":"https://json-schema.org/draft/2020-12/schema","type":"not-a-json-type"}'
    )
    result = subprocess.run(
        [sys.executable, str(VALIDATOR), str(tmp_path)],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "broken.schema.json" in result.stdout + result.stderr
