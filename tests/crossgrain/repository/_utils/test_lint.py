"""Verify complete-tree shell discovery and CI's actual ShellCheck invocation."""

import importlib
import subprocess
from pathlib import Path

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "src/crossgrain/repository/commands/linting.py").is_file()
)


def test_full_tree_shellcheck_detects_nested_and_extensionless_scripts(
    tmp_path, monkeypatch
):
    monkeypatch.syspath_prepend(str(ROOT / "src"))
    from crossgrain.repository.commands import linting

    monkeypatch.setattr(linting, "ROOT", tmp_path)
    for name in (
        "scripts/check.sh",
        "scripts/helper.bash",
        "project/demo/scripts/run",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\nprintf '%s\\n' \"$1\"\n", newline="\n")
    (tmp_path / ".github/workflows").mkdir(parents=True)
    ignored = tmp_path / "node_modules/vendor/bad.sh"
    ignored.parent.mkdir(parents=True)
    ignored.write_text("#!/bin/sh\nprintf '%s\\n' $1\n", newline="\n")
    commands = []
    actual_run = subprocess.run

    def run(args, **kwargs):
        commands.append(args)
        if args[0] == "shellcheck":
            return actual_run(args, **kwargs)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(
        importlib.import_module("crossgrain.repository._utils.lint").subprocess,
        "run",
        run,
    )
    assert linting.lint_repo().code == 0
    shell = next(args for args in commands if args[0] == "shellcheck")
    assert set(shell[2:]) == {
        "./scripts/check.sh",
        "./scripts/helper.bash",
        "./project/demo/scripts/run",
    }
    (tmp_path / "project/demo/scripts/run").write_text(
        "#!/bin/sh\nprintf '%s\\n' $1\n", newline="\n"
    )
    assert linting.lint_repo().code == 1


def test_full_tree_ignores_tox_environment_symlinks(tmp_path, monkeypatch):
    import sys

    import pytest

    if sys.platform == "win32":
        pytest.skip("symlink creation is not universally permitted on Windows")
    monkeypatch.syspath_prepend(str(ROOT / "src"))
    from crossgrain.repository.commands import linting

    monkeypatch.setattr(linting, "ROOT", tmp_path)
    monkeypatch.setattr(linting, "run_checks", lambda checks, *, cwd, verbose: 0)
    (tmp_path / ".github/workflows").mkdir(parents=True)
    target = tmp_path / "target"
    target.write_text("#!/bin/sh\necho safe\n", newline="\n")
    generated_python = tmp_path / ".tox/platform/bin/python"
    generated_python.parent.mkdir(parents=True)
    generated_python.symlink_to(target)
    isolock_script = tmp_path / ".isolock/bin/isolock"
    isolock_script.parent.mkdir(parents=True)
    isolock_script.symlink_to(target)
    assert linting.lint_repo().code == 0


def test_full_tree_rejects_shell_script_symlink(tmp_path, monkeypatch):
    import sys

    import pytest

    if sys.platform == "win32":
        pytest.skip("symlink creation is not universally permitted on Windows")
    monkeypatch.syspath_prepend(str(ROOT / "src"))
    from crossgrain.repository.commands import linting

    monkeypatch.setattr(linting, "ROOT", tmp_path)
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / "target").write_text("#!/bin/sh\necho safe\n", newline="\n")
    (tmp_path / "link.sh").symlink_to("target")
    assert linting.lint_repo().code == 2
