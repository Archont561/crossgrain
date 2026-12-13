"""Release-ref safety using a real temporary Git repository and a stubbed convco."""

from pathlib import Path
import runpy
import shutil
import subprocess

import pytest

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain/crossgrain.toml").is_file()
)


@pytest.fixture
def release_repo(tmp_path, monkeypatch):
    (tmp_path / "scripts").mkdir()
    shutil.copyfile(
        ROOT / "scripts/release_notes.py", tmp_path / "scripts/release_notes.py"
    )
    shutil.copytree(
        ROOT / "scripts/_utils",
        tmp_path / "scripts/_utils",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    monkeypatch.syspath_prepend(str(tmp_path / "scripts"))
    project = tmp_path / "crossgrain"
    project.mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname="crossgrain"\nversion="0.1.0"\n', newline="\n"
    )

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(tmp_path), *args],
            check=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
        ).stdout.strip()

    git("init", "-q")
    git("config", "core.autocrlf", "false")
    git("config", "user.email", "crossgrain@example.invalid")
    git("config", "user.name", "Crossgrain Test")
    git("add", ".")
    git("commit", "-qm", "feat: first release")
    git("tag", "-a", "v0.1.0", "-m", "release")
    head = git("rev-parse", "HEAD")
    dist = tmp_path / "release-artifacts/dist"
    dist.mkdir(parents=True)
    (dist / "package.whl").write_bytes(b"wheel")
    (dist / "package.tar.gz").write_bytes(b"sdist")
    monkeypatch.setenv(
        "CROSSGRAIN_OUTPUT_CHANGELOG", str(tmp_path / "release-artifacts/CHANGELOG.md")
    )
    monkeypatch.setenv("CROSSGRAIN_INPUT_DISTRIBUTIONS", str(dist))
    monkeypatch.setenv("CROSSGRAIN_RELEASE_SHA", head)
    monkeypatch.setenv("CROSSGRAIN_RELEASE_REF", "refs/tags/v0.1.0")
    monkeypatch.setenv("CROSSGRAIN_REHEARSAL", "false")
    return tmp_path


def run_notes(root, monkeypatch):
    module = runpy.run_path(str(root / "scripts/release_notes.py"))
    real_run = subprocess.run

    def fake_run(args, *a, **kw):
        if args[0] == "convco":
            Path(args[args.index("--output") + 1]).write_text(
                "# Changelog\n\n## v0.1.0\n", newline="\n"
            )
            return subprocess.CompletedProcess(args, 0)
        return real_run(args, *a, **kw)

    monkeypatch.setattr(subprocess, "run", fake_run)
    module["main"]()


def test_real_release_requires_matching_tag_and_sha(release_repo, monkeypatch):
    run_notes(release_repo, monkeypatch)
    assert "v0.1.0" in (release_repo / "release-artifacts/CHANGELOG.md").read_text()


@pytest.mark.parametrize(
    ("variable", "value", "message"),
    [
        ("CROSSGRAIN_RELEASE_REF", "refs/heads/main", "publishing requires"),
        ("CROSSGRAIN_RELEASE_REF", "refs/tags/v0.2.0", "publishing requires"),
        ("CROSSGRAIN_RELEASE_SHA", "0" * 40, "checked-out commit"),
        ("CROSSGRAIN_RELEASE_SHA", "", "publishing requires"),
        ("CROSSGRAIN_REHEARSAL", "maybe", "must be true or false"),
    ],
)
def test_invalid_release_inputs_fail_closed(
    release_repo, monkeypatch, variable, value, message
):
    monkeypatch.setenv(variable, value)
    with pytest.raises(SystemExit, match=message):
        run_notes(release_repo, monkeypatch)
    assert not (release_repo / "release-artifacts/CHANGELOG.md").exists()


def test_rehearsal_may_use_branch_without_tag(release_repo, monkeypatch):
    monkeypatch.setenv("CROSSGRAIN_REHEARSAL", "true")
    monkeypatch.setenv("CROSSGRAIN_RELEASE_REF", "refs/heads/main")
    run_notes(release_repo, monkeypatch)
    assert (release_repo / "release-artifacts/CHANGELOG.md").is_file()


def test_missing_distribution_blocks_release_notes(release_repo, monkeypatch):
    (release_repo / "release-artifacts/dist/package.whl").unlink()
    with pytest.raises(SystemExit, match="exactly one nonempty"):
        run_notes(release_repo, monkeypatch)
    assert not (release_repo / "release-artifacts/CHANGELOG.md").exists()


def test_annotated_tag_object_sha_is_peeled_to_commit(release_repo, monkeypatch):
    tag_object = subprocess.run(
        ["git", "-C", str(release_repo), "rev-parse", "refs/tags/v0.1.0"],
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    ).stdout.strip()
    monkeypatch.setenv("CROSSGRAIN_RELEASE_SHA", tag_object)
    run_notes(release_repo, monkeypatch)
    assert (release_repo / "release-artifacts/CHANGELOG.md").is_file()


@pytest.mark.parametrize("value", ["TRUE", "1", "yes", "", "false "])
def test_rehearsal_requires_exact_literal(release_repo, monkeypatch, value):
    monkeypatch.setenv("CROSSGRAIN_REHEARSAL", value)
    with pytest.raises(SystemExit, match="CROSSGRAIN_REHEARSAL must be true or false"):
        run_notes(release_repo, monkeypatch)
    assert not (release_repo / "release-artifacts/CHANGELOG.md").exists()


@pytest.mark.parametrize(
    "name", ["CROSSGRAIN_INPUT_DISTRIBUTIONS", "CROSSGRAIN_OUTPUT_CHANGELOG"]
)
def test_missing_artifact_environment_fails_closed(release_repo, monkeypatch, name):
    monkeypatch.delenv(name)
    with pytest.raises(SystemExit, match=f"{name} is required"):
        run_notes(release_repo, monkeypatch)
    assert not (release_repo / "release-artifacts/CHANGELOG.md").exists()


def test_release_settings_are_typed_and_ignore_dotenv(release_repo, monkeypatch):
    monkeypatch.chdir(release_repo)
    (release_repo / ".env").write_text("CROSSGRAIN_REHEARSAL=maybe\n", newline="\n")
    monkeypatch.delenv("CROSSGRAIN_REHEARSAL")
    module = runpy.run_path(str(release_repo / "scripts/release_notes.py"))
    settings = module["load_release_settings"]()
    assert settings.rehearsal == "true"
    assert settings.input_distributions == release_repo / "release-artifacts/dist"
    assert isinstance(settings.input_distributions, Path)
    assert isinstance(settings.output_changelog, Path)


def test_copied_release_notes_entry_point_loads_utilities(release_repo):
    import sys

    result = subprocess.run(
        [sys.executable, str(release_repo / "scripts/release_notes.py")],
        cwd=release_repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (release_repo / "release-artifacts/CHANGELOG.md").read_text().strip()


@pytest.mark.parametrize(
    "variable", ["CROSSGRAIN_INPUT_DISTRIBUTIONS", "CROSSGRAIN_OUTPUT_CHANGELOG"]
)
def test_unsafe_paths_rejected_before_changelog_is_touched(
    release_repo, monkeypatch, variable
):
    output = release_repo / "release-artifacts/CHANGELOG.md"
    output.write_text("keep existing notes", newline="\n")
    monkeypatch.setenv(variable, str(release_repo / "elsewhere"))
    with pytest.raises(SystemExit, match="unexpected or unsafe"):
        run_notes(release_repo, monkeypatch)
    assert output.read_text() == "keep existing notes"
