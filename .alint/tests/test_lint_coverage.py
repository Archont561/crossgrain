"""Protect the maintained documentation paths included in full-repository lint."""

from pathlib import Path

from crossgrain.repository._utils.lint import markdown_files

ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "crossgrain.toml").is_file()
    and (path / "crossgrain/src/crossgrain/repository/commands/linting.py").is_file()
)


def test_vale_maintainer_readmes_are_in_the_repository_markdown_lint_set():
    paths = set(markdown_files(ROOT))
    assert ".vale/README.md" in paths
    assert ".vale/styles/write-good/README.md" in paths
    assert not any(path.startswith(".agents/") for path in paths)
