from pathlib import Path

import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.generation import (
    GenerationPlan,
    plan_file_write,
    read_text_file,
)
from crossgrain.services.project_mutation import FileEdit, MutationPlan


def test_read_text_file_reads_utf8_text(tmp_path):
    path = tmp_path / "note.txt"
    path.write_text("hello\n", encoding="utf-8", newline="\n")

    assert read_text_file(path) == "hello\n"


def test_read_text_file_raises_crossgrain_error_for_missing_file(tmp_path):
    with pytest.raises(CrossgrainError):
        read_text_file(tmp_path / "missing.txt")


def test_generation_plan_apply_requires_force():
    plan = GenerationPlan(
        mutation=MutationPlan(Path("."), (), "msg"),
        requires_force=("README.md",),
    )

    with pytest.raises(CrossgrainError, match="--force"):
        plan.apply()


def test_generation_plan_delegates_diff_and_message():
    plan = GenerationPlan(
        mutation=MutationPlan(Path("."), (), "Generate files"),
        requires_force=(),
    )

    assert plan.message == "Generate files"
    assert plan.diff() == "(no file changes)\n"


def test_plan_file_write_plans_new_changed_and_unchanged_files(tmp_path):
    root = tmp_path
    target = root / "out.txt"

    edit, forced, rel = plan_file_write(target, "hello\n", root=root, force=False)
    assert isinstance(edit, FileEdit)
    assert forced is None
    assert rel == "out.txt"

    target.write_text("hello\n", encoding="utf-8", newline="\n")
    edit, forced, rel = plan_file_write(target, "hello\n", root=root, force=False)
    assert edit is None
    assert forced == "out.txt"
    assert rel == "out.txt"

    edit, forced, rel = plan_file_write(target, "changed\n", root=root, force=False)
    assert isinstance(edit, FileEdit)
    assert forced == "out.txt"
    assert rel == "out.txt"

    edit, forced, rel = plan_file_write(target, "changed\n", root=root, force=True)
    assert isinstance(edit, FileEdit)
    assert forced is None


def test_plan_file_write_rejects_symlink_escape(tmp_path):
    root = tmp_path / "ws"
    outside = tmp_path / "outside.txt"
    root.mkdir()
    outside.write_text("secret", encoding="utf-8")
    link = root / "link.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks not supported")
    with pytest.raises(CrossgrainError, match="unsafe output path"):
        plan_file_write(link, "x\n", root=root, force=True)
