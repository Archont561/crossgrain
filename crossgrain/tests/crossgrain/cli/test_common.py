import pytest
import typer
from crossgrain.cli.common import checked, not_implemented
from crossgrain.errors import CrossgrainError


def test_checked_translates_domain_errors(capsys):
    @checked
    def fail():
        raise CrossgrainError("bad workspace")

    with pytest.raises(typer.Exit) as error:
        fail()
    assert error.value.exit_code == 1
    assert "bad workspace" in capsys.readouterr().err


def test_unimplemented_commands_fail_without_success(capsys):
    with pytest.raises(typer.Exit) as error:
        not_implemented("publish")
    assert error.value.exit_code == 1
    assert "not implemented" in capsys.readouterr().err
