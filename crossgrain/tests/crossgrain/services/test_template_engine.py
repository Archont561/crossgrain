from __future__ import annotations

from pathlib import Path

import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.template_engine import (
    build_environment,
    code_span,
    markdown_escape,
    yaml_quote,
)
from jinja2 import TemplateNotFound


def test_builtin_macro_import_renders():
    env = build_environment()
    rendered = env.from_string(
        '{% from "builtin/markdown.j2" import name_list %}{{ name_list(items) }}'
    ).render(items=["alpha", "beta"])
    assert rendered == "- `alpha`\n- `beta`\n"


def test_builtin_task_list_macro_renders():
    env = build_environment()
    rendered = env.from_string(
        '{% from "builtin/markdown.j2" import task_list %}{{ task_list(tasks) }}'
    ).render(
        tasks=[
            {"name": "build", "description": "Build it"},
            {"name": "test", "description": None},
        ]
    )
    assert "- `build`: Build it" in rendered
    assert "- `test`" in rendered
    # no trailing description separator for missing description
    assert "- `test`:" not in rendered


def test_unknown_namespace_fails():
    env = build_environment()
    with pytest.raises(TemplateNotFound, match="unknown template namespace"):
        env.from_string('{% import "other/foo.j2" as x %}{{ x }}').render()


def test_missing_builtin_macro_fails():
    env = build_environment()
    with pytest.raises(TemplateNotFound, match="nope.j2"):
        env.from_string('{% import "builtin/nope.j2" as x %}{{ x }}').render()


def test_bare_name_rejected():
    env = build_environment()
    with pytest.raises(TemplateNotFound, match="allowlisted namespace"):
        env.from_string('{% include "README.md.j2" %}').render()


def test_absolute_path_rejected():
    env = build_environment()
    with pytest.raises(TemplateNotFound, match="logical, not absolute"):
        env.from_string('{% include "/etc/passwd.j2" %}').render()


def test_traversal_rejected():
    env = build_environment()
    with pytest.raises(TemplateNotFound, match="unsafe template name"):
        env.from_string('{% include "builtin/../README.md.j2" %}').render()


def test_backslash_rejected():
    env = build_environment()
    with pytest.raises(TemplateNotFound, match="unsafe template name"):
        env.from_string('{% include "builtin\\\\foo.j2" %}').render()


def test_non_j2_suffix_rejected():
    env = build_environment()
    with pytest.raises(TemplateNotFound, match="must end with"):
        env.from_string('{% include "builtin/common.txt" %}').render()


def test_workspace_macro_import_renders(tmp_path: Path):
    macros = tmp_path / "templates" / "macros"
    macros.mkdir(parents=True)
    (macros / "local.j2").write_text(
        "{% macro greet(name) %}Hello {{ name | markdown }}{% endmacro %}\n"
    )
    env = build_environment(workspace_root=tmp_path, macro_dirs=["templates/macros"])
    rendered = env.from_string(
        '{% from "workspace/local.j2" import greet %}{{ greet("world") }}'
    ).render()
    assert rendered == "Hello world"


def test_workspace_macro_not_configured_fails(tmp_path: Path):
    env = build_environment(workspace_root=tmp_path, macro_dirs=[])
    with pytest.raises(TemplateNotFound, match="not configured"):
        env.from_string('{% import "workspace/local.j2" as x %}').render()


def test_workspace_macro_missing_file_fails(tmp_path: Path):
    macros = tmp_path / "templates" / "macros"
    macros.mkdir(parents=True)
    env = build_environment(workspace_root=tmp_path, macro_dirs=["templates/macros"])
    with pytest.raises(TemplateNotFound, match="local.j2"):
        env.from_string('{% import "workspace/local.j2" as x %}').render()


