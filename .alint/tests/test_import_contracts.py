"""Prove each architecture contract detects a violation in isolation."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = next(
    p / "crossgrain"
    for p in Path(__file__).resolve().parents
    if (p / "crossgrain/src/crossgrain").is_dir()
)


@pytest.fixture
def isolated_package(tmp_path):
    lint = shutil.which("lint-imports")
    if not lint:
        pytest.skip("import-linter is a development dependency")
    shutil.copytree(
        ROOT / "src" / "crossgrain",
        tmp_path / "src" / "crossgrain",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(ROOT / ".importlinter", tmp_path / ".importlinter")
    return tmp_path, lint


def run_contracts(root, lint):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    return subprocess.run(
        [lint, ".importlinter", "--no-cache"],
        check=False,
        cwd=root,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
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
    root, lint = isolated_package
    with (root / "src" / "crossgrain" / module).open("a") as file:
        file.write(f"\n{bad_import}\n")
    result = run_contracts(root, lint)
    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        contract in line and "BROKEN" in line for line in result.stdout.splitlines()
    ), result.stdout + result.stderr


def test_services_cannot_reach_cli_framework_transitively(isolated_package):
    root, lint = isolated_package
    (root / "src/crossgrain/helper_violation.py").write_text("import narthex\n")
    with (root / "src/crossgrain/services/graph.py").open("a") as file:
        file.write("\nimport crossgrain.helper_violation\n")
    result = run_contracts(root, lint)
    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        "Services never depend on presentation" in line and "BROKEN" in line
        for line in result.stdout.splitlines()
    ), result.stdout + result.stderr


def test_service_adapter_and_cli_service_imports_are_allowed(isolated_package):
    root, lint = isolated_package
    with (root / "src/crossgrain/services/graph.py").open("a") as file:
        file.write("\nimport crossgrain.adapters.git\n")
    with (root / "src/crossgrain/cli/project.py").open("a") as file:
        file.write("\nimport crossgrain.services.changes\n")
    result = run_contracts(root, lint)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "6 kept, 0 broken" in result.stdout
