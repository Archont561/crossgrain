"""Exercise the actual staged-content lint gate in isolated Git repositories."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "tools/src/crossgrain_tools/commands/staged.py").is_file()
)


def git(root, *args):
    return subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def lint(root):
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONPATH": os.pathsep.join(
            [str(ROOT), str(ROOT / "tools/src"), os.environ.get("PYTHONPATH", "")]
        ),
    }
    return subprocess.run(
        [sys.executable, "-m", "tools", "lint-staged"],
        check=False,
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "core.autocrlf", "false")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.com")
    for name in ("rude.toml", ".rumdl.toml", ".vale.ini", "lychee.toml"):
        shutil.copy(ROOT / name, tmp_path / name)
    shutil.copytree(ROOT / ".vale", tmp_path / ".vale")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "initial")
    return tmp_path


def test_python_checks_staged_content_not_working_tree(repo):
    file = repo / "space name.py"
    file.write_text("value = 1\n", newline="\n")
    git(repo, "add", file.name)
    file.write_text("value=undefined_name\n", newline="\n")
    result = lint(repo)
    assert result.returncode == 0, result.stdout + result.stderr
    git(repo, "add", file.name)
    file.write_text("value = 1\n", newline="\n")
    result = lint(repo)
    assert result.returncode == 1
    assert "F821" in result.stdout
    assert "ruff format --check" in result.stdout


def test_workflow_and_markdown_failures_are_gated(repo):
    workflow = repo / ".github/workflows/invalid.yaml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(
        "name: Broken\non: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ${{ unknown.property }}\n",
        newline="\n",
    )
    (repo / "bad.md").write_text(
        "# Bad\n\nThis is a splling mistake.\n\n##Missing space\n", newline="\n"
    )
    git(repo, "add", "-A")
    result = lint(repo)
    assert result.returncode == 1
    assert "+ actionlint" in result.stdout
    assert "+ rumdl" in result.stdout
    assert "+ vale" in result.stdout
    assert "MD" in result.stdout
    assert "Spelling" in result.stdout
    assert "unknown" in result.stdout + result.stderr


def test_deletions_are_not_sent_to_linters(repo):
    file = repo / "gone.py"
    file.write_text("value = 1\n", newline="\n")
    git(repo, "add", file.name)
    git(repo, "commit", "-qm", "add python")
    git(repo, "rm", file.name)
    result = lint(repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "+ rude" not in result.stdout


@pytest.mark.parametrize(
    ("name", "shebang"),
    [
        ("space script.sh", "#!/bin/sh"),
        ("script.bash", "#!/bin/bash"),
        ("executable", "#!/usr/bin/env bash"),
    ],
)
def test_shellcheck_uses_staged_content(repo, name, shebang):
    script = repo / name
    script.write_text(f"{shebang}\nprintf '%s\\n' \"$1\"\n", newline="\n")
    git(repo, "add", name)
    script.write_text(f"{shebang}\nprintf '%s\\n' $1\n", newline="\n")
    valid = lint(repo)
    assert valid.returncode == 0, valid.stdout + valid.stderr
    assert "+ shellcheck" in valid.stdout
    git(repo, "add", name)
    script.write_text(f"{shebang}\nprintf '%s\\n' \"$1\"\n", newline="\n")
    invalid = lint(repo)
    assert invalid.returncode != 0
    assert "SC2086" in invalid.stdout + invalid.stderr


def test_staged_shell_symlink_is_rejected(repo):
    if sys.platform == "win32":
        pytest.skip("symlink creation is not universally permitted on Windows")
    (repo / "safe.sh").write_text("#!/bin/sh\necho safe\n", newline="\n")
    (repo / "unsafe.sh").symlink_to("safe.sh")
    git(repo, "add", "-A")
    result = lint(repo)
    assert result.returncode != 0 and "symlink" in result.stderr


def test_staged_docs_report_style_warnings_and_gate_style_errors(repo):
    document = repo / "docs/example.md"
    document.parent.mkdir()
    document.write_text("# Example\n\nThis is clearly useful.\n", newline="\n")
    git(repo, "add", "docs/example.md")
    advisory = lint(repo)
    assert advisory.returncode == 0, advisory.stdout + advisory.stderr
    assert "write-good.Weasel" in advisory.stdout
    document.write_text("# Example\n\nFirstly, open the page.\n", newline="\n")
    git(repo, "add", "docs/example.md")
    error = lint(repo)
    assert error.returncode != 0
    assert "Microsoft.Ordinal" in error.stdout


def test_local_links_are_checked_against_index_and_remote_is_offline(repo):
    document = repo / "guide with spaces.md"
    target = repo / "target.md"
    target.write_text("# Target\n\n## Details\n", newline="\n")
    document.write_text(
        "# Guide\n\n[Local](target.md#details) and [remote](https://nonexistent.invalid/path).\n",
        newline="\n",
    )
    git(repo, "add", document.name, target.name)
    target.unlink()  # The staged target still exists.
    passing = lint(repo)
    assert passing.returncode == 0, passing.stdout + passing.stderr
    assert "+ lychee" in passing.stdout and "--offline" in passing.stdout
    document.write_text("# Guide\n\n[Missing](absent.md).\n", newline="\n")
    git(repo, "add", document.name)
    document.write_text("# Guide\n\n[Local](target.md#details).\n", newline="\n")
    failing = lint(repo)
    assert failing.returncode != 0
    assert "absent.md" in failing.stdout + failing.stderr


def test_mdx_links_and_fragments_checked(repo):
    document = repo / "docs/content/docs/guide.mdx"
    document.parent.mkdir(parents=True)
    (document.parent / "target.mdx").write_text("# Target\n\n## Found\n", newline="\n")
    document.write_text("# Guide\n\n[Target](/docs/target#missing).\n", newline="\n")
    git(repo, "add", "docs")
    failed = lint(repo)
    assert failed.returncode != 0
    assert "missing" in failed.stdout + failed.stderr
    document.write_text("# Guide\n\n[Target](/docs/target#found).\n", newline="\n")
    git(repo, "add", "docs")
    valid = lint(repo)
    assert valid.returncode == 0, valid.stdout + valid.stderr


def test_deleted_target_is_checked_against_unchanged_index_documents(repo):
    docs = repo / "docs/content/docs"
    docs.mkdir(parents=True)
    source = docs / "guide with spaces.mdx"
    target = docs / "target page.md"
    source.write_text("# Guide\n\n[Target](target%20page.md).\n", newline="\n")
    target.write_text("# Target\n", newline="\n")
    git(repo, "add", "docs")
    git(repo, "commit", "-qm", "add linked docs")
    git(repo, "rm", "docs/content/docs/target page.md")

    result = lint(repo)
    assert result.returncode != 0, result.stdout + result.stderr
    assert "target%20page.md" in result.stdout + result.stderr
    assert "--offline" in result.stdout


def test_renamed_target_is_checked_against_unchanged_index_documents(repo):
    docs = repo / "docs/content/docs"
    docs.mkdir(parents=True)
    (docs / "guide.md").write_text("# Guide\n\n[Target](old-name.md).\n", newline="\n")
    (docs / "old-name.md").write_text("# Target\n", newline="\n")
    git(repo, "add", "docs")
    git(repo, "commit", "-qm", "add linked docs")
    git(repo, "mv", "docs/content/docs/old-name.md", "docs/content/docs/new-name.md")

    result = lint(repo)
    assert result.returncode != 0, result.stdout + result.stderr
    assert "old-name.md" in result.stdout + result.stderr


def test_deleted_target_scan_rejects_indexed_markdown_symlinks(repo):
    if sys.platform == "win32":
        pytest.skip("symlink creation is not universally permitted on Windows")
    docs = repo / "docs/content/docs"
    docs.mkdir(parents=True)
    (docs / "guide.md").write_text("# Guide\n", newline="\n")
    (docs / "target.md").write_text("# Target\n", newline="\n")
    git(repo, "add", "docs")
    git(repo, "commit", "-qm", "add linked docs")
    (docs / "linked.mdx").symlink_to("guide.md")
    git(repo, "add", "docs/content/docs/linked.mdx")
    git(repo, "rm", "docs/content/docs/target.md")

    result = lint(repo)
    assert result.returncode == 2
    assert "symlink" in result.stderr
