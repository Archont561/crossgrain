"""A two-project temporary workspace for mutation, impact and check tests."""

import pytest


@pytest.fixture
def harbor_workspace_factory(tmp_path, monkeypatch):
    """Write the shared Harbor workspace shell for service CLI tests."""
    import tomlkit

    monkeypatch.chdir(tmp_path)

    def build(*, projects=()):
        manifest = {
            "workspace": {
                "name": "Harbor",
                "projects": list(projects),
                "metadata": {"team": "Mariners"},
            }
        }
        (tmp_path / "crossgrain.toml").write_text(tomlkit.dumps(manifest))
        return tmp_path

    return build


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "crossgrain.toml").write_text("""# root comment
[workspace]
name = "sample"
projects = [
  "packages/*", # existing project glob
]
""")
    for name in ("alpha", "beta"):
        directory = tmp_path / "packages" / name
        directory.mkdir(parents=True)
        (directory / "crossgrain.toml").write_text(
            f'# {name} comment\n[project]\nname = "{name}"\n'
        )
    return tmp_path
