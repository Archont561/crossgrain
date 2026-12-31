from __future__ import annotations

from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest
from crossgrain import cli, plugins
from crossgrain.errors import CrossgrainError
from crossgrain.models import WorkspaceManifest
from crossgrain.plugins import (
    PluginCommandGroup,
    PluginInfo,
    WorkflowActionDescriptor,
    WorkflowActionPort,
    hookimpl,
    register_enabled_plugins,
    registered_workflow_actions,
)
from crossgrain.services.workspace import WorkspaceService
from narthex import App, CommandGroup


def workspace_factory(tmp_path, enabled=(), *, plugin_tables=""):
    enabled_values = ", ".join(f'"{name}"' for name in enabled)
    (tmp_path / "crossgrain.toml").write_text(
        f"""[workspace]
name = "plugins-test"
projects = []

[plugins]
enabled = [{enabled_values}]
{plugin_tables}
""",
        encoding="utf-8",
    )
    return WorkspaceService().load(tmp_path)


class DemoPlugin:
    def __init__(self, *, plugin_id="demo", api_major=1, groups=(), actions=()):
        self.plugin_id = plugin_id
        self.api_major = api_major
        self.groups = groups
        self.actions = actions
        self.context = None

    @hookimpl
    def crossgrain_plugin_info(self):
        return PluginInfo(self.plugin_id, self.api_major)

    @hookimpl
    def crossgrain_cli_commands(self, context):
        self.context = context
        return self.groups

    @hookimpl
    def crossgrain_workflow_actions(self, context):
        self.context = context
        return self.actions


def entrypoint(name, plugin):
    return SimpleNamespace(name=name, load=lambda: plugin)


def test_disabled_plugin_entry_points_are_not_imported(tmp_path, monkeypatch):
    def should_not_load():
        raise AssertionError("disabled plugin was loaded")

    monkeypatch.setattr(
        plugins,
        "entry_points",
        lambda **kwargs: [
            SimpleNamespace(name="disabled", load=should_not_load),
            SimpleNamespace(name="disabled", load=should_not_load),
        ],
    )
    workspace = workspace_factory(tmp_path, plugin_tables='github = "not a table"\n')
    assert register_enabled_plugins(App("crossgrain"), workspace) == ()


def test_enabled_plugin_loads_with_immutable_context(tmp_path, monkeypatch):
    plugin = DemoPlugin()
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    workspace = workspace_factory(
        tmp_path,
        ["demo"],
        plugin_tables='[plugins.demo]\nlabel = "sample"\nitems = ["a", "b"]\n',
    )
    app = App("crossgrain")
    assert register_enabled_plugins(app, workspace) == ("demo",)
    assert plugin.context.plugin_id == "demo"
    assert plugin.context.settings["label"] == "sample"
    assert plugin.context.settings["items"] == ("a", "b")
    with pytest.raises(TypeError):
        plugin.context.settings["label"] = "changed"
    with pytest.raises(TypeError):
        plugin.context.workspace.metadata["name"] = "changed"
    with pytest.raises(FrozenInstanceError):
        plugin.context.plugin_id = "other"


def test_enabled_plugin_registers_typed_workflow_actions(tmp_path, monkeypatch):
    descriptor = WorkflowActionDescriptor(
        action_id="normalize",
        version="1.2.0",
        inputs={"value": WorkflowActionPort("string")},
        outputs={"value": WorkflowActionPort("string")},
        platforms=("linux-64",),
        effects=("workspace-read",),
        run=lambda context, values: {"value": values["value"].strip()},
    )
    plugin = DemoPlugin(actions=[descriptor])
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    workspace = workspace_factory(tmp_path, ["demo"])
    app = App("crossgrain")

    assert register_enabled_plugins(app, workspace) == ("demo",)
    actions = registered_workflow_actions(app)
    registered = actions[("demo", "normalize")]
    assert registered.api_major == 1
    assert registered.context.plugin_id == "demo"
    assert registered.descriptor.version == "1.2.0"
    with pytest.raises(TypeError):
        actions[("demo", "other")] = registered


def test_duplicate_workflow_action_ids_fail_registration(tmp_path, monkeypatch):
    descriptor = WorkflowActionDescriptor(
        action_id="normalize",
        version="1.0.0",
        inputs={},
        outputs={},
        platforms=("linux-64",),
        effects=(),
        run=lambda context, values: {},
    )
    plugin = DemoPlugin(actions=[descriptor, descriptor])
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    workspace = workspace_factory(tmp_path, ["demo"])
    with pytest.raises(CrossgrainError, match="duplicate workflow action"):
        register_enabled_plugins(App("crossgrain"), workspace)


