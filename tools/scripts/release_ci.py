"""GitHub Actions release glue; actual build and changelog remain Crossgrain tasks."""

import argparse
import os
from pathlib import Path

from crossgrain_tools._utils.release_ci import (
    conda_build,
    output_commit,
    publish_github,
    publish_prefix,
    smoke,
    verify,
)

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation",
        choices=(
            "output-commit",
            "verify",
            "publish-github",
            "conda-build",
            "smoke",
            "publish-prefix",
        ),
    )
    operation = parser.parse_args().operation
    if operation == "publish-prefix":
        publish_prefix(
            ROOT,
            release_tag=os.environ.get("CROSSGRAIN_RELEASE_TAG"),
            github_repository=os.environ.get("GITHUB_REPOSITORY"),
        )
        return
    {
        "output-commit": output_commit,
        "verify": verify,
        "publish-github": publish_github,
        "conda-build": conda_build,
        "smoke": smoke,
    }[operation](ROOT)


if __name__ == "__main__":
    main()
