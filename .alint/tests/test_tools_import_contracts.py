"""Prove the tools package boundary rejects command-to-app imports."""

from pathlib import Path

import pytest

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "crossgrain.toml").is_file() and (path / "tools/src/tools").is_dir()
)


@pytest.fixture
def isolated_tools_package(isolated_import_package):
    return isolated_import_package(
        ROOT / "tools/src/tools", ROOT / "tools/.importlinter"
    )


def test_tools_commands_cannot_import_app_composition(isolated_tools_package):
    root, run_contracts = isolated_tools_package
    result = run_contracts()
    assert result.returncode == 0, result.stdout + result.stderr

    with (root / "src/tools/commands/validation.py").open("a") as file:
        file.write("\nimport tools.app\n")
    result = run_contracts()
    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        "Tool commands do not depend on application composition" in line
        and "BROKEN" in line
        for line in result.stdout.splitlines()
    ), result.stdout + result.stderr
