# Release and Runtime Operations

## Trigger and scope

Use when publishing, deploying, rolling back, or checking release health.

## Repository evidence

- `embrace/reclaim/embrace/client/app/interaction.js`
- `package.json`
- `embrace/reclaim/sound/src/pack.cjs`
- `embrace/reclaim/embrace/client/build.cjs`
- `embrace/reclaim/sound/src/voice.js`
- `embrace/blend/export_web.py`
- `archive/saved-snow/realtime/review/release/acceptance/ten-minutes.json`
- `archive/saved-snow/realtime/review/release/frames/auto-matches.json`
- `archive/saved-snow/realtime/review/release/frames/matches.json`

## Confirmed flows

### 构建与声音排查

- Entry: `package.json`
- Path: `package.json` → `embrace/reclaim/embrace/client/build.cjs` → `embrace/reclaim/sound/src/pack.cjs` → `embrace/reclaim/sound/src/voice.js`
- Side effects: 先写无声页，再写有声页。
- Failure/recovery: 检查构建警告、打开的文件、首次交互与 M 键，切回前台复听。
- Verification: npm run build; 断网打开 embrace/reclaim/sound/index.html。

## Confirmed invariants

- 核对导出目录和主线资源目录后再重建两份页面。 Evidence: `embrace/blend/export_web.py`, `embrace/reclaim/embrace/client/build.cjs`, `embrace/reclaim/sound/src/pack.cjs`.

## Workflow

1. Read the declared release workflow, scripts, changelog/version sources, and runtime checks.
2. Confirm the intended version, artifact set, environment, compatibility notes, and rollback criteria.
3. Run documented pre-release verification and prefer an available dry run.
4. Publish or deploy only through declared tooling; verify health and preserve an audit trail.

## Stop conditions

Stop when version, target environment, required approval, health criteria, or rollback path is unclear.

## Verification requirements

- Use the declared release verification and dry-run procedure.

## Handoff

State the evidence inspected, decisions made, files changed, checks run, documentation impact, and any unresolved risk.

<!-- REPO-CONTEXT:GENERATED; edit source evidence or use repo-context-creator refine -->
