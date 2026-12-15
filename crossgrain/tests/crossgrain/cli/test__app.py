from crossgrain.cli import app
from crossgrain.cli._app import app as root_app
from typer.testing import CliRunner


def test_command_modules_register_on_shared_root_application():
    assert root_app is app
    result = CliRunner().invoke(root_app, ["--help"])
    assert result.exit_code == 0
    assert all(
        name in result.stdout for name in ("validate", "project", "check", "run")
    )
