# Crossgrain GitHub capability

This optional plugin provides allowlisted GitHub contribution-template generation. It is discovered through the `crossgrain.plugins` Pluggy entry-point group and is imported only when a workspace enables it:

```toml
[plugins]
enabled = ["github"]

[plugins.github]
# Optional plugin-owned settings.
```

Commands are available under `crossgrain github`:

```console
crossgrain github templates --all --dry-run
crossgrain github template pull-request
```

The previous `crossgrain generate github-templates` and `crossgrain generate github-template` paths remain as compatibility aliases while the plugin is enabled. Preserve them through an explicit deprecation window; remove them only in a planned breaking release after consumers have been notified and had a release window to install and enable the plugin explicitly. Generation stays explicit, destination-allowlisted, previewable, and non-destructive unless `--force` is passed. The plugin is local code running with the caller's OS permissions; Pluggy is an extension mechanism, not a sandbox.

The core `crossgrain` distribution does not depend on `crossgrain-github`. Core-only installations retain the core CLI and omit the GitHub commands; consumers opt into the capability by installing this package and enabling `github` in the workspace root `crossgrain.toml`.
