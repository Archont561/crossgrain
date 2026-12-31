import sys
from pathlib import Path as _Path

sys.path.insert(0, str(_Path(__file__).parent))

"""Small temporary workspaces shared by mirrored unit tests."""

import pytest


@pytest.fixture
def sample_workspace(tmp_path):
    (tmp_path / "crossgrain.toml").write_text("""[workspace]
name = "sample"
projects = []
[tasks.build]
command = "python -c 'print(42)'"
[tasks.build.outputs.report]
path = "results.xml"
role = "tests"
format = "junit"
""")
    return tmp_path


@pytest.fixture
def workspace_factory(tmp_path):
    """Build a fresh task workspace from declarative tasks and workspace files."""
    import tomlkit
    from crossgrain.core import Workspace

    def build(*, tasks, workspace=None, files=None):
        manifest = {"workspace": {"projects": [], **(workspace or {})}, "tasks": tasks}
        (tmp_path / "crossgrain.toml").write_text(tomlkit.dumps(manifest))
        for relative_path, content in (files or {}).items():
            path = tmp_path / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                path.write_bytes(content)
            else:
                path.write_text(content)
        return Workspace(tmp_path)

    return build


@pytest.fixture
def demo(tmp_path):
    """Copy the runnable example so tests can mutate it safely."""
    import shutil
    from pathlib import Path

    root = next(
        p for p in Path(__file__).resolve().parents if (p / "pixi.toml").is_file()
    )
    target = tmp_path / "demo"
    shutil.copytree(
        root / "crossgrain/example",
        target,
        ignore=shutil.ignore_patterns("generated", "cache", "__pycache__"),
    )
    return target


@pytest.fixture
def set_project_task_command(demo):
    """Replace one example task command through its TOML project manifest."""
    import tomlkit

    def set_command(project, task, command):
        manifest = demo / "packages" / project / "crossgrain.toml"
        data = tomlkit.parse(manifest.read_text(encoding="utf-8"))
        data["tasks"][task]["command"] = command
        manifest.write_text(tomlkit.dumps(data), encoding="utf-8")

    return set_command