def test_workspace_macro_traversal_rejected(tmp_path: Path):
    macros = tmp_path / "templates" / "macros"
    macros.mkdir(parents=True)
    secret = tmp_path / "secret.j2"
    secret.write_text("leak")
    env = build_environment(workspace_root=tmp_path, macro_dirs=["templates/macros"])
    with pytest.raises(
        TemplateNotFound, match="unsafe template name|escapes macro root"
    ):
        env.from_string('{% include "workspace/../secret.j2" %}').render()


def test_workspace_macro_absolute_rejected(tmp_path: Path):
    macros = tmp_path / "templates" / "macros"
    macros.mkdir(parents=True)
    env = build_environment(workspace_root=tmp_path, macro_dirs=["templates/macros"])
    with pytest.raises(
        TemplateNotFound, match="logical, not absolute|unsafe template name"
    ):
        env.from_string('{% include "workspace//etc/passwd.j2" %}').render()


def test_workspace_macro_symlink_escape_rejected(tmp_path: Path):
    macros = tmp_path / "templates" / "macros"
    macros.mkdir(parents=True)
    outside = tmp_path / "outside.j2"
    outside.write_text("SECRET={{ nope }}")
    link = macros / "leak.j2"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks not supported")
    env = build_environment(workspace_root=tmp_path, macro_dirs=["templates/macros"])
    with pytest.raises(TemplateNotFound, match="symlink|escapes macro root"):
        env.from_string('{% include "workspace/leak.j2" %}').render()


def test_workspace_macro_outside_macro_root_rejected(tmp_path: Path):
    """A workspace macro root must not expose arbitrary workspace files."""
    macros = tmp_path / "templates" / "macros"
    macros.mkdir(parents=True)
    # file exists in workspace but outside macro root
    (tmp_path / "README.md.j2").write_text("TOP SECRET")
    env = build_environment(workspace_root=tmp_path, macro_dirs=["templates/macros"])
    with pytest.raises(TemplateNotFound):
        env.from_string('{% include "workspace/../../README.md.j2" %}').render()


def test_workspace_macro_dir_must_exist_when_used(tmp_path: Path):
    env = build_environment(workspace_root=tmp_path, macro_dirs=["missing/macros"])
    with pytest.raises(CrossgrainError, match="macro directory not found"):
        env.from_string('{% import "workspace/x.j2" as x %}').render()


def test_workspace_macro_dir_must_be_inside_workspace(tmp_path: Path):
    outside = tmp_path.parent / "outside-macros"
    outside.mkdir(exist_ok=True)
    env = build_environment(workspace_root=tmp_path, macro_dirs=["../outside-macros"])
    with pytest.raises(
        (CrossgrainError, Exception), match="inside the workspace|escapes"
    ):
        env.from_string('{% import "workspace/x.j2" as x %}').render()


def test_workspace_macro_dir_absolute_rejected(tmp_path: Path):
    env = build_environment(
        workspace_root=tmp_path, macro_dirs=[str(tmp_path / "macros")]
    )
    with pytest.raises(CrossgrainError, match="relative path"):
        env.from_string('{% import "workspace/x.j2" as x %}').render()


def test_existing_inline_macros_still_work():
    env = build_environment()
    rendered = env.from_string(
        "{% macro hi(name) %}Hi {{ name }}{% endmacro %}{{ hi('A') }}"
    ).render()
    assert rendered == "Hi A"


def test_yaml_quote_filter():
    env = build_environment()
    # plain string
    assert yaml_quote("hello") == '"hello"'
    # colon / boolean-like / null-like should be quoted safely
    rendered = env.from_string("name: {{ value | yaml_quote }}").render(value="true")
    assert rendered == 'name: "true"'
    rendered = env.from_string("name: {{ value | yaml_quote }}").render(value="null")
    assert rendered == 'name: "null"'
    rendered = env.from_string("name: {{ value | yaml_quote }}").render(value="a: b")
    assert '"a: b"' in rendered
    rendered = env.from_string("name: {{ value | yaml_quote }}").render(
        value="line1\nline2"
    )
    # should be a valid YAML scalar (quoted/escaped), not a raw newline
    import yaml

    parsed = yaml.safe_load(rendered)
    assert parsed["name"] == "line1\nline2"


