"""Shared JSON Schema validation for parsed repository configuration."""

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


def validate_against_schema(document: Any, schema_path: Path) -> None:
    """Validate an already-parsed config document against a JSON Schema file."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(document)
