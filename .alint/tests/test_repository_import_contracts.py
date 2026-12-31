"""Prove repository capabilities respect Crossgrain core import boundaries."""

from pathlib import Path

import pytest

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "crossgrain/src/crossgrain/repository").is_dir()
)


@pytest.fixture
def isolated_repository_package(isolated_import_package):
    return isolated_import_package(
        ROOT / "crossgrain/src/crossgrain",
        ROOT / "crossgrain/pyproject.toml",
    )


def test_repository_commands_cannot_import_cli_composition(isolated_repository_package):
    root, run_contracts = isolated_repository_package
    result = run_contracts()
    assert result.returncode == 0, result.stdout + result.stderr

    module = root / "src/crossgrain/repository/commands/validation.py"
    with module.open("a") as file:
        file.write("\nimport crossgrain.cli.repository\n")
    result = run_contracts()
    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        "Repository capabilities do not depend on CLI composition" in line
        and "BROKEN" in line
        for line in result.stdout.splitlines()
    ), result.stdout + result.stderr
