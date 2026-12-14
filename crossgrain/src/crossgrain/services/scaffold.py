"""Explicit file creation for the implemented workspace and script scaffolds."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..domain import WorkspaceView
from ..errors import CrossgrainError


@dataclass(frozen=True)
class ScriptScaffold:
    script: Path
    manifest: Path
    name: str
    interpreter: str
    extension: str


class ScriptTemplate(Protocol):
    language: str
    extension: str
    interpreter: str

    def render(self) -> str: ...


@dataclass(frozen=True)
class _StaticScriptTemplate:
    language: str
    extension: str
    interpreter: str
    content: str

    def render(self) -> str:
        return self.content


_REGISTRY: dict[str, ScriptTemplate] = {}


def register_script_template(template: ScriptTemplate) -> ScriptTemplate:
    _REGISTRY[template.language] = template
    return template


def script_template_for(language: str) -> ScriptTemplate:
    try:
        return _REGISTRY[language]
    except KeyError as exc:
        choices = ", ".join(_REGISTRY)
        raise CrossgrainError(f"language must be one of: {choices}") from exc


for _template in (
    _StaticScriptTemplate(
        "bash",
        "sh",
        "bash",
        '#!/usr/bin/env bash\nset -euo pipefail\necho "Hello from Crossgrain"\n',
    ),
    _StaticScriptTemplate(
        "python",
        "py",
        "python",
        '#!/usr/bin/env python3\nprint("Hello from Crossgrain")\n',
    ),
    _StaticScriptTemplate(
        "typescript",
        "ts",
        "bun",
        'console.log("Hello from Crossgrain");\n',
    ),
):
    register_script_template(_template)


def init_workspace(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    f = path / "crossgrain.toml"
    if f.exists():
        raise CrossgrainError(f"{f} already exists")
    f.write_text(
        '[workspace]\nprojects = ["packages/*"]\n\n[tasks.hello]\ncommand = "echo Hello from Crossgrain"\n'
    )
    return f


def scaffold_script(
    ws: WorkspaceView, name: str, language: str, project: str = ""
) -> ScriptScaffold:
    if not name or not all(c.isalnum() or c in "-_" for c in name):
        raise CrossgrainError(
            "name must contain only letters, digits, hyphens, or underscores"
        )
    if project and project not in ws.projects:
        raise CrossgrainError(f"unknown project: {project}")
    base = ws.projects[project].path if project else ws.root
    template = script_template_for(language)
    p = base / "scripts" / f"{name}.{template.extension}"
    if not p.resolve().is_relative_to(ws.root):
        raise CrossgrainError("script path escapes workspace")
    if p.exists():
        raise CrossgrainError(f"{p} already exists")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(template.render())
    return ScriptScaffold(
        p, base / "crossgrain.toml", name, template.interpreter, template.extension
    )
