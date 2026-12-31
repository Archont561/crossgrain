"""Render project documentation from built-in or user-owned Jinja2 templates.

Generation is explicit. Templates receive only plain workspace/project facts;
no process is run. Writes are planned first and refuse overwrites by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from ..models import ProjectManifest
from .generation import GenerationPlan, plan_file_write, read_text_file
from .project_mutation import MutationPlan
from .template_engine import TemplateRenderer
from .workspace import validate_manifest

DOCUMENTS = {"readme": "README.md", "agents": "AGENTS.md"}
WORKSPACE_EXTRA_DOCUMENTS = {
    "contributing": "CONTRIBUTING.md",
    "license": "LICENSE",
    "security": "SECURITY.md",
    "code-of-conduct": "CODE_OF_CONDUCT.md",
}


@dataclass(frozen=True)
class DocumentationPlan(GenerationPlan):
    sources: tuple[tuple[str, str], ...]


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
        return read_text_file(path), path.relative_to(root).as_posix()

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
            if project.path.resolve() == ws.root.resolve() and ws.manifest.project:
                manifest = ws.manifest.project
            else:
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
        renderer = TemplateRenderer.for_workspace(ws)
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
            rendered = renderer.render(
                template_text,
                context={**context, "document": kind},
                error_label=f"{kind} template ({label})",
            )
            output_name = (
                getattr(manifest.documentation, f"{kind}_output", None)
                if project is not None and manifest is not None
                else None
            )
            output = (project.path if project else ws.root) / (
                output_name or documents[kind]
            )
            edit, forced, _rel = plan_file_write(
                output, rendered, root=ws.root, force=force
            )
            if forced is not None:
                requires_force.append(forced)
            if edit is not None:
                edits.append(edit)
            sources.append((kind, label))
        mutation = MutationPlan(
            ws.root,
            tuple(edits),
            f"Generate project documentation for {name}"
            if project
            else "Generate workspace documentation",
        )
        return DocumentationPlan(mutation, tuple(requires_force), tuple(sources))
