# A2 离线原型 · 开发自测

- 入口：`../index.html`，双击以 `file://` 打开。原型为 REQ-001 的待评审候选，不是生产实现。
- 被测 HTML SHA-256：`5582a1a9191c643b88ce9ed6d683401f200632848c4bfcb96bccbb3566f883e9`；`app.js` SHA-256：`6b378a1cf8d92f32af594265bc576e441808d55002104123b503e382b4df40e8`。
- 原 A1 HTML 与源码哈希仍分别为 `bd831d87f24c6ce96b5d42a136a05ef0c702fa613c979b929aafac2d237e280b`、`2f0bcd0b688889747628040a653ce8ada6dd98fcde7b29ebaac13ac432b5f219`；本轮未修改 A1。
- 本机 Chrome headless、独立进程；测试屏幕为 480 × 480 和 320 × 568 模拟触控。以下命令均从项目根目录运行，均退出 0。

## 交互

- `node prototype-a2/checks/verify.cjs`：鼠标拖球到远处并观察不参与；94–95 帧附近抽走后扑空，收爪中送回后无需重载，约 3.71 秒再次抱稳。nudge、blend-catch 窗口各实测 down→move→up 后未触发 caught、球未被拉回；影片约第 105 帧举球中抽走，进入 unlift。事件和位置见 `journey/observations.json`，画面见 `journey/near.png`、`miss.png`、`caught.png`、`lift-interrupted.png`、`lift-retract.png`。
- 同一脚本在歪头抱球时以实际球外侧触点 `(320,347)` 开始短拖。首段 move 到读取状态约 19 ms，球心由约 0.604 移至 0.542 画幅；松手后球心 x=0.1583，保留约 30px 的抓取偏移。`journey/tilt-before.png`、`tilt-first.png` 与 `release-sheet.jpg` 记录可见过程；截图采集开销存在，19 ms 不是设备端延迟基准。
- `node prototype-a2/checks/long-drag.cjs`：实际鼠标拖动约 1.19 秒，十次采样球均随手势向目标移动，终点 x=0.2083。见 `long-drag.json`。
- 同一 `verify.cjs` 使用 Chrome 模拟触屏：第二指移动时球仍在 x=0.5，第一指移动至 x=0.25；取消后 pointer 清空。还检查了页面无 pageerror。实体触屏未测。
- `node prototype-a2/checks/fatigue.cjs`：模拟时钟加实际鼠标重复近距互动，前两次接住，第三次以 tired 不参与；模拟休息 18 秒后再次邀请可接住。首个扑空后的立即重试由正常时钟旅程另行覆盖。详见 `fatigue.json`；这些参数只是候选规则。
- `node prototype-a2/checks/offline.cjs`：Chrome 离线模式下通过 `file://` 加载并拖球，HTTP 请求数 0、页面错误 0。静态核对 src/href 无外链，HTML 内嵌的脚本与当前 `app.js` 一致，文件 12,282,750 字节。
- `node prototype-a2/checks/frames90.cjs`：从普通入口采集 `frame-90.png`、`frame-95.png`、`frame-pulled.png`；截图前后读到的影片帧区间分别为 90.17–91.17 与 95.17–96。源影片约 90 和 95 帧的鼻尖及前爪可见，样本未见双鼻和旧球色块。截图非逐像素无缝证明。

## 画面与限制

- 使用用户提供的 `plates/ground.png`、`tilt.png`、`neutral.png`、`reach.png` 的缩放副本局部补空；其余脸和背景沿用原片。球由实时位置及原球的局部纹理绘制，滚动使用屏幕空间旋转和柔边，并非完整三维球面或物理抓握。
- 对比 5182 版本，本轮移除了在 y=375 开始的不透明阴影带，保留先绘制的柔和椭圆阴影，再覆盖原影片头部。`journey/miss.png` 在鼻下仍能辨出较弱的毛色与光照交界；不能声称各帧均无接缝。该次有界修正仅处理阴影层顺序，不继续扩展素材或重做动作。
- 原片的遮挡、补画与前爪不是独立动态深度层，低头、抱球及回正过程中仍可能出现光照、毛流或局部姿态的衔接差异；快拖时球色从抱姿内圈素材渐变到地面球材质。素材与运动结果不应解释成真实物理。
- 原片无球素材仅覆盖少量姿态，长时间、不同终端、真实用户观感、真实设备性能及输入到显示的硬件延迟均未验证。没有提交、发布、网络模型调用或生命周期状态变更。
