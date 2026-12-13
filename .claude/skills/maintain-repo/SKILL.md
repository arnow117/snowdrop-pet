---
name: maintain-repo
description: Repository-specific workflows for feature and refactor changes, troubleshooting and incident diagnosis, release and runtime operations, documentation maintenance. Use when a task matches one of the generated profiles and repository evidence, invariants, ordered checks, or handoff requirements must be followed.
---

# Maintain snowdrop-pet

Read the root `AGENTS.md` and the nearest scoped `AGENTS.md` before using a profile. Treat repository files as authoritative when this generated context disagrees with current code.

## Select a profile

| Task | Profile |
|---|---|
| Use when implementing a feature, behavior change, or cross-component refactor. | `references/feature-change.md` |
| Use when diagnosing failing tests, regressions, runtime failures, or incidents. | `references/troubleshooting.md` |
| Use when publishing, deploying, rolling back, or checking release health. | `references/release-operations.md` |
| Use when code changes invalidate repository guidance or reference documents. | `references/documentation-maintenance.md` |

Read only the matching file under `references/`. Combine profiles when a task genuinely crosses concerns, such as a database change included in a feature release.

## Shared execution rules

1. Start from the evidence paths and declared commands in the selected profile.
2. Confirm inferred behavior against representative source and tests before editing.
3. Preserve canonical document ownership; link instead of duplicating explanations.
4. Stop when required human policy or product intent is missing.
5. Run focused checks first, then the repository-level checks justified by the affected scope.
6. Report changed behavior, evidence inspected, verification run, documentation impact, and remaining uncertainty.


## SDLC lifecycle coordination

1. Do not edit `.sdlc-v1/state.json` or change Requirement, Feature, Task, validation, review, or release status. Only the SDLC lifecycle commands own those records.
2. Treat `.sdlc-v1/context/<feature-id>.engineering.md` as the active Feature decision record. Keep this generated context focused on durable architecture and documentation; link to active Feature context instead of copying it.
3. Run repository-context `sync` or `refine` before SDLC validation when it belongs to the current Feature. After validation, either start a separate maintenance Requirement or re-run validation before review or release.

## Repository context

- Evidence model: `.repo-context/evidence.json`
- Context manifest: `.repo-context/manifest.yaml`
- Canonical context: `AGENTS.md`
- Canonical context: `docs/index.md`
- Canonical context: `docs/architecture.md`
- Canonical context: `docs/development.md`

<!-- REPO-CONTEXT:GENERATED; edit source evidence or use repo-context-creator refine -->