def test_workflow_action_descriptor_rejects_uncontracted_cache_and_effects():
    with pytest.raises(ValueError, match="caching is not implemented"):
        WorkflowActionDescriptor(
            action_id="cached",
            version="1.0.0",
            inputs={},
            outputs={},
            platforms=("linux-64",),
            effects=(),
            run=lambda context, values: {},
            cache_policy="enabled",
        )
    with pytest.raises(ValueError, match="unknown workflow action effect"):
        WorkflowActionDescriptor(
            action_id="unknown-effect",
            version="1.0.0",
            inputs={},
            outputs={},
            platforms=("linux-64",),
            effects=("unbounded",),
            run=lambda context, values: {},
        )


def test_broken_enabled_plugin_load_has_plugin_context(tmp_path, monkeypatch):
    def broken_load():
        raise RuntimeError("import exploded")

    monkeypatch.setattr(
        plugins,
        "entry_points",
        lambda **kwargs: [SimpleNamespace(name="demo", load=broken_load)],
    )
    workspace = workspace_factory(tmp_path, ["demo"])
    with pytest.raises(CrossgrainError, match="demo.*import exploded"):
        register_enabled_plugins(App("crossgrain"), workspace)


def test_cli_main_registers_workspace_plugins_before_running(tmp_path, monkeypatch):
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nname = "main-test"\nprojects = []\n'
        '[plugins]\nenabled = ["demo"]\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    plugin = DemoPlugin(groups=[PluginCommandGroup(CommandGroup("demo"))])
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    app = App("crossgrain")
    ran = []
    monkeypatch.setattr(app, "run", lambda: ran.append(True))
    monkeypatch.setattr(cli, "app", app)

    cli.main()

    assert ran == [True]
    assert any(mount.name == "demo" for mount in app.declarations.mounts)


def test_enabled_missing_plugin_reports_available_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(
        plugins,
        "entry_points",
        lambda **kwargs: [entrypoint("available", DemoPlugin(plugin_id="available"))],
    )
    workspace = workspace_factory(tmp_path, ["missing"])
    with pytest.raises(CrossgrainError, match="missing.*available"):
        register_enabled_plugins(App("crossgrain"), workspace)


def test_duplicate_entry_point_ids_are_rejected_without_import(tmp_path, monkeypatch):
    loaded = []

    def load():
        loaded.append(True)
        return DemoPlugin()

    monkeypatch.setattr(
        plugins,
        "entry_points",
        lambda **kwargs: [
            SimpleNamespace(name="demo", load=load),
            SimpleNamespace(name="demo", load=load),
        ],
    )
    workspace = workspace_factory(tmp_path, ["demo"])
    with pytest.raises(CrossgrainError, match="duplicate.*entry-point"):
        register_enabled_plugins(App("crossgrain"), workspace)
    assert loaded == []


def test_incompatible_plugin_api_is_rejected(tmp_path, monkeypatch):
    plugin = DemoPlugin(api_major=2)
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    workspace = workspace_factory(tmp_path, ["demo"])
    with pytest.raises(CrossgrainError, match="requires 1"):
        register_enabled_plugins(App("crossgrain"), workspace)


def test_plugin_identity_must_match_entry_point(tmp_path, monkeypatch):
    plugin = DemoPlugin(plugin_id="other")
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    workspace = workspace_factory(tmp_path, ["demo"])
    with pytest.raises(CrossgrainError, match="mismatched ID"):
        register_enabled_plugins(App("crossgrain"), workspace)


def test_plugin_root_group_must_use_its_id(tmp_path, monkeypatch):
    plugin = DemoPlugin(groups=[PluginCommandGroup(CommandGroup("not-demo"))])
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    workspace = workspace_factory(tmp_path, ["demo"])
    with pytest.raises(CrossgrainError, match="primary command group"):
        register_enabled_plugins(App("crossgrain"), workspace)


def test_plugin_command_group_cannot_collide_with_core_group(tmp_path, monkeypatch):
    plugin = DemoPlugin(
        plugin_id="generate",
        groups=[PluginCommandGroup(CommandGroup("generate"))],
    )
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("generate", plugin)]
    )
    workspace = workspace_factory(tmp_path, ["generate"])
    app = App("crossgrain")
    app.include(CommandGroup("generate"))
    with pytest.raises(CrossgrainError, match="plugin 'generate'.*collides"):
        register_enabled_plugins(app, workspace)


def test_enabled_plugin_settings_must_be_a_table(tmp_path, monkeypatch):
    plugin = DemoPlugin()
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kwargs: [entrypoint("demo", plugin)]
    )
    workspace = workspace_factory(
        tmp_path, ["demo"], plugin_tables='demo = "not a table"\n'
    )
    with pytest.raises(CrossgrainError, match="plugins.demo must be a table"):
        register_enabled_plugins(App("crossgrain"), workspace)


def test_plugin_activation_rejects_duplicate_ids():
    with pytest.raises(ValueError, match="duplicate IDs"):
        WorkspaceManifest.model_validate(
            {"workspace": {}, "plugins": {"enabled": ["demo", "demo"]}}
        )
