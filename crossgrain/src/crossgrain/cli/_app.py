"""The Narthex app and its shared output renderers."""

from __future__ import annotations

from dataclasses import dataclass

from narthex import App, AppContext


@dataclass(frozen=True)
class Text:
    """A human-facing text record with a registered Narthex renderer."""

    value: str


class CrossgrainContext(AppContext):
    """Per-invocation Narthex context for the Crossgrain CLI."""


app = App(
    "crossgrain",
    help="Crossgrain: an experimental, independent workspace task runner.",
    ctx=CrossgrainContext,
    mcp=False,
)


@app.renderer(Text)
def render_text(ctx: CrossgrainContext, value: Text) -> str:
    """Render a CLI text record as-is; JSON mode retains its named field."""
    return value.value


@app.renderer(list[dict])
def render_rows(ctx: CrossgrainContext, value: list[dict]) -> str:
    """Render mapping records as tab-separated rows in human-readable mode."""
    if not value:
        return ""
    keys = list(value[0])
    return "\n".join("\t".join(str(row.get(key, "")) for key in keys) for row in value)


@app.renderer(dict)
def render_mapping(ctx: CrossgrainContext, value: dict) -> str:
    """Render one mapping as stable key/value lines."""
    return "\n".join(
        f"{key}: {item if item is not None else '-'}" for key, item in value.items()
    )
