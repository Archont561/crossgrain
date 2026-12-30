"""Fixtures for the optional GitHub capability package."""

import pytest


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
name = "Harbor"
projects = []

[plugins]
enabled = ["github"]
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    return tmp_path
