# Development

从仓库根目录开始。只想体验时，直接下载并打开[有声版](../embrace/reclaim/sound/index.html)。首次触碰启用声音，M 切换静音。

<!-- REPO-DOCS:BEGIN prerequisites -->
## Prerequisites

| 环境 | 用途 | 依据 |
|---|---|---|
| Node.js 与 npm | 在 Node.js 25 环境验证过。版本锁定以根目录锁文件为准 | [package.json](../package.json) · [锁文件](../package-lock.json) |
| 支持 WebGL 2 的 Chrome | 断网试玩、手势和声音复核 | [使用说明](../embrace/reclaim/使用说明.md) |
| Blender 4.5 | 只在重建三维源资产时需要 | [制作说明](../embrace/README.md) |
<!-- REPO-DOCS:END prerequisites -->

## Setup

在克隆目录执行 `npm ci`。仓库根目录提供 Three.js、esbuild 和 Playwright Core。归档内的两个包是旧版工具，根目录未声明 npm workspaces。普通开发使用本仓库的依赖。若本地曾配置 `SNOWDROP_NODE_MODULES`，先检查它是否仍指向外部目录。

<!-- REPO-DOCS:BEGIN commands -->
## Commands

| 任务 | 命令 | 范围 | 来源 | 验证 |
|---|---|---|---|---|
| 安装 | `npm ci` | 根目录 | package-lock.json | 干净副本已验证 |
| 测试 | `npm test` | 抢球、接触 | package.json | 已执行 |
| 构建 | `npm run build` | 护球版的两份 HTML | package.json | 已执行 |
<!-- REPO-DOCS:END commands -->

## Focused Validation

先按[架构中的验证表](architecture.md#focused-validation)选用例。涉及画面或输入时重建，打开 `embrace/reclaim/sound/index.html`，从抱球姿态慢慢向左拿走，放回脚边再快速向右抽走。核对球跟手、只够一次、收爪后可以马上摸头打断。再从地上挪一次球，确认没有误触发。用窄窗检查方屏外留白对坐标的影响。

记录浏览器、视口、输入设备、版本和看到的结果。模拟步频、定格评审和真实帧率分别记录。Node 测试覆盖接触与表演控制，浏览器体验和独立硬件性能需另取证。

## Common Workflows

- **改动作**。从 [main.js](../embrace/reclaim/embrace/client/app/main.js) 找到状态所有者，改对应源码和测试。构建后检查无声、有声页面的差异，避免把其他原型一起更新。
- **改模型**。用 [Blender 导出脚本](../embrace/blend/export_web.py) 导出到 `embrace/web/assets/`。先比较原图和网格，再按需成套更新 `embrace/reclaim/embrace/web/assets/`。主线不会从上一级自动取新模型。
- **改声音**。检查 `embrace/reclaim/sound/assets/` 下的[音色样本](../embrace/reclaim/sound/assets/catch.wav)和[触发逻辑](../embrace/reclaim/sound/src/voice.js)。重建后复核首次触碰、后台恢复、静音与重复落地。
- **记证据**。原始序列可留在本机。根目录忽略 `evidence/` 内的新文件，交付前核对文档引用的精选记录已经进 Git。

## Troubleshooting

画面没变时先核对浏览器地址和构建产物。早期 `embrace/client/` 与当前 `embrace/reclaim/embrace/client/` 同名，原有的 [capture.cjs](../evidence/embrace-motion/capture.cjs) 默认也指向早期客户端。新建录制前检查输入页。个别素材缺失时构建器会发出警告并尝试占位，成功退出仍需开页确认。

## Related Documentation

[协作入口](../AGENTS.md) · [运行架构](architecture.md) · [项目地图](../.sdlc-v1/project.md) · [文档目录](index.md)
