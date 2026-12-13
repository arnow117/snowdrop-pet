# 松鼠小屋 · 运行架构

> Scope: `.`
> 本文追踪当前方屏护球版。产品意图由 [REQ-001](../.sdlc-v1/context/REQ-001.product.md) 记录，早期分层试验和自主活动原型有各自的运行入口。

## Purpose and Scope

用户拿走一颗球，角色仍能试着把它够回来。这里最重要的边界是**谁有权移动球**。程序把球的运动和松鼠的表演分开，手指拖动时可以立刻带走球，爪子只负责追赶。房间由固定机位底图提供，角色与球在 WebGL 中实时渲染。当前页面没有自由漫游或跨会话记忆。

## System at a Glance

```mermaid
flowchart LR
    I[鼠标与触控] --> B[interaction.js 球和输入]
    B -->|球位与状态| R[reclaim.js 一次反应]
    B -->|基础姿态| C[character.js 角色]
    R -->|目标与情绪| C
    C --> A[anatomy.js 前肢网格]
    A --> V[Three.js 方屏渲染]
    B -->|球位| V
    I --> S[voice.js]
    B -->|页面快照| S
    S --> W[Web Audio]
```

每帧由 [main.js](../embrace/reclaim/embrace/client/app/main.js) 先推进球，再推进护球反应和角色，最后更新阴影并渲染。声音从指针事件和页面快照读取结果。打包后的页面不需要后台服务。

## Responsibilities and Boundaries

| 模块 | 负责 | 边界与依赖 |
|---|---|---|
| interaction.js | 命中测试、指针捕获、拖动平面、下落与捡回 | 使用真实球网格，记录本次拖动之前的状态 |
| reclaim.js | 判断拿球动作是否成立，选择侧别、速度和表演阶段 | 观察手势及球位，输出姿态请求，不能回写球位 |
| character.js | 混合头、眼、肩、腕和呼吸 | 将目标传给可见网格，跟随球和反应的时序 |
| anatomy.js 与 grip-contact.js | 指腹采样、限制位移、调节受力 | 使用球面距离近似接触，接管时解除贴合 |
| scene.js 与 loader.js | 载入几何、材质、遮挡及阴影 | 固定投影与贴图相关，换机位要重新检验轮廓 |
| voice.js | 解锁、音效触发、静音与页面可见性 | 读取 `window.__snow.snapshot()` 和 `ballPosition()`，不能改变交互结果 |

## Implementations

[构建脚本](../embrace/reclaim/embrace/client/build.cjs) 将主线的模型、纹理和应用打成无声页面。[音频打包器](../embrace/reclaim/sound/src/pack.cjs) 再内嵌音效与播放代码。两个 HTML 共用同一套交互。

地址参数 `?take=grip` 只比较逐指校正，`?take=weight` 再加入受力表现。两个参数都会停用抢球表演。检查情绪前移除参数。历史的[房间漫游版](../archive/saved-snow/realtime/README.md) 独立运行，不能用它验证主线的触发逻辑。

## State and Lifecycle

- **球**从 `hold` 开始。命中后进入 `drag`，沿指针移动。轻触未明显移动时释放会恢复之前的状态。移动后释放进入 `fall`。落稳且够得着时经过 `reach → lift → hold`，落得远就停在 `idle`。捕获丢失与触摸取消也走释放路径。
- **反应**只在从抱球、伸爪或举球开始并实际移开时触发。先看、伸、停、收空爪，再短暂低头、回看和恢复。一个手势至多尝试一次。送回、重新抱住或摸头能打断。只看累计位移容易把手抖误作抢球，主线同时检查净位移。
- **观察**用 `snapshot().state` 看球，`emotion` 看表演，`contact.active` 看接触。两套状态都有 `reach`，含义不同。屏幕球心是方屏内归一化坐标，`ballPosition()` 返回三维位置。刷新会重置这些运行时状态。

## Boundary Invariants

1. 拖动期间球跟手，任何扑空、接触修正和情绪都不能拖住或复制球。
2. 地面挪球、原地轻点和小幅抖动不算从爪里拿走。反向拖动也不重复计次。
3. 接触检查以最终可见指腹为依据。隐藏关节贴住球，无法单独证明画面可信。
4. 导出与运行时使用不同资源目录。只重导模型不会更新主线页面。

## Failure Modes and Recovery

| 现象 | 先检查 | 恢复与复验 |
|---|---|---|
| 打开后报 WebGL、场景或球缺失 | main.js 的启动报错和构建警告 | 确认浏览器支持 WebGL 2，核对资源清单和二进制配对，再重建并打开页面 |
| 拿走后爪子不动 | 参数、拖前状态、净位移、`attempts` | 从抱球状态重试，分别对照地面球和举球中断 |
| 拖动后不能再拿 | 指针所有权、释放和取消 | 模拟取消后再次抓取，排除残留指针和接触约束 |
| 有动作无声 | 打开的文件、首次触碰、M 键和页面可见性 | 使用有声版，前台触碰并检查落地和再次抱球两次事件 |

## Key Files

<!-- ARCH-DOC:BEGIN key-files -->
- [输入和球](../embrace/reclaim/embrace/client/app/interaction.js) · [护球反应](../embrace/reclaim/embrace/client/app/reclaim.js) · [角色控制](../embrace/reclaim/embrace/client/app/character.js)
- [前肢网格](../embrace/reclaim/embrace/client/app/anatomy.js) · [指腹校正](../embrace/reclaim/embrace/client/app/grip-contact.js) · [材质与阴影](../embrace/reclaim/embrace/client/app/scene.js)
- [场景导出](../embrace/blend/export_web.py) · [运行时资源](../embrace/reclaim/embrace/web/assets/) · [声音](../embrace/reclaim/sound/src/voice.js)
<!-- ARCH-DOC:END key-files -->

## Focused Validation

<!-- ARCH-DOC:BEGIN focused-validation -->
| 改动 | 最小检查 | 补充观察 |
|---|---|---|
| 拿球与中断 | `node --test embrace/reclaim/tests/reclaim.test.cjs` | 快抽、慢拿、归还、摸头、再次拿走 |
| 指腹与受力 | `node --test embrace/reclaim/tests/contact.test.cjs` | 歪头、举球、扑空最远处的腕肘轮廓 |
| 页面与声音 | `npm run build` | 断网打开有声版，首次交互、静音、后台恢复 |
<!-- ARCH-DOC:END focused-validation -->

## Relationships to Other Documentation

[开发指南](development.md) 负责复现步骤。[护球复核](../evidence/embrace-motion/reclaim-work/复核.md) 解释取舍和测量限制。[行为与记忆](../planner/桌宠行为与记忆.md) 列出待验证的下一幕。