def test_yaml_quote_handles_quotes_and_hash():
    import yaml

    env = build_environment()
    rendered = env.from_string("v: {{ value | yaml_quote }}").render(
        value='he said "hi" #1'
    )
    parsed = yaml.safe_load(rendered)
    assert parsed["v"] == 'he said "hi" #1'


def test_markdown_and_code_filters():
    assert markdown_escape("a_b*c") == r"a\_b\*c"
    assert code_span("x") == "`x`"
    assert code_span("a`b") == "`` a`b ``"


def test_documentation_service_renders_workspace_macro(tmp_path: Path):
    from crossgrain.services.documentation import DocumentationService
    from crossgrain.services.workspace import Workspace

    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
name = "Demo"
projects = []

[documentation]
macro_dirs = ["templates/macros"]
workspace_readme_template = "templates/README.md.j2"
"""
    )
    macros = tmp_path / "templates" / "macros"
    macros.mkdir(parents=True)
    (macros / "common.j2").write_text(
        "{% macro heading(name) %}# {{ name | markdown }}{% endmacro %}\n"
    )
    templates = tmp_path / "templates"
    templates.mkdir(exist_ok=True)
    (templates / "README.md.j2").write_text(
        '{% from "workspace/common.j2" import heading %}{{ heading(workspace.name) }}\n'
    )

    ws = Workspace(tmp_path)
    plan = DocumentationService(ws).plan(None, document="readme")
    assert len(plan.mutation.edits) == 1
    assert plan.mutation.edits[0].after == "# Demo\n"


def test_documentation_service_renders_builtin_macro(tmp_path: Path):
    from crossgrain.services.documentation import DocumentationService
    from crossgrain.services.workspace import Workspace

    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
name = "Demo"
projects = []
"""
    )
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "README.md.j2").write_text(
        '{% from "builtin/markdown.j2" import name_list %}# {{ workspace.name | markdown }}\n\n{{ name_list(["a", "b"]) }}'
    )

    ws = Workspace(tmp_path)
    plan = DocumentationService(ws).plan(
        None, document="readme", readme_template="templates/README.md.j2"
    )
    assert "- `a`" in plan.mutation.edits[0].after
    assert "- `b`" in plan.mutation.edits[0].after


def test_github_template_service_exposes_yaml_quote(tmp_path: Path):
    # Existing github template uses yaml_quote filter; rendering should still work.
    from crossgrain.services.github_templates import GitHubTemplatesService
    from crossgrain.services.workspace import Workspace

    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nname = "Demo"\nprojects = []\n'
    )
    ws = Workspace(tmp_path)
    plan = GitHubTemplatesService(ws).plan(template="bug-report")
    edit = plan.mutation.edits[0]
    assert "name: Bug report" in edit.after


def test_multiple_workspace_macro_roots(tmp_path: Path):
    first = tmp_path / "macros1"
    second = tmp_path / "macros2"
    first.mkdir()
    second.mkdir()
    (second / "b.j2").write_text("B")
    (first / "a.j2").write_text("A")
    env = build_environment(workspace_root=tmp_path, macro_dirs=["macros1", "macros2"])
    assert env.from_string('{% include "workspace/a.j2" %}').render() == "A"
    assert env.from_string('{% include "workspace/b.j2" %}').render() == "B"


def test_workspace_macro_root_must_be_subdirectory(tmp_path: Path):
    # "." resolves to workspace root itself; reject to avoid exposing all files.
    env = build_environment(workspace_root=tmp_path, macro_dirs=["."])
    with pytest.raises(
        CrossgrainError, match="workspace subdirectory|inside the workspace"
    ):
        env.from_string('{% import "workspace/x.j2" as x %}').render()
