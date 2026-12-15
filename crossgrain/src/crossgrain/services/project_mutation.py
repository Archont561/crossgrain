"""Plan and apply conservative project-manifest changes.

Plans are validated in a temporary manifest-only workspace before any writes.
TOML edits preserve unrelated comments and formatting using tomlkit.
"""

from __future__ import annotations

import difflib
import glob
import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path

import tomlkit

from ..errors import CrossgrainError
from ..models import ProjectManifest
from .workspace import Workspace, validate_manifest


@dataclass(frozen=True)
class FileEdit:
    path: Path
    before: str | None
    after: str


@dataclass(frozen=True)
class MutationPlan:
    root: Path
    edits: tuple[FileEdit, ...]
    message: str

    def diff(self) -> str:
        result = []
        for edit in self.edits:
            name = edit.path.relative_to(self.root).as_posix()
            result.extend(
                difflib.unified_diff(
                    (edit.before or "").splitlines(keepends=True),
                    edit.after.splitlines(keepends=True),
                    fromfile=name if edit.before is not None else "/dev/null",
                    tofile=name,
                )
            )
        return "".join(result) or "(no file changes)\n"

    def apply(self) -> None:
        # Optimistic concurrency check: never intentionally overwrite a modified file.
        for edit in self.edits:
            if edit.path.is_symlink() or not edit.path.resolve().is_relative_to(
                self.root
            ):
                raise CrossgrainError(f"unsafe file path: {edit.path}")
            if edit.before is None:
                if edit.path.exists():
                    raise CrossgrainError(f"{edit.path} already exists")
            elif not edit.path.is_file() or _read(edit.path) != edit.before:
                raise CrossgrainError(f"{edit.path} changed since planning; retry")
        completed: list[FileEdit] = []
        created_dirs: list[Path] = []
        try:
            for edit in self.edits:
                missing = []
                parent = edit.path.parent
                while not parent.exists():
                    missing.append(parent)
                    parent = parent.parent
                for directory in reversed(missing):
                    directory.mkdir()
                    created_dirs.append(directory)
                _atomic_write(edit.path, edit.after, must_create=edit.before is None)
                completed.append(edit)
        except (OSError, CrossgrainError) as exc:
            rollback_errors = []
            for edit in reversed(completed):
                try:
                    # Never erase a concurrent writer's later update.
                    if edit.path.is_file() and _read(edit.path) == edit.after:
                        if edit.before is None:
                            edit.path.unlink()
                        else:
                            _atomic_write(edit.path, edit.before)
                    else:
                        rollback_errors.append(f"{edit.path} changed after write")
                except (OSError, CrossgrainError) as rollback:
                    rollback_errors.append(str(rollback))
            for directory in reversed(created_dirs):
                try:
                    directory.rmdir()
                except OSError:
                    pass
            suffix = (
                f"; rollback incomplete: {'; '.join(rollback_errors)}"
                if rollback_errors
                else ""
            )
            raise CrossgrainError(f"file operation failed: {exc}{suffix}") from exc


def _atomic_write(path: Path, text: str, *, must_create: bool = False) -> None:
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=".crossgrain-edit-",
            delete=False,
        ) as f:
            tmp = Path(f.name)
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        if must_create:
            # Atomic no-clobber creation; hardlink requires the same filesystem.
            os.link(tmp, path)
            tmp.unlink()
        else:
            os.replace(tmp, path)
        tmp = None
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def _read(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, UnicodeError) as exc:
        raise CrossgrainError(f"{path}: {exc}") from exc


def _doc(path: Path):
    before = _read(path)
    try:
        return before, tomlkit.parse(before)
    except (ValueError, TypeError) as exc:
        raise CrossgrainError(f"{path}: {exc}") from exc


def _set_array(table, key: str, values: list[str]) -> None:
    # Edit in place to retain formatting/comments attached to surviving entries.
    if key not in table:
        table[key] = values
        return
    array = table[key]
    for index in reversed(range(len(array))):
        if array[index] not in values:
            del array[index]
    for value in values:
        if value not in array:
            array.append(value)


