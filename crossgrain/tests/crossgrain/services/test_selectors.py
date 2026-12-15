from pathlib import Path
from types import SimpleNamespace

import pytest
from crossgrain.core import CrossgrainError, Workspace
from crossgrain.services.selectors import SelectorService
from hypothesis import given
from hypothesis import strategies as st


def test_selectors_and_plan(demo):
    w = Workspace(demo)
    assert w.select("release") == ["release"]
    assert w.select(":test") == ["app:test", "core:test"]
    assert w.select("packages/a*:test") == ["app:test"]
    assert w.select(":test", ["library"]) == ["core:test"]
    assert w.order(["app:build"]) == ["core:build", "app:build"]
    assert w.order(["release"]).count("core:build") == 1
    with pytest.raises(CrossgrainError):
        w.select("nonexistent")


@st.composite
def generated_selector_workspaces(draw):
    names = draw(
        st.lists(
            st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=8),
            min_size=1,
            max_size=12,
            unique=True,
        )
    )
    root = Path("/workspace")
    projects = {}
    tasks = {}
    for name in names:
        project_tags = draw(st.sets(st.sampled_from(["library", "backend", "ci"])))
        task_tags = draw(st.sets(st.sampled_from(["library", "backend", "ci"])))
        projects[name] = SimpleNamespace(
            path=root / "packages" / name, tags=project_tags
        )
        key = f"{name}:test"
        tasks[key] = SimpleNamespace(key=key, project=name, name="test", tags=task_tags)
    return SimpleNamespace(root=root, projects=projects, tasks=tasks)


@given(generated_selector_workspaces())
def test_project_selectors_are_sorted_and_filter_on_project_or_task_tags(workspace):
    selector = SelectorService(workspace)
    expected = sorted(workspace.tasks)
    assert selector.select(":test") == expected
    for name in workspace.projects:
        assert selector.select(f"{name}:test") == [f"{name}:test"]
        assert selector.select(f"packages/{name}:test") == [f"{name}:test"]
    for tag in ("library", "backend", "ci"):
        tagged = sorted(
            key
            for key, task in workspace.tasks.items()
            if tag in task.tags or tag in workspace.projects[task.project].tags
        )
        if tagged:
            assert selector.select(":test", [tag]) == tagged
        else:
            with pytest.raises(CrossgrainError, match="no tasks match"):
                selector.select(":test", [tag])
