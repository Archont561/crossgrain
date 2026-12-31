"""Prove each architecture contract detects a violation in isolation."""

from pathlib import Path

import pytest

ROOT = next(
    p / "."
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain/src/crossgrain").is_dir()
)


@pytest.fixture
def isolated_package(isolated_import_package):
    return isolated_import_package(
        ROOT / "crossgrain/src" / "crossgrain", ROOT / "crossgrain/pyproject.toml"
    )


@pytest.mark.parametrize(
    ("module", "bad_import", "contract"),
    [
        (
            "services/graph.py",
            "import narthex",
            "Services never depend on presentation",
        ),
        ("services/cache.py", "import subprocess", "Services use process adapters"),
        (
            "adapters/git.py",
            "import crossgrain.services.planning",
            "Adapters do not depend",
        ),
        (
            "domain.py",
            "import crossgrain.services.graph",
            "Domain and settings do not depend",
        ),
        (
            "cli/project.py",
            "import crossgrain.adapters.git",
            "CLI depends on Crossgrain services",
        ),
        (
            "domain.py",
            "import subprocess",
            "Domain and settings do not import subprocess",
        ),
    ],
)
def test_each_contract_rejects_forbidden_imports(
    isolated_package, module, bad_import, contract
):
    root, run_contracts = isolated_package
    with (root / "src" / "crossgrain" / module).open("a") as file:
        file.write(f"\n{bad_import}\n")
    result = run_contracts()
    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        contract in line and "BROKEN" in line for line in result.stdout.splitlines()
    ), result.stdout + result.stderr


def test_services_cannot_reach_cli_framework_transitively(isolated_package):
    root, run_contracts = isolated_package
    (root / "src/crossgrain/helper_violation.py").write_text("import narthex\n")
    with (root / "src/crossgrain/services/graph.py").open("a") as file:
        file.write("\nimport crossgrain.helper_violation\n")
    result = run_contracts()
    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        "Services never depend on presentation" in line and "BROKEN" in line
        for line in result.stdout.splitlines()
    ), result.stdout + result.stderr


def test_service_adapter_and_cli_service_imports_are_allowed(isolated_package):
    root, run_contracts = isolated_package
    with (root / "src/crossgrain/services/graph.py").open("a") as file:
        file.write("\nimport crossgrain.adapters.git\n")
    with (root / "src/crossgrain/cli/project.py").open("a") as file:
        file.write("\nimport crossgrain.services.changes\n")
    result = run_contracts()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "7 kept, 0 broken" in result.stdout
