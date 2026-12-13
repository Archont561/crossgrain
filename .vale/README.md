# Vale style presets

The style rules are vendored so documentation linting works offline and uses the same versions in hooks and CI. They are Vale-compatible implementations, not official Google or Microsoft products.

| Style | Version | Source | License |
| --- | --- | --- | --- |
| Microsoft | v0.15.2 | [vale-cli/Microsoft](https://github.com/vale-cli/Microsoft/tree/v0.15.2) | MIT |
| Google | v0.7.2 | [vale-cli/Google](https://github.com/vale-cli/Google/tree/v0.7.2) | MIT |
| write-good | v0.4.1 | [vale-cli/write-good](https://github.com/vale-cli/write-good/tree/v0.4.1) | MIT |

Each style directory includes its upstream license. The write-good README also retains its original upstream notice. The Crossgrain vocabulary is in `styles/config/vocabularies/Crossgrain/accept.txt`.

The `.vale.ini` file applies these three styles to documentation under `docs/`, while other Markdown keeps the builtin Vale checks. Microsoft contractions and product-specific terminology are disabled for technical prose; other rules retain their upstream levels. The lint tasks report warnings for review and fail on error-level alerts. Some style suggestions are subjective, so review them rather than applying them mechanically.

To update a style, replace its rule directory and license from the pinned upstream tag, update the version above, then run `pixi run --locked crossgrain run docs:prose` and `pixi run --locked crossgrain run lint-repo`. Review changes in diagnostics before committing. No `vale sync` or network access is needed for ordinary linting.
