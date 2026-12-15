"""Shared Jinja2 rendering helpers for Crossgrain template generation.

This module centralizes sandboxed environment setup, safe template namespace
loading, and escaping helpers used by documentation and GitHub template
generation. It does not execute commands and it does not read the network.
"""

from __future__ import annotations

import re
from importlib.resources import files
from pathlib import Path
from typing import Any

from jinja2 import BaseLoader, StrictUndefined, TemplateError, TemplateNotFound
from jinja2.sandbox import SandboxedEnvironment

from ..errors import CrossgrainError

BUILTIN_NAMESPACE = "builtin"
WORKSPACE_NAMESPACE = "workspace"
_ALLOWED_NAMESPACES = (BUILTIN_NAMESPACE, WORKSPACE_NAMESPACE)
_JINJA_SUFFIX = ".j2"
_NS_SEP = "/"
_SPACE = " "


def markdown_escape(value: Any) -> str:
    """Escape plain text for safe inline Markdown rendering."""
    text = str(value).replace("\r", _SPACE).replace("\n", _SPACE)
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", text)


def code_span(value: Any) -> str:
    """Render a value as a Markdown code span."""
    text = str(value).replace("\n", _SPACE).replace("\r", _SPACE)
    longest = max(
        (len(match.group()) for match in re.finditer(r"`+", text)),
        default=0,
    )
    fence = "`" * (longest + 1)
    if "`" in text or text.startswith(_SPACE) or text.endswith(_SPACE):
        return f"{fence} {text} {fence}"
    return f"{fence}{text}{fence}"


def yaml_quote(value: Any) -> str:
    """Quote a value for safe YAML scalar interpolation."""
    import yaml

    return yaml.safe_dump(str(value), default_style='"', allow_unicode=True).strip()


def _reject_bad_name_chars(name: str) -> None:
    if not isinstance(name, str) or not name:
        raise TemplateNotFound(name, "template name must be a non-empty string")
    if "\\" in name or "\x00" in name:
        raise TemplateNotFound(name, f"unsafe template name: {name!r}")
    if name.startswith(_NS_SEP) or re.match(r"^[A-Za-z]:", name):
        raise TemplateNotFound(
            name, f"template name must be logical, not absolute: {name!r}"
        )


def _split_namespace(name: str) -> tuple[str, list[str]]:
    parts = name.split(_NS_SEP)
    if len(parts) < 2:
        allowed = ", ".join(_ALLOWED_NAMESPACES)
        raise TemplateNotFound(
            name,
            f"template name must use an allowlisted namespace ({allowed}): {name!r}",
        )
    namespace = parts[0]
    if namespace not in _ALLOWED_NAMESPACES:
        allowed = ", ".join(_ALLOWED_NAMESPACES)
        raise TemplateNotFound(
            name,
            f"unknown template namespace {namespace!r}; allowed: {allowed}",
        )
    return namespace, parts[1:]


def _validate_subpath(name: str, subparts: list[str]) -> str:
    if not subparts or any(part in ("", ".", "..") for part in subparts):
        raise TemplateNotFound(name, f"unsafe template name: {name!r}")
    if any("\\" in part or "\x00" in part for part in subparts):
        raise TemplateNotFound(name, f"unsafe template name: {name!r}")
    subpath = _NS_SEP.join(subparts)
    if not subpath.endswith(_JINJA_SUFFIX):
        raise TemplateNotFound(
            name, f"template name must end with {_JINJA_SUFFIX!r}: {name!r}"
        )
    return subpath


def _normalize_logical_name(name: str) -> tuple[str, str]:
    """Validate and split a logical template name into namespace/subpath."""
    _reject_bad_name_chars(name)
    namespace, subparts = _split_namespace(name)
    subpath = _validate_subpath(name, subparts)
    return namespace, subpath


