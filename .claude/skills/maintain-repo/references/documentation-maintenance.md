# Documentation Maintenance

## Trigger and scope

Use when code changes invalidate repository guidance or reference documents.

## Repository evidence

- `AGENTS.md`
- `docs/index.md`
- `docs/architecture.md`
- `docs/development.md`
- `package.json`
- `planner/桌宠行为与记忆.md`
- `archive/saved-snow/realtime/package.json`
- `archive/saved-snow/snowdrop/player/package.json`
- `README.md`
- `archive/saved-snow/3d/production.md`
- `archive/saved-snow/3d/reference-blender-45-hair-curves.md`
- `archive/saved-snow/3d/scene/README.md`
- `archive/saved-snow/edition-2/review.md`
- `archive/saved-snow/edition-2/reviews/notes.md`
- `archive/saved-snow/realtime/README.md`
- `archive/saved-snow/realtime/contract.md`
- `archive/saved-snow/realtime/pet/checks/results.md`
- `archive/saved-snow/realtime/planner/双线需求草案.md`

## Confirmed flows

### 追溯变更与验收证据

- Entry: `AGENTS.md`
- Path: `AGENTS.md` → `docs/index.md` → `docs/architecture.md` → `docs/development.md`
- Side effects: 按修改范围同步指引与验证入口。
- Failure/recovery: 索引与 HEAD 不一致时直接检查源码和差异。历史演示不能代表当前主线。
- Verification: 验证文档链接在全新克隆中可用，按变更面复核命令。

## Confirmed invariants

- 根目录 npm 命令对应 embrace/reclaim，历史漫游与长期记忆需独立核实。 Evidence: `package.json`, `AGENTS.md`, `planner/桌宠行为与记忆.md`.

## Workflow

1. Identify the changed behavior and the canonical document profile that owns its explanation.
2. Update source-derived facts from code/config evidence and request review for human-owned intent or policy.
3. Replace duplicate coverage with a link or narrower scope.
4. Update AGENTS guidance only when contributors need the rule before a change.
5. Run link, ownership, protocol, and cross-context audits.

## Stop conditions

Stop before changing human-owned goal, product, roadmap, design, or security policy without confirmation.

## Verification requirements

- Preserve canonical ownership, remove redundant coverage, and run the repository context audit.

## Handoff

State the evidence inspected, decisions made, files changed, checks run, documentation impact, and any unresolved risk.

<!-- REPO-CONTEXT:GENERATED; edit source evidence or use repo-context-creator refine -->
