# 松鼠小屋 · Snowdrop

[Agent 从这里开始](AGENTS.md) · [SDLC 项目地图](.sdlc-v1/project.md) · [运行架构](docs/architecture.md) · [开发与验证](docs/development.md) · [文档导航](docs/index.md)

一只抱着彩球的方屏桌宠。慢慢拿走球，它会试着够回来。突然抽走，留意它收起的两只空爪和偷偷看回来的眼神。

![松鼠在小屋里抱球](evidence/embrace-motion/reclaim-final/start.png)

**[有声试玩](embrace/reclaim/sound/index.html)** · [10 秒演示](embrace/reclaim/play.mp4) · [左旧右新](embrace/reclaim/compare.mp4) · [下一步想法](planner/桌宠行为与记忆.md)

下载仓库后，用支持 WebGL 2 的 Chrome 打开 `embrace/reclaim/sound/index.html`。也可只下载该文件，在 GitHub 文件页点 Download raw file 后本地打开。模型、图片和声音已经嵌入，双击可用。首次触碰开启声音，按 M 静音。把球拖回脚边松开，等它捡起，再试试半途拿走。

## 从哪里开始

| 目的 | 入口 |
|---|---|
| 改当前桌宠 | [护球版](embrace/reclaim/使用说明.md) · [动作与造型](embrace/reclaim/embrace/client/app/) · [音色](embrace/reclaim/sound/src/) · [测试](embrace/reclaim/tests/) |
| 改三维造型 | [Blender 源模型](embrace/blend/snow-soft.blend) · [制作与导出](embrace/README.md) · [底图](plates/README.md) |
| 看效果怎么演进 | [圆脸版](embrace/cheeks/使用说明.md) · [圆爪版](embrace/round/) · [分层试验一](prototype/) · [分层试验二](prototype-a2/) · [声音试验](sound/读我.md) |
| 看早期场景 | [像素版](archive/saved-snow/saved-snow-pixel.html) · [早期三维版](archive/saved-snow/saved-snow-3d.html) · [方屏拟真短片](archive/saved-snow/snowdrop/life/README.md) · [能走动、玩球、回窝的实时版](archive/saved-snow/realtime/README.md) |
| 看设计依据 | [需求记录](.sdlc-v1/context/REQ-001.product.md) · [技术路线](planner/技术路线调研.md) · [算法试算](planner/algorithm-study/调研与试算.md) · [护球复核](evidence/embrace-motion/reclaim-work/复核.md) |

当前主线是 `embrace/reclaim/` 的固定机位交互。房间使用底图，角色、前肢和球通过实时网格驱动。走动、睡觉在另一个早期原型里。短时防备、长期记忆和独立硬件仍在设计阶段。

## 从源码构建

在仓库根目录使用 Node.js 和 npm，开发验证版本为 Node.js 25。依赖版本由根目录的锁文件固定。

```sh
npm ci
npm test
npm run build
```

构建使用已入库的 `embrace/reclaim/embrace/web/assets/`，生成无声与有声两个 HTML。只改互动时无需安装 Blender。要重新建模，按[模型流程](embrace/README.md)使用 Blender 4.5。导出先进入 `embrace/web/assets/`，检查后再将需要的资产同步到护球版目录，防止误改历史版本。

仓库保留可编辑模型、源代码、绑定的素材与音效、各阶段代表作品及文档引用的复核证据。逐帧录制缓存、重复交付压缩包、本机依赖和用户下载目录中的原始参考视频留在本机。历史工具可能另需 Blender、浏览器或视频处理工具。早期 iframe 预览的外部渲染器可用 `SNOWDROP_RENDERER` 指定，不影响当前试玩和构建。Three.js 许可见 [LICENSE.three.txt](LICENSE.three.txt)。
