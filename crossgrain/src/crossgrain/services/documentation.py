"""Render project documentation from built-in or user-owned Jinja2 templates.

Generation is explicit. Templates receive only plain workspace/project facts;
no process is run. Writes are planned first and refuse overwrites by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
import re

from jinja2 import BaseLoader, StrictUndefined, TemplateError
from jinja2.sandbox import SandboxedEnvironment

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from ..models import ProjectManifest
from .project_mutation import FileEdit, MutationPlan
from .workspace import validate_manifest


DOCUMENTS = {"readme": "README.md", "agents": "AGENTS.md"}
WORKSPACE_EXTRA_DOCUMENTS = {
    "contributing": "CONTRIBUTING.md",
    "license": "LICENSE",
    "security": "SECURITY.md",
    "code-of-conduct": "CODE_OF_CONDUCT.md",
}


def _code(value) -> str:
    """Make a Markdown code span even when the value contains backticks."""
    text = str(value).replace("\n", " ").replace("\r", " ")
    longest = max((len(match.group()) for match in re.finditer(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    return (
        f"{fence} {text} {fence}"
        if "`" in text or text.startswith(" ") or text.endswith(" ")
        else f"{fence}{text}{fence}"
    )


def _markdown(value) -> str:
    # Prevent names from becoming Markdown headings/links or extra lines.
    text = str(value).replace("\r", " ").replace("\n", " ")
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", text)


def _read(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8", newline="") as stream:
            return stream.read()
    except (OSError, UnicodeError) as exc:
        raise CrossgrainError(f"{path}: {exc}") from exc


@dataclass(frozen=True)
class DocumentationPlan:
    mutation: MutationPlan
    requires_force: tuple[str, ...]
    sources: tuple[tuple[str, str], ...]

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


class DocumentationService:
    """Create a previewable plan for selected project documents."""

    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    @staticmethod
    def builtin(document: str, *, scope: str = "project") -> str:
        if document not in DOCUMENTS:
            raise CrossgrainError("document must be readme or agents")
        if scope not in ("project", "workspace"):
            raise CrossgrainError("scope must be project or workspace")
        template_name = DOCUMENTS[document] + ".j2"
        if scope == "workspace":
            template_name = "workspace-" + template_name
        try:
            return (
                files("crossgrain")
                .joinpath("templates", template_name)
                .read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError) as exc:
            raise CrossgrainError(
                f"built-in {document} template unavailable: {exc}"
            ) from exc

    def _template(
        self, document: str, source: str | None, *, scope: str = "project"
    ) -> tuple[str, str]:
        if source is None or source == "builtin":
            return self.builtin(document, scope=scope), "builtin"
        root = self.workspace.root
        if not source or Path(source).is_absolute():
            raise CrossgrainError(
                "template path must be nonempty and relative to the workspace root"
            )
        path = (root / source).resolve()
        if not path.is_relative_to(root) or path == root:
            raise CrossgrainError(
                f"template must be a file inside the workspace: {source}"
            )
        if not path.is_file():
            raise CrossgrainError(f"template not found: {source}")
        return _read(path), path.relative_to(root).as_posix()

    def _context(self, name: str) -> dict:
        ws = self.workspace
        p = ws.projects[name]
        project = p.metadata.model_dump(mode="json")
        project["root"] = p.path.relative_to(ws.root).as_posix()
        task_context = []
        for task in sorted(
            (t for t in ws.tasks.values() if t.project == name), key=lambda t: t.name
        ):
            data = task.definition.model_dump(mode="json", exclude={"env"})
            data.update(name=task.name, selector=task.key)
            task_context.append(data)
        return {
            "workspace": ws.manifest.workspace.model_dump(mode="json"),
            "project": project,
            "tasks": task_context,
        }

    def plan(
        self,
        name: str | None,
        *,
        document: str = "all",
        force: bool = False,
        readme_template: str | None = None,
        agents_template: str | None = None,
        template: str | None = None,
    ) -> DocumentationPlan:
        ws = self.workspace
        if name is not None and name not in ws.projects:
            raise CrossgrainError(f"unknown project: {name}")
        documents = (
            DOCUMENTS
            if name is not None
            else {**DOCUMENTS, **WORKSPACE_EXTRA_DOCUMENTS}
        )
        if document not in ("all", *documents):
            raise CrossgrainError(
                "unknown document; choose all or one of: " + ", ".join(documents)
            )
        if template is not None and (
            name is not None or document in ("all", *DOCUMENTS)
        ):
            raise CrossgrainError(
                "--template requires selecting one additional workspace document"
            )
        # Keep the established meaning of all: README and AGENTS only.
        selected = list(DOCUMENTS) if document == "all" else [document]
        overrides = {"readme": readme_template, "agents": agents_template}
        for kind, override in overrides.items():
            if override is not None and kind not in selected:
                raise CrossgrainError(f"--{kind}-template requires selecting {kind}")
        project = ws.projects[name] if name is not None else None
        if project is not None:
            manifest = validate_manifest(
                ProjectManifest, project.path / "crossgrain.toml"
            )
            context = self._context(name)
        else:
            manifest = None
            projects = []
            for p in sorted(ws.projects.values(), key=lambda p: p.name):
                data = p.metadata.model_dump(mode="json")
                data["root"] = p.path.relative_to(ws.root).as_posix()
                projects.append(data)
            tasks = []
            for task in sorted(
                (t for t in ws.tasks.values() if t.project is None),
                key=lambda t: t.name,
            ):
                data = task.definition.model_dump(mode="json", exclude={"env"})
                data.update(name=task.name, selector=task.key)
                tasks.append(data)
            context = {
                "workspace": ws.manifest.workspace.model_dump(mode="json"),
                "projects": projects,
                "tasks": tasks,
            }
        environment = SandboxedEnvironment(
            loader=BaseLoader(),
            undefined=StrictUndefined,
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )
        environment.filters["code"] = _code
        environment.filters["markdown"] = _markdown
        edits = []
        requires_force = []
        sources = []
        # Render and preflight every selected file before any is written.
        for kind in selected:
            key = f"{kind}_template"
            # Root and project templates have different contexts and settings.
            source = overrides.get(kind) if kind in DOCUMENTS else template
            if kind in WORKSPACE_EXTRA_DOCUMENTS and source is None:
                source = ws.manifest.documentation.workspace_templates.get(kind)
                if source is None or source == "builtin":
                    raise CrossgrainError(
                        f"{kind} requires an explicit workspace template"
                    )
            if source is None and manifest is not None:
                source = getattr(manifest.documentation, key) or getattr(
                    ws.manifest.documentation, key
                )
            elif source is None:
                source = getattr(ws.manifest.documentation, f"workspace_{key}")
            template_text, label = self._template(
                kind, source, scope="project" if project else "workspace"
            )
            try:
                rendered = environment.from_string(template_text).render(
                    **context, document=kind
                )
            except (TemplateError, ValueError, TypeError) as exc:
                raise CrossgrainError(f"{kind} template ({label}): {exc}") from exc
            output = (project.path if project else ws.root) / documents[kind]
            if output.is_symlink() or not output.resolve().is_relative_to(ws.root):
                raise CrossgrainError(f"unsafe output path: {output}")
            if output.exists() and not output.is_file():
                raise CrossgrainError(f"output is not a regular file: {output}")
            before = _read(output) if output.exists() else None
            if before is not None and not force:
                requires_force.append(output.relative_to(ws.root).as_posix())
            if before != rendered:
                edits.append(FileEdit(output, before, rendered))
            sources.append((kind, label))
        mutation = MutationPlan(
            ws.root,
            tuple(edits),
            f"Generate project documentation for {name}"
            if project
            else "Generate workspace documentation",
        )
        return DocumentationPlan(mutation, tuple(requires_force), tuple(sources))
