"""Generate versioned Crossgrain task-script helper utilities.

Generation is explicit. Helpers are ordinary workspace files with deterministic
content and no repository-specific logic. Writes are planned first and refuse
overwrites by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .project_mutation import FileEdit, MutationPlan


def _read(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8", newline="") as stream:
            return stream.read()
    except (OSError, UnicodeError) as exc:
        raise CrossgrainError(f"{path}: {exc}") from exc


SCRIPT_UTILS_VERSION = "1"

_PYTHON_HELPER = '''"""Crossgrain generated script utility (crossgrain-script-utils v1).

This file is a thin convenience wrapper around the public
``crossgrain.task_context`` API. Import it explicitly from task scripts that run
in an environment where the ``crossgrain`` package is available.

It reads task artifact metadata from the Crossgrain execution contract:
- CROSSGRAIN_INPUTS_JSON / CROSSGRAIN_OUTPUTS_JSON (structured contract)
- per-name CROSSGRAIN_INPUT_<TOKEN> / CROSSGRAIN_OUTPUT_<TOKEN> env vars are
  part of the same contract but are not required by this Python helper.

This helper is not a security boundary. Treat environment values as untrusted
process input.
"""

from __future__ import annotations

from pathlib import Path

from crossgrain.task_context import (
    INPUTS_ENV,
    OUTPUTS_ENV,
    TaskArtifact,
    TaskArtifactNotFound,
    TaskContext,
    TaskContextError,
    TaskContextNotAvailable,
)

__all__ = [
    "INPUTS_ENV",
    "OUTPUTS_ENV",
    "TaskArtifact",
    "TaskArtifactNotFound",
    "TaskContext",
    "TaskContextError",
    "TaskContextNotAvailable",
    "ensure_output_parent",
    "input_path",
    "load",
    "output_path",
    "task_context",
]


def load() -> TaskContext:
    """Load task context from Crossgrain environment variables."""

    return TaskContext.from_env()


def task_context() -> TaskContext:
    """Alias for :func:`load`."""

    return load()


def input_path(name: str, *, context: TaskContext | None = None) -> Path:
    """Return the path for a named input artifact."""

    ctx = load() if context is None else context
    return ctx.input(name).path


def output_path(name: str, *, context: TaskContext | None = None) -> Path:
    """Return the path for a named output artifact."""

    ctx = load() if context is None else context
    return ctx.output(name).path


def ensure_output_parent(name: str, *, context: TaskContext | None = None) -> Path:
    """Create the parent directory for a named output artifact and return its path."""

    path = output_path(name, context=context)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
'''

_SHELL_HELPER = r"""# Crossgrain generated script utility (crossgrain-script-utils v1)
# shellcheck shell=sh
#
# Source this file explicitly from POSIX shell task scripts:
#   . scripts/crossgrain/task_context.sh
#
# Minimal contract (no JSON tooling required):
#   - reads CROSSGRAIN_INPUT_<TOKEN> / CROSSGRAIN_OUTPUT_<TOKEN> env vars
#   - TOKEN is the artifact name uppercased with non-[A-Za-z0-9] replaced by '_'
#     (matches crossgrain.domain_utils.token)
#
# Optional richer metadata is available in CROSSGRAIN_INPUTS_JSON /
# CROSSGRAIN_OUTPUTS_JSON, but this helper intentionally does not require a JSON
# parser for the minimal path.
#
# This helper is not a security boundary. Treat environment values as untrusted
# process input.

_cg_token() {
	_cg_name="$1"
	printf '%s' "${_cg_name}" | LC_ALL=C tr '[:lower:]' '[:upper:]' | LC_ALL=C sed 's/[^A-Z0-9]/_/g'
}

_cg_require_env() {
	_cg_rname="${1:?cg_require_env: variable name is required}"
	if ! _cg_rval=$(printenv "${_cg_rname}" 2>/dev/null) || [ -z "${_cg_rval}" ]; then
		printf '%s\n' "cg_require_env: required environment variable '${_cg_rname}' is missing or empty" >&2
		return 1
	fi
	printf '%s\n' "${_cg_rval}"
}

cg_require_env() {
	_cg_require_env "$@"
}

