"""Repository configuration and schema checks built into Crossgrain."""

from __future__ import annotations

import configparser
import json
from dataclasses import dataclass
from json import JSONDecodeError
from pathlib import Path

import yaml
from jsonschema.exceptions import SchemaError, ValidationError
from jsonschema.validators import validator_for

from crossgrain.repository._utils.config_validation import validate_against_schema

ROOT = Path(__file__).resolve().parents[4]


@dataclass(frozen=True)
class CheckResult:
    """Captured text and status from one validation command."""

    code: int
    stdout: str = ""
    stderr: str = ""


def backlog_config() -> CheckResult:
    """Validate backlog/config.yml against its schema and cross-field rules."""
    config_path = ROOT / "backlog/config.yml"
    schema_path = ROOT / ".alint/schemas/backlog-config.schema.json"
    try:
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        validate_against_schema(config, schema_path)
        if config["default_status"] not in config["statuses"]:
            raise ValueError("default_status must be one of statuses")
    except (
        OSError,
        JSONDecodeError,
        yaml.YAMLError,
        ValidationError,
        TypeError,
        ValueError,
    ) as error:
        return CheckResult(1, stderr=f"Invalid backlog/config.yml: {error}\n")
    return CheckResult(0, stdout="backlog/config.yml is valid\n")


_LIST_OPTIONS = {
    ("tox", "requires"),
    ("tox", "env_list"),
    ("testenv:platform", "commands"),
}
_BOOLEAN_OPTIONS = {
    ("testenv:platform", "system_site_packages"),
    ("testenv:platform", "skip_missing_interpreters"),
}


def parse_tox_config(config_path: Path) -> dict[str, dict[str, object]]:
    """Normalize supported tox.ini sections for schema validation."""
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    with config_path.open(encoding="utf-8") as stream:
        parser.read_file(stream, source=str(config_path))
    config: dict[str, dict[str, object]] = {}
    for section in parser.sections():
        values: dict[str, object] = {}
        for key, value in parser.items(section, raw=True):
            option = (section, key)
            if option in _LIST_OPTIONS:
                values[key] = [
                    item.strip()
                    for line in value.splitlines()
                    for item in line.split(",")
                    if item.strip()
                ]
            elif option in _BOOLEAN_OPTIONS:
                values[key] = parser.getboolean(section, key)
            else:
                values[key] = value.strip()
        config[section] = values
    return config


def tox_config() -> CheckResult:
    """Validate tox.ini against its focused JSON Schema."""
    try:
        config = parse_tox_config(ROOT / "tox.ini")
        validate_against_schema(config, ROOT / ".alint/schemas/tox-config.schema.json")
    except (
        OSError,
        configparser.Error,
        JSONDecodeError,
        ValidationError,
        ValueError,
    ) as error:
        return CheckResult(1, stderr=f"Invalid tox.ini: {error}\n")
    return CheckResult(0, stdout="tox.ini is valid\n")


def json_schemas(schema_dir: Path) -> CheckResult:
    """Meta-validate all schema definitions in a directory."""
    paths = sorted(schema_dir.rglob("*.schema.json"))
    if not paths:
        return CheckResult(
            1,
            stderr=f"No *.schema.json files found in {schema_dir}\n",
        )
    stdout: list[str] = []
    stderr: list[str] = []
    failures = 0
    for path in paths:
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(schema, dict):
                raise TypeError("schema root must be a JSON object")
            validator_for(schema).check_schema(schema)
        except (
            OSError,
            json.JSONDecodeError,
            SchemaError,
            TypeError,
            ValueError,
        ) as error:
            failures += 1
            try:
                label = path.relative_to(schema_dir)
            except ValueError:
                label = path
            stderr.append(f"INVALID {label}: {error}")
        else:
            try:
                label = path.relative_to(schema_dir)
            except ValueError:
                label = path
            stdout.append(f"valid   {label}")
    if failures:
        stderr.append(f"{failures} of {len(paths)} JSON Schema definition(s) invalid")
        return CheckResult(
            1,
            "".join(f"{line}\n" for line in stdout),
            "".join(f"{line}\n" for line in stderr),
        )
    stdout.append(f"Validated {len(paths)} JSON Schema definition(s).")
    return CheckResult(0, "".join(f"{line}\n" for line in stdout))
