import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.settings import effective_settings
from crossgrain.settings import ManifestSettings


def test_settings_service_translates_invalid_environment(monkeypatch):
    monkeypatch.setenv("CROSSGRAIN_JOBS", "not-a-number")
    with pytest.raises(CrossgrainError, match="invalid settings.*jobs"):
        effective_settings(ManifestSettings())
    assert effective_settings(ManifestSettings(), jobs=3).jobs == 3
