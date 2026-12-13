# 松鼠小屋 · 文档导航

<!-- REPO-DOCS:BEGIN navigation -->
## Start Here

[试玩与项目概览](../README.md) · [Agent 工作入口](../AGENTS.md) · [SDLC 项目地图](../.sdlc-v1/project.md)

第一次接手时，先确认需要改动的是护球版还是归档原型。遇到“球被拿走时它应该怎么做”这类问题，先看需求与真实画面，再读球和表演各自的控制逻辑。

## Document Map

| 你正在做什么 | 到哪里找 | 能回答什么 |
|---|---|---|
| 恢复项目进度 | [生命周期记录](../.sdlc-v1/state.json) · [需求正文](../.sdlc-v1/context/REQ-001.product.md) | 状态、当前引用、已确认决定与开放项 |
| 判断一个想法是否已实现 | [桌宠行为与记忆](../planner/桌宠行为与记忆.md) | 已有反应与候选场景的区别 |
| 定位输入、姿态、声音问题 | [运行架构](architecture.md) | 每帧顺序、球的控制权、反应如何被打断 |
| 搭环境与验收 | [开发指南](development.md) · [使用说明](../embrace/reclaim/使用说明.md) | 构建入口、可重复操作和排查顺序 |
| 调整造型与接触 | [制作流程](../embrace/README.md) · [算法试算](../planner/algorithm-study/调研与试算.md) · [护球复核](../evidence/embrace-motion/reclaim-work/复核.md) | 资产来源、测量方法、采用与撤回的尝试 |
| 回看技术选择 | [技术路线](../planner/技术路线调研.md) · [早期自主活动](../archive/saved-snow/realtime/README.md) | 比较候选路线及旧版能力 |
<!-- REPO-DOCS:END navigation -->

## Documentation Authority

[项目地图](../.sdlc-v1/project.md) 说明哪些检查可用，生命周期记录决定当前阶段。已确认的产品选择由需求正文维护。进入正式 Feature 后，按状态引用查相应工程上下文。架构说明描述当前代码，历史录像仅支持对应版本的结论。

## 如何接续 SDLC

从仓库根目录读取 `.sdlc-v1/state.json`，沿 `product_context_ref` 查看当前需求。安装了外部 SDLC Pilot 的环境可用 `lifecycle_state.py --repo . next` 查询下一步。缺少工具时仍可阅读项目地图和需求，状态变更只通过该工具执行。

当需求仍为 `captured` 且未绑定 Feature 时，先在规格阶段核对体验和验收依据。以护球为例，分别记录“从爪里拿走”“只在地面挪动”“中途送回”三种输入，区分实际反应、希望看到的反应和待确认的选择。不要从演示录像或通过的单元测试推断产品已验收。

## Maintenance

新增或移动文档时同步导航。维护者可在仓库根目录使用外部 `repo-context-creator` 做审计和同步。仓库内的 [maintain-repo](../.claude/skills/maintain-repo/SKILL.md) 提供具体任务的排查与验证路线。索引记录采集时的提交，交接时核对当前提交及差异，不能用旧索引代替当前代码检查。
