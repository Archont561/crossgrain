"""Generate GitHub contribution templates explicitly from trusted workspace data.

Templates are rendered with Jinja2 (sandboxed, strict undefined) and planned as
workspace file edits. No generation happens implicitly during run/check/config
load. Writes are non-destructive by default and use atomic replacement.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml

from ..errors import CrossgrainError
from .generation import GenerationPlan, plan_file_write
from .project_mutation import MutationPlan
from .template_engine import TemplateRenderer
from .workspace import Workspace
from .yaml_loader import safe_load


@dataclass(frozen=True)
class GitHubTemplateSpec:
    """One allowlisted GitHub template and its destination."""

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
class GitHubTemplatesPlan(GenerationPlan):
    """Preview/apply plan for selected GitHub templates."""

    sources: tuple[tuple[str, str, str], ...]  # (name, destination, source)


def _expect_mapping(data: Any, *, destination: str, label: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise CrossgrainError(f"{destination}: {label} must be a YAML mapping")
    return data


def _expect_nonempty_string(data: dict[str, Any], key: str, *, destination: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise CrossgrainError(
            f"{destination}: issue form '{key}' must be a non-empty string"
        )
    return value


def _validate_issue_form_body_item(item: Any, *, destination: str, index: int) -> None:
    if not isinstance(item, dict):
        raise CrossgrainError(
            f"{destination}: issue form body item {index} must be a mapping"
        )
    item_type = item.get("type")
    if not isinstance(item_type, str) or not item_type:
        raise CrossgrainError(
            f"{destination}: issue form body item {index} must have a string 'type'"
        )
    for key in ("attributes", "validations"):
        value = item.get(key)
        if value is not None and not isinstance(value, dict):
            raise CrossgrainError(
                f"{destination}: issue form body item {index} '{key}' must be a mapping"
            )


def _validate_issue_form(data: Any, *, destination: str) -> None:
    mapping = _expect_mapping(data, destination=destination, label="issue form")
    for key in ("name", "description", "body"):
        if key not in mapping:
            raise CrossgrainError(
                f"{destination}: issue form is missing required field '{key}'"
            )
    _expect_nonempty_string(mapping, "name", destination=destination)
    _expect_nonempty_string(mapping, "description", destination=destination)
    body = mapping["body"]
    if not isinstance(body, list):
        raise CrossgrainError(f"{destination}: issue form 'body' must be a list")
    for index, item in enumerate(body):
        _validate_issue_form_body_item(item, destination=destination, index=index)
    labels = mapping.get("labels")
    if labels is not None and (
        not isinstance(labels, list) or not all(isinstance(x, str) for x in labels)
    ):
        raise CrossgrainError(
            f"{destination}: issue form 'labels' must be a list of strings"
        )


def _validate_contact_link(link: Any, *, destination: str, index: int) -> None:
    mapping = _expect_mapping(
        link,
        destination=destination,
        label=f"issue config contact_links[{index}]",
    )
    for key in ("name", "url", "about"):
        value = mapping.get(key)
        if not isinstance(value, str) or not value.strip():
            raise CrossgrainError(
                f"{destination}: issue config contact_links[{index}] requires non-empty string '{key}'"
            )
    unknown = sorted(set(mapping) - {"name", "url", "about"})
    if unknown:
        raise CrossgrainError(
            f"{destination}: issue config contact_links[{index}] has unknown keys: {', '.join(unknown)}"
        )


def _validate_issue_config(data: Any, *, destination: str) -> None:
    mapping = _expect_mapping(data, destination=destination, label="issue config")
    unknown = sorted(set(mapping) - {"blank_issues_enabled", "contact_links"})
    if unknown:
        raise CrossgrainError(
            f"{destination}: issue config has unknown top-level keys: {', '.join(unknown)}"
        )
    blank = mapping.get("blank_issues_enabled")
    if blank is not None and not isinstance(blank, bool):
        raise CrossgrainError(
            f"{destination}: issue config 'blank_issues_enabled' must be a boolean"
        )
    links = mapping.get("contact_links")
    if links is None:
        return
    if not isinstance(links, list):
        raise CrossgrainError(
            f"{destination}: issue config 'contact_links' must be a list"
        )
    for index, link in enumerate(links):
        _validate_contact_link(link, destination=destination, index=index)


def _validate_rendered(spec: GitHubTemplateSpec, rendered: str) -> None:
    if spec.kind == "pull-request":
        if not rendered.strip():
            raise CrossgrainError(f"{spec.destination}: rendered template is empty")
        return
    try:
        data = safe_load(rendered)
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

    def __init__(self, workspace: Workspace):
        self.workspace = workspace

    @staticmethod
    def names() -> tuple[str, ...]:
        """Return allowlisted template names."""
        return tuple(GITHUB_TEMPLATES)

    @staticmethod
    def builtin(name: str) -> str:
        """Return a built-in template source by name."""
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
        for project in sorted(ws.projects.values(), key=lambda item: item.name):
            data = project.metadata.model_dump(mode="json")
            data["root"] = project.path.relative_to(ws.root).as_posix()
            projects.append(data)
        tasks = []
        for task in sorted(
            (item for item in ws.tasks.values() if item.project is None),
            key=lambda item: item.name,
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

    def _render(self, spec: GitHubTemplateSpec, context: dict[str, Any]) -> str:
        template_text = self.builtin(spec.name)
        renderer = TemplateRenderer(
            workspace_root=self.workspace.root,
            macro_dirs=list(self.workspace.manifest.documentation.macro_dirs),
        )
        rendered = renderer.render(
            template_text,
            context={**context, "template": spec.name},
            error_label=f"GitHub template '{spec.name}' ({spec.builtin})",
        )
        _validate_rendered(spec, rendered)
        return rendered

    def _selected_specs(
        self, *, template: str | None, all_templates: bool
    ) -> list[GitHubTemplateSpec]:
        if all_templates == (template is not None):
            raise CrossgrainError("select exactly one of --template <name> or --all")
        if template is not None and template not in GITHUB_TEMPLATES:
            raise CrossgrainError(
                "unknown GitHub template; choose one of: " + ", ".join(GITHUB_TEMPLATES)
            )
        if all_templates:
            return list(GITHUB_TEMPLATES.values())
        return [GITHUB_TEMPLATES[template]]  # type: ignore[index]

    def _plan_one(
        self,
        spec: GitHubTemplateSpec,
        *,
        context: dict[str, Any],
        force: bool,
    ) -> tuple[object | None, str | None, tuple[str, str, str]]:
        rendered = self._render(spec, context)
        output = self._destination_path(spec)
        edit, requires_force, _ = plan_file_write(
            output,
            rendered,
            root=self.workspace.root,
            force=force,
            display=spec.destination,
        )
        return edit, requires_force, (spec.name, spec.destination, "builtin")

    def plan(
        self,
        *,
        template: str | None = None,
        all_templates: bool = False,
        force: bool = False,
    ) -> GitHubTemplatesPlan:
        """Build a validated plan for selected GitHub templates."""
        selected = self._selected_specs(template=template, all_templates=all_templates)
        context = self._context()
        edits = []
        requires_force = []
        sources = []
        for spec in selected:
            edit, forced, source = self._plan_one(spec, context=context, force=force)
            if edit is not None:
                edits.append(edit)
            if forced is not None:
                requires_force.append(forced)
            sources.append(source)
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
