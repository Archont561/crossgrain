"""Typed environment inputs for repository automation scripts."""

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class CIEnvironment(BaseSettings):
    """GitHub inputs are optional so local and unknown events run full checks."""

    model_config = SettingsConfigDict(case_sensitive=True, env_file=None)

    event_name: str = Field(default="", validation_alias="GITHUB_EVENT_NAME")
    event_path: Path | None = Field(default=None, validation_alias="GITHUB_EVENT_PATH")
    output: Path | None = Field(default=None, validation_alias="GITHUB_OUTPUT")

    @field_validator("event_path", "output", mode="before")
    @classmethod
    def empty_path_is_absent(cls, value):
        return None if value == "" else value


class CommitOutputEnvironment(BaseSettings):
    """Only the output-commit operation requires a GitHub output path."""

    model_config = SettingsConfigDict(case_sensitive=True, env_file=None)

    output: Path | None = Field(default=None, validation_alias="GITHUB_OUTPUT")

    @field_validator("output", mode="before")
    @classmethod
    def empty_path_is_absent(cls, value):
        return None if value == "" else value


class ReleaseEnvironment(BaseSettings):
    """Release verification values supplied by GitHub Actions."""

    model_config = SettingsConfigDict(case_sensitive=True, env_file=None)

    expected_commit: str = Field(default="", validation_alias="EXPECTED_COMMIT")
    github_repository: str = Field(default="", validation_alias="GITHUB_REPOSITORY")
    github_ref: str = Field(default="", validation_alias="GITHUB_REF")
    github_ref_name: str = Field(default="", validation_alias="GITHUB_REF_NAME")


class ReleaseNotesEnvironment(BaseSettings):
    """Typed release settings, loaded only from the inherited environment."""

    model_config = SettingsConfigDict(case_sensitive=True, env_file=None)

    rehearsal: Literal["true", "false"] = Field(
        default="true", validation_alias="CROSSGRAIN_REHEARSAL"
    )
    release_ref: str = Field(default="", validation_alias="CROSSGRAIN_RELEASE_REF")
    release_sha: str = Field(default="", validation_alias="CROSSGRAIN_RELEASE_SHA")
    input_distributions: Path | None = Field(
        default=None, validation_alias="CROSSGRAIN_INPUT_DISTRIBUTIONS"
    )
    output_changelog: Path | None = Field(
        default=None, validation_alias="CROSSGRAIN_OUTPUT_CHANGELOG"
    )
