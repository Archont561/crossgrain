"""Keep hosted CI focused on orchestration and platform-owned uploads."""

import re
from pathlib import Path

import yaml

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / ".github/workflows/ci.yml").is_file()
)


def _workflow(name: str) -> dict:
    path = ROOT / ".crossgrain/workflows" / f"{name}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_ci_delegates_all_repository_logic_to_crossgrain_workflows():
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    steps = ci["jobs"]["check"]["steps"]
    run_steps = [step["run"] for step in steps if "run" in step]

    assert run_steps == [
        "pixi run --locked crossgrain workflow run continuous-integration"
    ]
    upload_index = next(
        i for i, step in enumerate(steps) if step.get("uses", "").startswith("codecov/")
    )
    assert upload_index > next(i for i, step in enumerate(steps) if "run" in step)
    ci_workflow = _workflow("ci")
    assert [step["task"] for step in ci_workflow["jobs"]["check"]["steps"]] == [
        "release-ci-install-docs-deps",
        "lint-changed",
        "secrets-history",
        "check",
    ]


def test_every_hosted_run_delegates_to_a_declared_crossgrain_workflow():
    declared = {
        workflow["name"]
        for path in (ROOT / ".crossgrain/workflows").glob("*.yaml")
        for workflow in [yaml.safe_load(path.read_text(encoding="utf-8"))]
    }
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        hosted = yaml.safe_load(path.read_text(encoding="utf-8"))
        for job in hosted["jobs"].values():
            for step in job.get("steps", []):
                if "run" not in step:
                    continue
                command = step["run"]
                match = re.search(r"\bcrossgrain workflow run ([a-z0-9-]+)\b", command)
                assert match, f"{path}: hosted run must call a Crossgrain workflow"
                assert match.group(1) in declared, (
                    f"{path}: unknown workflow {match.group(1)!r}"
                )


def test_platform_and_docs_workflows_dispatch_named_crossgrain_workflows():
    for path, job_name, command in (
        (
            ".github/workflows/ci.yml",
            "platform",
            "pixi run --locked -e release crossgrain workflow run platform-verification",
        ),
        (
            ".github/workflows/docs.yml",
            "build",
            "pixi run --locked -e docs crossgrain workflow run docs-publish",
        ),
    ):
        workflow = yaml.safe_load((ROOT / path).read_text())
        run_commands = [
            step["run"] for step in workflow["jobs"][job_name]["steps"] if "run" in step
        ]
        assert run_commands == [command]

    assert _workflow("platform-verification")["jobs"]["test"]["steps"] == [
        {"task": "platform-test"}
    ]
    assert _workflow("docs-publish")["jobs"]["build"]["steps"] == [
        {"task": "release-ci-install-docs-deps"},
        {"task": "docs:build"},
    ]
