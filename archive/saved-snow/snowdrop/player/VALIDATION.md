# 验证记录（2026-12-12）

## 三维离线版

由 `../scene` 的真实素材构建；25 个视角、sleep、wish、12 张 hello、4 张 idle、2 张 blink、3 张 nap、8 张 roll、6 张 chime 均已内联。两个版本均为 WebP 质量 90。

| 文件 | 像素尺寸 | 字节 | SHA-256 |
| --- | --- | ---: | --- |
| `companion.html` | 960×720 | 2,418,449 | `f095cce8be950bcf9a529b470109b1de37cb8638ae42174bef43f5eb35fa3f7d` |
| `companion-lite.html` | 640×480 | 1,427,085 | `31e96b5d9cd5f4baa745e8ab914090b2f7e117875da1dbbfde0bafe826ef9946` |

构建命令：

```sh
node build.cjs --width 960 --quality 90 --out companion.html
node build.cjs --width 640 --quality 90 --out companion-lite.html
```

同一源码和上述制品上的检查，Node v25.9.0、Chromium 159.0.8154.6、macOS arm64：

- `node --test test/unit.test.js`：22/22 通过。
- `PLAYWRIGHT_CORE=/path/to/playwright-core node test/e2e.check.js`：18/18 通过。使用合成夹具，验证命令、动作顺序、声音调用、后台恢复、界面与尺寸；夹具已清理。
- `PLAYWRIGHT_CORE=/path/to/playwright-core node --test test/real.check.js`：2/2 通过。对两个正式文件，以 390×844 移动浏览器视口逐一验证 25 个视角的风铃、小窝和投影球命中；验证正脸、耳朵、8 帧 roll、hello 到 wish、睡眠唤醒、静音风铃、纯净模式和无外部网络请求。模拟侧视窗口连续变更 320×560、480×480、960×720、480×480，另覆盖睡眠与纯净模式下多次 resize，画布中心 alpha 均非零。

风铃和小窝中心依据真实场景两端及正面视角校准，并按视角插值；球使用每帧真实投影。上述为 Chromium 移动触摸模拟，不能代替 iOS 或 Android 设备的解码性能、触感和实际音频听感。声音调用测试使用 WebAudio mock。

## 方屏视频版素材更新

`../life/小屋.html` 已使用新的 `../portrait/play.mp4` 重新构建，包含 attention、greet、play 和 nap。play 经 ffprobe 核对为 1080×1080、40 帧、1.666667 秒；HTML SHA-256 为 `cf2e9b0edf777d0b6b0aeb9fa3f113e3820d56016e90f7a519688009c14c615e`。在 `../life` 执行 `PLAYWRIGHT_CORE=/path/to/playwright-core node --test test/life.test.cjs`：1/1 通过，覆盖离线动作、偏头和落地球命中、小憩及后台恢复。iOS/WebView 真机表现仍待验证。
