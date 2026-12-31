"""Prove policy rules detect regressions in isolated copies, not just a green tree."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pixi.toml").is_file())
REQUIRED = (
    "crossgrain.toml",
    "pixi.toml",
    "pixi.lock",
    "crossgrain/src/crossgrain/cli/repository.py",
    "crossgrain/src/crossgrain/repository/__init__.py",
    "codecov.yml",
    "backlog/config.yml",
    "tox.ini",
    "renovate.json",
    ".gitignore",
    ".alint.yml",
    ".devcontainer/devcontainer.json",
    ".devcontainer/Dockerfile",
    ".dockerignore",
    ".hadolint.yaml",
    ".alint/schemas/devcontainer.schema.json",
    ".alint/schemas/pixi-no-tasks.schema.json",
    ".alint/schemas/crossgrain-import-boundaries.schema.json",
    ".alint/schemas/crossgrain-ci-lint.schema.json",
    ".alint/schemas/crossgrain-secret-scans.schema.json",
    ".alint/schemas/backlog-config.schema.json",
    ".alint/schemas/tox-config.schema.json",
    ".alint/schemas/ci.schema.json",
    ".alint/schemas/release.schema.json",
    "crossgrain/src/crossgrain/repository/commands/release_ci.py",
    "crossgrain/src/crossgrain/repository/commands/validation.py",
    "crossgrain/src/crossgrain/repository/commands/linting.py",
    "crossgrain/src/crossgrain/repository/commands/isolation.py",
    "crossgrain/src/crossgrain/repository/_utils/lint.py",
    "crossgrain/tests/crossgrain/cli/test_repository.py",
    "crossgrain/tests/crossgrain/repository/_utils/test_lint.py",
    "crossgrain/tests/crossgrain/repository/commands/test_isolation.py",
    "crossgrain/tests/crossgrain/repository/commands/test_linting.py",
    "crossgrain/tests/crossgrain/repository/commands/test_release_ci.py",
    "crossgrain/tests/crossgrain/repository/commands/test_validation.py",
    ".alint/schemas/codecov.schema.json",
    ".alint/schemas/lychee-config.schema.json",
    ".alint/schemas/rude-config.schema.json",
    ".alint/schemas/rumdl-config.schema.json",
    ".alint/schemas/vale-config.schema.json",
    "skills-lock.json",
    ".agents/skills/bdd-scenarios/SKILL.md",
    ".agents/skills/tdd/SKILL.md",
    ".agents/skills/clean-code-principles/SKILL.md",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
    "crossgrain/crossgrain.toml",
    "crossgrain/pyproject.toml",
    "crossgrain/recipe.yml",
    "crossgrain/example/crossgrain.toml",
    "crossgrain/example/packages/core/crossgrain.toml",
    "crossgrain/example/packages/app/crossgrain.toml",
    "crossgrain/example/.crossgrain/workflows/release.yml",
    "crossgrain/example/tests/test_workflow.py",
    "crossgrain/example/tests/test_execution.py",
    "crossgrain/example/tests/conftest.py",
    "crossgrain/example/benchmarks/test_bench_example.py",
    "lychee.toml",
    "rude.toml",
    ".rumdl.toml",
    ".vale.ini",
    "crossgrain/README.md",
    "crossgrain/AGENTS.md",
    "crossgrain/tests/README.md",
    "crossgrain/src/crossgrain/__init__.py",
    "crossgrain/features/dogfood.feature",
    "docs/crossgrain.toml",
    "package.json",
    "bun.lock",
    "docs/package.json",
)


def run_alint(root):
    return subprocess.run(
        ["alint", "check"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


@pytest.fixture
def policy_tree(tmp_path):
    for name in REQUIRED:
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    result = run_alint(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    return tmp_path


@pytest.mark.parametrize(
    "addition",
    [
        '\n[tasks]\nhello = "echo no"\n',
        '\n[feature.sneaky.tasks]\nhello = "echo no"\n',
        '\n[target.linux-64.tasks]\nhello = "echo no"\n',
        '\n[feature.sneaky.target.linux-64.tasks]\nhello = "echo no"\n',
    ],
)
def test_pixi_tasks_are_rejected(policy_tree, addition):
    p = policy_tree / "pixi.toml"
    p.write_text(p.read_text() + addition)
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-pixi-tasks" in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    ("path", "before", "after", "rule"),
    [
        (
            ".github/workflows/ci.yml",
            "pixi run --locked crossgrain workflow run continuous-integration",
            "pixi run test",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/ci.yml",
            "pixi run --locked crossgrain workflow run continuous-integration",
            "pixi run lint",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/ci.yml",
            "files: coverage/python.xml",
            "files: missing.xml",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/ci.yml",
            "flags: python",
            "flags: other",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/ci.yml",
            "fail_ci_if_error: true",
            "fail_ci_if_error: false",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/ci.yml",
            "pixi run --locked crossgrain workflow run continuous-integration",
            "echo bypass",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/ci.yml",
            "fetch-depth: 0",
            "fetch-depth: 1",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/release.yml",
            "pixi run --locked -e release crossgrain workflow run release-build",
            "echo bypass",
            "release-uses-crossgrain",
        ),
    ],
)
def test_automation_must_call_crossgrain(policy_tree, path, before, after, rule):
    p = policy_tree / path
    assert before in p.read_text()
    p.write_text(p.read_text().replace(before, after))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and rule in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("require_ci_to_pass: true", "require_ci_to_pass: false"),
        ("target: 90%", "target: 80%"),
        ('"docs/**"', '"documentation/**"'),
    ],
)
def test_codecov_schema_rejects_policy_drift(policy_tree, before, after):
    path = policy_tree / "codecov.yml"
    contents = path.read_text()
    assert before in contents
    path.write_text(contents.replace(before, after, 1))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "codecov-config-schema" in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    ("path", "before", "after", "rule"),
    [
        (
            "lychee.toml",
            'include_fragments = "anchor-only"',
            'include_fragments = "all"',
            "lychee-config-schema",
        ),
        (
            "rude.toml",
            'select = ["F", "CC0", "CC1", "CC2", "CC3", "CC4", "CC5", "CC6", "CC9"]',
            'select = ["E"]',
            "rude-config-schema",
        ),
        (
            ".rumdl.toml",
            'flavor = "mdx"',
            'flavor = "markdown"',
            "rumdl-config-schema",
        ),
        (
            ".vale.ini",
            "MinAlertLevel = warning",
            "MinAlertLevel = suggestion",
            "vale-config-schema",
        ),
        (
            ".devcontainer/devcontainer.json",
            '"remoteUser": "vscode"',
            '"remoteUser": 3',
            "devcontainer-json-schema",
        ),
    ],
)
def test_tool_config_schemas_reject_policy_drift(
    policy_tree, path, before, after, rule
):
    config = policy_tree / path
    contents = config.read_text()
    assert before in contents
    config.write_text(contents.replace(before, after, 1))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and rule in result.stdout, (
        result.stdout + result.stderr
    )


def test_rude_schema_accepts_documented_rule_overrides(policy_tree):
    path = policy_tree / "rude.toml"
    path.write_text(
        path.read_text()
        + """
