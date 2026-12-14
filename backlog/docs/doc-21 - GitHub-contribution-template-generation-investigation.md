---
id: doc-21
title: GitHub contribution template generation investigation
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is an investigation for TASK-2. It is not implemented Crossgrain
functionality and not an approval to generate GitHub templates by default.

Crossgrain already generates workspace/project documentation explicitly
(`crossgrain project docs`, `crossgrain workspace-docs`) using Jinja2 templates,
workspace-contained paths, dry-run planning, and `--force` overwrite protection
(`services/documentation.py`, doc-5). This document explores whether the same
explicit-generation model can safely cover GitHub contribution templates under
`.github/`.

## Problem

Repositories often need GitHub contribution templates (issue forms, issue chooser
config, pull request templates). Hand-maintaining them duplicates repository
metadata that Crossgrain already knows (project names, task commands, docs links,
support channels, license/security policy). The risk is accidental churn: GitHub
templates are public-facing policy surfaces, so generation must be explicit,
reviewable, and safe.

## Candidate destinations

Only workspace-contained paths under `.github/` would be supported. Candidate
outputs:

| Kind | Destination | Format | Notes |
| --- | --- | --- | --- |
| Issue form | `.github/ISSUE_TEMPLATE/<name>.yml` | YAML (GitHub issue form schema) | One file per form. |
| Issue chooser config | `.github/ISSUE_TEMPLATE/config.yml` | YAML | Optional; controls blank issues/contact links. |
| Default PR template | `.github/pull_request_template.md` or `.github/PULL_REQUEST_TEMPLATE.md` | Markdown | Single default template. |
| Named PR templates | `.github/PULL_REQUEST_TEMPLATE/<name>.md` | Markdown | Optional; only if explicitly selected. |

Out of scope for this feature: `CODEOWNERS`, workflow files, `Dependabot` config,
security policy content beyond existing workspace-doc generation, and any
automatic GitHub API mutation.

The supported destination set must be an explicit allowlist. A template may not
write arbitrary files under `.github/` (for example workflows) just because the
path is inside `.github/`.

## Proposed command surface (illustrative)

Generation remains explicit. Two shapes are plausible:

1. Extend workspace-doc generation with a separate document group, e.g.
   `crossgrain workspace-docs --document github-issue-forms --dry-run`.
2. Add a dedicated command, e.g. `crossgrain github-templates generate --dry-run`.

The dedicated command is clearer because GitHub templates are not "workspace
docs" and may produce multiple files per selection. A likely shape:

```sh
# Illustrative only: not implemented.
crossgrain github-templates plan --template bug-report
crossgrain github-templates apply --template bug-report --force
crossgrain github-templates plan --all
```

Requirements regardless of shape:

- `plan`/`--dry-run` shows the full file plan and diff without writing.
- `apply` writes only the planned files.
- No generation happens during `crossgrain run`, `check`, or config load.
- Selection is explicit (`--template <name>` / `--all`); no implicit "all
  templates" default.

## Template sources and context

### Sources

Templates should follow the existing documentation template model:

- Built-in templates shipped with Crossgrain for a small default set.
- Optional workspace-configured templates, referenced by workspace-relative path.

Template lookup rules:

- A configured path must be non-empty, relative, and resolve inside the workspace
  root (same boundary rule as `DocumentationService._template`).
- Symlinks that escape the workspace root are rejected.
- Missing templates are errors with the configured path.

### Context

Templates receive plain, trusted-by-the-user repository data; rendering runs no
processes. The initial context should reuse/align with workspace template
context (`workspace_template_context()`): workspace name/root metadata, projects
(name/path/kind/readme), and root tasks (name/command/cwd/inputs/outputs). It
may also expose selected repo metadata already present in config (e.g. support
channel, docs URL) if those fields are explicitly modeled.

Rules:

- No environment variable values.
- No task command output, no shell evaluation, no network access.
- Sensitive data may still appear if a user puts it in manifest/template source;
  templates are trusted input (same as doc-5), not a security boundary.
- Context schema must be documented and versioned for template compatibility.

## YAML validation and rendering

Issue forms and chooser config are YAML consumed by GitHub. Generation must
validate rendered YAML before writing:

