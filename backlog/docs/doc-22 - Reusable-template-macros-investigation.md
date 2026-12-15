---
id: doc-22
title: Reusable template macros investigation
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is an investigation for TASK-3. It is not implemented Crossgrain
functionality.

Crossgrain renders documentation templates with Jinja2
(`SandboxedEnvironment`, `StrictUndefined`, `BaseLoader`) and exposes only plain
workspace/project data (`services/documentation.py`, doc-5). Templates currently
support in-file macros, but not shared imports/includes across files.

## Problem

Workspace and project templates duplicate common fragments (command tables,
project lists, badges/links, safety notes). GitHub template generation (doc-21)
would increase that pressure. Reuse is useful, but template loading is a file
access boundary: imports/includes must not allow arbitrary filesystem reads.

## Current behavior (grounding)

- `DocumentationService._template()` reads a single template file. Workspace
  templates must be non-empty, relative, and resolve inside the workspace root.
- Rendering uses `SandboxedEnvironment(loader=BaseLoader())` with
  `StrictUndefined` and `autoescape=False`.
- Context is plain data (`workspace_template_context()` / project context); no
  env values and no process execution.
- There is no template search path, no `{% include %}` / `{% import %}` file
  resolution, and no macro library.

## Options

### Option A: Keep in-file macros only (status quo)

Authors copy/paste or use Jinja macros defined in the same file.

- Pros: no new file-access surface; simplest mental model.
- Cons: duplication grows with more templates.

### Option B: Built-in macro library shipped by Crossgrain

Ship versioned macros in package resources (e.g. `crossgrain/templates/macros/`).
Templates import by logical name:

```jinja
{% from "crossgrain/macros.md.j2" import command_table %}
```

- Pros: reusable, reviewed, versioned with Crossgrain.
- Cons: requires a loader that can resolve only approved built-in names.

### Option C: Workspace override macro directory

Allow workspace templates under a configured workspace-contained directory (e.g.
`templates/macros/`) to be imported by relative logical name.

- Pros: repository-specific reuse without copying into every template.
- Cons: expands filesystem access; needs strict containment rules.

### Option D: Combined (recommended direction)

Provide a small built-in macro library (B) and an optional workspace macro
directory (C). Workspace templates may import built-ins and workspace macros.
Built-ins may not import workspace macros. Resolution is by logical name, never
by arbitrary filesystem path.

## Safety constraints

The Jinja sandbox limits attribute access but **does not** make template source
selection safe. Loader design must enforce:

- No arbitrary absolute paths or `..` traversal in import/include names.
- No symlink escape outside the allowed root (workspace root for workspace
  macros; package resource tree for built-ins).
- No reading files outside the allowlisted macro roots (especially `.git/`,
  secrets, or unrelated workspace files) unless explicitly intended by a future
  decision.
- No network fetches, no process execution.
- Template names are normalized logical names (POSIX-like, `.j2` suffix policy
  defined), not raw user paths passed to the OS.

Recommended loader model:

- `PrefixLoader`/mapping with explicit namespaces, e.g. `builtin/` and
  `workspace/`.
- Built-in namespace resolves only packaged resources.
- Workspace namespace resolves only under the configured workspace macro root
  after `safe_path`/containment checks.
- Unknown namespace/name is a render error.

## Context and YAML escaping

- Macro context remains the same plain data model as doc-5; macros receive values
  explicitly as arguments or via documented globals.
- No environment variables, secrets, or command output in context.
- For YAML targets (GitHub issue forms, doc-21), provide a `yaml`/`yaml_quote`
  filter or require structured YAML-safe helpers; plain Markdown escaping is not
  sufficient for YAML strings. The escaping function must be deterministic and
  tested (newlines, colons, quotes, leading `-`, booleans/null-like strings).
- For Markdown targets, keep existing `_markdown`/`_code` helpers available as
  filters/macros.

## Backward compatibility

- Existing templates that do not use imports/includes continue to render
  unchanged.
- Existing in-file `{% macro %}` definitions remain supported.
- New loader/namespaces are additive. No implicit import of macros.
- Template context additions are additive; removals/renames require a documented
  migration.

## Trusted-template limitation

Templates remain trusted repository input. Sandboxing reduces accidental unsafe
constructs but is not a security boundary against a malicious template author.
The security boundary is: no arbitrary filesystem access outside allowlisted
roots, no process/network side effects, and clear errors.

## Test plan (for implementation)

- Unit: built-in macro import renders; unknown namespace/name fails.
- Unit: workspace macro import resolves inside configured root; absolute/`..`/
  symlink-escape paths fail.
- Unit: workspace template cannot read arbitrary workspace files outside macro
  root (unless explicitly allowed by design).
- Unit: YAML escaping filter covers quotes/newlines/colon/bool-like/null-like
  values.
- Regression: existing README/AGENTS/workspace-doc templates render unchanged.
- Integration: dry-run/apply generation works with macro-using templates.

## Recommendation

Implement Option D in a narrow form: a small built-in macro namespace first, then
an optional workspace macro namespace with strict containment checks. Do not
allow arbitrary filesystem includes. Coordinate with doc-21 (GitHub templates)
for YAML escaping helpers.
