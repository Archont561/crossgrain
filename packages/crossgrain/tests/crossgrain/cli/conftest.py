"""The real workspace for read-only CLI inspection tests."""

from pathlib import Path

import pytest


@pytest.fixture
def repo(monkeypatch):
    root = next(
        p
        for p in Path(__file__).resolve().parents
        if (p / "packages/crossgrain/crossgrain.toml").is_file()
    )
    monkeypatch.chdir(root)
    return root
