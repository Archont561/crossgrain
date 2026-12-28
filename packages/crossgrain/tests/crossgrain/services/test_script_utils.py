import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

requires_sh = pytest.mark.skipif(
    os.name == "nt" or shutil.which("sh") is None, reason="POSIX sh required"
)
from crossgrain.core import Workspace, run
from crossgrain.errors import CrossgrainError
from crossgrain.services.script_utils import ScriptUtilsService


def _ws(tmp_path: Path) -> Workspace:
    (tmp_path / "crossgrain.toml").write_text(
        '[workspace]\nprojects = ["pkg"]\n', encoding="utf-8"
    )
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "crossgrain.toml").write_text('[project]\nname = "pkg"\n', encoding="utf-8")
    return Workspace(tmp_path)


def test_plan_generates_both_helpers_by_default(tmp_path):
    ws = _ws(tmp_path)
    plan = ScriptUtilsService(ws).plan(directory="scripts/crossgrain")

    assert plan.requires_force == ()
    assert [kind for kind, _ in plan.files] == ["python", "shell"]
    assert [path for _, path in plan.files] == [
        "scripts/crossgrain/task_context.py",
        "scripts/crossgrain/task_context.sh",
    ]
    assert "Dry run; no workspace files changed." not in plan.message
    diff = plan.diff()
    assert "scripts/crossgrain/task_context.py" in diff
    assert "scripts/crossgrain/task_context.sh" in diff
    assert "crossgrain-script-utils v1" in diff

    plan.apply()

    py = (tmp_path / "scripts/crossgrain/task_context.py").read_text(encoding="utf-8")
    sh = (tmp_path / "scripts/crossgrain/task_context.sh").read_text(encoding="utf-8")
    assert "from crossgrain.task_context import" in py
    assert "def ensure_output_parent" in py
    assert "cg_input_path()" in sh
    assert "CROSSGRAIN_INPUT_" in sh
    assert "CROSSGRAIN_OUTPUT_" in sh
    assert "python3" not in sh.lower()
    assert "jq" not in sh.lower()


def test_plan_lang_selection(tmp_path):
    ws = _ws(tmp_path)
    plan = ScriptUtilsService(ws).plan(directory="tools", lang="python")
    assert [kind for kind, _ in plan.files] == ["python"]
    plan.apply()
    assert (tmp_path / "tools/task_context.py").is_file()
    assert not (tmp_path / "tools/task_context.sh").exists()


def test_plan_requires_force_for_existing_files(tmp_path):
    ws = _ws(tmp_path)
    target = tmp_path / "scripts/crossgrain"
    target.mkdir(parents=True)
    (target / "task_context.py").write_text("# custom\n", encoding="utf-8")

    plan = ScriptUtilsService(ws).plan(directory="scripts/crossgrain", lang="python")
    assert plan.requires_force == ("scripts/crossgrain/task_context.py",)
    assert "# custom" in plan.diff()
    with pytest.raises(CrossgrainError, match="require --force"):
        plan.apply()
    assert (target / "task_context.py").read_text(encoding="utf-8") == "# custom\n"

    forced = ScriptUtilsService(ws).plan(
        directory="scripts/crossgrain", lang="python", force=True
    )
    forced.apply()
    content = (target / "task_context.py").read_text(encoding="utf-8")
    assert "crossgrain-script-utils v1" in content
    assert content != "# custom\n"


def test_plan_unchanged_file_is_not_rewritten(tmp_path):
    ws = _ws(tmp_path)
    plan = ScriptUtilsService(ws).plan(directory="scripts/crossgrain", lang="python")
    plan.apply()
    path = tmp_path / "scripts/crossgrain/task_context.py"
    before = path.read_bytes()

    again = ScriptUtilsService(ws).plan(
        directory="scripts/crossgrain", lang="python", force=True
    )
    assert again.diff() == "(no file changes)\n"
    assert again.mutation.edits == ()
    again.apply()
    assert path.read_bytes() == before


