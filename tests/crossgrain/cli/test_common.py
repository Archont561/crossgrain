import pytest
from crossgrain.cli.common import checked, not_implemented
from crossgrain.errors import CrossgrainError
from narthex import NarthexError


def test_checked_translates_domain_errors(capsys):
    @checked
    def fail():
        raise CrossgrainError("bad workspace")

    with pytest.raises(NarthexError) as error:
        fail()
    assert "bad workspace" in str(error.value)


def test_unimplemented_commands_fail_without_success(capsys):
    with pytest.raises(NarthexError) as error:
        not_implemented("publish")
    assert "not implemented" in str(error.value)