class ProjectMutationService:
    def __init__(self, workspace: Workspace):
        self.ws = workspace
        self.root = workspace.root

    def _root_doc(self):
        path = self.root / "crossgrain.toml"
        before, doc = _doc(path)
        return path, before, doc

    def _path(self, value: str | Path) -> Path:
        candidate = Path(value)
        path = (
            (self.root / candidate).resolve()
            if not candidate.is_absolute()
            else candidate.resolve()
        )
        if path == self.root or not path.is_relative_to(self.root):
            raise CrossgrainError(
                "project path must be inside the workspace and not its root"
            )
        return path

    def _plan(
        self, edits: list[FileEdit], message: str, extra: dict[Path, str] | None = None
    ) -> MutationPlan:
        edits = [e for e in edits if e.before != e.after]
        # Shadow only discovered and candidate manifests. Task commands are never executed.
        with tempfile.TemporaryDirectory(prefix="crossgrain-plan-") as tmp:
            shadow = Path(tmp)
            manifests = {
                self.root / "crossgrain.toml": _read(self.root / "crossgrain.toml")
            }
            for p in self.ws.projects.values():
                path = p.path / "crossgrain.toml"
                manifests[path] = _read(path)
            manifests.update(extra or {})
            manifests.update({e.path: e.after for e in edits})
            for path, text in manifests.items():
                target = shadow / path.relative_to(self.root)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8", newline="")
            try:
                Workspace(shadow)
            except CrossgrainError as exc:
                raise CrossgrainError(
                    f"proposed change would invalidate workspace: {exc}"
                ) from exc
        return MutationPlan(self.root, tuple(edits), message)

    def _register(self, path: Path, root_table) -> None:
        rel = path.relative_to(self.root).as_posix()
        excludes = [
            x
            for x in root_table.get("project_excludes", [])
            if self._path(str(x)) != path
        ]
        _set_array(root_table, "project_excludes", excludes)
        patterns = list(root_table.get("projects", []))
        # Explicit registration works regardless of current or future glob shape.
        if rel not in patterns:
            patterns.append(rel)
        _set_array(root_table, "projects", patterns)

    def add(self, value: str | Path) -> MutationPlan:
        path = self._path(value)
        file = path / "crossgrain.toml"
        if (
            not file.is_file()
            or file.is_symlink()
            or not file.resolve().is_relative_to(self.root)
        ):
            raise CrossgrainError(
                f"expected existing project manifest inside workspace: {file}"
            )
        validate_manifest(ProjectManifest, file)
        if any(p.path == path for p in self.ws.projects.values()):
            raise CrossgrainError(
                f"project already registered: {path.relative_to(self.root)}"
            )
        root_file, before, doc = self._root_doc()
        self._register(path, doc["workspace"])
        return self._plan(
            [FileEdit(root_file, before, tomlkit.dumps(doc))],
            f"Register {path.relative_to(self.root)}",
            {file: _read(file)},
        )

    def create(
        self,
        name: str,
        *,
        path: str | Path | None,
        template: str,
        kind: str | None,
        language: str | None,
    ) -> MutationPlan:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
            raise CrossgrainError(
                "name must start with a letter or digit and contain only letters, digits, hyphens, or underscores"
            )
        if template != "minimal":
            raise CrossgrainError("template must be minimal")
        target = self._path(path or f"packages/{name}")
        if target.exists():
            raise CrossgrainError(f"project path already exists: {target}")
        # Minimal means just a manifest; ecosystem manifests/layout are project-owned.
        doc = tomlkit.document()
        project = tomlkit.table()
        project["name"] = name
        if kind is not None:
            project["kind"] = kind
        if language is not None:
            project["languages"] = [language]
        doc["project"] = project
        root_file, before, root_doc = self._root_doc()
        self._register(target, root_doc["workspace"])
        return self._plan(
            [
                FileEdit(target / "crossgrain.toml", None, tomlkit.dumps(doc)),
                FileEdit(root_file, before, tomlkit.dumps(root_doc)),
            ],
            f"Create {name} at {target.relative_to(self.root)}",
        )

    def remove(self, name: str) -> MutationPlan:
        if name not in self.ws.projects:
            raise CrossgrainError(f"unknown project: {name}")
        path = self.ws.projects[name].path
        rel = path.relative_to(self.root).as_posix()
        root_file, before, doc = self._root_doc()
        table = doc["workspace"]
        # Delete exact path registrations; keep globs and exclude their match.
        patterns = []
        for item in table.get("projects", []):
            val = str(item)
            if not glob.has_magic(val):
                resolved = (self.root / val).resolve()
                if resolved == path or resolved == path / "crossgrain.toml":
                    continue
            patterns.append(val)
        _set_array(table, "projects", patterns)
        exclusions = list(table.get("project_excludes", []))
        if rel not in exclusions:
            exclusions.append(rel)
        _set_array(table, "project_excludes", exclusions)
        return self._plan(
            [FileEdit(root_file, before, tomlkit.dumps(doc))],
            f"Unregister {name}; project files will remain",
        )

    def link(
        self, project: str, dependency: str, *, remove: bool = False
    ) -> MutationPlan:
        if project not in self.ws.projects:
            raise CrossgrainError(f"unknown project: {project}")
        if dependency not in self.ws.projects:
            raise CrossgrainError(f"unknown project: {dependency}")
        file = self.ws.projects[project].path / "crossgrain.toml"
        before, doc = _doc(file)
        table = doc["project"]
        dependencies = list(table.get("dependencies", []))
        if remove:
            if dependency not in dependencies:
                raise CrossgrainError(f"{project} does not depend on {dependency}")
            dependencies = [x for x in dependencies if x != dependency]
        else:
            if dependency in dependencies:
                raise CrossgrainError(f"{project} already depends on {dependency}")
            dependencies.append(dependency)
        _set_array(table, "dependencies", dependencies)
        action = "Unlink" if remove else "Link"
        return self._plan(
            [FileEdit(file, before, tomlkit.dumps(doc))],
            f"{action} {project} -> {dependency}",
        )
