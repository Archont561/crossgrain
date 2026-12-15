"""Reusable helpers shared by repository automation entry points."""

from .changes import changed_paths, is_docs_only
from .config_validation import validate_against_schema
from .git import checked_output, staged_link_target_changes, staged_paths
from .lint import (
    SHELL_EXTENSIONS,
    SKIP_DIRECTORIES,
    is_shell_script,
    link_command,
    lint_commands,
    lint_paths,
    markdown_files,
    shell_scripts,
)
from .lint import (
    run_checks as run_checks,
)

__all__ = [
    "SHELL_EXTENSIONS",
    "SKIP_DIRECTORIES",
    "changed_paths",
    "checked_output",
    "is_docs_only",
    "is_shell_script",
    "link_command",
    "lint_commands",
    "lint_paths",
    "markdown_files",
    "run_checks",
    "shell_scripts",
    "staged_link_target_changes",
    "staged_paths",
    "validate_against_schema",
]
