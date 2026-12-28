from crossgrain_github import __version__


def test_package_has_independent_version() -> None:
    assert __version__ == "0.1.0"
