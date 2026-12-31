"""Shared temporary workspaces for repository policy tests."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def validation_tree(tmp_path, monkeypatch):
    """Create a temporary repository containing one validator input and schema."""

    def build(validation_module, *, schema_name: str, config_path: str, contents: str):
        root = tmp_path / "repo"
        schema_dir = root / ".alint" / "schemas"
        schema_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy(
            validation_module.ROOT / ".alint" / "schemas" / schema_name,
            schema_dir / schema_name,
        )
        config = root / config_path
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(contents)
        monkeypatch.setattr(validation_module, "ROOT", root)
        return root

    return build


@pytest.fixture
def isolated_import_package(tmp_path):
    """Copy a package and import-linter contract into a disposable source tree."""

    def create(source_package: Path, config: Path):
        lint = shutil.which("lint-imports")
        if not lint:
            pytest.skip("import-linter is a development dependency")

        destination = tmp_path / "src" / source_package.name
        shutil.copytree(
            source_package,
            destination,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copy(config, tmp_path / "pyproject.toml")

        def run_contracts():
            env = os.environ.copy()
            env["PYTHONPATH"] = str(tmp_path / "src")
            return subprocess.run(
                [lint, "pyproject.toml", "--no-cache"],
                check=False,
                cwd=tmp_path,
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )

        return tmp_path, run_contracts

    return create
