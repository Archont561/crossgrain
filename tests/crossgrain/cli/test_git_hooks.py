"""Ensure the native hook-management and generic trigger commands are registered."""

from crossgrain.cli import git_hooks, triggers


def test_native_hook_cli_modules_register_handlers() -> None:
    assert callable(git_hooks.status)
    assert callable(git_hooks.install)
    assert callable(git_hooks.uninstall)
    assert callable(triggers.trigger_event)
