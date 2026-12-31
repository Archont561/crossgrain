"""Pure changed-file selection and documentation classification tests."""

from pathlib import Path

from crossgrain.repository._utils.changes import changed_paths, is_docs_only


def test_documentation_only_classification_requires_mdx_paths():
    assert is_docs_only(["docs/a.mdx", "docs/nested/b.mdx"])
    assert not is_docs_only(["docs/a.mdx", "README.md"])
    assert not is_docs_only(["docs/a.md"])
    assert not is_docs_only(None)


def test_changed_paths_fail_closed_for_untrusted_event_data(tmp_path):
    assert changed_paths(tmp_path, "workflow_dispatch", {}) is None
    assert changed_paths(tmp_path, "push", {"before": "not-a-sha"}) is None
    assert changed_paths(tmp_path, "push", {"before": "0" * 40}) is None
    assert (
        changed_paths(tmp_path, "push", {"before": "a" * 40, "deleted": True}) is None
    )
    assert changed_paths(tmp_path, "pull_request", {"pull_request": {}}) is None


def test_changed_paths_reports_git_diff_names_without_renames(init_git_repo, tmp_path):
    repo = init_git_repo(tmp_path, empty_commit="baseline")
    base = (
        __import__("subprocess")
        .run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        .stdout.strip()
    )
    (repo / "new file.mdx").write_text("# New\n", encoding="utf-8")
    __import__("subprocess").run(["git", "-C", str(repo), "add", "-A"], check=True)
    __import__("subprocess").run(
        ["git", "-C", str(repo), "commit", "-qm", "docs: add file"], check=True
    )
    assert changed_paths(repo, "push", {"before": base}) == ["new file.mdx"]
