import pytest
from crossgrain.errors import CrossgrainError


def test_domain_error_preserves_message_and_is_catchable():
    with pytest.raises(CrossgrainError, match="invalid workspace"):
        raise CrossgrainError("invalid workspace")
