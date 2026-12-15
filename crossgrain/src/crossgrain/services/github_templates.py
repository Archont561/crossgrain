"""Generate GitHub contribution templates explicitly from trusted workspace data.

Templates are rendered with Jinja2 (sandboxed, strict undefined) and planned as
workspace file edits. No generation happens implicitly during run/check/config
load. Writes are non-destructive by default and use atomic replacement.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
import re
from typing import Any

from jinja2 import BaseLoader, StrictUndefined, TemplateError
from jinja2.sandbox import SandboxedEnvironment

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .project_mutation import FileEdit, MutationPlan


def _code(value: Any) -> str:
    """Make a Markdown/YAML-safe code span for plain text values."""
    text = str(value).replace("\n", " ").replace("\r", " ")
    longest = max((len(match.group()) for match in re.finditer(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    return (
        f"{fence} {text} {fence}"
        if "`" in text or text.startswith(" ") or text.endswith(" ")
        else f"{fence}{text}{fence}"
    )


def _markdown(value: Any) -> str:
    text = str(value).replace("\r", " ").replace("\n", " ")
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", text)


def _yaml_quote(value: Any) -> str:
    """Quote a value for safe YAML scalar interpolation in templates."""
    import yaml

    return yaml.safe_dump(str(value), default_style='"', allow_unicode=True).strip()


def _read(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8", newline="") as stream:
            return stream.read()
    except (OSError, UnicodeError) as exc:
        raise CrossgrainError(f"{path}: {exc}") from exc


@dataclass(frozen=True)
class GitHubTemplateSpec:
    name: str
    destination: str  # workspace-relative POSIX path under .github/
    kind: str  # issue-form | issue-config | pull-request
    builtin: str  # template filename under templates/github/


# Explicit allowlist. Nothing outside this mapping can be generated.
GITHUB_TEMPLATES: dict[str, GitHubTemplateSpec] = {
    "bug-report": GitHubTemplateSpec(
        name="bug-report",
        destination=".github/ISSUE_TEMPLATE/bug-report.yml",
        kind="issue-form",
        builtin="bug-report.yml.j2",
    ),
    "feature-request": GitHubTemplateSpec(
        name="feature-request",
        destination=".github/ISSUE_TEMPLATE/feature-request.yml",
        kind="issue-form",
        builtin="feature-request.yml.j2",
    ),
    "config": GitHubTemplateSpec(
        name="config",
        destination=".github/ISSUE_TEMPLATE/config.yml",
        kind="issue-config",
        builtin="config.yml.j2",
    ),
    "pull-request": GitHubTemplateSpec(
        name="pull-request",
        destination=".github/pull_request_template.md",
        kind="pull-request",
        builtin="pull-request.md.j2",
    ),
}

ALLOWED_DESTINATIONS = frozenset(spec.destination for spec in GITHUB_TEMPLATES.values())


@dataclass(frozen=True)
class GitHubTemplatesPlan:
    mutation: MutationPlan
    requires_force: tuple[str, ...]
    sources: tuple[tuple[str, str, str], ...]  # (name, destination, source)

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


def _validate_issue_form(data: Any, *, destination: str) -> None:
    if not isinstance(data, dict):
        raise CrossgrainError(
            f"{destination}: issue form must be a YAML mapping with top-level fields"
        )
    for key in ("name", "description", "body"):
        if key not in data:
            raise CrossgrainError(
                f"{destination}: issue form is missing required field '{key}'"
            )
    if not isinstance(data["name"], str) or not data["name"].strip():
        raise CrossgrainError(f"{destination}: issue form 'name' must be a non-empty string")
    if not isinstance(data["description"], str) or not data["description"].strip():
        raise CrossgrainError(
            f"{destination}: issue form 'description' must be a non-empty string"
        )
    body = data["body"]
    if not isinstance(body, list):
        raise CrossgrainError(f"{destination}: issue form 'body' must be a list")
    for index, item in enumerate(body):
        if not isinstance(item, dict):
            raise CrossgrainError(
                f"{destination}: issue form body item {index} must be a mapping"
            )
        item_type = item.get("type")
        if not isinstance(item_type, str) or not item_type:
            raise CrossgrainError(
                f"{destination}: issue form body item {index} must have a string 'type'"
            )
        attrs = item.get("attributes")
        if attrs is not None and not isinstance(attrs, dict):
            raise CrossgrainError(
                f"{destination}: issue form body item {index} 'attributes' must be a mapping"
            )
        validations = item.get("validations")
        if validations is not None and not isinstance(validations, dict):
            raise CrossgrainError(
                f"{destination}: issue form body item {index} 'validations' must be a mapping"
            )
    labels = data.get("labels")
    if labels is not None and (
        not isinstance(labels, list) or not all(isinstance(x, str) for x in labels)
    ):
        raise CrossgrainError(f"{destination}: issue form 'labels' must be a list of strings")


def _validate_issue_config(data: Any, *, destination: str) -> None:
    if not isinstance(data, dict):
        raise CrossgrainError(
            f"{destination}: issue config must be a YAML mapping"
        )
    allowed = {"blank_issues_enabled", "contact_links"}
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise CrossgrainError(
            f"{destination}: issue config has unknown top-level keys: {', '.join(unknown)}"
        )
    blank = data.get("blank_issues_enabled")
    if blank is not None and not isinstance(blank, bool):
        raise CrossgrainError(
            f"{destination}: issue config 'blank_issues_enabled' must be a boolean"
        )
    links = data.get("contact_links")
    if links is None:
        return
    if not isinstance(links, list):
        raise CrossgrainError(f"{destination}: issue config 'contact_links' must be a list")
    for index, link in enumerate(links):
        if not isinstance(link, dict):
            raise CrossgrainError(
                f"{destination}: issue config contact_links[{index}] must be a mapping"
            )
        for key in ("name", "url", "about"):
            if key not in link or not isinstance(link[key], str) or not link[key].strip():
                raise CrossgrainError(
                    f"{destination}: issue config contact_links[{index}] requires non-empty string '{key}'"
                )
        allowed_link = {"name", "url", "about"}
        unknown_link = sorted(set(link) - allowed_link)
        if unknown_link:
            raise CrossgrainError(
                f"{destination}: issue config contact_links[{index}] has unknown keys: {', '.join(unknown_link)}"
            )


def _validate_rendered(spec: GitHubTemplateSpec, rendered: str) -> None:
    if spec.kind == "pull-request":
        # Markdown/text: no YAML schema validation.
        if not rendered.strip():
            raise CrossgrainError(f"{spec.destination}: rendered template is empty")
        return
    import yaml

    try:
        data = yaml.safe_load(rendered)
    except yaml.YAMLError as exc:
        raise CrossgrainError(f"{spec.destination}: invalid YAML: {exc}") from exc
    if spec.kind == "issue-form":
        _validate_issue_form(data, destination=spec.destination)
    elif spec.kind == "issue-config":
        _validate_issue_config(data, destination=spec.destination)
    else:
        raise CrossgrainError(f"unknown GitHub template kind: {spec.kind}")


class GitHubTemplatesService:
    """Plan explicit generation of allowlisted .github templates."""

    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    @staticmethod
    def names() -> tuple[str, ...]:
        return tuple(GITHUB_TEMPLATES)

    @staticmethod
    def builtin(name: str) -> str:
        spec = GITHUB_TEMPLATES.get(name)
        if spec is None:
            raise CrossgrainError(
                "unknown GitHub template; choose one of: " + ", ".join(GITHUB_TEMPLATES)
            )
        try:
            return (
                files("crossgrain")
                .joinpath("templates", "github", spec.builtin)
                .read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError) as exc:
            raise CrossgrainError(
                f"built-in GitHub template '{name}' unavailable: {exc}"
            ) from exc

    def _context(self) -> dict[str, Any]:
        ws = self.workspace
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
        return {
            "workspace": ws.manifest.workspace.model_dump(mode="json"),
            "projects": projects,
            "tasks": tasks,
        }

    def _destination_path(self, spec: GitHubTemplateSpec) -> Path:
        root = self.workspace.root.resolve()
        rel = Path(spec.destination)
        if rel.is_absolute() or not spec.destination:
            raise CrossgrainError(f"unsafe destination path: {spec.destination}")
        if spec.destination not in ALLOWED_DESTINATIONS:
            raise CrossgrainError(
                f"non-allowlisted GitHub template destination: {spec.destination}"
            )
        path = (root / rel).resolve()
        github_root = (root / ".github").resolve()
        if not path.is_relative_to(github_root):
            raise CrossgrainError(
                f"destination must be under .github/: {spec.destination}"
            )
        if not path.is_relative_to(root) or path == root:
            raise CrossgrainError(f"unsafe destination path: {spec.destination}")
        return path

    def plan(
        self,
        *,
        template: str | None = None,
        all_templates: bool = False,
        force: bool = False,
    ) -> GitHubTemplatesPlan:
        if all_templates == (template is not None):
            raise CrossgrainError(
                "select exactly one of --template <name> or --all"
            )
        if template is not None and template not in GITHUB_TEMPLATES:
            raise CrossgrainError(
                "unknown GitHub template; choose one of: " + ", ".join(GITHUB_TEMPLATES)
            )
        selected = (
            list(GITHUB_TEMPLATES.values())
            if all_templates
            else [GITHUB_TEMPLATES[template]]  # type: ignore[index]
        )
        context = self._context()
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
        environment.filters["yaml_quote"] = _yaml_quote

        edits: list[FileEdit] = []
        requires_force: list[str] = []
        sources: list[tuple[str, str, str]] = []
        for spec in selected:
            template_text = self.builtin(spec.name)
            try:
                rendered = environment.from_string(template_text).render(
                    **context, template=spec.name
                )
            except (TemplateError, ValueError, TypeError) as exc:
                raise CrossgrainError(
                    f"GitHub template '{spec.name}' ({spec.builtin}): {exc}"
                ) from exc
            _validate_rendered(spec, rendered)
            output = self._destination_path(spec)
            if output.is_symlink() or not output.resolve().is_relative_to(
                self.workspace.root.resolve()
            ):
                raise CrossgrainError(f"unsafe output path: {spec.destination}")
            if output.exists() and not output.is_file():
                raise CrossgrainError(f"output is not a regular file: {spec.destination}")
            before = _read(output) if output.exists() else None
            if before is not None and not force:
                requires_force.append(spec.destination)
            if before != rendered:
                edits.append(FileEdit(output, before, rendered))
            sources.append((spec.name, spec.destination, "builtin"))
        mutation = MutationPlan(
            self.workspace.root,
            tuple(edits),
            "Generate GitHub contribution templates",
        )
        return GitHubTemplatesPlan(
            mutation=mutation,
            requires_force=tuple(requires_force),
            sources=tuple(sources),
        )
