"""Exercise the project build entry point with a stub builder, never publishing."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/crossgrain/crossgrain.toml").is_file()
)


def _set_output(env: dict[str, str], path: Path) -> None:
    env["CROSSGRAIN_OUTPUTS_JSON"] = json.dumps(
        {
            "distributions": {
                "path": str(path),
                "role": "package",
                "format": "python-distributions",
            }
        }
    )
    env.setdefault("CROSSGRAIN_INPUTS_JSON", json.dumps({}))


@pytest.fixture
def build_repository(tmp_path):
    project = tmp_path / "packages/crossgrain"
    project.mkdir(parents=True)
    shutil.copytree(
        ROOT / "packages/crossgrain/scripts",
        project / "scripts",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (project / "pyproject.toml").write_text(
        '[project]\nname="crossgrain"\nversion="0.1.0"\n', newline="\n"
    )
    # The subprocess runs a tiny fake `python -m build` rather than building an archive.
    package = tmp_path / "fake-builder/build"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", newline="\n")
    (package / "__main__.py").write_text(
        "from pathlib import Path\n"
        "import sys\n"
        "output = Path(sys.argv[sys.argv.index('--outdir') + 1])\n"
        "(output / 'crossgrain-0.1.0-py3-none-any.whl').write_bytes(b'wheel')\n"
        "(output / 'crossgrain-0.1.0.tar.gz').write_bytes(b'source')\n",
        newline="\n",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = (
        str(package.parent) + os.pathsep + str(ROOT / "packages/crossgrain/src")
    )
    _set_output(env, tmp_path / "release-artifacts/dist")
    return tmp_path, project, env


def run_build(project, env):
    return subprocess.run(
        [sys.executable, str(project / "scripts/build.py")],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def test_build_entry_point_runs_steps_and_validates_artifacts(build_repository):
    root, project, env = build_repository
    output = root / "release-artifacts/dist"
    output.mkdir(parents=True)
    (output / "old-artifact").write_text("stale", newline="\n")
    result = run_build(project, env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert {path.name for path in output.iterdir()} == {
        "crossgrain-0.1.0-py3-none-any.whl",
        "crossgrain-0.1.0.tar.gz",
    }


def test_invalid_output_never_removes_existing_files(build_repository):
    root, project, env = build_repository
    outside = root / "elsewhere"
    outside.mkdir()
    sentinel = outside / "keep"
    sentinel.write_text("safe", newline="\n")
    _set_output(env, outside)
    result = run_build(project, env)
    assert result.returncode != 0
    assert "unexpected or unsafe distributions output path" in result.stderr
    assert sentinel.read_text() == "safe"


def test_wrong_distribution_name_is_rejected(build_repository):
    _root, project, env = build_repository
    metadata = project / "pyproject.toml"
    metadata.write_text('[project]\nname="other"\nversion="0.1.0"\n', newline="\n")
    result = run_build(project, env)
    assert result.returncode != 0
    assert "distribution filenames do not match" in result.stderr


def test_build_rejects_symlinked_output(build_repository):
    root, project, env = build_repository
    if sys.platform == "win32":
        pytest.skip("symlink creation is not universally permitted on Windows")
    elsewhere = root / "elsewhere"
    elsewhere.mkdir()
    sentinel = elsewhere / "keep"
    sentinel.write_text("safe", newline="\n")
    output = root / "release-artifacts/dist"
    output.parent.mkdir()
    output.symlink_to(elsewhere, target_is_directory=True)
    result = run_build(project, env)
    assert result.returncode != 0
    assert "unexpected or unsafe distributions output path" in result.stderr
    assert sentinel.read_text() == "safe"
