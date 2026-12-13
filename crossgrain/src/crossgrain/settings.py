"""Runtime settings: explicit CLI, environment, workspace manifest, defaults.

Workspace metadata lives in crossgrain.toml; settings do not replace that metadata.
No dotenv, user-global, or secret-file sources are loaded implicitly.
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.fields import FieldInfo
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)


class ManifestSettings(BaseModel):
    """Strict optional overrides in the root manifest's [settings] table."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    jobs: int | None = Field(default=None, ge=1)
    cache: bool | None = None
    watch_interval: float | None = Field(default=None, ge=0.1)


_manifest_values: ContextVar[dict[str, Any]] = ContextVar(
    "crossgrain_manifest_settings", default={}
)


class WorkspaceSettingsSource(PydanticBaseSettingsSource):
    """Read the already-validated manifest for the current load operation."""

    def get_field_value(
        self, field: FieldInfo, field_name: str
    ) -> tuple[Any, str, bool]:
        return _manifest_values.get().get(field_name), field_name, False

    def __call__(self) -> dict[str, Any]:
        return _manifest_values.get()


class CrossgrainSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CROSSGRAIN_",
        case_sensitive=False,
        extra="forbid",
        env_file=None,
        allow_inf_nan=False,
    )

    jobs: int = Field(default=1, ge=1, description="Maximum concurrent task processes")
    cache: bool = Field(
        default=True, description="Read and write eligible task cache records"
    )
    watch_interval: float = Field(
        default=1.0, ge=0.1, description="Watch polling interval in seconds"
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # First source wins; defaults are automatically applied after these.
        return (init_settings, env_settings, WorkspaceSettingsSource(settings_cls))


def resolve_settings(
    manifest: ManifestSettings, **cli_overrides: Any
) -> CrossgrainSettings:
    """Load independently per call; a ContextVar keeps concurrent loads isolated."""
    token = _manifest_values.set(manifest.model_dump(exclude_none=True))
    try:
        return CrossgrainSettings(
            **{key: value for key, value in cli_overrides.items() if value is not None}
        )
    finally:
        _manifest_values.reset(token)
