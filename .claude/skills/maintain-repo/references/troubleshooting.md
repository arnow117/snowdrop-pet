# Troubleshooting and Incident Diagnosis

## Trigger and scope

Use when diagnosing failing tests, regressions, runtime failures, or incidents.

## Repository evidence

- `embrace/reclaim/embrace/client/app/main.js`
- `embrace/reclaim/embrace/client/app/reclaim.js`
- `embrace/reclaim/embrace/client/app/interaction.js`
- `package.json`
- `embrace/reclaim/embrace/client/app/character.js`
- `embrace/reclaim/embrace/client/app/grip-contact.js`
- `embrace/reclaim/embrace/client/build.cjs`
- `embrace/reclaim/sound/src/pack.cjs`
- `embrace/reclaim/sound/src/voice.js`
- `embrace/reclaim/tests/reclaim.test.cjs`
- `embrace/blend/export_web.py`
- `archive/saved-snow/realtime/package.json`
- `archive/saved-snow/snowdrop/player/package.json`
- `archive/saved-snow/snowdrop/player/test/e2e.check.js`
- `archive/saved-snow/snowdrop/player/test/fixtures/make-scene.js`
- `archive/saved-snow/snowdrop/player/test/real.check.js`
- `archive/saved-snow/snowdrop/player/test/unit.test.js`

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

1. Capture the exact symptom, environment, input, expected result, and smallest reproduction.
2. Follow the failing path from its public entrypoint and compare it with a passing neighbor.
3. Form one falsifiable hypothesis at a time and collect evidence before changing code.
4. Fix the root cause, add regression coverage, and check adjacent failure and recovery paths.

## Stop conditions

Stop before destructive recovery or production mutation without explicit authorization and a rollback path.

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
