"""Properties of shared naming and workspace-boundary helpers."""

import string
import tempfile
from pathlib import Path

import pytest
from crossgrain.domain_utils import safe_path, string_list, token
from crossgrain.errors import CrossgrainError
from hypothesis import example, given
from hypothesis import strategies as st


@given(st.text())
@example("core-build/output")
def test_token_normalizes_and_is_idempotent(value):
    result = token(value)
    assert result == "".join(
        char.upper() if char in string.ascii_letters + string.digits else "_"
        for char in value
    )
    assert len(result) == len(value)
    assert all(char in string.ascii_uppercase + string.digits + "_" for char in result)
    assert token(result) == result


components = st.lists(
    st.text(
        alphabet=string.ascii_lowercase + string.digits + "_-", min_size=1, max_size=12
    ),
    min_size=1,
    max_size=5,
)


@given(components)
@example(["inside"])
def test_safe_path_accepts_relative_workspace_paths(parts):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        assert safe_path(root, "/".join(parts), root) == root.joinpath(*parts)


@given(components)
@example(["outside"])
def test_safe_path_rejects_paths_escaping_workspace(parts):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve() / "workspace"
        root.mkdir()
        with pytest.raises(CrossgrainError, match="escapes workspace"):
            safe_path(root, "../" + "/".join(parts), root)


@given(st.lists(st.text()))
@example(["a", "b"])
def test_string_list_accepts_any_list_of_strings(values):
    assert string_list(values, "tags") == values


@given(st.lists(st.text()), st.one_of(st.integers(), st.none(), st.booleans()))
@example(["a"], 2)
def test_string_list_rejects_non_string_entries(values, invalid):
    with pytest.raises(CrossgrainError, match="tags must be an array of strings"):
        string_list([*values, invalid], "tags")
