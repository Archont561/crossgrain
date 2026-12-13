import pytest
from crossgrain.core import Workspace, CrossgrainError


def test_task_cycle(demo):
    p = demo / "packages/core/crossgrain.toml"
    p.write_text(
        p.read_text()
        .replace("[tasks.build]\n", '[tasks.build]\ndepends = ["test"]\n')
        .replace("[tasks.test]\n", '[tasks.test]\ndepends = ["build"]\n')
    )
    with pytest.raises(CrossgrainError, match="task cycle"):
        Workspace(demo)


def test_project_cycle(demo):
    p = demo / "packages/core/crossgrain.toml"
    p.write_text(
        p.read_text().replace('name = "core"', 'name = "core"\ndependencies = ["app"]')
    )
    with pytest.raises(CrossgrainError, match="project cycle"):
        Workspace(demo)


def test_collision_and_escape(demo):
    p = demo / "packages/core/crossgrain.toml"
    p.write_text(
        p.read_text().replace(
            'path = "generated/core.txt"', 'path = "../../../../outside"'
        )
    )
    with pytest.raises(CrossgrainError, match="escapes workspace"):
        Workspace(demo)


def test_output_collision(demo):
    p = demo / "packages/app/crossgrain.toml"
    p.write_text(
        p.read_text().replace(
            'path = "generated/app.txt"', 'path = "../core/generated/core.txt"'
        )
    )
    with pytest.raises(CrossgrainError, match="overlapping outputs"):
        Workspace(demo)