_cg_lookup_artifact() {
	_cg_kind="$1"
	_cg_name="$2"
	if [ -z "${_cg_name}" ]; then
		printf '%s\n' "cg_${_cg_kind}_path: artifact name is required" >&2
		return 1
	fi
	_cg_tok=$(_cg_token "${_cg_name}")
	if [ "${_cg_kind}" = "input" ]; then
		_cg_var="CROSSGRAIN_INPUT_${_cg_tok}"
		_cg_prefix='CROSSGRAIN_INPUT_'
	else
		_cg_var="CROSSGRAIN_OUTPUT_${_cg_tok}"
		_cg_prefix='CROSSGRAIN_OUTPUT_'
	fi
	if ! _cg_val=$(printenv "${_cg_var}" 2>/dev/null) || [ -z "${_cg_val}" ]; then
		_cg_avail=$(env | LC_ALL=C sed -n "s/^\(${_cg_prefix}[A-Za-z0-9_]*\)=.*/\1/p" | LC_ALL=C sort | LC_ALL=C tr '\n' ' ' | LC_ALL=C sed 's/[[:space:]]*$//')
		printf '%s\n' "cg_${_cg_kind}_path: unknown ${_cg_kind} artifact '${_cg_name}' (expected ${_cg_var}); available env vars: ${_cg_avail:-<none>}" >&2
		return 1
	fi
	printf '%s\n' "${_cg_val}"
}

cg_input_path() {
	_cg_lookup_artifact input "${1-}"
}

cg_output_path() {
	_cg_lookup_artifact output "${1-}"
}

cg_ensure_output_parent() {
	_cg_path=$(cg_output_path "${1-}") || return 1
	_cg_dir=$(dirname -- "${_cg_path}")
	mkdir -p -- "${_cg_dir}"
	printf '%s\n' "${_cg_path}"
}
"""

_HELPERS = {
    "python": ("task_context.py", _PYTHON_HELPER),
    "shell": ("task_context.sh", _SHELL_HELPER),
}


@dataclass(frozen=True)
class ScriptUtilsPlan:
    mutation: MutationPlan
    requires_force: tuple[str, ...]
    files: tuple[tuple[str, str], ...]  # (label, workspace-relative path)

    @property
    def message(self) -> str:
        return self.mutation.message

    def diff(self) -> str:
        return self.mutation.diff()

    def apply(self) -> None:
        if self.requires_force:
            raise CrossgrainError(
                "existing files require --force: " + ", ".join(self.requires_force)
            )
        self.mutation.apply()


class ScriptUtilsService:
    """Plan generation of versioned script helper files."""

    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def plan(
        self, *, directory: str, lang: str = "all", force: bool = False
    ) -> ScriptUtilsPlan:
        ws = self.workspace
        if lang not in ("all", "python", "shell"):
            raise CrossgrainError("lang must be one of: all, python, shell")
        if not directory or Path(directory).is_absolute():
            raise CrossgrainError(
                "directory must be a non-empty path relative to the workspace root"
            )
        target_dir = (ws.root / directory).resolve()
        if not target_dir.is_relative_to(ws.root) or target_dir == ws.root:
            raise CrossgrainError(
                f"directory must be inside the workspace and not its root: {directory}"
            )
        raw_dir = ws.root / directory
        if raw_dir.is_symlink():
            raise CrossgrainError(f"directory must not be a symlink: {directory}")
        if target_dir.exists() and not target_dir.is_dir():
            raise CrossgrainError(f"target path is not a directory: {directory}")

        selected = ("python", "shell") if lang == "all" else (lang,)
        edits: list[FileEdit] = []
        requires_force: list[str] = []
        files: list[tuple[str, str]] = []
        for kind in selected:
            filename, content = _HELPERS[kind]
            output = target_dir / filename
            if output.is_symlink() or not output.resolve().is_relative_to(ws.root):
                raise CrossgrainError(f"unsafe output path: {output}")
            if output.exists() and output.is_dir():
                raise CrossgrainError(f"output is a directory: {output}")
            if output.exists() and not output.is_file():
                raise CrossgrainError(f"output is not a regular file: {output}")
            before = _read(output) if output.exists() else None
            rel = output.resolve().relative_to(ws.root).as_posix()
            if before is not None and not force:
                requires_force.append(rel)
            if before != content:
                edits.append(FileEdit(output, before, content))
            files.append((kind, rel))

        mutation = MutationPlan(
            ws.root,
            tuple(edits),
            f"Generate Crossgrain script utilities ({', '.join(selected)}) in {target_dir.relative_to(ws.root).as_posix()}",
        )
        return ScriptUtilsPlan(mutation, tuple(requires_force), tuple(files))
