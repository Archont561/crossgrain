"""Verify and publish repository release artifacts."""

import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from packaging.utils import (
    canonicalize_name,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import Version

from .environment import CommitOutputEnvironment, ReleaseEnvironment


def command(root: Path, *args: str) -> str:
    return subprocess.run(
        args, cwd=root, check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


def output_commit(root: Path) -> None:
    output = CommitOutputEnvironment().output
    if not output:
        raise SystemExit("GITHUB_OUTPUT is required")
    commit = command(root, "git", "rev-parse", "--verify", "HEAD^{commit}")
    if not re.fullmatch(r"[0-9a-f]{40,64}", commit):
        raise SystemExit("invalid checked-out commit")
    with open(output, "a", encoding="utf-8") as file:
        file.write(f"commit={commit}\n")


def validate_release_context(settings: ReleaseEnvironment) -> None:
    if not re.fullmatch(r"[0-9a-f]{40,64}", settings.expected_commit):
        raise SystemExit("EXPECTED_COMMIT must be a full lowercase commit SHA")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", settings.github_repository):
        raise SystemExit("invalid GitHub repository")
    if (
        not re.fullmatch(r"v\d+\.\d+\.\d+", settings.github_ref_name)
        or settings.github_ref != f"refs/tags/{settings.github_ref_name}"
    ):
        raise SystemExit("a stable version tag ref is required")


def project_metadata(root: Path, settings: ReleaseEnvironment) -> dict:
    metadata = tomllib.loads(
        (root / "packages/crossgrain/pyproject.toml").read_text(encoding="utf-8")
    )["project"]
    if settings.github_ref_name != f"v{metadata['version']}":
        raise SystemExit("tag does not match the package version")
    return metadata


def verify_release_commits(root: Path, settings: ReleaseEnvironment) -> None:
    if (
        command(root, "git", "rev-parse", "--verify", "HEAD^{commit}")
        != settings.expected_commit
    ):
        raise SystemExit("checked-out commit does not match the built commit")
    live_commit = command(
        root,
        "gh",
        "api",
        f"repos/{settings.github_repository}/commits/{settings.github_ref_name}",
        "--jq",
        ".sha",
    )
    if live_commit != settings.expected_commit:
        raise SystemExit("release tag no longer resolves to the built commit")


def release_artifacts(root: Path) -> list[Path]:
    artifacts = root / "release-artifacts"
    dist = artifacts / "dist"
    notes = artifacts / "CHANGELOG.md"
    if artifacts.is_symlink() or dist.is_symlink() or not dist.is_dir():
        raise SystemExit("missing or unsafe artifacts directory")
    entries = list(dist.iterdir())
    wheels = [p for p in entries if p.name.endswith(".whl")]
    sdists = [p for p in entries if p.name.endswith(".tar.gz")]
    if len(entries) != 2 or len(wheels) != 1 or len(sdists) != 1:
        raise SystemExit("expected exactly one wheel and one source distribution")
    files = [wheels[0], sdists[0], notes]
    if any(p.is_symlink() or not p.is_file() or p.stat().st_size == 0 for p in files):
        raise SystemExit("release artifacts must be nonempty regular files")
    return files


def conda_artifacts(root: Path) -> list[Path]:
    conda_dir = root / "release-artifacts" / "conda"
    if not conda_dir.exists():
        return []
    if conda_dir.is_symlink() or not conda_dir.is_dir():
        raise SystemExit("unsafe conda artifacts directory")
    packages = sorted(p for p in conda_dir.rglob("*.conda") if p.is_file())
    if any(p.is_symlink() or p.stat().st_size == 0 for p in packages):
        raise SystemExit("conda artifacts must be nonempty regular files")
    return packages


def validate_distribution_names(files: list[Path], metadata: dict) -> None:
    wheel, sdist = files[:2]
    try:
        wheel_name, wheel_version, *_ = parse_wheel_filename(wheel.name)
        sdist_name, sdist_version = parse_sdist_filename(sdist.name)
        wanted = (canonicalize_name(metadata["name"]), Version(metadata["version"]))
    except (ValueError, TypeError) as exc:
        raise SystemExit("invalid distribution filename or package metadata") from exc
    if (wheel_name, wheel_version) != wanted or (sdist_name, sdist_version) != wanted:
        raise SystemExit("distribution filenames do not match the package")


def verify(root: Path) -> tuple[str, str, list[Path]]:
    settings = ReleaseEnvironment()
    validate_release_context(settings)
    metadata = project_metadata(root, settings)
    verify_release_commits(root, settings)
    files = release_artifacts(root)
    validate_distribution_names(files, metadata)
    print(
        f"Verified {settings.github_ref_name} at {settings.expected_commit} and release artifacts"
    )
    return settings.github_repository, settings.github_ref_name, files


def publish_github(root: Path) -> None:
    repository, tag, files = verify(root)
    conda = conda_artifacts(root)
    subprocess.run(
        [
            "gh",
            "release",
            "create",
            tag,
            *(str(p) for p in files),
            *(str(p) for p in conda),
            "--repo",
            repository,
            "--verify-tag",
            "--title",
            tag,
            "--notes-file",
            str(files[2]),
        ],
        cwd=root,
        check=True,
    )


def conda_build(root: Path) -> None:
    conda_dir = root / "release-artifacts" / "conda"
    conda_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pixi", "global", "install", "rattler-build"], cwd=root, check=True)
    subprocess.run(
        [
            "rattler-build",
            "build",
            "--recipe",
            "packages/crossgrain/recipe.yaml",
            "--output-dir",
            str(conda_dir),
            "-c",
            "conda-forge",
        ],
        cwd=root,
        check=True,
    )
    packages = sorted(conda_dir.rglob("*.conda"))
    if len(packages) != 1:
        raise SystemExit(f"expected exactly one conda package, found {len(packages)}")
    checksums = []
    for p in packages:
        digest = __import__("hashlib").sha256(p.read_bytes()).hexdigest()
        rel = p.relative_to(conda_dir).as_posix()
        checksums.append(f"{digest}  {rel}\n")
    (conda_dir / "SHA256SUMS").write_text("".join(sorted(checksums)), encoding="utf-8")
    print((conda_dir / "SHA256SUMS").read_text(encoding="utf-8"), end="")


def smoke(root: Path) -> None:
    dist = root / "release-artifacts" / "dist"
    wheels = sorted(dist.glob("crossgrain-*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"expected exactly one wheel, found {len(wheels)}")
    wheel = wheels[0]
    with tempfile.TemporaryDirectory() as tmp:
        venv_dir = Path(tmp) / "venv"
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
        if os.name == "nt":
            python = venv_dir / "Scripts" / "python.exe"
            crossgrain = venv_dir / "Scripts" / "crossgrain.exe"
        else:
            python = venv_dir / "bin" / "python"
            crossgrain = venv_dir / "bin" / "crossgrain"
        subprocess.run(
            [str(python), "-m", "pip", "install", "--upgrade", "pip"], check=True
        )
        subprocess.run([str(python), "-m", "pip", "install", str(wheel)], check=True)
        subprocess.run([str(crossgrain), "--help"], check=True)
        subprocess.run(
            [
                str(python),
                "-c",
                "import crossgrain; print('crossgrain ' + crossgrain.__version__)",
            ],
            check=True,
        )


def publish_prefix(
    root: Path,
    *,
    release_tag: str | None = None,
    github_repository: str | None = None,
) -> None:
    conda_dir = root / "release-artifacts" / "conda"
    packages = sorted(p for p in conda_dir.rglob("*.conda") if p.is_file())
    if len(packages) != 1:
        tag = (release_tag or "").strip()
        repository = (github_repository or "").strip()
        if not tag or not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
            raise SystemExit(
                f"expected exactly one conda package, found {len(packages)}"
            )
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise SystemExit("invalid GitHub repository")
        conda_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "gh",
                "release",
                "download",
                tag,
                "--repo",
                repository,
                "--pattern",
                "*.conda",
                "--dir",
                str(conda_dir),
            ],
            cwd=root,
            check=True,
        )
        packages = sorted(p for p in conda_dir.rglob("*.conda") if p.is_file())
        if len(packages) != 1:
            raise SystemExit(
                f"expected exactly one conda package, found {len(packages)}"
            )
    subprocess.run(["pixi", "global", "install", "rattler-build"], cwd=root, check=True)
    subprocess.run(
        [
            "rattler-build",
            "upload",
            "prefix",
            "-c",
            "archont561/archont561",
            str(packages[0]),
            "--generate-attestation",
        ],
        cwd=root,
        check=True,
    )
