from pathlib import Path

from crossgrain.services.release import ReleaseService
from crossgrain.services.workspace import WorkspaceService


def make_workspace(tmp_path: Path):
    (tmp_path / "crossgrain.toml").write_text(
        """[workspace]
name = "sample"
projects = ["pkg"]

[[release.units]]
name = "pkg"
strategy = "fixed"
version = "0.1.0"
projects = ["pkg"]

[[release.units.manifests]]
path = "pkg/pyproject.toml"
kind = "pyproject"

[[release.units.manifests]]
path = "pkg/src/pkg/__init__.py"
kind = "python-module"

[[release.units.manifests]]
path = "recipe/recipe.yaml"
kind = "rattler-recipe"
""",
        encoding="utf-8",
    )
    pkg = tmp_path / "pkg"
    (pkg / "src/pkg").mkdir(parents=True)
    (pkg / "crossgrain.toml").write_text('[project]\nname = "pkg"\n', encoding="utf-8")
    (pkg / "pyproject.toml").write_text(
        '[project]\nname = "pkg"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    (pkg / "src/pkg/__init__.py").write_text(
        '__version__ = "0.1.0"\n', encoding="utf-8"
    )
    recipe = tmp_path / "recipe"
    recipe.mkdir()
    (recipe / "recipe.yaml").write_text(
        'context:\n  name: pkg\n  version: "0.1.0"\n', encoding="utf-8"
    )
    return WorkspaceService().load(tmp_path)


def test_status_reports_in_sync(tmp_path):
    ws = make_workspace(tmp_path)
    statuses = ReleaseService(ws).status()
    assert len(statuses) == 1
    assert statuses[0].name == "pkg"
    assert statuses[0].in_sync is True
    assert [m.version for m in statuses[0].manifests] == ["0.1.0", "0.1.0", "0.1.0"]


def test_bump_updates_config_and_manifests(tmp_path):
    ws = make_workspace(tmp_path)
    _unit, new_version, changes = ReleaseService(ws).bump("pkg", "minor")
    assert new_version == "0.2.0"
    assert {c.path for c in changes} == {
        "crossgrain.toml",
        "pkg/pyproject.toml",
        "pkg/src/pkg/__init__.py",
        "recipe/recipe.yaml",
    }
    assert 'version = "0.2.0"' in (tmp_path / "crossgrain.toml").read_text(
        encoding="utf-8"
    )
    assert 'version = "0.2.0"' in (tmp_path / "pkg/pyproject.toml").read_text(
        encoding="utf-8"
    )
    assert '__version__ = "0.2.0"' in (tmp_path / "pkg/src/pkg/__init__.py").read_text(
        encoding="utf-8"
    )
    assert 'version: "0.2.0"' in (tmp_path / "recipe/recipe.yaml").read_text(
        encoding="utf-8"
    )


def test_stamp_resyncs_drifted_manifest(tmp_path):
    ws = make_workspace(tmp_path)
    manifest = tmp_path / "pkg/pyproject.toml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace("0.1.0", "0.0.9"), encoding="utf-8"
    )
    statuses = ReleaseService(ws).status()
    assert statuses[0].in_sync is False
    changes = ReleaseService(ws).stamp("pkg")
    assert [c.path for c in changes] == ["pkg/pyproject.toml"]
    statuses = ReleaseService(ws).status()
    assert statuses[0].in_sync is True
