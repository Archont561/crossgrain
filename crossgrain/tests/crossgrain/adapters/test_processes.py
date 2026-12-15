import os
import shlex
import subprocess
import sys

from crossgrain.adapters.processes import run_shell


def shell_command(*args):
    return subprocess.list2cmdline(args) if os.name == "nt" else shlex.join(args)


def test_shell_receives_working_directory_and_environment(tmp_path):
    command = shell_command(
        sys.executable,
        "-c",
        'import os,pathlib; pathlib.Path("out").write_text(os.environ["CROSSGRAIN_TEST_VALUE"])',
    )
    assert (
        run_shell(command, tmp_path, {**os.environ, "CROSSGRAIN_TEST_VALUE": "hello"})
        == 0
    )
    assert (tmp_path / "out").read_text() == "hello"


def test_shell_propagates_exit_status(tmp_path):
    command = shell_command(sys.executable, "-c", "import sys; sys.exit(7)")
    assert run_shell(command, tmp_path, dict(os.environ)) == 7
