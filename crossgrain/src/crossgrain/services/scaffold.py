"""Explicit file creation for the implemented workspace and script scaffolds."""

from dataclasses import dataclass
from pathlib import Path
from ..domain import WorkspaceView
from ..errors import CrossgrainError


@dataclass(frozen=True)
class ScriptScaffold:
    script: Path
    manifest: Path
    name: str
    interpreter: str
    extension: str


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
    templates = {
        "bash": (
            "sh",
            '#!/usr/bin/env bash\nset -euo pipefail\necho "Hello from Crossgrain"\n',
            "bash",
        ),
        "python": (
            "py",
            '#!/usr/bin/env python3\nprint("Hello from Crossgrain")\n',
            "python",
        ),
        "typescript": ("ts", 'console.log("Hello from Crossgrain");\n', "bun"),
    }
    if language not in templates:
        raise CrossgrainError("language must be bash, python, or typescript")
    ext, content, interpreter = templates[language]
    p = base / "scripts" / f"{name}.{ext}"
    if not p.resolve().is_relative_to(ws.root):
        raise CrossgrainError("script path escapes workspace")
    if p.exists():
        raise CrossgrainError(f"{p} already exists")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return ScriptScaffold(p, base / "crossgrain.toml", name, interpreter, ext)