[tool.rude.rules.CC001]
max_lines = 500
exclude_tests = true
exclude_paths = ["generated/**"]

[tool.rude.rules.CC101]
max_lines = 40

[tool.rude.rules.CC403]
min_occurrences = 3

[tool.rude.rules.CC903]
keywords = ["TODO", "FIXME"]
reference_date = "2026-12-08"
"""
    )
    result = run_alint(policy_tree)
    assert result.returncode == 0, result.stdout + result.stderr


def test_rude_schema_rejects_unknown_rule_options(policy_tree):
    path = policy_tree / "rude.toml"
    path.write_text(
        path.read_text()
        + """
[tool.rude.rules.CC101]
max_line_count = 40
"""
    )
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "rude-config-schema" in result.stdout, (
        result.stdout + result.stderr
    )


def test_required_feature_is_enforced(policy_tree):
    (policy_tree / "crossgrain/features/dogfood.feature").unlink()
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0 and "require-crossgrain-dogfood-feature" in result.stdout
    ), result.stdout + result.stderr


def test_fixture_directory_is_rejected(policy_tree):
    p = policy_tree / "crossgrain/fixtures"
    p.mkdir()
    (p / "data.txt").write_text("not allowed")
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-crossgrain-fixtures" in result.stdout, (
        result.stdout + result.stderr
    )


def test_root_tools_directory_is_rejected(policy_tree):
    (policy_tree / "tools").mkdir()
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-root-tools-directory" in result.stdout, (
        result.stdout + result.stderr
    )


def test_nested_crossgrain_package_is_rejected(policy_tree):
    (policy_tree / "packages/crossgrain").mkdir(parents=True)
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-nested-crossgrain-package" in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    ("path", "rule"),
    [
        ("renovate.json", "require-renovate-config"),
        (
            "crossgrain/src/crossgrain/repository/commands/validation.py",
            "require-json-schema-check-command",
        ),
        (
            "crossgrain/src/crossgrain/repository/commands/linting.py",
            "require-jinja-lint-command",
        ),
        ("backlog/config.yml", "require-backlog-config"),
        (".alint/schemas/backlog-config.schema.json", "require-backlog-config-schema"),
        ("tox.ini", "require-tox-config"),
        (".alint/schemas/tox-config.schema.json", "require-tox-config-schema"),
        (
            "crossgrain/src/crossgrain/repository/commands/validation.py",
            "require-tox-config-command",
        ),
        ("package.json", "require-bun-workspace-manifest"),
        ("bun.lock", "require-bun-workspace-lock"),
        (".alint/schemas/codecov.schema.json", "require-codecov-schema"),
        (".alint/schemas/lychee-config.schema.json", "require-lychee-config-schema"),
        (".alint/schemas/rude-config.schema.json", "require-rude-config-schema"),
        (".alint/schemas/rumdl-config.schema.json", "require-rumdl-config-schema"),
        (".alint/schemas/vale-config.schema.json", "require-vale-config-schema"),
        ("crossgrain/pyproject.toml", "require-crossgrain-pyproject"),
        ("crossgrain/recipe.yml", "require-crossgrain-recipe"),
        ("crossgrain/example/crossgrain.toml", "require-example-workspace-manifest"),
        (
            "crossgrain/example/.crossgrain/workflows/release.yml",
            "require-example-release-workflow",
        ),
        (
            "crossgrain/example/packages/core/crossgrain.toml",
            "require-example-core-manifest",
        ),
        (
            "crossgrain/example/packages/app/crossgrain.toml",
            "require-example-app-manifest",
        ),
        ("crossgrain/example/tests/test_workflow.py", "require-example-tests"),
        (
            "crossgrain/example/benchmarks/test_bench_example.py",
            "require-example-benchmark",
        ),
        ("skills-lock.json", "require-agent-skills-lock"),
        (".agents/skills/bdd-scenarios", "require-agent-skills"),
        (".agents/skills/tdd", "require-agent-skills"),
        (".agents/skills/clean-code-principles", "require-agent-skills"),
    ],
)
def test_policy_assets_are_required(policy_tree, path, rule):
    target = policy_tree / path
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()
    result = run_alint(policy_tree)
    assert result.returncode != 0 and rule in result.stdout, (
        result.stdout + result.stderr
    )


def test_crossgrain_owns_git_hooks_and_ci_lint():
    assert not (ROOT / "lefthook.yml").exists()
    manifest = (ROOT / "crossgrain.toml").read_text(encoding="utf-8")
    assert "[tasks.lint-changed]" in manifest
    assert 'command = "crossgrain lint-changed"' in manifest
    assert "[tasks.lint-staged]" in manifest
    assert "[tasks.secrets-staged]" in manifest
    assert "[tasks.lint-commit-message]" in manifest
    assert 'command = "crossgrain commit-message"' in manifest
    assert 'event = "git-hook.pre-commit"' in manifest
    assert 'event = "git-hook.commit-msg"' in manifest


def test_repository_wide_merge_conflict_detection(policy_tree):
    p = policy_tree / "crossgrain/features/dogfood.feature"
    p.write_text(
        p.read_text() + "\n<<<<<<< HEAD\nleft\n=======\nright\n>>>>>>> branch\n"
    )
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-merge-conflicts" in result.stdout, (
        result.stdout + result.stderr
    )


def test_each_project_requires_source_tests_features_and_manifest(policy_tree):
    project = policy_tree / "crossgrain"
    tests = project / "tests"
    backup = project / "tests.backup"
    tests.rename(backup)
    result = run_alint(policy_tree)
    assert result.returncode != 0 and (
        "project-source-and-tests-layout" in result.stdout
        or "python-source-has-mirrored-test" in result.stdout
    ), result.stdout + result.stderr
    backup.rename(tests)
    result = run_alint(policy_tree)
    assert result.returncode == 0, result.stdout + result.stderr


def test_python_mirrored_partners_are_per_path_and_ignore_dunders(policy_tree):
    project = policy_tree / "."
    for name in (
        "crossgrain/src/pkg/a.py",
        "crossgrain/src/other/a.py",
        "crossgrain/src/pkg/__init__.py",
        "crossgrain/src/pkg/__helper.py",
    ):
        p = project / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# source\n")
    first = project / "crossgrain/tests/pkg/test_a.py"
    first.parent.mkdir(parents=True, exist_ok=True)
    first.write_text("def test_a(): assert True\n")
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "python-source-has-mirrored-test" in result.stdout
    assert "crossgrain/tests/other/test_a.py" in result.stdout
    assert "crossgrain/tests/pkg/test___helper.py" in result.stdout
    assert "test___init__.py" not in result.stdout
    for name in (
        "crossgrain/tests/other/test_a.py",
        "crossgrain/tests/pkg/test___helper.py",
    ):
        p = project / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("def test_partner(): assert True\n")
    result = run_alint(policy_tree)
    assert result.returncode == 0, result.stdout + result.stderr


def test_release_schema_rejects_extra_inline_script_in_any_job(policy_tree):
    p = policy_tree / ".github/workflows/release.yml"
    p.write_text(
        p.read_text()
        + "\n  extra:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo unsafe\n"
    )
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "release-uses-crossgrain" in result.stdout, (
        result.stdout + result.stderr
    )


def test_release_schema_rejects_inline_steps_even_alongside_required_tasks(policy_tree):
    p = policy_tree / ".github/workflows/release.yml"
    text = p.read_text()
    marker = "      - name: Publish distributions using PyPI Trusted Publishing"
    assert marker in text
    p.write_text(text.replace(marker, "      - run: echo bypass\n" + marker))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "release-uses-crossgrain" in result.stdout, (
        result.stdout + result.stderr
    )


def test_crossgrain_repository_cli_is_required(policy_tree):
    path = policy_tree / "crossgrain/src/crossgrain/cli/repository.py"
    path.unlink()
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0 and "require-release-notes-command" in result.stdout
    ), result.stdout + result.stderr


def test_agent_skills_stay_out_of_repository_markdown_lint(policy_tree):
    path = policy_tree / "crossgrain/src/crossgrain/repository/_utils/lint.py"
    path.write_text(path.read_text() + "\n# include .agents markdown\n")
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0
        and "keep-agent-skills-out-of-repo-markdown-lint" in result.stdout
    ), result.stdout + result.stderr


def test_lefthook_configuration_is_forbidden(policy_tree):
    (policy_tree / "lefthook.yml").write_text("ci: {}\n")
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-lefthook-config" in result.stdout


def test_github_scripts_must_be_in_root_scripts(policy_tree):
    legacy = policy_tree / ".github/scripts"
    legacy.mkdir()
    (legacy / "helper.py").write_text("pass\n")
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-github-scripts-directory" in result.stdout, (
        result.stdout + result.stderr
    )


def test_features_must_be_outside_tests(policy_tree):
    legacy = policy_tree / "crossgrain/tests/features"
    legacy.mkdir(parents=True)
    (legacy / "old.feature").write_text("Feature: old\n")
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "features-not-under-tests" in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    "script_directory",
    [
        "crossgrain/example/scripts",
        "crossgrain/example/packages/core/scripts",
        "crossgrain/example/packages/app/scripts",
    ],
)
def test_example_commands_must_not_move_into_standalone_scripts(
    policy_tree, script_directory
):
    (policy_tree / script_directory).mkdir(parents=True)
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0 and "no-example-standalone-scripts" in result.stdout
    ), result.stdout + result.stderr


def test_example_uses_toml_tasks_and_a_release_workflow(policy_tree):
    import tomllib

    example = policy_tree / "crossgrain/example"
    manifest = tomllib.loads((example / "crossgrain.toml").read_text())
    project_manifest = tomllib.loads(
        (policy_tree / "crossgrain/crossgrain.toml").read_text()
    )
    workflow = (example / ".crossgrain/workflows/release.yml").read_text()

    assert manifest["tasks"]["release"]["command"] == "crossgrain workflow run release"
    assert manifest["tasks"]["release"]["cache"] is False
    assert project_manifest["tasks"]["test-example"]["command"].endswith(
        "example/tests"
    )
    assert project_manifest["tasks"]["bench-example"]["command"].endswith(
        "example/benchmarks --benchmark-only -q"
    )
    assert "test-example" in project_manifest["tasks"]["test"]["depends"]
    assert "- task: core:test" in workflow
    assert "- task: app:test" in workflow
    executable_python = [
        path
        for path in example.rglob("*.py")
        if not path.is_relative_to(example / "tests")
        and not path.is_relative_to(example / "benchmarks")
    ]
    assert not executable_python


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('command = "lint-imports pyproject.toml"', 'command = "echo bypass"'),
        (
            'command = "lint-imports pyproject.toml"\ninputs = ["src/**/*.py", "pyproject.toml"]\ncache = false',
            'command = "lint-imports pyproject.toml"\ninputs = ["src/**/*.py", "pyproject.toml"]\ncache = true',
        ),
        (
            '[tasks.test]\ncommand = "python -m pytest -q -c pyproject.toml tests --cov=src/crossgrain --cov-config=pyproject.toml --cov-report=term --cov-report=xml:coverage/python.xml"\ndepends = ["check-boundaries", "test-example"]',
            '[tasks.test]\ncommand = "python -m pytest -q"\ndepends = []',
        ),
        (
            """[tasks.test-fast]
