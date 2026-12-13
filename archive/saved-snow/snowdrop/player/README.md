# 小屋桌宠播放器（player）

一个纯离线、触摸优先的桌宠播放器。单文件 HTML，浏览器和常见 WebView 里直接打开即用，
画面是"一扇通往小屋的窗"：4:3 的渲染画面完整等比居中，四周是浅柔雾色填充，
没有任何仪表盘、边框或说明面板。

播放器只做一件事：把已经渲染好的画面按状态播放出来。**它不是实时渲染器**，
画面里的每一帧都是 3D 场景事先渲染好的图片，播放器只负责挑选哪一帧、什么时候换帧。

---

## 一、交付物

| 文件 | 说明 |
|---|---|
| `build.cjs` | 构建脚本：读场景 → 转 webp → 内联成单文件 HTML |
| `companion.html` | 960×720 高画质离线版（WebP 质量 90） |
| `companion-lite.html` | 640×480 低内存离线版（WebP 质量 90） |
| `src/template.html` | 页面骨架与样式（雾色背景、4:3 舞台、角落控件、操作提示） |
| `src/core/state.js` | 纯状态机：姿态、视角、纯净模式、静音 |
| `src/core/actions.js` | 命令契约与参数校验 |
| `src/core/hotspots.js` | 触摸热点（松鼠、彩球、小窝、风铃） |
| `src/core/input.js` | 输入映射：手势、拖动、键盘快捷键 |
| `src/render/renderer.js` | 帧播放器：解码缓存、序列推进、绘制 |
| `src/audio/chime.js` | WebAudio 合成风铃与轻触音 |
| `src/main.js` | 装配：DOM、时钟、生命周期、`window.Snowdrop` |
| `test/unit.test.js` | Node 单元测试（状态机、契约、热点、输入、构建） |
| `test/e2e.check.js` | 合成素材上的 Playwright 端到端测试 |
| `test/real.check.js` | 两个正式版本、真实场景的移动视口触摸测试 |
| `test/fixtures/make-scene.js` | 生成测试用合成场景（仅测试用，不是产品素材） |

---

## 二、构建

```bash
cd snowdrop/player
node build.cjs                 # 从 ../scene 构建，输出 ./companion.html
node build.cjs --check         # 只校验场景，不写文件
node build.cjs --width 960 --quality 90 --out ./companion.html  # 主版 960×720
node build.cjs --width 640 --quality 90 --out ./companion-lite.html  # 低内存版 640×480
node build.cjs --width 1200 --quality 82   # 更高画质
node build.cjs --scene ../3d/scene --out /tmp/x.html   # 指定别的场景
```

参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `--scene <dir>` | `../scene` | 场景目录 |
| `--out <file>` | `./companion.html` | 输出路径 |
| `--width <px>` | `960` | 内联帧宽度，高度按 4:3 推算 |
| `--quality <q>` | `74` | webp 质量 1–100 |
| `--check` | 关 | 只校验场景，不写文件 |

依赖：`node`（≥ 20.15，用到 `zlib.crc32`）和 `cwebp`（默认 `/opt/homebrew/bin/cwebp`，
可用环境变量 `CWEBP` 覆盖）。**没有 npm 依赖，不联网。**

### 场景目录约定

构建脚本要求场景目录提供：

```
scene/
├── frames/00.png … 24.png     # 25 个视角，12 为正面，全部 1200×900 的 4:3
├── sleep.png                  # 闭眼抱球
├── wish.png                   # 张嘴举双掌、球在左侧地上
├── projections.json           # 彩球中心归一化坐标
└── motion/                    # 可选，动作序列
    ├── hello/*.png            # 抱球 → 双爪举起
    ├── idle/*.png             # 抱球 → 轻微吸气（呼吸）
    ├── blink/*.png            # 睁眼 → 闭眼
    ├── nap/*.png              # 抱球 → 睡
    ├── roll/*.png             # 彩球滚动（可选）
    └── chime/*.png            # 风铃轻摆（可选）
```

`projections.json` 的键是两位数字字符串、`sleep`、`wish`，值是 `[x, y]`，
x 向右、y 向下，和画面坐标一致。彩球热点直接用这份数据，所以镜头转动时热点始终跟得住。

**素材没到位时构建会明确失败**，一次列出所有缺失文件，不会用占位图凑数：