def test_plan_rejects_unsafe_or_invalid_paths(tmp_path):
    ws = _ws(tmp_path)
    outside = tmp_path.parent / "outside"
    with pytest.raises(CrossgrainError, match="inside the workspace"):
        ScriptUtilsService(ws).plan(directory="../outside")
    with pytest.raises(CrossgrainError, match="non-empty"):
        ScriptUtilsService(ws).plan(directory="")
    with pytest.raises(CrossgrainError, match="relative"):
        ScriptUtilsService(ws).plan(directory=str(outside))
    with pytest.raises(CrossgrainError, match="inside the workspace"):
        ScriptUtilsService(ws).plan(directory=".")

    file_target = tmp_path / "scripts"
    file_target.write_text("not a dir\n", encoding="utf-8")
    with pytest.raises(CrossgrainError, match="not a directory"):
        ScriptUtilsService(ws).plan(directory="scripts")


def test_plan_rejects_symlink_escape(tmp_path):
    ws = _ws(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    link = tmp_path / "linkdir"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks not supported")
    with pytest.raises(CrossgrainError, match="inside the workspace|symlink"):
        ScriptUtilsService(ws).plan(directory="linkdir")

    target = tmp_path / "scripts"
    target.mkdir()
    real = tmp_path / "real.py"
    real.write_text("x", encoding="utf-8")
    output_link = target / "task_context.py"
    try:
        output_link.symlink_to(real)
    except OSError:
        pytest.skip("symlinks not supported")
    with pytest.raises(
        CrossgrainError, match="not a regular file|symlink|unsafe output path"
    ):
        ScriptUtilsService(ws).plan(directory="scripts", lang="python", force=True)


def test_plan_rejects_unknown_lang(tmp_path):
    ws = _ws(tmp_path)
    with pytest.raises(CrossgrainError, match="lang must be one of"):
        ScriptUtilsService(ws).plan(directory="scripts/crossgrain", lang="ruby")


def _run_shell(script: str, *, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", "-c", script],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


@requires_sh
def test_shell_helper_reads_flat_env_and_errors_clearly(tmp_path):
    ws = _ws(tmp_path)
    plan = ScriptUtilsService(ws).plan(directory="scripts/crossgrain", lang="shell")
    plan.apply()
    helper = tmp_path / "scripts/crossgrain/task_context.sh"

    env = os.environ.copy()
    env["CROSSGRAIN_INPUT_DIST"] = "/tmp/dist.whl"
    env["CROSSGRAIN_OUTPUT_REPORT"] = "/tmp/out/report.json"

    ok = _run_shell(f'. "{helper}" && cg_input_path dist', env=env)
    assert ok.returncode == 0
    assert ok.stdout.strip() == "/tmp/dist.whl"

    ok = _run_shell(f'. "{helper}" && cg_output_path report', env=env)
    assert ok.returncode == 0
    assert ok.stdout.strip() == "/tmp/out/report.json"

    bad = _run_shell(f'. "{helper}" && cg_input_path missing', env=env)
    assert bad.returncode != 0
    assert "unknown input artifact 'missing'" in bad.stderr
    assert "CROSSGRAIN_INPUT_MISSING" in bad.stderr
    assert "CROSSGRAIN_INPUT_DIST" in bad.stderr

    missing_env = {k: v for k, v in env.items() if not k.startswith("CROSSGRAIN_")}
    bad_env = _run_shell(f'. "{helper}" && cg_output_path report', env=missing_env)
    assert bad_env.returncode != 0
    assert "CROSSGRAIN_OUTPUT_REPORT" in bad_env.stderr


@requires_sh
def test_shell_helper_ensure_output_parent_and_require_env(tmp_path):
    ws = _ws(tmp_path)
    ScriptUtilsService(ws).plan(directory="scripts/crossgrain", lang="shell").apply()
    helper = tmp_path / "scripts/crossgrain/task_context.sh"

    out = tmp_path / "nested/dir/report.json"
    env = os.environ.copy()
    env["CROSSGRAIN_OUTPUT_REPORT"] = str(out)
    env["MY_VALUE"] = "hello"

    ok = _run_shell(f'. "{helper}" && cg_ensure_output_parent report', env=env)
    assert ok.returncode == 0
    assert ok.stdout.strip() == str(out)
    assert out.parent.is_dir()

    ok = _run_shell(f'. "{helper}" && cg_require_env MY_VALUE', env=env)
    assert ok.returncode == 0
    assert ok.stdout.strip() == "hello"

    bad = _run_shell(f'. "{helper}" && cg_require_env NOPE', env=env)
    assert bad.returncode != 0
    assert "NOPE" in bad.stderr


@requires_sh
def test_shell_helper_handles_special_name_tokenization(tmp_path):
    ws = _ws(tmp_path)
    ScriptUtilsService(ws).plan(directory="scripts/crossgrain", lang="shell").apply()
    helper = tmp_path / "scripts/crossgrain/task_context.sh"

    env = os.environ.copy()
    env["CROSSGRAIN_INPUT_MY_DIST_FILE_1"] = "/tmp/a.whl"
    ok = _run_shell(f'. "{helper}" && cg_input_path "my-dist.file 1"', env=env)
    assert ok.returncode == 0
    assert ok.stdout.strip() == "/tmp/a.whl"


def test_python_helper_delegates_to_task_context_contract(tmp_path, monkeypatch):
    ws = _ws(tmp_path)
    ScriptUtilsService(ws).plan(directory="scripts/crossgrain", lang="python").apply()
    helper = tmp_path / "scripts/crossgrain/task_context.py"
    # The generated helper imports crossgrain.task_context; make the local source
    # importable for this unit test.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "src"))

    namespace: dict[str, object] = {}
    exec(  # noqa: S102
        compile(helper.read_text(encoding="utf-8"), str(helper), "exec"),
        namespace,
    )

    load = namespace["load"]
    input_path = namespace["input_path"]
    output_path = namespace["output_path"]
    ensure_output_parent = namespace["ensure_output_parent"]
    TaskContext = namespace["TaskContext"]
    TaskContextNotAvailable = namespace["TaskContextNotAvailable"]
    TaskArtifactNotFound = namespace["TaskArtifactNotFound"]

    out_path = tmp_path / "out" / "report.json"
    env = {
        "CROSSGRAIN_INPUTS_JSON": json.dumps(
            {
                "dist": {
                    "path": "/tmp/dist.whl",
                    "producer": "pkg:build",
                    "role": "dist",
                    "format": "wheel",
                }
            }
        ),
        "CROSSGRAIN_OUTPUTS_JSON": json.dumps(
            {"report": {"path": str(out_path), "role": "report", "format": "json"}}
        ),
    }
    monkeypatch.setenv("CROSSGRAIN_INPUTS_JSON", env["CROSSGRAIN_INPUTS_JSON"])
    monkeypatch.setenv("CROSSGRAIN_OUTPUTS_JSON", env["CROSSGRAIN_OUTPUTS_JSON"])

    ctx = load()
    assert isinstance(ctx, TaskContext)
    assert input_path("dist", context=ctx) == Path("/tmp/dist.whl")
    out = ensure_output_parent("report", context=ctx)
    assert out == tmp_path / "out" / "report.json"
    assert out.parent.is_dir()
    assert output_path("report", context=ctx) == out

    with pytest.raises(TaskArtifactNotFound, match="unknown input artifact 'nope'"):
        input_path("nope", context=ctx)

    monkeypatch.delenv("CROSSGRAIN_INPUTS_JSON", raising=False)
    monkeypatch.delenv("CROSSGRAIN_OUTPUTS_JSON", raising=False)
    with pytest.raises(TaskContextNotAvailable):
        load()


@pytest.mark.skipif(
    os.name == "nt",
    reason="POSIX shell/task-script integration not yet validated on Windows",
)
def test_python_helper_task_script_integration(tmp_path, monkeypatch):
    ws = _ws(tmp_path)
    ScriptUtilsService(ws).plan(
        directory="pkg/scripts/crossgrain", lang="python"
    ).apply()

    src = str(Path(__file__).resolve().parents[3] / "src")
    monkeypatch.setenv(
        "PYTHONPATH", src + os.pathsep + os.environ.get("PYTHONPATH", "")
    )

    pkg = tmp_path / "pkg"
    (pkg / "scripts").mkdir(parents=True, exist_ok=True)
    (pkg / "scripts" / "build.py").write_text(
        "from pathlib import Path\n"
        "p = Path('dist/out.txt')\n"
        "p.parent.mkdir(parents=True, exist_ok=True)\n"
        "p.write_text('ok', encoding='utf-8')\n",
        encoding="utf-8",
    )
    (pkg / "scripts" / "report.py").write_text(
        """from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "crossgrain"))
from task_context import ensure_output_parent, input_path, load

ctx = load()
out = ensure_output_parent("report", context=ctx)
out.write_text(
    json.dumps(
        {
            "dist": str(input_path("dist", context=ctx)),
            "report": str(out),
        }
    ),
    encoding="utf-8",
)
""",
        encoding="utf-8",
    )
    (pkg / "crossgrain.toml").write_text(
        """[project]
name = "pkg"

[tasks.build]
command = "python scripts/build.py"

[tasks.build.outputs.dist]
path = "dist/out.txt"
role = "dist"
format = "text"

[tasks.report]
command = "python scripts/report.py"
depends = ["pkg:build"]
inputs = ["scripts/report.py", "scripts/crossgrain/task_context.py"]

[tasks.report.outputs.report]
path = "out/report.json"
role = "report"
format = "json"
""",
        encoding="utf-8",
    )

    ws = Workspace(tmp_path)
    messages: list[str] = []
    assert run(ws, ["pkg:report"], 2, False, messages.append)
    report = json.loads((pkg / "out/report.json").read_text(encoding="utf-8"))
    assert report["dist"] == str((pkg / "dist/out.txt").resolve())
    assert report["report"] == str((pkg / "out/report.json").resolve())


def test_shell_helper_task_script_integration(tmp_path):
    ws = _ws(tmp_path)
    ScriptUtilsService(ws).plan(
        directory="pkg/scripts/crossgrain", lang="shell"
    ).apply()

    pkg = tmp_path / "pkg"
    (pkg / "scripts").mkdir(parents=True, exist_ok=True)
    script = pkg / "scripts" / "report.sh"
    script.write_text(
        """#!/usr/bin/env sh
set -eu

. "$(dirname "$0")/crossgrain/task_context.sh"

dist=$(cg_input_path "dist")
out=$(cg_ensure_output_parent "report")
printf '%s\n%s\n' "$dist" "$out" > "$out"
""",
        encoding="utf-8",
    )
    script.chmod(0o755)
    (pkg / "crossgrain.toml").write_text(
        """[project]
name = "pkg"

[tasks.build]
command = "python -c \\"from pathlib import Path; p=Path('dist/out.txt'); p.parent.mkdir(parents=True, exist_ok=True); p.write_text('ok', encoding='utf-8')\\""

[tasks.build.outputs.dist]
path = "dist/out.txt"
role = "dist"
format = "text"

[tasks.report]
command = "sh scripts/report.sh"
depends = ["pkg:build"]
inputs = ["scripts/report.sh", "scripts/crossgrain/task_context.sh"]

[tasks.report.outputs.report]
path = "out/report.txt"
role = "report"
format = "text"
""",
        encoding="utf-8",
    )

    ws = Workspace(tmp_path)
    messages: list[str] = []
    assert run(ws, ["pkg:report"], 2, False, messages.append)
    lines = (pkg / "out/report.txt").read_text(encoding="utf-8").strip().splitlines()
    assert lines == [
        str((pkg / "dist/out.txt").resolve()),
        str((pkg / "out/report.txt").resolve()),
    ]
