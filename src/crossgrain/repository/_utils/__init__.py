"""Reusable helpers shared by repository automation entry points.

Exports remain available from this package for existing callers, but importing
one helper module does not eagerly load every optional validation dependency.
"""

from importlib import import_module

_EXPORTS = {
    "SHELL_EXTENSIONS": "lint",
    "SKIP_DIRECTORIES": "lint",
    "changed_paths": "changes",
    "checked_output": "git",
    "is_docs_only": "changes",
    "is_shell_script": "lint",
    "link_command": "lint",
    "lint_commands": "lint",
    "lint_paths": "lint",
    "markdown_files": "lint",
    "run_checks": "lint",
    "shell_scripts": "lint",
    "staged_link_target_changes": "git",
    "staged_paths": "git",
    "validate_against_schema": "config_validation",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    """Load a re-export only when a caller asks for it."""
    try:
        module = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(name) from exc
    return getattr(import_module(f"{__name__}.{module}"), name)