```
The scene is not finished yet. Missing 27 file(s):
  frames/01.png
  ...
```

### 降级规则

动作序列缺失时不报错，改用同样是真渲染的静态帧：

| 动作 | 有序列 | 无序列 |
|---|---|---|
| 击掌 | 播 `hello` | 直接切到 `wish`（举双掌）并保持 |
| 玩球 | 播 `roll` | 用 `hello` 前半段去程 + 倒放回程；仍无则切 `wish` |
| 入睡 | 播 `nap` | 直接切 `sleep` |
| 呼吸 / 眨眼 | 播 `idle` / `blink` | 不做动画，静置在主画面 |
| 风铃 | 空闲时转回正面播 `chime` 后回到原视角，静音时也有画面反馈 | 保持原画面；睡着时仍会唤醒 |

---

## 三、对外接口

页面加载完成后，WebView 内可以直接调用：

```js
window.Snowdrop.command('look', 3);   // → true
window.Snowdrop.getState();
```

### 命令

| 命令 | 参数 | 行为 |
|---|---|---|
| `look` | 整数 `-12 … 12` | 转到对应视角，`0` 是正面 |
| `greet` | — | 击掌 |
| `play` | — | 玩彩球 |
| `sleep` | — | 抱着球睡下 |
| `wake` | — | 醒来，重新抱球 |
| `chime` | — | 敲风铃（睡着时会把它叫醒） |
| `quiet` | 布尔 | 纯净模式：没有控件的干净画面 |
| `mute` | 布尔 | 声音开关，默认静音 |

参数严格校验。类型不对、越界、未知命令一律**拒绝并原样返回状态**：

```js
window.Snowdrop.command('look', 99);    // → false，状态不变
window.Snowdrop.command('look', '3');   // → false，必须是整数
window.Snowdrop.command('dance');       // → false，未知命令
window.Snowdrop.command('quiet', 1);    // → false，必须是布尔
```

### 状态

```js
window.Snowdrop.getState();
// {
//   version: '1.0.0',
//   mode: 'idle',        // idle | greet | play | sleep | wake
//   angle: 0,            // -12 … 12
//   quiet: false,
//   muted: true,
//   sequence: null,      // 正在响应的命令
//   program: null,       // 播放中时为当前帧键
//   frame: '12',         // 当前画面对应的帧键
//   ready: true,         // 帧是否已解码
//   reducedMotion: false,
//   actions: ['look', 'greet', 'play', 'sleep', 'wake', 'chime', 'quiet', 'mute']
// }
```

### 键盘快捷键

| 键 | 作用 |
|---|---|
| `←` / `→` | 左右看一格（按住 `Shift` 一次看四格） |
| `Home` | 回正 |
| `G` | 击掌 |
| `P` | 玩彩球 |
| `S` | 睡觉 |
| `W` | 醒来 |
| `C` | 敲风铃 |
| `M` | 声音开关 |
| `Q` | 纯净模式开关 |
| `F` | 全屏 |
| `H` | 再看一次操作提示 |
| `Esc` | 退出纯净模式 |

键盘与触摸走同一套命令，行为完全一致。

---

## 四、交互规则

- **拖动**：在画面上左右拖，拖满整个宽度正好从最左扫到最右 25 个视角。拖动结束不会误判成点击。
- **轻触松鼠**（头或肚子）→ 击掌。
- **轻触彩球** → 玩球。彩球位置来自当前帧的投影，镜头转动时热点跟着走。
- **轻触左边的小窝** → 睡觉；再点一次 → 醒来。
- **轻触右上角风铃** → 响一声风铃。
- **空闲**：静置约 3 秒后开始真实呼吸（`idle` 序列来回播），每隔十几秒眨一次眼。
  这些都是渲染好的帧，不是 CSS 抖动。
- **界面**：初次进入只出现一行提示（`轻触松鼠击掌 · 拨动彩球 · 左右看`），几秒后淡出。
  右上角四个小图标：声音、全屏、提示、纯净。静置约 6 秒后所有控件淡出，
  再次移动或轻触会唤回。
- **纯净模式**：控件不再自动出现，但触摸和键盘照常可用；`Q`、`Esc` 或长按画面可以退出。
- **减弱动效**（系统设置 `prefers-reduced-motion: reduce`）：动作直接跳到目的姿态并保持约 4 秒，
  不做逐帧播放，也不会马上跳回。
