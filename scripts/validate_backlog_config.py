"""Validate the project-owned backlog YAML configuration."""

from importlib import import_module
import sys
from json import JSONDecodeError
from pathlib import Path

import yaml
from jsonschema.exceptions import ValidationError

config_validation = import_module(
    "scripts._utils.config_validation" if __package__ else "_utils.config_validation"
)

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "backlog/config.yml"
SCHEMA = ROOT / ".alint/schemas/backlog-config.schema.json"


def validate_config(config_path: Path = CONFIG, schema_path: Path = SCHEMA) -> None:
    """Parse and validate the backlog config, including its default status link."""
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config_validation.validate_against_schema(config, schema_path)
    if config["default_status"] not in config["statuses"]:
        raise ValueError("default_status must be one of statuses")


def main() -> int:
    try:
        validate_config()
    except (
        OSError,
        JSONDecodeError,
        yaml.YAMLError,
        ValidationError,
        TypeError,
        ValueError,
    ) as error:
        print(f"Invalid backlog/config.yml: {error}", file=sys.stderr)
        return 1
    print("backlog/config.yml is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
