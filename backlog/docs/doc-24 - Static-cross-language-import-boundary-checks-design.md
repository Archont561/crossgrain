---
id: doc-24
title: Static cross-language import boundary checks design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is an investigation for TASK-6. It is not implemented Crossgrain
functionality.

Crossgrain owns task selection/orchestration and policy finding lifecycle
(doc-10). `alint` owns structural repository policy. External tools own
language-specific analysis. This document explores how static, cross-language
import boundary checks could be expressed and orchestrated without turning
Crossgrain into a multi-language parser.

## Problem

Monorepos need lightweight boundary rules such as "project A may not import
project B" or "this layer may not import that layer". Some rules are easy to
catch with static text patterns; others require language-aware parsing.
Crossgrain should not guess dynamic imports or reimplement language toolchains.

## Design principles

- **Static only.** Checks inspect source text / declared import forms. No runtime
  tracing, no dynamic import resolution, no execution.
- **Conservative.** Unsupported or ambiguous syntax is reported as "not covered"
  by the static check, not silently accepted.
- **Policy in alint / external checkers.** Crossgrain orchestrates; it does not
  own the policy language.
- **Project-aware.** Rules map to Crossgrain projects/paths so affected selection
  and ownership are clear.

## Supported static imports (candidate scope)

Initial scope should be explicit and narrow:

| Language | Static forms (candidate) | Excluded |
| --- | --- | --- |
| Python | `import x`, `from x import y`, relative `from .x import y` | `importlib.import_module()`, `__import__()`, runtime `sys.path` tricks, computed names |
| TypeScript/JavaScript | `import ... from "x"`, `export ... from "x"`, `require("x")` string literal | dynamic `import(x)`, computed `require`, loader aliases not resolved statically |
| Go | `import "x"` / import blocks | build-tag-conditional analysis beyond file selection, reflection/plugin loading |
| Shell | not an import boundary language | sourced files are separate policy checks |

A rule must declare which languages/forms it covers. A check that only covers
Python static imports must not claim to enforce TS/JS boundaries.

## What "grep-like" means here

The first implementation candidate can be line-oriented/static pattern matching
for known syntactic forms (fast, auditable, cross-language). It must still be
structured enough to avoid obvious false positives:

- match only import statements, not comments/strings where practical;
- normalize quoted module specifiers;
- report file, line, matched import, and rule id.

For languages where syntax is ambiguous for grep, use an external checker or a
small language-aware extractor. Do not pretend regex is a parser.

## Boundary model

Rules should be declarative (alint policy or a dedicated policy file), for
example:

```yaml
# Illustrative only: not implemented.
- id: no-ui-to-db
  from: projects/web/**
  deny_imports_from: projects/db/**
  languages: [python, typescript]
```

Needed fields:

- rule id/name and message;
- source scope (project id, path glob, or layer name);
- denied/allowed target scope;
- language/import forms covered;
- severity and optional baseline key (see TASK-22).

Resolution maps import specifiers/paths to workspace projects where possible.
Unresolvable imports are "unknown" (configurable: ignore, warn, or fail) and
must be reported explicitly.

## Orchestration through Crossgrain

- `alint` defines/owns policy rules and evaluates structural/static checks.
- Crossgrain runs alint as an external checker task (existing `policy`/task
  model) and provides project/workspace context, affected selection, and report
  aggregation.
- Language-specific tools (e.g. ESLint boundaries, depcruise, import-linter) may
  be wrapped as external tasks when they provide better precision. Crossgrain does
  not embed their rule engines.
- Crossgrain task metadata (`inputs`, tags, project scope) controls when checks
  run; it does not reinterpret rule semantics.

Suggested flow:

1. Alint/external checker reads policy + source files.
2. Checker emits findings (file/line/rule/message/severity).
3. Crossgrain executes/checks tasks and surfaces report/finding output.
4. TASK-22 baselines may suppress known findings without changing rule meaning.

## Limitations

- Dynamic imports and runtime-computed module paths are excluded.
- Re-exports/barrel files may hide real dependencies; static checks may need
  special handling or language-aware tools.
- Path alias/tsconfig/webpack resolution can make TS imports ambiguous without
  tool support.
- Generated code should be either checked or explicitly excluded by policy.
- "Grep-like" checks can produce false negatives for unsupported syntax and
  false positives for unusual formatting; tests must pin behavior.

## Test plan (for implementation)

- Fixture repos per language with allowed and denied static imports.
- Cases for comments/strings/dynamic import forms (must not be treated as static
  matches unless specified).
- Cross-project resolution tests (workspace project boundaries).
- Unknown import resolution behavior tests (ignore/warn/fail).
- Integration test: Crossgrain runs the checker task and reports findings.

## Recommendation

Start with Python static imports via an existing checker or a narrow alint rule,
then extend to TS/JS only with a syntax-aware extractor or established external
tool. Keep dynamic imports out of scope and make coverage explicit in rule
metadata.
