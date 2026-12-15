"""Meta-validate repository JSON Schemas using jsonschema's draft validators."""

import argparse
import json
import sys
from pathlib import Path

from jsonschema.exceptions import SchemaError
from jsonschema.validators import validator_for

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCHEMA_DIR = ROOT / ".alint/schemas"


def validate_directory(schema_dir: Path) -> int:
    """Validate every *.schema.json definition in a directory."""
    paths = sorted(schema_dir.rglob("*.schema.json"))
    if not paths:
        print(f"No *.schema.json files found in {schema_dir}", file=sys.stderr)
        return 1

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
            print(f"INVALID {label}: {error}", file=sys.stderr)
        else:
            try:
                label = path.relative_to(schema_dir)
            except ValueError:
                label = path
            print(f"valid   {label}")

    if failures:
        print(
            f"{failures} of {len(paths)} JSON Schema definition(s) invalid",
            file=sys.stderr,
        )
        return 1
    print(f"Validated {len(paths)} JSON Schema definition(s).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "schema_dir",
        nargs="?",
        type=Path,
        default=DEFAULT_SCHEMA_DIR,
        help="directory containing *.schema.json files (default: .alint/schemas)",
    )
    args = parser.parse_args()
    return validate_directory(args.schema_dir)


if __name__ == "__main__":
    raise SystemExit(main())
