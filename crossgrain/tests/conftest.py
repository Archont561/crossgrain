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
def demo(tmp_path):
    """Copy the runnable demo so tests can mutate it without touching examples."""
    import shutil
    from pathlib import Path

    project = next(
        p
        for p in Path(__file__).resolve().parents
        if (p / "src/crossgrain").is_dir() and (p / "pyproject.toml").is_file()
    )
    target = tmp_path / "demo"
    shutil.copytree(
        project / "examples/demo",
        target,
        ignore=shutil.ignore_patterns("generated", ".crossgrain", "__pycache__"),
    )
    return target
