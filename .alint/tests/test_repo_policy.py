"""Prove policy rules detect regressions in isolated copies, not just a green tree."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain" / "crossgrain.toml").is_file()
)
REQUIRED = (
    "crossgrain.toml",
    "pixi.toml",
    "pixi.lock",
    "tools/src/crossgrain_tools/app.py",
    "tools/pyproject.toml",
    "tools/__main__.py",
    "tools/src/tools/__init__.py",
    "tools/src/tools/__main__.py",
    "tools/src/crossgrain_tools/__init__.py",
    "README.md",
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
    "tools/src/crossgrain_tools/commands/release_ci.py",
    "tools/src/crossgrain_tools/commands/validation.py",
    "tools/src/crossgrain_tools/commands/linting.py",
    "tools/src/crossgrain_tools/commands/isolation.py",
    "tools/src/crossgrain_tools/_utils/lint.py",
    ".alint/schemas/lefthook.schema.json",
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
    "lefthook.yml",
    "crossgrain/scripts/build.py",
    "crossgrain/crossgrain.toml",
    "crossgrain/pyproject.toml",
    "crossgrain/recipe.yaml",
    "crossgrain/.importlinter",
    "lychee.toml",
    "rude.toml",
    ".rumdl.toml",
    ".vale.ini",
    "crossgrain/README.md",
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
            "pixi run --locked crossgrain check",
            "pixi run test",
            "ci-uses-crossgrain",
        ),
        (
            ".github/workflows/ci.yml",
            "pixi run --locked crossgrain run ci-lint",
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
            "pixi run --locked crossgrain run secrets-history",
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
            "lefthook.yml",
            "pixi run --locked crossgrain run secrets-staged",
            "echo bypass",
            "hooks-use-crossgrain",
        ),
        (
            "lefthook.yml",
            "pixi run --locked crossgrain run lint-changed",
            "echo bypass",
            "hooks-use-crossgrain",
        ),
        (
            "lefthook.yml",
            "pixi run --locked crossgrain run lint-staged",
            "pixi run lint",
            "hooks-use-crossgrain",
        ),
        (
            ".github/workflows/release.yml",
            "pixi run --locked -e release crossgrain run release-ci-verify",
            "echo bypass",
            "release-uses-crossgrain",
        ),
        (
            "lefthook.yml",
            "pixi run --locked crossgrain run ':test-fast' --tag non-slow",
            "pixi run test",
            "hooks-use-crossgrain",
        ),
        (
            "lefthook.yml",
            "pixi run --locked crossgrain run repo-policy-test-fast",
            "echo bypass",
            "hooks-use-crossgrain",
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
        ("crossgrain/src/", "crossgrain/tests/"),
        ("tools/src/", "tools/tests/"),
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


def test_root_scripts_directory_is_rejected(policy_tree):
    (policy_tree / "scripts").mkdir()
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-root-scripts-directory" in result.stdout, (
        result.stdout + result.stderr
    )


def test_tools_scripts_directory_is_rejected(policy_tree):
    scripts = policy_tree / "tools/scripts"
    scripts.mkdir()
    (scripts / "standalone.py").write_text("pass\\n")
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "no-tools-scripts-directory" in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    ("path", "rule"),
    [
        ("renovate.json", "require-renovate-config"),
        (
            "tools/src/crossgrain_tools/commands/validation.py",
            "require-json-schema-check-command",
        ),
        ("tools/src/crossgrain_tools/app.py", "require-pixi-lock-check-command"),
        (
            "tools/src/crossgrain_tools/commands/linting.py",
            "require-jinja-lint-command",
        ),
        ("backlog/config.yml", "require-backlog-config"),
        (".alint/schemas/backlog-config.schema.json", "require-backlog-config-schema"),
        ("tox.ini", "require-tox-config"),
        (".alint/schemas/tox-config.schema.json", "require-tox-config-schema"),
        (
            "tools/src/crossgrain_tools/commands/validation.py",
            "require-tox-config-command",
        ),
        ("package.json", "require-bun-workspace-manifest"),
        ("bun.lock", "require-bun-workspace-lock"),
        (".alint/schemas/codecov.schema.json", "require-codecov-schema"),
        (".alint/schemas/lychee-config.schema.json", "require-lychee-config-schema"),
        (".alint/schemas/rude-config.schema.json", "require-rude-config-schema"),
        (".alint/schemas/rumdl-config.schema.json", "require-rumdl-config-schema"),
        (".alint/schemas/vale-config.schema.json", "require-vale-config-schema"),
        ("tools/__main__.py", "require-tools-module-entrypoint"),
        ("tools/src/tools/__main__.py", "require-installed-tools-module"),
        ("crossgrain/recipe.yaml", "require-crossgrain-recipe"),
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


def test_lefthook_runs_crossgrain_and_propagates_failure(tmp_path, monkeypatch):
    import os

    if os.name == "nt":
        pytest.skip("test uses a POSIX fake pixi executable")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=30)
    shutil.copyfile(ROOT / "lefthook.yml", tmp_path / "lefthook.yml")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "pixi"
    fake.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOOK_LOG"\nexit "${HOOK_EXIT:-0}"\n'
    )
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])
    log = tmp_path / "hook.log"
    monkeypatch.setenv("HOOK_LOG", str(log))
    install = subprocess.run(
        ["lefthook", "install"],
        check=False,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert install.returncode == 0, install.stdout + install.stderr
    subprocess.run(["git", "add", "lefthook.yml"], cwd=tmp_path, check=True, timeout=30)
    hook = tmp_path / ".git/hooks/pre-commit"
    ok = subprocess.run(
        [str(hook)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert set(log.read_text().splitlines()) == {
        "run --locked crossgrain run lint-staged",
        "run --locked crossgrain run secrets-staged",
    }
    subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "initial",
        ],
        cwd=tmp_path,
        check=True,
    )
    push = tmp_path / ".git/hooks/pre-push"
    pushed = subprocess.run(
        [str(push), "origin", "unused"],
        check=False,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert pushed.returncode == 0, pushed.stdout + pushed.stderr
    assert (
        "run --locked crossgrain run :test-fast --tag non-slow"
        in log.read_text().splitlines()
    )
    assert (
        "run --locked crossgrain run repo-policy-test-fast"
        in log.read_text().splitlines()
    )
    # A failure in the separate repository-policy command must block the push.
    fake.write_text(
        '#!/bin/sh\ncase "$*" in *repo-policy-test-fast*) exit 9;; esac\nexit 0\n'
    )
    policy_failed_push = subprocess.run(
        [str(push), "origin", "unused"],
        check=False,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert policy_failed_push.returncode != 0, (
        policy_failed_push.stdout + policy_failed_push.stderr
    )
    fake.write_text(
        '#!/bin/sh\nprintf "%s\n" "$*" >> "$HOOK_LOG"\nexit "${HOOK_EXIT:-0}"\n'
    )
    monkeypatch.setenv("HOOK_EXIT", "9")
    (tmp_path / "changed.md").write_text("# changed\n")
    subprocess.run(["git", "add", "changed.md"], cwd=tmp_path, check=True)
    failed = subprocess.run(
        [str(hook)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert failed.returncode != 0, failed.stdout + failed.stderr
    failed_push = subprocess.run(
        [str(push), "origin", "unused"],
        check=False,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert failed_push.returncode != 0, failed_push.stdout + failed_push.stderr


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
    assert (
        result.returncode != 0 and "project-source-and-tests-layout" in result.stdout
    ), result.stdout + result.stderr
    backup.rename(tests)
    result = run_alint(policy_tree)
    assert result.returncode == 0, result.stdout + result.stderr


def test_python_mirrored_partners_are_per_path_and_ignore_dunders(policy_tree):
    project = policy_tree / "crossgrain"
    for name in (
        "src/pkg/a.py",
        "src/other/a.py",
        "src/pkg/__init__.py",
        "src/pkg/__helper.py",
    ):
        p = project / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# source\n")
    first = project / "tests/pkg/test_a.py"
    first.parent.mkdir(parents=True, exist_ok=True)
    first.write_text("def test_a(): assert True\n")
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "python-source-has-mirrored-test" in result.stdout
    assert "tests/other/test_a.py" in result.stdout
    assert "tests/pkg/test___helper.py" in result.stdout
    assert "test___init__.py" not in result.stdout
    for name in ("tests/other/test_a.py", "tests/pkg/test___helper.py"):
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


def test_narthex_tools_app_is_required(policy_tree):
    path = policy_tree / "tools/src/crossgrain_tools/app.py"
    path.unlink()
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0
        and "require-narthex-tools-app-entrypoint" in result.stdout
    ), result.stdout + result.stderr


def test_agent_skills_stay_out_of_repository_markdown_lint(policy_tree):
    path = policy_tree / "tools/src/crossgrain_tools/_utils/lint.py"
    path.write_text(path.read_text() + "\n# include .agents markdown\n")
    result = run_alint(policy_tree)
    assert (
        result.returncode != 0
        and "keep-agent-skills-out-of-repo-markdown-lint" in result.stdout
    ), result.stdout + result.stderr


def test_commit_hook_must_pipe_the_git_managed_message_file(policy_tree):
    path = policy_tree / "lefthook.yml"
    contents = path.read_text()
    command = (
        'pixi run --locked crossgrain run lint-commit-message < '
        '"$(git rev-parse --git-path COMMIT_EDITMSG)"'
    )
    assert command in contents
    path.write_text(
        contents.replace(
            command, "pixi run --locked crossgrain run lint-commit-message"
        )
    )
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "hooks-use-crossgrain" in result.stdout, (
        result.stdout + result.stderr
    )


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
    assert (
        result.returncode != 0 and "project-source-and-tests-layout" in result.stdout
    ), result.stdout + result.stderr


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('command = "lint-imports .importlinter"', 'command = "echo bypass"'),
        (
            'command = "lint-imports .importlinter"\ninputs = ["src/**/*.py", ".importlinter", "pyproject.toml", "../pixi.lock"]\ncache = false',
            'command = "lint-imports .importlinter"\ninputs = ["src/**/*.py", ".importlinter", "pyproject.toml", "../pixi.lock"]\ncache = true',
        ),
        (
            '[tasks.test]\ncommand = "cd .. && python -m pytest -q -c crossgrain/pyproject.toml crossgrain/tests crossgrain/scripts/tests tools/tests --cov=crossgrain/src/crossgrain --cov=tools/src --cov-config=crossgrain/pyproject.toml --cov-report=term --cov-report=xml:coverage/python.xml"\ndepends = ["check-boundaries"]',
            '[tasks.test]\ncommand = "python -m pytest -q"\ndepends = []',
        ),
        (
            '[tasks.test-fast]\ndepends = ["check-boundaries"]',
            "[tasks.test-fast]\ndepends = []",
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
        "--cov=crossgrain/src/crossgrain",
        "--cov=tools/src",
        "tools/tests",
        "--cov-report=xml:coverage/python.xml",
        'path = "../coverage/python.xml"',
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


@pytest.mark.parametrize(
    "fragment", ["lefthook run ci --no-auto-install", "python -m tools lint-changed"]
)
def test_ci_lint_tasks_cannot_be_bypassed(policy_tree, fragment):
    manifest = policy_tree / "crossgrain.toml"
    content = manifest.read_text()
    assert fragment in content
    manifest.write_text(content.replace(fragment, "echo bypass", 1))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "crossgrain-ci-lint-enforced" in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "isolock-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-check", "pixi-lock-check", "pyproject-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
            'depends = ["repo-check", "pixi-lock-check", "lint-repo", "devcontainer-lint", "gherkin-lint", "jinja-lint", "backlog-config-check", "isolock-config-check", "tox-config-check", "docs:typecheck", "docs:css-test", "test"]',
        ),
        (
            'depends = ["repo-policy-test", "json-schema-check"]',
            'depends = ["json-schema-check"]',
        ),
        (
            'depends = ["repo-policy-test", "json-schema-check"]',
            'depends = ["repo-policy-test"]',
        ),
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
def test_policy_test_wiring_cannot_be_bypassed(policy_tree, before, after):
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
    project = tmp_path / "crossgrain"
    project.mkdir(parents=True)
    shutil.copyfile(ROOT / "crossgrain/pyproject.toml", project / "pyproject.toml")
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
        ("crossgrain/.importlinter", "require-importlinter-config"),
    ],
)
def test_tool_config_files_are_required(policy_tree, filename, rule):
    (policy_tree / filename).unlink()
    result = run_alint(policy_tree)
    assert result.returncode != 0 and rule in result.stdout, (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize("property_name", ["skip", "glob", "args"])
def test_required_hook_jobs_cannot_be_skipped(policy_tree, property_name):
    path = policy_tree / "lefthook.yml"
    text = path.read_text()
    line = "    - name: lint-staged\n"
    assert line in text
    value = "true" if property_name == "skip" else '"*"'
    path.write_text(text.replace(line, line + f"      {property_name}: {value}\n", 1))
    result = run_alint(policy_tree)
    assert result.returncode != 0 and "hooks-use-crossgrain" in result.stdout
