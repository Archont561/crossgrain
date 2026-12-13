"""Resolve settings and translate validation errors into domain errors."""

from pydantic import ValidationError
from ..errors import CrossgrainError
from ..settings import ManifestSettings, resolve_settings


def effective_settings(manifest: ManifestSettings, **cli_overrides):
    try:
        return resolve_settings(manifest, **cli_overrides)
    except ValidationError as e:
        field_names = {
            "CROSSGRAIN_JOBS": "jobs",
            "CROSSGRAIN_JOBS": "jobs",
            "CROSSGRAIN_CACHE": "cache",
            "CROSSGRAIN_CACHE": "cache",
            "CROSSGRAIN_WATCH_INTERVAL": "watch_interval",
            "CROSSGRAIN_WATCH_INTERVAL": "watch_interval",
        }
        details = "; ".join(
            f"{'.'.join(field_names.get(str(part), str(part)) for part in error['loc'])}: {error['msg']}"
            for error in e.errors(include_url=False)
        )
        raise CrossgrainError(
            f"invalid settings (CLI, CROSSGRAIN_ environment, or workspace manifest): {details}"
        ) from e
