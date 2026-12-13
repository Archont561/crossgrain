"""Build exactly one wheel and source distribution into Crossgrain's declared output."""

from pathlib import Path
import os

from _utils.build import (
    build_distributions,
    prepare_output,
    validate_distributions,
    validate_output,
)

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    output = Path(os.environ["CROSSGRAIN_OUTPUT_DISTRIBUTIONS"])
    validate_output(ROOT, output)
    prepare_output(output)
    build_distributions(ROOT, output)
    validate_distributions(ROOT, output)


if __name__ == "__main__":
    main()