- Parse rendered output as YAML (single document unless explicitly required).
- Fail with source template name, destination path, and parse error location.
- For issue forms (`.github/ISSUE_TEMPLATE/*.yml`, except `config.yml`), perform
  lightweight structural checks: top-level mapping with required GitHub fields
  (`name`, `description`, `body`) and expected types for `body` items.
- For `config.yml`, validate known top-level keys (`blank_issues_enabled`,
  `contact_links`) and their basic shapes.
- For Markdown PR templates, no YAML schema validation; normal UTF-8/text
  rendering checks apply.

Validation runs in both dry-run and apply modes. Dry-run must fail on invalid
rendered output rather than showing an invalid plan as applicable.

The generator should not attempt full fidelity validation against every GitHub
schema revision. Structural checks catch common template mistakes; GitHub remains
the final authority.

## Overwrite protection and dry-run behavior

Use the existing generation safety model:

- Default is non-destructive: if a selected destination exists, the plan is
  previewable but apply fails with "existing files require --force" (or an
  equivalent explicit message).
- `--force` replaces the whole selected file content; it does not merge.
- Dry-run/plan computes rendered content, validates it, and shows unified diffs
  without writing.
- Multi-file plans use per-file atomic replacement and best-effort rollback
  (existing `MutationPlan` behavior), not crash-atomic transactions.
- Unchanged rendered output should be reported as "up to date", not rewritten.

## Safe paths and filesystem boundaries

- All destinations are resolved under the workspace root.
- Destination must be inside `.github/` and must match the allowlist for the
  selected template kind.
- Reject absolute paths, `..` traversal, empty segments, and symlink escapes.
- Reject writes outside `.github/` even if requested by config.
- For directory outputs (`ISSUE_TEMPLATE/`), create parent directories only within
  the allowed destination root.
- Do not delete stale files unless a future explicit `--prune` mode is designed;
  default generation is additive/replace-selected-only.

## Alint integration

Generation and policy checking stay separate:

- Crossgrain generates files explicitly.
- `alint` may enforce repository policy about whether required GitHub templates
  exist and/or contain required markers.

Possible alint rules (follow-up, not part of TASK-2 implementation):

- require `.github/pull_request_template.md` or configured equivalent;
- require selected issue form files;
- require "Generated by Crossgrain" markers only if the project chooses
  marker-based ownership.

Do not make alint depend on Crossgrain runtime. If marker checks are used, define
the marker format in the template context/docs and keep it stable.

## Tests (for implementation)

- **Path safety:** reject absolute/`..`/symlink-escape/workflow-path destinations;
  allow only allowlisted `.github/` targets.
- **Rendering:** built-in template renders expected YAML/Markdown from workspace
  context; missing template/configured path errors are clear.
- **Validation:** malformed YAML fails; invalid issue-form structure fails;
  `config.yml` shape errors fail; valid PR Markdown passes.
- **Overwrite protection:** existing file blocks apply without `--force`; `--force`
  replaces content.
- **Dry-run:** no files written; diff/plan shown; invalid output still fails.
- **Atomicity/rollback:** partial multi-file failure does not leave partial
  unreported state beyond existing best-effort rollback contract.
- **Alint integration (if adopted):** policy checks pass/fail on fixture
  repositories with/without required templates; no Crossgrain runtime dependency.

## Open questions

- Command name/surface (`workspace-docs` extension vs dedicated
  `github-templates` command).
- Whether default built-in templates should be conservative/minimal or include
  project-specific fields.
- Whether to support user-selectable destination filename variants for PR
  templates (GitHub accepts several).
- How template ownership markers interact with hand-edited files.
- Whether config lives under `[workspace]` template settings or a dedicated
  `[workspace.github]`/`[templates.github]` section.
- Whether TASK-3 shared macro/import support is a prerequisite for ergonomic
  built-in templates.

## Recommendation

Proceed only as a separate implementation task after deciding command surface and
config shape. Start with a narrow allowlisted destination set (one PR template +
one issue form + optional config), explicit plan/apply, YAML structural
validation, and no stale-file deletion. Reuse `DocumentationService`/`MutationPlan`
patterns where possible instead of inventing a second generation model.
