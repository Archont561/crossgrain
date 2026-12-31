import pytest
import yaml
from crossgrain.services.yaml_loader import safe_load


def test_yaml_loader_uses_yaml_12_boolean_resolution():
    data = safe_load("on: push\ntruth: true\nlegacy_yes: yes\n")

    assert data == {"on": "push", "truth": True, "legacy_yes": "yes"}


def test_yaml_loader_rejects_duplicate_keys_at_any_depth():
    with pytest.raises(yaml.YAMLError, match="duplicate key 'name'"):
        safe_load("outer:\n  name: first\n  name: second\n")


def test_yaml_loader_rejects_duplicate_top_level_keys():
    with pytest.raises(yaml.YAMLError, match="duplicate key 'enabled'"):
        safe_load("enabled: true\nenabled: false\n")
