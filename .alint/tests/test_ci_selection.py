"""Verify CI test and upload steps use the same safe change classification."""

from pathlib import Path

import yaml

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / ".github/workflows/ci.yml").is_file()
)


def test_ci_runs_changed_lint_and_conditions_both_coverage_steps():
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    steps = workflow["jobs"]["check"]["steps"]
    lint = next(i for i, step in enumerate(steps) if step.get("id") == "changed")
    checks = next(
        i
        for i, step in enumerate(steps)
        if step.get("run") == "pixi run --locked crossgrain check"
    )
    upload = next(
        i
        for i, step in enumerate(steps)
        if step.get("uses", "").startswith("codecov/codecov-action@")
    )
    assert steps[lint]["run"] == "pixi run --locked crossgrain run lint-changed"
    assert lint < checks < upload
    assert (
        steps[checks]["if"]
        == steps[upload]["if"]
        == "steps.changed.outputs.docs_only != 'true'"
    )
    assert any(
        step.get("run") == "pixi run --locked crossgrain run repo-check"
        and step.get("if") == "steps.changed.outputs.docs_only == 'true'"
        for step in steps
    )
    assert any(
        step.get("run") == "pixi run --locked crossgrain run secrets-history"
        and "if" not in step
        for step in steps
    )
