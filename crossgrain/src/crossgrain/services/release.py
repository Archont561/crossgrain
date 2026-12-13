"""Version groups: bumping, manifest stamping, and sync checks."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import tomlkit

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from ..models import ReleaseUnit, VersionManifest

SEMVER = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?(?:\+(?P<build>[0-9A-Za-z.-]+))?$"
)
BUMP_PARTS = ("major", "minor", "patch")


@dataclass(frozen=True)
class ManifestVersion:
    path: str
    kind: str
    version: str | None
    error: str | None = None


@dataclass(frozen=True)
class UnitStatus:
    name: str
    strategy: str
    version: str | None
    projects: list[str]
    manifests: list[ManifestVersion]

    @property
    def in_sync(self) -> bool:
        if self.version is None:
            return all(m.error is None for m in self.manifests)
        return all(
            m.version == self.version and m.error is None for m in self.manifests
        )


@dataclass(frozen=True)
class StampChange:
    path: str
    kind: str
    old: str | None
    new: str


class ReleaseService:
    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def units(self) -> list[ReleaseUnit]:
        return list(self.workspace.manifest.release.units)

    def unit(self, name: str) -> ReleaseUnit:
        for unit in self.units():
            if unit.name == name:
                return unit
        known = ", ".join(u.name for u in self.units()) or "(none)"
        raise CrossgrainError(f"unknown release unit: {name}; known units: {known}")

    def status(self, name: str | None = None) -> list[UnitStatus]:
        units = [self.unit(name)] if name else self.units()
        return [self._status(u) for u in units]

    def bump(self, name: str, part: str) -> tuple[ReleaseUnit, str, list[StampChange]]:
        if part not in BUMP_PARTS:
            raise CrossgrainError(
                f"unsupported bump part: {part}; expected one of {', '.join(BUMP_PARTS)}"
            )
        unit = self.unit(name)
        if unit.version is None:
            raise CrossgrainError(
                f"release unit {name!r} has no canonical version to bump"
            )
        new_version = bump_semver(unit.version, part)
        updated = unit.model_copy(update={"version": new_version})
        config_change = self._write_config_version(name, unit.version, new_version)
        changes = self._stamp(updated, new_version)
        if config_change is not None:
            changes.insert(0, config_change)
        return updated, new_version, changes

    def stamp(self, name: str | None = None) -> list[StampChange]:
        units = [self.unit(name)] if name else self.units()
        changes: list[StampChange] = []
        for unit in units:
            if unit.version is None:
                raise CrossgrainError(
                    f"release unit {unit.name!r} has no canonical version to stamp"
                )
            changes.extend(self._stamp(unit, unit.version))
        return changes

    def check(self, name: str | None = None) -> list[UnitStatus]:
        statuses = self.status(name)
        return statuses

    def _write_config_version(
        self, name: str, old_version: str | None, new_version: str
    ) -> StampChange | None:
        config_path = self.workspace.root / "crossgrain.toml"
        if not config_path.is_file():
            return None
        old = config_path.read_text(encoding="utf-8")
        try:
            data = tomlkit.parse(old)
        except Exception as exc:
            raise CrossgrainError(f"cannot parse crossgrain.toml: {exc}") from exc
        units = data.get("release", {}).get("units", [])
        target = None
        for unit in units:
            if isinstance(unit, dict) and unit.get("name") == name:
                target = unit
                break
        if target is None:
            raise CrossgrainError(f"release unit {name!r} not found in crossgrain.toml")
        if target.get("version") == new_version:
            return None
        target["version"] = new_version
        new = tomlkit.dumps(data)
        config_path.write_bytes(preserve_newlines(old, new))
        return StampChange("crossgrain.toml", "config", old_version, new_version)

    def _status(self, unit: ReleaseUnit) -> UnitStatus:
        manifests = [self._read_manifest(m) for m in unit.manifests]
        return UnitStatus(
            name=unit.name,
            strategy=unit.strategy,
            version=unit.version,
            projects=list(unit.projects),
            manifests=manifests,
        )

    def _manifest_path(self, manifest: VersionManifest) -> Path:
        path = (self.workspace.root / manifest.path).resolve()
        if not path.is_relative_to(self.workspace.root.resolve()):
            raise CrossgrainError(f"manifest path escapes workspace: {manifest.path}")
        return path

    def _read_manifest(self, manifest: VersionManifest) -> ManifestVersion:
        path = self._manifest_path(manifest)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return ManifestVersion(manifest.path, manifest.kind, None, str(exc))
        try:
            version = read_version(text, manifest)
        except Exception as exc:  # noqa: BLE001
            return ManifestVersion(manifest.path, manifest.kind, None, str(exc))
        return ManifestVersion(manifest.path, manifest.kind, version)

    def _stamp(self, unit: ReleaseUnit, version: str) -> list[StampChange]:
        changes: list[StampChange] = []
        for manifest in unit.manifests:
            path = self._manifest_path(manifest)
            try:
                old = path.read_text(encoding="utf-8")
            except OSError as exc:
                raise CrossgrainError(f"cannot read {manifest.path}: {exc}") from exc
            try:
                current = read_version(old, manifest)
            except Exception as exc:
                raise CrossgrainError(
                    f"cannot read version from {manifest.path}: {exc}"
                ) from exc
            if current == version:
                continue
            new = write_version(old, manifest, version)
            if new == old:
                if current != version:
                    raise CrossgrainError(
                        f"could not stamp {manifest.path}: version not updated"
                    )
                continue
            path.write_bytes(preserve_newlines(old, new))
            changes.append(StampChange(manifest.path, manifest.kind, current, version))
        return changes


def preserve_newlines(old: str, new: str) -> bytes:
    # If original used CRLF, keep CRLF in the new content.
    if "\r\n" in old and "\r\n" not in new:
        new = new.replace("\n", "\r\n")
    return new.encode("utf-8")


def bump_semver(version: str, part: str) -> str:
    match = SEMVER.fullmatch(version)
    if not match:
        raise CrossgrainError(
            f"unsupported version format for bump: {version!r} (expected X.Y.Z)"
        )
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    patch = int(match.group("patch"))
    if part == "major":
        major, minor, patch = major + 1, 0, 0
    elif part == "minor":
        minor, patch = minor + 1, 0
    elif part == "patch":
        patch += 1
    else:
        raise CrossgrainError(f"unsupported bump part: {part}")
    return f"{major}.{minor}.{patch}"


def _toml_get(data: dict, key: str):
    cur = data
    parts = key.split(".")
    for part in parts:
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _toml_set(data: dict, key: str, value: str) -> None:
    cur = data
    parts = key.split(".")
    for part in parts[:-1]:
        if part not in cur or not isinstance(cur[part], dict):
            raise CrossgrainError(f"missing TOML key path: {key}")
        cur = cur[part]
    if parts[-1] not in cur:
        raise CrossgrainError(f"missing TOML key: {key}")
    cur[parts[-1]] = value


def _manifest_key(manifest: VersionManifest) -> str:
    if manifest.kind == "pyproject":
        return "project.version"
    if manifest.kind == "cargo":
        return "package.version"
    if manifest.kind == "cargo-workspace":
        return "workspace.package.version"
    if manifest.kind == "npm":
        return "version"
    if manifest.kind in {"toml", "json"}:
        if not manifest.key:
            raise CrossgrainError(
                f"{manifest.kind} manifest requires key: {manifest.path}"
            )
        return manifest.key
    return ""


def read_version(text: str, manifest: VersionManifest) -> str | None:
    kind = manifest.kind
    if kind == "version-file":
        value = text.strip()
        return value or None
    if kind in {"pyproject", "cargo", "cargo-workspace", "toml"}:
        data = tomlkit.parse(text)
        value = _toml_get(data, _manifest_key(manifest))
        if value is None:
            return None
        if not isinstance(value, str):
            raise CrossgrainError(f"version is not a string in {manifest.path}")
        return value
    if kind in {"npm", "json"}:
        data = json.loads(text)
        value = _toml_get(data, _manifest_key(manifest))
        if value is None:
            return None
        if not isinstance(value, str):
            raise CrossgrainError(f"version is not a string in {manifest.path}")
        return value
    if kind == "rattler-recipe":
        match = re.search(r'(?m)^(\s*version:\s*)"([^"]+)"\s*$', text)
        if not match:
            return None
        return match.group(2)
    if kind == "python-module":
        match = re.search(r'(?m)^__version__\s*=\s*"([^"]+)"\s*$', text)
        if not match:
            match = re.search(r"(?m)^__version__\s*=\s*'([^']+)'\s*$", text)
        if not match:
            return None
        return match.group(1)
    raise CrossgrainError(f"unsupported manifest kind: {kind}")


def write_version(text: str, manifest: VersionManifest, version: str) -> str:
    kind = manifest.kind
    if kind == "version-file":
        newline = "\r\n" if "\r\n" in text else "\n"
        return version + newline
    if kind in {"pyproject", "cargo", "cargo-workspace", "toml"}:
        data = tomlkit.parse(text)
        key = _manifest_key(manifest)
        _toml_set(data, key, version)
        return tomlkit.dumps(data)
    if kind in {"npm", "json"}:
        key = _manifest_key(manifest)
        # Preserve formatting via targeted replacement when possible.
        pattern = re.compile(
            r'("(?P<key>' + re.escape(key) + r')"\s*:\s*")(?P<value>[^"]*)(")'
        )
        match = pattern.search(text)
        if not match:
            # Fall back to JSON load/dump.
            data = json.loads(text)
            _toml_set(data, key, version)
            rendered = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
            return rendered
        return text[: match.start("value")] + version + text[match.end("value") :]
    if kind == "rattler-recipe":
        pattern = re.compile(r'(?m)^(\s*version:\s*)"([^"]+)"(\s*)$')
        match = pattern.search(text)
        if not match:
            raise CrossgrainError(
                f"could not find version field in rattler recipe: {manifest.path}"
            )
        return text[: match.start(2)] + version + text[match.end(2) :]
    if kind == "python-module":
        pattern = re.compile(r'(?m)^(__version__\s*=\s*")([^"]+)("(?:\s*)$)')
        match = pattern.search(text)
        if not match:
            pattern = re.compile(r"(?m)^(__version__\s*=\s*')([^']+)('(\s*)$)")
            match = pattern.search(text)
        if not match:
            raise CrossgrainError(
                f"could not find __version__ in python module: {manifest.path}"
            )
        return text[: match.start(2)] + version + text[match.end(2) :]
    raise CrossgrainError(f"unsupported manifest kind: {kind}")
