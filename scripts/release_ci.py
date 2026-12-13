"""GitHub Actions release glue; actual build and changelog remain Crossgrain tasks."""

import argparse
from pathlib import Path

from _utils.release_ci import output_commit, publish_github, verify

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation", choices=("output-commit", "verify", "publish-github")
    )
    args = parser.parse_args()
    {
        "output-commit": output_commit,
        "verify": verify,
        "publish-github": publish_github,
    }[args.operation](ROOT)


if __name__ == "__main__":
    main()
