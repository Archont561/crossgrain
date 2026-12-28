"""Steps for building and validating Crossgrain distributions."""

from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

from packaging.utils import (
    canonicalize_name,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import Version


def validate_output(root: Path, output: Path) -> None:
    expected = root / "release-artifacts" / "dist"
    if (
        output != expected
        or output.parent.is_symlink()
        or output.is_symlink()
        or not output.resolve().is_relative_to(root)
    ):
        raise SystemExit("unexpected or unsafe distributions output path")


def prepare_output(output: Path) -> None:
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)


def build_distributions(root: Path, output: Path) -> None:
    subprocess.run(
        [sys.executable, "-m", "build", "--no-isolation", "--outdir", str(output)],
        check=True,
        cwd=root / "packages/crossgrain",
    )


def validate_distributions(root: Path, output: Path) -> None:
    wheels = list(output.glob("*.whl"))
    sdists = list(output.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1 or len(list(output.iterdir())) != 2:
        raise SystemExit("expected exactly one wheel and one source distribution")
    if any(
        not p.is_file() or p.is_symlink() or p.stat().st_size == 0
        for p in (*wheels, *sdists)
    ):
        raise SystemExit("distribution artifact is missing, empty, or a symlink")
    metadata = tomllib.loads((root / "packages/crossgrain/pyproject.toml").read_text())[
        "project"
    ]
    name, version = canonicalize_name(metadata["name"]), Version(metadata["version"])
    wheel_name, wheel_version, *_ = parse_wheel_filename(wheels[0].name)
    sdist_name, sdist_version = parse_sdist_filename(sdists[0].name)
    if (wheel_name, wheel_version) != (name, version) or (
        sdist_name,
        sdist_version,
    ) != (name, version):
        raise SystemExit(
            "distribution filenames do not match the project name and version"
        )
