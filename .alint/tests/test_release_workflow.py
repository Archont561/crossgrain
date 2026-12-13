"""Static guardrails; actionlint and an actual GitHub rehearsal remain necessary."""

from pathlib import Path
import yaml

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain/crossgrain.toml").is_file()
)


def test_release_jobs_use_build_artifacts_and_safe_gates():
    # BaseLoader preserves the GitHub YAML key `on` as a string.
    workflow = yaml.load(
        (ROOT / ".github/workflows/release.yml").read_text(), Loader=yaml.BaseLoader
    )
    assert (
        workflow["on"]["workflow_dispatch"]["inputs"]["rehearsal"]["default"] == "true"
    )
    assert "v*" in workflow["on"]["push"]["tags"]
    jobs = workflow["jobs"]
    assert set(jobs) == {"build", "publish-pypi", "publish-github"}
    build = jobs["build"]
    assert build["outputs"]["artifact_id"] == "${{ steps.upload.outputs.artifact-id }}"
    assert build["outputs"]["commit"] == "${{ steps.build.outputs.commit }}"
    assert any(
        "pixi run --locked -e release crossgrain run release-ci-build"
        in step.get("run", "")
        for step in build["steps"]
    )
    upload = next(step for step in build["steps"] if step.get("id") == "upload")
    paths = upload["with"]["path"].splitlines()
    assert paths == [
        "release-artifacts/dist/*.whl",
        "release-artifacts/dist/*.tar.gz",
        "release-artifacts/CHANGELOG.md",
    ]
    assert upload["with"]["if-no-files-found"] == "error"
    for name in ("publish-pypi", "publish-github"):
        job = jobs[name]
        assert job["needs"] == "build"
        gate = job["if"]
        assert "needs.build.outputs.artifact_id != ''" in gate
        assert "needs.build.outputs.commit != ''" in gate
        assert "startsWith(github.ref, 'refs/tags/')" in gate
        assert "github.event_name == 'push'" in gate
        assert (
            "github.event_name == 'workflow_dispatch' && inputs.rehearsal == false"
            in gate
        )
        download = next(
            step
            for step in job["steps"]
            if "actions/download-artifact@" in step.get("uses", "")
        )
        assert (
            download["with"]["artifact-ids"] == "${{ needs.build.outputs.artifact_id }}"
        )
        checkout = next(
            step for step in job["steps"] if "actions/checkout@" in step.get("uses", "")
        )
        assert checkout["with"]["ref"] == "${{ needs.build.outputs.commit }}"
        assert checkout["with"]["persist-credentials"] == "false"
        assert any(
            "prefix-dev/setup-pixi@" in step.get("uses", "")
            and step["with"]["environments"] == "release"
            and step["with"]["locked"] == "true"
            for step in job["steps"]
        )
        verification = next(
            step for step in job["steps"] if step.get("env", {}).get("EXPECTED_COMMIT")
        )
        assert (
            verification["env"]["EXPECTED_COMMIT"]
            == "${{ needs.build.outputs.commit }}"
        )
        expected = (
            "release-ci-verify"
            if name == "publish-pypi"
            else "release-ci-publish-github"
        )
        assert (
            verification["run"]
            == f"pixi run --locked -e release crossgrain run {expected}"
        )
    assert jobs["publish-pypi"]["environment"]["name"] == "pypi"
    assert jobs["publish-pypi"]["permissions"]["id-token"] == "write"
    assert jobs["publish-github"]["permissions"]["contents"] == "write"
    assert any(
        "pypa/gh-action-pypi-publish@" in step.get("uses", "")
        for step in jobs["publish-pypi"]["steps"]
    )
    for job in jobs.values():
        for step in job["steps"]:
            if "uses" in step:
                ref = step["uses"].rsplit("@", 1)[-1]
                assert len(ref) == 40 and all(c in "0123456789abcdef" for c in ref)
