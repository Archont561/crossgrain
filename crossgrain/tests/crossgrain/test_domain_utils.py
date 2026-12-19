"""Properties of shared naming and workspace-boundary helpers."""

import os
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
path_segments = st.lists(st.sampled_from(["alpha", "beta", ".", ".."]), max_size=8)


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


@given(path_segments)
def test_safe_path_never_returns_a_path_outside_workspace(segments):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "workspace"
        base = root / "nested"
        base.mkdir(parents=True)
        text = "/".join(segments)
        resolved = (base / text).resolve()

        if resolved.is_relative_to(root.resolve()):
            assert safe_path(base, text, root) == resolved
        else:
            with pytest.raises(CrossgrainError, match="escapes workspace"):
                safe_path(base, text, root)


@given(
    st.text(alphabet=string.ascii_lowercase + string.digits, min_size=1, max_size=12)
)
def test_safe_path_rejects_absolute_paths_outside_workspace(name):
    with tempfile.TemporaryDirectory() as directory:
        tmp_path = Path(directory)
        root = tmp_path / "workspace"
        root.mkdir()
        outside = tmp_path / "outside" / name

        with pytest.raises(CrossgrainError, match="escapes workspace"):
            safe_path(root, str(outside), root)


@pytest.mark.skipif(os.name != "nt", reason="Windows path syntax")
@given(
    st.text(alphabet=string.ascii_lowercase + string.digits, min_size=1, max_size=12)
)
def test_safe_path_rejects_windows_backslash_traversal(name):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "workspace"
        base = root / "nested"
        base.mkdir(parents=True)

        with pytest.raises(CrossgrainError, match="escapes workspace"):
            safe_path(base, f"..\\..\\{name}", root)


@pytest.mark.skipif(os.name != "nt", reason="Windows drive path syntax")
@given(
    st.text(alphabet=string.ascii_lowercase + string.digits, min_size=1, max_size=12)
)
def test_safe_path_rejects_outside_drive_paths(name):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "workspace"
        root.mkdir()
        outside = f"{root.drive}\\{name}"

        with pytest.raises(CrossgrainError, match="escapes workspace"):
            safe_path(root, outside, root)


@given(st.lists(st.text()))
@example(["a", "b"])
def test_string_list_accepts_any_list_of_strings(values):
    assert string_list(values, "tags") == values


non_string_values = st.one_of(
    st.integers(),
    st.floats(allow_nan=True, allow_infinity=True),
    st.none(),
    st.booleans(),
    st.binary(),
    st.lists(st.text()),
    st.dictionaries(st.text(), st.text()),
    st.tuples(st.text()),
)


@given(st.lists(st.text()), non_string_values)
@example(["a"], 2)
@example(["name"], {"key": "value"})
def test_string_list_rejects_non_string_entries(values, invalid):
    with pytest.raises(CrossgrainError, match="tags must be an array of strings"):
        string_list([*values, invalid], "tags")
