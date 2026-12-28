"""Static guardrails; actionlint and an actual GitHub rehearsal remain necessary."""

from pathlib import Path

import yaml

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/crossgrain/crossgrain.toml").is_file()
)


def test_release_jobs_use_build_artifacts_and_safe_gates():
    # BaseLoader preserves the GitHub YAML key `on` as a string.
    workflow = yaml.load(
        (ROOT / ".github/workflows/release.yml").read_text(), Loader=yaml.BaseLoader
    )
    assert (
        workflow["on"]["workflow_dispatch"]["inputs"]["rehearsal"]["default"] == "true"
    )
    assert workflow["on"]["push"]["tags"] == ["v[0-9]+.[0-9]+.[0-9]+"]
    jobs = workflow["jobs"]
    assert set(jobs) == {
        "build",
        "smoke-test",
        "publish-pypi",
        "publish-prefix",
        "publish-github",
        "publish-prefix-recovery",
    }
    build = jobs["build"]
    assert build["outputs"]["artifact_id"] == "${{ steps.upload.outputs.artifact-id }}"
    assert build["outputs"]["commit"] == "${{ steps.build.outputs.commit }}"
    assert any(
        "pixi run --locked -e release crossgrain run release-ci-build"
        in step.get("run", "")
        for step in build["steps"]
    )
    assert any(
        "pixi run --locked -e release crossgrain run release-ci-conda-build"
        in step.get("run", "")
        for step in build["steps"]
    )
    build_pixi = next(
        step
        for step in build["steps"]
        if "prefix-dev/setup-pixi@" in step.get("uses", "")
    )
    build_envs = build_pixi["with"]["environments"]
    if isinstance(build_envs, str):
        build_envs = build_envs.split()
    assert set(build_envs) >= {"docs", "release"}
    assert build_pixi["with"]["locked"] == "true"
    assert any(
        "pixi run --locked -e release crossgrain run release-ci-install-docs-deps"
        in step.get("run", "")
        for step in build["steps"]
    )
    upload = next(step for step in build["steps"] if step.get("id") == "upload")
    paths = upload["with"]["path"].splitlines()
    assert paths == [
        "release-artifacts/dist/*.whl",
        "release-artifacts/dist/*.tar.gz",
        "release-artifacts/CHANGELOG.md",
        "release-artifacts/conda/**/*.conda",
        "release-artifacts/conda/SHA256SUMS",
    ]
    assert upload["with"]["if-no-files-found"] == "error"

    smoke = jobs["smoke-test"]
    assert smoke["needs"] == "build"
    assert any(
        "pixi run --locked -e release crossgrain run release-ci-smoke"
        in step.get("run", "")
        for step in smoke["steps"]
    )
    smoke_download = next(
        step
        for step in smoke["steps"]
        if "actions/download-artifact@" in step.get("uses", "")
    )
    assert (
        smoke_download["with"]["artifact-ids"]
        == "${{ needs.build.outputs.artifact_id }}"
    )
    smoke_checkout = next(
        step for step in smoke["steps"] if "actions/checkout@" in step.get("uses", "")
    )
    assert smoke_checkout["with"]["ref"] == "${{ needs.build.outputs.commit }}"

    publish_gate = [
        "needs.build.outputs.artifact_id != ''",
        "needs.build.outputs.commit != ''",
        "startsWith(github.ref, 'refs/tags/')",
        "github.event_name == 'push'",
        "github.event_name == 'workflow_dispatch' && inputs.rehearsal == false",
    ]
    for name in ("publish-pypi", "publish-prefix", "publish-github"):
        job = jobs[name]
        assert job["needs"] == ["build", "smoke-test"]
        gate = job["if"]
        for fragment in publish_gate:
            assert fragment in gate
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

    for name, expected in (
        ("publish-pypi", "release-ci-verify"),
        ("publish-github", "release-ci-publish-github"),
    ):
        job = jobs[name]
        verification = next(
            step for step in job["steps"] if step.get("env", {}).get("EXPECTED_COMMIT")
        )
        assert (
            verification["env"]["EXPECTED_COMMIT"]
            == "${{ needs.build.outputs.commit }}"
        )
        assert (
            verification["run"]
            == f"pixi run --locked -e release crossgrain run {expected}"
        )

    prefix = jobs["publish-prefix"]
    assert any(
        "pixi run --locked -e release crossgrain run release-ci-publish-prefix"
        in step.get("run", "")
        for step in prefix["steps"]
    )
    assert jobs["publish-pypi"]["environment"]["name"] == "pypi"
    assert jobs["publish-pypi"]["permissions"]["id-token"] == "write"
    assert jobs["publish-prefix"]["environment"]["name"] == "prefix"
    assert jobs["publish-prefix"]["permissions"]["id-token"] == "write"
    assert jobs["publish-prefix"]["permissions"]["attestations"] == "write"
    assert jobs["publish-github"]["permissions"]["contents"] == "write"
    assert any(
        "pypa/gh-action-pypi-publish@" in step.get("uses", "")
        for step in jobs["publish-pypi"]["steps"]
    )
    recovery = jobs["publish-prefix-recovery"]
    assert "github.event_name == 'workflow_dispatch'" in recovery["if"]
    assert "inputs.publish_prefix_tag != ''" in recovery["if"]
    assert recovery["environment"]["name"] == "prefix"
    assert recovery["permissions"]["id-token"] == "write"
    assert recovery["permissions"]["attestations"] == "write"
    assert any(
        step.get("env", {}).get("CROSSGRAIN_RELEASE_TAG")
        == "${{ inputs.publish_prefix_tag }}"
        and step.get("run")
        == "pixi run --locked -e release crossgrain run release-ci-publish-prefix"
        for step in recovery["steps"]
    )

    for job in jobs.values():
        for step in job["steps"]:
            if "uses" in step:
                ref = step["uses"].rsplit("@", 1)[-1]
                assert len(ref) == 40 and all(c in "0123456789abcdef" for c in ref)
