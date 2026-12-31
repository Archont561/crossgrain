import json
import os

import pytest
from crossgrain.api import (
    INPUTS_ENV,
    OUTPUTS_ENV,
    TaskArtifact,
    TaskArtifactNotFound,
    TaskContext,
    TaskContextError,
    TaskContextNotAvailable,
)
from crossgrain.core import Workspace, run
from crossgrain.errors import CrossgrainError


def test_task_context_round_trip_from_json():
    ctx = TaskContext.from_json(
        inputs_json={
            "dist": {
                "path": "/tmp/dist.whl",
                "producer": "pkg:build",
                "role": "dist",
                "format": "wheel",
            }
        },
        outputs_json={
            "report": {
                "path": "/tmp/report.json",
                "role": "report",
                "format": "json",
            }
        },
    )

    from pathlib import Path

    assert ctx.input("dist") == TaskArtifact(
        name="dist",
        path=Path("/tmp/dist.whl"),
        role="dist",
        format="wheel",
        producer="pkg:build",
    )
    assert ctx.output("report").path == Path("/tmp/report.json")
    assert ctx.output("report").producer is None
    assert ctx.require_input("dist").name == "dist"
    assert ctx.require_output("report").role == "report"


def test_task_context_accepts_json_strings_and_ignores_unknown_fields():
    ctx = TaskContext.from_json(
        inputs_json=json.dumps(
            {"dist": {"path": "/tmp/dist.whl", "producer": "pkg:build", "extra": 1}}
        ),
        outputs_json='{"report": {"path": "/tmp/report.json", "role": null, "format": "json", "future": true}}',
    )

    assert ctx.input("dist").producer == "pkg:build"
    assert ctx.output("report").role is None
    assert ctx.output("report").format == "json"


def test_from_env_reads_mapping_without_mutating_it(monkeypatch):
    env = {
        INPUTS_ENV: json.dumps(
            {"dist": {"path": "/tmp/dist.whl", "producer": "pkg:build"}}
        ),
        OUTPUTS_ENV: json.dumps({"report": {"path": "/tmp/report.json"}}),
    }
    before = dict(env)
    monkeypatch.setenv(INPUTS_ENV, "should-not-be-read")
    monkeypatch.setenv(OUTPUTS_ENV, "should-not-be-read")

    ctx = TaskContext.from_env(env)

    assert ctx.input("dist").path.as_posix().endswith("/tmp/dist.whl")
    assert ctx.output("report").name == "report"
    assert env == before
    assert os.environ[INPUTS_ENV] == "should-not-be-read"


def test_try_from_env_returns_none_only_when_absent(monkeypatch):
    monkeypatch.delenv(INPUTS_ENV, raising=False)
    monkeypatch.delenv(OUTPUTS_ENV, raising=False)

    assert TaskContext.try_from_env({}) is None

    with pytest.raises(TaskContextError, match="not valid JSON"):
        TaskContext.try_from_env({INPUTS_ENV: "{", OUTPUTS_ENV: "{}"})


def test_missing_env_vars_raise_clear_error(monkeypatch):
    monkeypatch.delenv(INPUTS_ENV, raising=False)
    monkeypatch.delenv(OUTPUTS_ENV, raising=False)

    with pytest.raises(
        TaskContextNotAvailable,
        match=r"missing CROSSGRAIN_INPUTS_JSON, CROSSGRAIN_OUTPUTS_JSON",
    ):
        TaskContext.from_env({})

    with pytest.raises(TaskContextNotAvailable, match=r"from_json\(\) in tests"):
        TaskContext.from_env({INPUTS_ENV: "{}"})


@pytest.mark.parametrize(
    ("inputs_json", "outputs_json", "message"),
    [
        ("[]", "{}", "CROSSGRAIN_INPUTS_JSON must be a JSON object"),
        ("{}", "[]", "CROSSGRAIN_OUTPUTS_JSON must be a JSON object"),
        ("{", "{}", "CROSSGRAIN_INPUTS_JSON is not valid JSON"),
        ('{"a": 1}', "{}", r"CROSSGRAIN_INPUTS_JSON\['a'\] must be a JSON object"),
        ('{"a": {"role": "x"}}', "{}", r"missing required field 'path'"),
        ('{"a": {"path": ""}}', "{}", r"field 'path' must be a non-empty string"),
        (
            '{"a": {"path": "/tmp/x", "role": 1}}',
            "{}",
            r"field 'role' must be a string or null",
        ),
        (
            '{"a": {"path": "/tmp/x", "producer": []}}',
            "{}",
            r"field 'producer' must be a string or null",
        ),
    ],
)
def test_invalid_contract_raises_typed_error(inputs_json, outputs_json, message):
    with pytest.raises(TaskContextError, match=message):
        TaskContext.from_json(inputs_json=inputs_json, outputs_json=outputs_json)


