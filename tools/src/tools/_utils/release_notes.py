"""Validate release context and generate repository release notes."""

import re
import subprocess
import tomllib
from pathlib import Path

from crossgrain.task_context import TaskContext, TaskContextError
from pydantic import ValidationError

from .environment import ReleaseNotesEnvironment
from .git import git


def load_release_settings() -> ReleaseNotesEnvironment:
    try:
        settings = ReleaseNotesEnvironment()
    except ValidationError as exc:
        if any(error["loc"] == ("CROSSGRAIN_REHEARSAL",) for error in exc.errors()):
            raise SystemExit("CROSSGRAIN_REHEARSAL must be true or false") from exc
        raise SystemExit("invalid release environment") from exc
    return settings


def load_task_context() -> TaskContext:
    try:
        return TaskContext.from_env()
    except TaskContextError as exc:
        raise SystemExit(str(exc)) from exc


def validate_release_ref(root: Path, settings: ReleaseNotesEnvironment) -> str:
    rehearsal = settings.rehearsal
    ref = settings.release_ref
    expected_sha = settings.release_sha
    head = git(root, "rev-parse", "--verify", "HEAD^{commit}")
    if expected_sha:
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}", expected_sha):
            raise SystemExit("invalid expected release SHA")
        try:
            expected_commit = git(
                root,
                "rev-parse",
                "--verify",
                "--end-of-options",
                f"{expected_sha}^{{commit}}",
            )
        except subprocess.CalledProcessError as exc:
            raise SystemExit(
                "checked-out commit does not match the requested release commit"
            ) from exc
        if expected_commit != head:
            raise SystemExit(
                "checked-out commit does not match the requested release commit"
            )
    version = tomllib.loads((root / "packages/crossgrain/pyproject.toml").read_text())[
        "project"
    ]["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit(
            "release workflow currently supports stable X.Y.Z versions only"
        )
    if rehearsal == "false":
        if not expected_sha or ref != f"refs/tags/v{version}":
            raise SystemExit(
                f"publishing requires ref refs/tags/v{version} and an expected commit SHA"
            )
        tag_commit = git(root, "rev-parse", "--verify", f"{ref}^{{commit}}")
        if tag_commit != head:
            raise SystemExit("release tag does not point to the checked-out commit")
    return head


def validate_distributions(root: Path, context: TaskContext) -> Path:
    try:
        dist = context.input("distributions").path
    except TaskContextError as exc:
        raise SystemExit(str(exc)) from exc
    if (
        dist != root / "release-artifacts/dist"
        or dist.parent.is_symlink()
        or dist.is_symlink()
        or not dist.resolve().is_relative_to(root)
    ):
        raise SystemExit("unexpected or unsafe distribution input path")
    wheels, sdists = list(dist.glob("*.whl")), list(dist.glob("*.tar.gz"))
    if (
        len(wheels) != 1
        or len(sdists) != 1
        or len(list(dist.iterdir())) != 2
        or any(p.stat().st_size == 0 for p in (*wheels, *sdists))
    ):
        raise SystemExit(
            "build must provide exactly one nonempty wheel and source distribution"
        )
    return dist


def validate_changelog_output(root: Path, context: TaskContext) -> Path:
    try:
        output = context.output("changelog").path
    except TaskContextError as exc:
        raise SystemExit(str(exc)) from exc
    if (
        output != root / "release-artifacts/CHANGELOG.md"
        or output.parent.is_symlink()
        or output.is_symlink()
        or not output.resolve().is_relative_to(root)
    ):
        raise SystemExit("unexpected or unsafe changelog output path")
    return output


def generate_changelog(root: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.unlink(missing_ok=True)
    subprocess.run(
        [
            "convco",
            "changelog",
            "--max-versions",
            "1",
            "--no-links",
            "--output",
            str(output),
            "HEAD",
        ],
        cwd=root,
        check=True,
    )
    if not output.is_file() or not output.read_text().strip():
        raise SystemExit("convco generated empty release notes")
