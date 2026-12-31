"""Typed repository workflow inputs use explicit environment aliases."""

from crossgrain.repository._utils.environment import (
    CIEnvironment,
    ReleaseNotesEnvironment,
)


def test_ci_environment_normalizes_empty_optional_paths(monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_EVENT_PATH", "")
    monkeypatch.setenv("GITHUB_OUTPUT", "")
    environment = CIEnvironment()
    assert environment.event_name == "push"
    assert environment.event_path is None
    assert environment.output is None


def test_release_notes_environment_isolated_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("CROSSGRAIN_REHEARSAL=false\n")
    monkeypatch.delenv("CROSSGRAIN_REHEARSAL", raising=False)
    assert ReleaseNotesEnvironment().rehearsal == "true"