def test_lookup_miss_reports_available_names():
    ctx = TaskContext.from_json(
        inputs_json={"dist": {"path": "/tmp/dist.whl", "producer": "pkg:build"}},
        outputs_json={"report": {"path": "/tmp/report.json"}},
    )

    with pytest.raises(
        TaskArtifactNotFound, match=r"unknown input artifact 'missing'; available: dist"
    ) as err:
        ctx.input("missing")
    assert isinstance(err.value, KeyError)
    assert isinstance(err.value, CrossgrainError)

    with pytest.raises(
        TaskArtifactNotFound, match=r"unknown output artifact 'nope'; available: report"
    ):
        ctx.require_output("nope")


def test_from_env_supports_custom_var_names():
    ctx = TaskContext.from_env(
        {
            "MY_IN": json.dumps(
                {"dist": {"path": "/tmp/dist.whl", "producer": "pkg:build"}}
            ),
            "MY_OUT": json.dumps({"report": {"path": "/tmp/report.json"}}),
        },
        inputs_var="MY_IN",
        outputs_var="MY_OUT",
    )

    assert ctx.input("dist").producer == "pkg:build"
    assert ctx.output("report").path.name == "report.json"


def test_loading_does_not_touch_filesystem_or_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = {p.name for p in tmp_path.iterdir()}
    cwd = os.getcwd()

    TaskContext.from_json(
        inputs_json={
            "dist": {"path": str(tmp_path / "missing.whl"), "producer": "pkg:build"}
        },
        outputs_json={"report": {"path": str(tmp_path / "out/report.json")}},
    )

    assert os.getcwd() == cwd
    assert {p.name for p in tmp_path.iterdir()} == before


def test_api_reexports_are_available():
    from crossgrain.task_context import TaskContext as DirectTaskContext

    from crossgrain import TaskContext as TopLevelTaskContext

    assert DirectTaskContext is TaskContext
    assert TopLevelTaskContext is TaskContext


def test_executor_contract_integration(tmp_path, monkeypatch):
    # Ensure the subprocess task can import crossgrain from this checkout.
    from pathlib import Path

    src = str(Path(__file__).resolve().parents[2] / "src")
    monkeypatch.setenv(
        "PYTHONPATH", src + os.pathsep + os.environ.get("PYTHONPATH", "")
    )

    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
projects = ["pkg", "consumer"]
"""
    )
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "crossgrain.toml").write_text(
        """[project]
name = "pkg"

[tasks.build]
command = "python -c \\"from pathlib import Path; p=Path('dist/out.txt'); p.parent.mkdir(parents=True, exist_ok=True); p.write_text('ok', encoding='utf-8')\\""

[tasks.build.outputs.dist]
path = "dist/out.txt"
role = "dist"
format = "text"
"""
    )
    (tmp_path / "consumer" / "scripts").mkdir(parents=True)
    (tmp_path / "consumer" / "scripts" / "write_ctx.py").write_text(
        """
import json
from crossgrain.task_context import TaskContext

ctx = TaskContext.from_env()
out = ctx.output("report").path
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({
    "input_names": sorted(ctx.inputs),
    "output_names": sorted(ctx.outputs),
    "dist_producer": ctx.input("dist").producer,
    "dist_path": str(ctx.input("dist").path),
    "report_format": ctx.output("report").format,
}), encoding="utf-8")
""".lstrip(),
        encoding="utf-8",
    )
    (tmp_path / "consumer" / "crossgrain.toml").write_text(
        """[project]
name = "consumer"

[tasks.report]
command = "python scripts/write_ctx.py"
depends = ["pkg:build"]

[tasks.report.outputs.report]
path = "out/report.json"
role = "report"
format = "json"
"""
    )

    ws = Workspace(tmp_path)
    messages = []
    assert run(ws, ["consumer:report"], 2, False, messages.append)
    report = json.loads(
        (tmp_path / "consumer" / "out" / "report.json").read_text(encoding="utf-8")
    )
    assert report["input_names"] == ["dist"]
    assert report["output_names"] == ["report"]
    assert report["dist_producer"] == "pkg:build"
    assert report["dist_path"] == str((tmp_path / "pkg" / "dist" / "out.txt").resolve())
    assert report["report_format"] == "json"