command = "python -m pytest -q -m 'not slow'"
depends = ["check-boundaries", "test-example"]""",
            """[tasks.test-fast]
command = "python -m pytest -q -m 'not slow'"
depends = []""",
        ),
    ],
)
def test_import_boundary_gate_cannot_be_removed_from_test_tasks(policy_tree, old, new):
    manifest = policy_tree / "crossgrain/crossgrain.toml"
    content = manifest.read_text()
    assert old in content
    manifest.write_text(content.replace(old, new, 1))
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0
        and "crossgrain-import-boundaries-enforced" in result.stdout
    ), result.stdout + result.stderr


@pytest.mark.parametrize(
    "fragment", ["--pre-commit --staged", "--log-opts=--all", "--redact"]
)
def test_secret_scan_configuration_is_enforced(policy_tree, fragment):
    manifest = policy_tree / "crossgrain.toml"
    content = manifest.read_text()
    assert fragment in content
    manifest.write_text(content.replace(fragment, "", 1))
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0 and "crossgrain-secret-scans-enforced" in result.stdout
    ), result.stdout + result.stderr


@pytest.mark.parametrize(
    "fragment",
    [
        "--cov=src/crossgrain",
        "--cov-report=xml:coverage/python.xml",
        'path = "coverage/python.xml"',
    ],
)
def test_python_coverage_report_cannot_be_removed(policy_tree, fragment):
    manifest = policy_tree / "crossgrain/crossgrain.toml"
    content = manifest.read_text()
    assert fragment in content
    manifest.write_text(content.replace(fragment, "", 1))
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0
        and "crossgrain-import-boundaries-enforced" in result.stdout
    ), result.stdout + result.stderr


def test_ci_lint_task_cannot_be_bypassed(policy_tree):
    fragment = "crossgrain lint-changed"
    manifest = policy_tree / "crossgrain.toml"
    content = manifest.read_text()
    assert fragment in content
    manifest.write_text(content.replace(fragment, "echo bypass", 1))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "crossgrain-ci-lint-enforced" in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    ("task", "removed"),
    [
        ("check", name)
        for name in (
            "pixi-lock-check",
            "pyproject-check",
            "lint-repo",
            "gherkin-lint",
            "jinja-lint",
            "backlog-config-check",
            "isolock-config-check",
            "tox-config-check",
            "docs:typecheck",
            "docs:css-test",
        )
    ]
    + [("repo-check", name) for name in ("repo-policy-test", "json-schema-check")],
)
def test_policy_test_wiring_cannot_be_bypassed(policy_tree, task, removed):
    manifest = policy_tree / "crossgrain.toml"
    text = manifest.read_text()
    section = f"[tasks.{task}]"
    start = text.index(section)
    end = text.find("\n[", start + len(section))
    if end < 0:
        end = len(text)
    body = text[start:end]
    match = re.search(r"^depends = \[([^]]*)\]$", body, re.MULTILINE)
    assert match and f'"{removed}"' in match.group(1)
    updated = match.group(1).replace(f'"{removed}", ', "", 1)
    if updated == match.group(1):
        updated = match.group(1).replace(f', "{removed}"', "", 1)
    body = body[: match.start(1)] + updated + body[match.end(1) :]
    manifest.write_text(text[:start] + body + text[end:])
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "crossgrain-ci-lint-enforced" in result.stdout


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            "python -m pytest -q -c crossgrain/pyproject.toml .alint/tests",
            "echo bypass policy tests",
        ),
        (
            "python -m pytest -q -m 'not slow' -c crossgrain/pyproject.toml .alint/tests",
            "echo bypass fast policy tests",
        ),
    ],
)
def test_policy_test_commands_cannot_be_bypassed(policy_tree, before, after):
    manifest = policy_tree / "crossgrain.toml"
    text = manifest.read_text()
    assert before in text
    manifest.write_text(text.replace(before, after, 1))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "crossgrain-ci-lint-enforced" in result.stdout


def test_fast_policy_task_excludes_only_slow_tests(tmp_path):
    import shlex
    import sys
    import tomllib

    manifest = tomllib.loads((ROOT / "crossgrain.toml").read_text())
    task = manifest["tasks"]["repo-policy-test-fast"]
    assert task["cache"] is False and "non-slow" in task["tags"]
    tests = tmp_path / ".alint/tests"
    tests.mkdir(parents=True)
    (tests / "test_samples.py").write_text(
        "import pytest\ndef test_fast(): pass\n@pytest.mark.slow\ndef test_slow(): assert False\n"
    )
    project = tmp_path / "."
    (project / "crossgrain").mkdir()
    shutil.copyfile(
        ROOT / "crossgrain/pyproject.toml", project / "crossgrain/pyproject.toml"
    )
    command = shlex.split(task["command"])
    command[0] = sys.executable
    result = subprocess.run(
        command,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout and "1 deselected" in result.stdout


@pytest.mark.parametrize(
    ("filename", "rule"),
    [
        ("lychee.toml", "require-lychee-config"),
        ("rude.toml", "require-rude-config"),
        (".rumdl.toml", "require-rumdl-config"),
        (".vale.ini", "require-vale-config"),
    ],
)
def test_tool_config_files_are_required(policy_tree, filename, rule):
    (policy_tree / filename).unlink()
    result = run_alint(policy_tree)
    assert result.returncode != 0 and rule in result.stdout, (
        result.stdout + result.stderr
    )
