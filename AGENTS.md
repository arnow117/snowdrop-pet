# Snowdrop · 松鼠小屋

> Scope: `.`
> 本文适用于整个仓库。子目录若有 `AGENTS.md`，在该目录内优先遵循更具体的指引。

## What This Repository Is

这是一个可以断网运行的方屏桌宠原型。默认开发入口是 [embrace/reclaim](embrace/reclaim/使用说明.md)。除非任务明确指定历史版，先从该目录定位。根目录的 npm 脚本只构建和测试这条主线。

## Read First

<!-- AGENTS:BEGIN read-order -->
1. [需求记录](.sdlc-v1/context/REQ-001.product.md) 区分探索目标、试验与确认结果。先看末尾最近一次评审，早期章节保留历史称呼。
2. [SDLC 项目地图](.sdlc-v1/project.md) 给出变更区域和可用检查。接续已有工作时，按 [state.json](.sdlc-v1/state.json) 的引用查当前需求或 Feature，避免凭最近的录像推断进度。
3. [开发指南](docs/development.md) 用于复现与定位。[运行架构](docs/architecture.md) 说明球、动作、接触与声音的边界。
<!-- AGENTS:END read-order -->

## Repository Map

<!-- AGENTS:BEGIN repo-map -->
| 路径 | 改什么 |
|---|---|
| `embrace/reclaim/embrace/client/app/` | 输入、球、角色、网格和 WebGL 场景 |
| `embrace/reclaim/sound/` | 声音触发、音色和最终有声页 |
| `embrace/reclaim/tests/` | 手势及指腹接触回归 |
| `embrace/blend/`、`plates/` | Blender 模型、导出与底图 |
| `archive/`、`prototype*/`、`sound/`、`embrace/{client,round,cheeks}/` | 旧版与独立试验，保留可比对的基线 |
| `planner/`、`evidence/` | 备选方案与可回溯的复核资料 |
<!-- AGENTS:END repo-map -->

## Working Rules

- 先在源码里搜索。单文件 HTML 内含依赖、代码和二进制，直接修改会在下次构建时丢失。
- `interaction.js` 管球。表演与指腹校正只动角色。拿球时即刻解除贴合，取消手势后仍须能再次抓取。
- 先确认任务是哪版。早期漫游原型有独立状态机，当前版的情绪和接触测试不能证明漫游、睡眠或长期记忆已经交付。
- 保留方屏原机位和相同手势作为对照。若画面与数值冲突，分别记录观察与测量条件。

## Change Contracts

| 改动 | 同时检查 | 验证 |
|---|---|---|
| 球、爪、情绪 | `interaction.js`、`reclaim.js`、`character.js` 和快照消费者 | 抖动、半举抽走、送回、触摸取消 |
| 模型、材质 | 导出到 `embrace/web/assets/` 后先核对，再同步所需文件到 `embrace/reclaim/embrace/web/assets/` | 同机位看抱紧、歪头与松手 |
| 音效 | `voice.js` 与 `window.__snow` 的字段、无声页与有声打包顺序 | 首次触碰、M 静音、切后台恢复 |

## Commands

<!-- AGENTS:BEGIN commands -->
| 用途 | 在仓库根目录运行 | 依据 |
|---|---|---|
| 安装 | `npm ci` | package-lock.json |
| 手势 | `node --test embrace/reclaim/tests/reclaim.test.cjs` | reclaim.test.cjs |
| 接触 | `node --test embrace/reclaim/tests/contact.test.cjs` | contact.test.cjs |
| 主线回归 | `npm test` | package.json |
| 重建两份离线页面 | `npm run build` | package.json |
<!-- AGENTS:END commands -->

## Verification Strategy

源码变更先跑对应测试，再检查主线。涉及画面、交互或资源时，在重建的 [有声页](embrace/reclaim/sound/index.html) 断网复现并检查控制台。区分单元测试、浏览器实测、抽帧观察和设备实测。记录没有执行的检查。

## Documentation Maintenance

[文档目录](docs/index.md) 列出各主题的维护位置。[维护技能](.claude/skills/maintain-repo/SKILL.md) 支持任务定位。改变入口、资源目录或验证方式时，同步相关指南和项目地图。若索引指向旧提交，先核对差异及当前源码。

## Definition of Done

检查变更范围、可复现步骤与结果。若重新打包，核对两个 HTML 的变动原因。核查证据链接实际进入 Git。按受影响范围说明尚存风险，保留历史原型和未涉及的用户改动。
