---
id: decision-12
title: Stage the workflow proposal without overriding existing safety designs
date: '2026-12-13T00:00:00Z'
status: accepted
---

## Context

The consolidated proposal *Crossgrain workflows, triggers, macros, plugins — and the repo changes they imply* presents a broad architecture and implementation plan. It combines native workflows, event triggers, hook migration, task macros and conditions, plugin extensions, output capture, and a fleet utility program. The repository already has design records for argv/placeholders (doc-8/doc-12), incremental execution (doc-13), conditions (doc-14), hooks (doc-9/doc-15), and capability plugins (doc-30), with TASK-51 implementing only the plugin contract and pilot after its prerequisites.

The attachment is explicitly a proposal, and its stated evidence snapshot date (2026-12-30) is later than this decision date. Its fleet counts and source snapshot are therefore not treated as verified repository evidence. The proposal is useful as a candidate design and sequencing input, not as approval to implement or remove existing behavior.

## Decision

- Preserve Crossgrain's existing task DAG, cache, selector, and Pixi boundaries (decision-1). New workflow execution must compose existing tasks rather than create another task scheduler.
- Do not execute or auto-discover `.github/workflows/*` locally. A future native workflow feature may use `.crossgrain/workflows/`; any GitHub workflow translation must be explicit and must report unsupported/hosted-only constructs rather than silently dropping them.
- Keep Git hooks opt-in and keep Lefthook installed until a separate, evidence-backed parity and migration gate is met. Existing doc-15 safety requirements remain authoritative: index snapshot correctness, foreign-hook refusal, journal/recovery, explicit installation, and no security-boundary claims.
- Keep argv expansion as the safe path for file/context values. Do not adopt `simpleeval` or another general expression language until doc-14's structured-condition design is explicitly reconciled and its threat model and type rules are reviewed.
- Keep plugin discovery and lifecycle within TASK-51/doc-30. The proposal does not authorize plugin graph mutation, importing disabled plugins, or widening the public plugin API; Narthex remains an application framework, not a plugin loader.
- Accept the proposal's dependency-hygiene and basic task-event observability work as independently actionable, staged implementation slices (TASK-52–TASK-54). These do not authorize the larger workflow, hook replacement, or fleet migration.
- At decision time, treat native workflow semantics, trigger/macro contracts, reusable utility distribution, generated-file pinning, and fleet migration as design-only or deferred until their explicit follow-up gates are complete. Do not create implementation tickets for speculative utility candidates solely from the proposal's unverified counts.

## Consequences

TASK-52–TASK-54 cover bounded implementation slices. TASK-55 reconciled the native workflow/trigger design with the existing design records and recorded the explicit maintainer disposition. The approved local task/shell core and manual dispatch are being implemented in staged MILESTONE-5 tickets; watch follows the manual core, plugin actions/macros follow the core pilot, and opt-in existing-Lefthook mapping retains doc-15 gates. Lua remains deferred to a separate design-only review. TASK-51 remains the sole completed plugin implementation pilot; TASK-17–TASK-21 remain completed design tasks. See doc-31 and MILESTONE-5 for the phased scope; these approvals do not authorize hosted workflow execution, hook installation/replacement, `tools/` removal, or fleet migration.
