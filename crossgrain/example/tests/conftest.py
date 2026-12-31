"""Fixtures for tests that run the bundled example workspace."""

import shutil
import sys
from pathlib import Path

import pytest

# Reuse the CLI test runner shim shared by the package's test suite.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))


@pytest.fixture
def demo(tmp_path):
    """Copy the example workspace for a test that may create outputs or edit files."""
    source = Path(__file__).resolve().parents[1]
    target = tmp_path / "example"
    shutil.copytree(
        source,
        target,
        ignore=shutil.ignore_patterns("generated", "cache", "__pycache__"),
    )
    return target
