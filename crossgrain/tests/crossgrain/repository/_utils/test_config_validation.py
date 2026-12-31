"""JSON Schema validation helpers reject malformed schemas and documents."""

import json

import pytest
from jsonschema.exceptions import ValidationError

from crossgrain.repository._utils.config_validation import validate_against_schema


def test_validate_against_schema_accepts_and_rejects_documents(tmp_path):
    schema = tmp_path / "sample.schema.json"
    schema.write_text(json.dumps({"type": "object", "required": ["name"]}))
    validate_against_schema({"name": "Crossgrain"}, schema)
    with pytest.raises(ValidationError):
        validate_against_schema({}, schema)
