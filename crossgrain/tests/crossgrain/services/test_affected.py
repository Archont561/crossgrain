from crossgrain.core import Workspace


def test_affected_project_dependents_and_unknown(demo):
    w = Workspace(demo)
    chosen, reasons = w.affected(w.select(":test"), ["packages/core/src.txt"])
    assert chosen == ["app:test", "core:test"]
    assert "dependency core is affected" in reasons["app:test"]
    chosen, _ = w.affected(w.select(":test"), ["root-shared-file"])
    assert chosen == ["app:test", "core:test"]
    assert w.affected(w.select(":test"), [])[0] == []


def test_external_task_input_marks_project(demo):
    p = demo / "packages/app/crossgrain.toml"
    p.write_text(
        p.read_text().replace(
            'inputs = ["scripts/*.py", "src.txt"]', 'inputs = ["../core/other.txt"]', 1
        )
    )
    w = Workspace(demo)
    chosen, why = w.affected(["app:build"], ["packages/core/other.txt"])
    assert chosen == ["app:build"] and any(
        "declared input" in x for x in why["app:build"]
    )
