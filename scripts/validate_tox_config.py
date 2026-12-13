"""Validate the repository's tox.ini against its targeted JSON Schema."""

import configparser
from importlib import import_module
from json import JSONDecodeError
import sys
from pathlib import Path

from jsonschema.exceptions import ValidationError

config_validation = import_module(
    "scripts._utils.config_validation" if __package__ else "_utils.config_validation"
)

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "tox.ini"
SCHEMA = ROOT / ".alint/schemas/tox-config.schema.json"
LIST_OPTIONS = {
    ("tox", "requires"),
    ("tox", "env_list"),
    ("testenv:platform", "commands"),
}
BOOLEAN_OPTIONS = {
    ("testenv:platform", "system_site_packages"),
    ("testenv:platform", "skip_missing_interpreters"),
}


def parse_tox_config(config_path: Path) -> dict[str, dict[str, object]]:
    """Normalize the supported tox.ini sections and values for JSON Schema."""
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    with config_path.open(encoding="utf-8") as stream:
        parser.read_file(stream, source=str(config_path))

    config: dict[str, dict[str, object]] = {}
    for section in parser.sections():
        values: dict[str, object] = {}
        for key, value in parser.items(section, raw=True):
            option = (section, key)
            if option in LIST_OPTIONS:
                values[key] = [
                    item.strip()
                    for line in value.splitlines()
                    for item in line.split(",")
                    if item.strip()
                ]
            elif option in BOOLEAN_OPTIONS:
                values[key] = parser.getboolean(section, key)
            else:
                values[key] = value.strip()
        config[section] = values
    return config


def validate_config(config_path: Path = CONFIG, schema_path: Path = SCHEMA) -> None:
    """Validate tox.ini's parsed structure and required platform test commands."""
    config = parse_tox_config(config_path)
    config_validation.validate_against_schema(config, schema_path)


def main() -> int:
    try:
        validate_config()
    except (
        OSError,
        configparser.Error,
        JSONDecodeError,
        ValidationError,
        ValueError,
    ) as error:
        print(f"Invalid tox.ini: {error}", file=sys.stderr)
        return 1
    print("tox.ini is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
