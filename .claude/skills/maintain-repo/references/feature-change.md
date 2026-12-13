# Feature and Refactor Changes

## Trigger and scope

Use when implementing a feature, behavior change, or cross-component refactor.

## Repository evidence

- `package.json`
- `embrace/reclaim/embrace/client/app/main.js`
- `embrace/reclaim/sound/src/voice.js`
- `embrace/reclaim/embrace/client/app/interaction.js`
- `embrace/reclaim/embrace/client/app/reclaim.js`
- `embrace/reclaim/embrace/client/app/character.js`
- `embrace/reclaim/embrace/client/app/grip-contact.js`
- `embrace/reclaim/embrace/client/build.cjs`
- `embrace/reclaim/sound/src/pack.cjs`
- `embrace/reclaim/tests/reclaim.test.cjs`
- `embrace/blend/export_web.py`
- `archive/saved-snow/realtime/package.json`
- `archive/saved-snow/snowdrop/player/package.json`

## Confirmed flows

### 拿走、扑空与归还

- Entry: `embrace/reclaim/embrace/client/app/main.js`
- Path: `embrace/reclaim/embrace/client/app/main.js` → `embrace/reclaim/embrace/client/app/interaction.js` → `embrace/reclaim/embrace/client/app/reclaim.js` → `embrace/reclaim/embrace/client/app/character.js` → `embrace/reclaim/embrace/client/app/grip-contact.js`
- Side effects: 球跟手，角色更新伸爪与情绪，接触受状态控制。
- Failure/recovery: 抖动或地面拖动不触发抢球，送回、重新抱紧和摸头可打断。
- Verification: npm test; 对照抱球、举球中断、地面拖动与取消后重抓。

### 构建与声音排查

- Entry: `package.json`
- Path: `package.json` → `embrace/reclaim/embrace/client/build.cjs` → `embrace/reclaim/sound/src/pack.cjs` → `embrace/reclaim/sound/src/voice.js`
- Side effects: 先写无声页，再写有声页。
- Failure/recovery: 检查构建警告、打开的文件、首次交互与 M 键，切回前台复听。
- Verification: npm run build; 断网打开 embrace/reclaim/sound/index.html。

## Confirmed invariants

- 球位只由交互层控制，拿走时解除接触，表演不能反向拖住球。 Evidence: `embrace/reclaim/embrace/client/app/interaction.js`, `embrace/reclaim/embrace/client/app/reclaim.js`, `embrace/reclaim/embrace/client/app/character.js`.
- 一次有效拿走手势至多试够一次，不能把原地晃动当作抢球。 Evidence: `embrace/reclaim/embrace/client/app/reclaim.js`, `embrace/reclaim/tests/reclaim.test.cjs`.
- 核对导出目录和主线资源目录后再重建两份页面。 Evidence: `embrace/blend/export_web.py`, `embrace/reclaim/embrace/client/build.cjs`, `embrace/reclaim/sound/src/pack.cjs`.

## Workflow

1. Read the relevant architecture, implementation contract, and nearest scoped guidance.
2. Trace the current behavior from entrypoint through public contracts and side effects.
3. Identify affected components, compatibility constraints, and documentation owners.
4. Implement the smallest coherent change across every required layer.
5. Add or update focused tests, then run affected-scope verification.

## Stop conditions

Stop for owner input when acceptance behavior, compatibility, or product boundaries are ambiguous.

## Verification requirements

- Run `npm run test` when its scope is affected (declared in `package.json`).
- Run `npm run check --workspace snowdrop-player` when its scope is affected (declared in `archive/saved-snow/snowdrop/player/package.json`).
- Run `npm run test --workspace snowdrop-room-3d` when its scope is affected (declared in `archive/saved-snow/realtime/package.json`).
- Run `npm run test --workspace snowdrop-player` when its scope is affected (declared in `archive/saved-snow/snowdrop/player/package.json`).
- Run `npm run test:e2e --workspace snowdrop-player` when its scope is affected (declared in `archive/saved-snow/snowdrop/player/package.json`).
- Run `npm run test:unit --workspace snowdrop-player` when its scope is affected (declared in `archive/saved-snow/snowdrop/player/package.json`).

## Handoff

State the evidence inspected, decisions made, files changed, checks run, documentation impact, and any unresolved risk.

<!-- REPO-CONTEXT:GENERATED; edit source evidence or use repo-context-creator refine -->