def _read_text(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8", newline="") as stream:
            return stream.read()
    except (OSError, UnicodeError) as exc:
        raise CrossgrainError(f"{path}: {exc}") from exc


class TemplateNamespaceLoader(BaseLoader):
    """Resolve template imports/includes from allowlisted namespaces only.

    Supported namespaces:
    - ``builtin/<name>.j2``: packaged resources under
      ``crossgrain/templates/macros/``.
    - ``workspace/<name>.j2``: files under configured workspace macro
      directories.
    """

    def __init__(
        self,
        *,
        workspace_root: Path | None = None,
        macro_dirs: list[str] | None = None,
    ) -> None:
        self._workspace_root = workspace_root.resolve() if workspace_root else None
        self._macro_dirs = tuple(macro_dirs or ())
        self._workspace_macro_roots: tuple[Path, ...] | None = None

    def _workspace_roots(self) -> tuple[Path, ...]:
        if self._workspace_macro_roots is None:
            self._workspace_macro_roots = self._resolve_macro_roots()
        return self._workspace_macro_roots

    def _resolve_macro_roots(self) -> tuple[Path, ...]:
        if not self._macro_dirs:
            return ()
        if self._workspace_root is None:
            raise CrossgrainError(
                "workspace macro directories require a workspace root"
            )
        roots: list[Path] = []
        for raw in self._macro_dirs:
            roots.append(self._resolve_macro_root(raw))
        return tuple(roots)

    def _resolve_macro_root(self, raw: str) -> Path:
        assert self._workspace_root is not None
        if not raw or Path(raw).is_absolute():
            raise CrossgrainError(
                f"macro directory must be a non-empty relative path: {raw!r}"
            )
        root = (self._workspace_root / raw).resolve()
        if not root.is_relative_to(self._workspace_root):
            raise CrossgrainError(
                f"macro directory must be inside the workspace: {raw!r}"
            )
        if root == self._workspace_root:
            raise CrossgrainError(
                f"macro directory must be inside the workspace: {raw!r}"
            )
        if not root.exists() or not root.is_dir():
            raise CrossgrainError(f"macro directory not found: {raw}")
        return root

    def _builtin_source(self, name: str, full_name: str) -> tuple[str, str, Any]:
        resource = files("crossgrain").joinpath(
            "templates", "macros", *name.split(_NS_SEP)
        )
        try:
            source = resource.read_text(encoding="utf-8")
        except (FileNotFoundError, ModuleNotFoundError):
            raise TemplateNotFound(full_name) from None
        except (OSError, UnicodeError) as exc:
            raise CrossgrainError(
                f"built-in macro template '{full_name}' unavailable: {exc}"
            ) from exc
        return source, full_name, lambda: False

    def _workspace_source(self, name: str, full_name: str) -> tuple[str, str, Any]:
        roots = self._workspace_roots()
        if not roots:
            raise TemplateNotFound(
                full_name,
                "workspace macro imports are not configured "
                "(set documentation.macro_dirs)",
            )
        rel = Path(*name.split(_NS_SEP))
        for root in roots:
            found = self._resolve_workspace_candidate(root, rel, full_name)
            if found is not None:
                return found
        raise TemplateNotFound(full_name)

    def _resolve_workspace_candidate(
        self, root: Path, rel: Path, full_name: str
    ) -> tuple[str, str, Any] | None:
        assert self._workspace_root is not None
        unresolved = root / rel
        candidate = unresolved.resolve()
        if not candidate.is_relative_to(root.resolve()):
            raise TemplateNotFound(
                full_name, f"template escapes macro root: {full_name!r}"
            )
        # Reject symlinks to prevent escape or surprising indirection.
        if unresolved.is_symlink():
            raise TemplateNotFound(
                full_name,
                f"template macro must not be a symlink: {full_name!r}",
            )
        if not unresolved.exists():
            return None
        if not candidate.is_file():
            raise TemplateNotFound(full_name)
        if not candidate.is_relative_to(self._workspace_root):
            raise TemplateNotFound(
                full_name, f"template escapes workspace root: {full_name!r}"
            )
        source = _read_text(candidate)

        def uptodate(
            path: Path = candidate,
            mtime: float = candidate.stat().st_mtime,
        ) -> bool:
            try:
                return path.stat().st_mtime == mtime
            except OSError:
                return False

        return source, str(candidate), uptodate

    def get_source(
        self, _environment: Any, template: str
    ) -> tuple[str, str | None, Any]:
        """Load a template source from a constrained namespace."""
        namespace, subpath = _normalize_logical_name(template)
        if namespace == BUILTIN_NAMESPACE:
            return self._builtin_source(subpath, template)
        if namespace == WORKSPACE_NAMESPACE:
            return self._workspace_source(subpath, template)
        raise TemplateNotFound(template)

    def list_templates(self) -> list[str]:
        """Return known built-in macro template names."""
        names: list[str] = []
        root = files("crossgrain").joinpath("templates", "macros")
        try:
            items = list(root.iterdir())
        except (FileNotFoundError, ModuleNotFoundError, OSError):
            return names
        for item in items:
            name = item.name
            if name.endswith(_JINJA_SUFFIX):
                names.append(f"{BUILTIN_NAMESPACE}/{name}")
        return sorted(names)


def build_environment(
    *,
    workspace_root: Path | None = None,
    macro_dirs: list[str] | None = None,
) -> SandboxedEnvironment:
    """Build the standard Crossgrain sandboxed Jinja environment.

    The environment includes Markdown/YAML escaping filters and a
    constrained loader that resolves only ``builtin/...`` and
    ``workspace/...`` template names. Template rendering remains a
    trusted-template operation; the loader is a defense against
    accidental unsafe path access.
    """
    environment = SandboxedEnvironment(
        loader=TemplateNamespaceLoader(
            workspace_root=workspace_root,
            macro_dirs=macro_dirs,
        ),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    environment.filters["code"] = code_span
    environment.filters["markdown"] = markdown_escape
    environment.filters["yaml_quote"] = yaml_quote
    return environment


class TemplateRenderer:
    """Factory/renderer for sandboxed Jinja template strings."""

    def __init__(
        self,
        *,
        workspace_root: Path | None = None,
        macro_dirs: list[str] | None = None,
    ):
        self.workspace_root = workspace_root
        self.macro_dirs = tuple(macro_dirs or ())

    @classmethod
    def for_workspace(cls, workspace: Any) -> "TemplateRenderer":
        """Build a renderer using workspace macro settings."""
        return cls(
            workspace_root=workspace.root,
            macro_dirs=workspace.manifest.documentation.macro_dirs,
        )

    def render(
        self,
        source: str,
        /,
        *,
        context: dict[str, Any],
        error_label: str = "<template>",
    ) -> str:
        """Render a template source with the standard Crossgrain environment."""
        environment = build_environment(
            workspace_root=self.workspace_root,
            macro_dirs=list(self.macro_dirs),
        )
        try:
            return environment.from_string(source).render(**context)
        except (TemplateError, ValueError, TypeError) as exc:
            raise CrossgrainError(f"{error_label}: {exc}") from exc


def render_template_source(
    source: str,
    *,
    context: dict[str, Any],
    workspace_root: Path | None = None,
    macro_dirs: list[str] | None = None,
    template_name: str = "<template>",
) -> str:
    """Render a Jinja template source with the standard Crossgrain environment."""
    return TemplateRenderer(
        workspace_root=workspace_root, macro_dirs=macro_dirs
    ).render(source, context=context, error_label=template_name)
