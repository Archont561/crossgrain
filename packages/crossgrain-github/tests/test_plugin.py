from pathlib import Path
from types import MappingProxyType

from crossgrain.api import PluginContext, PluginWorkspaceSnapshot
from crossgrain_github.plugin import (
    PLUGIN_ID,
    crossgrain_cli_commands,
    crossgrain_plugin_info,
)


def test_plugin_info_declares_stable_id_and_api_major():
    info = crossgrain_plugin_info()
    assert info.plugin_id == PLUGIN_ID == "github"
    assert info.api_major == 1


def test_plugin_commands_include_primary_group_and_compatibility_aliases():
    workspace = PluginWorkspaceSnapshot(
        root=Path("."),
        metadata=MappingProxyType({}),
        projects=(),
        tasks=(),
        macro_dirs=(),
    )
    contributions = crossgrain_cli_commands(
        PluginContext(PLUGIN_ID, workspace, MappingProxyType({}))
    )

    assert contributions[0].group.name == "github"
    assert contributions[0].parent == ()
    assert not contributions[0].compatibility_alias
    assert [item.group.name for item in contributions[1:]] == [
        "github-templates",
        "github-template",
    ]
    assert all(item.parent == ("generate",) for item in contributions[1:])
    assert all(item.compatibility_alias for item in contributions[1:])
