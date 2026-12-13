---
id: doc-5
title: Documentation and template generation reference
type: guide
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-09T19:10:00Z'
---

## Documentation generation

Crossgrain creates documentation only when explicitly invoked. Project documents use built-in templates or project and workspace template settings. Workspace-root documents have separate settings and context. Template input must be trusted; sandboxing is not a security boundary.

```sh
pixi run --locked crossgrain project docs crossgrain --dry-run
pixi run --locked crossgrain workspace-docs --document readme --dry-run
pixi run --locked crossgrain workspace-docs --document contributing --dry-run
```

Both generators protect existing selected files unless `--force` is supplied. Force replaces the whole file, including handwritten text. Multi-file plans use per-file atomic replacement and best-effort rollback, not crash-atomic transactions. The workspace `all` selection means README and AGENTS only; select contributing, license, security or code-of-conduct individually.

The repository configures its custom workspace README and community-file templates in root `crossgrain.toml`, with templates under `templates/`. The license template reflects the explicit MIT choice. Workspace template context includes workspace metadata, projects and root tasks; project context includes workspace metadata, project and project tasks. Task environment variables are omitted, but commands may still contain sensitive text. No native-manifest inference or automatic synchronization is performed.

Templates can define macros in the same file. Shared template imports/includes, built-in macro libraries and `.github/ISSUE_TEMPLATE/` generation are not implemented; see the related investigation tasks. Read `docs/content/docs/documentation.mdx` for CLI settings and precedence.