- **页面不可见**：渲染循环暂停；回到前台继续，且不会把动作"快进"到结尾。
- **声音**：默认静音。用户在界面上打开后才创建音频上下文，用 WebAudio 合成风铃和轻触音，
  每次触发音高略有差异；若场景提供风铃序列，静音时也会摆动。只控制播放器自己的增益，**不会去改设备音量**。页面卸载时释放音频资源。

---

## 五、WebView 接入

### iOS（WKWebView）

```swift
let url = URL(fileURLWithPath: "/path/to/companion.html")
webView.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
webView.isInspectable = true        // 调试时用，正式包关掉
```

- 声音需要一次用户手势：让用户先点一下右上角的声音图标，再由宿主触发命令。
- 全屏需要 `webView.allowsFullscreenVideo` 与 WKUIDelegate 的全屏回调；播放器内部已经处理了
  `fullscreenchange`，宿主只需要把系统的全屏回调接上。

从宿主调用：

```swift
webView.evaluateJavaScript("window.Snowdrop.command('greet')") { _, error in
    if let error { print(error) }
}
```

### Android（WebView）

```kotlin
webView.settings.javaScriptEnabled = true
webView.settings.allowFileAccess = true
webView.webViewClient = object : WebViewClient() {
    override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = false
}
webView.loadUrl("file:///android_asset/companion.html")
```

- 全屏走 `WebChromeClient.onShowCustomView` / `onHideCustomView`。
- 调用命令：

```kotlin
webView.evaluateJavascript("window.Snowdrop.command('look', 4)", null)
```

### 通用注意事项

- 页面完全离线：`companion.html` 里所有图片都是 data URI，没有任何外链请求。
- 页面不写任何存储（无 cookie / localStorage / IndexedDB），不监听网络。
- 帧数据量较大，首次加载时会先解码正面帧再逐批解码其余帧，不会白屏，也不会丢掉第一次点击。
- 宿主如果需要精确控制音量，请自己在宿主侧处理，播放器不碰系统音量。

---

## 六、测试

```bash
cd snowdrop/player
node --test test/unit.test.js     # 单元测试
node test/e2e.check.js            # 合成夹具端到端（需要 playwright-core 与 chromium）
node --test test/real.check.js    # 对已构建的两版真实素材进行移动触摸验收
```

端到端测试用 `test/fixtures/make-scene.js` 生成一套**合成**场景（带颜色签名的假画面），
再构建出真实 HTML 文档，在 Chromium 里跑完整流程：

- 命令契约与非法输入
- 画面确实换到了对应视角的帧（读 canvas 像素）
- 键盘与触摸等价
- 热点命中（松鼠 / 彩球 / 小窝 / 风铃）
- 拖动不误触成点击
- 连点不叠加
- 控件静置淡出、移动唤回
- 纯净模式不自动弹 UI，且可退出
- 页面隐藏时暂停渲染循环
- 320 / 375 / 768 / 1024 / 1440 各尺寸不溢出、保持 4:3、不裁切
- 减弱动效直接到位并保持
- 全程没有任何网络请求

端到端测试依赖 playwright-core，路径可用环境变量 `PLAYWRIGHT_CORE` 覆盖：

```bash
PLAYWRIGHT_CORE=/path/to/node_modules/playwright-core node test/e2e.check.js
```

---

## 七、移植到实体屏幕的边界

现在的分层就是为了硬件移植留的口子：

- `src/core/*` 是纯逻辑，不碰 DOM、时钟和渲染，可以整体搬到设备端。
- `src/core/actions.js` 的命令集合就是宿主与桌宠之间的契约，换硬件不用改。
- `src/render/renderer.js` 是唯一和"帧"耦合的部分。硬件上如果能实时渲染，
  把 `playMotion` 换成实时渲染的调用即可，状态机和命令层不用动。
- `window.Snowdrop.command(action, value)` 是宿主唯一需要调用的入口。

## 八、尚未验证的部分

- **没有接任何物理设备，也没有做实机验证。** 硬件未选型。
- **不是实时渲染。** 画面全部来自预渲染帧，播放器不做 3D 计算。
- 已按当前 25 帧标定球、风铃和小窝热点，并用 Chromium 移动视口逐帧测试。更换场景或机位后应重新校准。
- Chromium 的模拟触摸与 WebAudio 调用不等同于 iOS、Android 真机的解码、性能和听感验证。
