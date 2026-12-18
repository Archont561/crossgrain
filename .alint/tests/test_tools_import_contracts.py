"""Prove the tools package boundary rejects command-to-app imports."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "tools/src/crossgrain_tools").is_dir()
)


@pytest.fixture
def isolated_tools_package(tmp_path):
    lint = shutil.which("lint-imports")
    if not lint:
        pytest.skip("import-linter is a development dependency")
    shutil.copytree(
        ROOT / "tools/src/crossgrain_tools",
        tmp_path / "src/crossgrain_tools",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(ROOT / "tools/.importlinter", tmp_path / ".importlinter")
    return tmp_path, lint


def run_contracts(root, lint):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    return subprocess.run(
        [lint, ".importlinter", "--no-cache"],
        check=False,
        cwd=root,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
    )


def test_tools_commands_cannot_import_app_composition(isolated_tools_package):
    root, lint = isolated_tools_package
    result = run_contracts(root, lint)
    assert result.returncode == 0, result.stdout + result.stderr

    with (root / "src/crossgrain_tools/commands/validation.py").open("a") as file:
        file.write("\nimport crossgrain_tools.app\n")
    result = run_contracts(root, lint)
    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        "Tool commands do not depend on application composition" in line
        and "BROKEN" in line
        for line in result.stdout.splitlines()
    ), result.stdout + result.stderr
