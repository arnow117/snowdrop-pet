# 小屋：方屏动态版

一只完全离线的方屏桌宠。首次打开播放一次轻柔回应；之后以 attention 视频末尾的小幅动作陪伴，间隔不规则短暂停歇，偶尔自主歪头。系统开启减弱动态效果时不自动播放。触摸脸或胸口击掌，触摸耳朵或风铃获得回应，触摸球玩球。点左边的小窝小憩，再点松鼠、球或小窝醒来。

右上角可以打开声音或进入纯净模式。静置时控件隐去；长按画面或按 `Q` 可切换纯净模式，`Esc` 可退出。风铃声音由本机合成，默认静音。画面上的短暂圆圈是触摸反馈。

键盘：`A` 回应，`G` 击掌，`P` 玩球，`S` 小憩，`W` 唤醒，`C` 风铃，`M` 声音，`Q` 纯净。

## 构建

需要 Node.js 和 ffmpeg，不需要下载 npm 依赖。`../portrait/attention.mp4` 必需；`greet.mp4`、`play.mp4`、`nap.png` 缺少时相应动作会明确提示不可用。视频原样内联，首帧从 attention 视频提取，避免静态底图与影片构图不一致。

```sh
node build.cjs
# 或指定本地输入和输出：
node build.cjs --scene /path/to/portrait --out /path/to/小屋.html
```

默认输出 `小屋.html`，所有视频和图片都包含在一个文件内，直接打开即可离线运行。构建时打印已包含和缺少的动作。`FFMPEG` 环境变量可以指定 ffmpeg 路径。

小憩从 attention 约 0.8 秒进入，到 3 秒处切到同一视频帧提取的 nap 图片并保持；醒来从该处继续回到正面。最终素材应保持该帧一致。视频采用静音 `playsinline`，浏览器阻止自动播放时轻触画面开始；不能解码时会显示提示。进入后台暂停，返回后继续；后台收到的新动作会在返回后执行。

WebView 接口：`window.Snowdrop.command(action, value)`，支持 `attention`、`greet`、`play`、`sleep`、`wake`、`chime`，以及布尔值的 `quiet`、`mute`。成功返回 true，不支持、素材缺失或参数无效返回 false。`window.Snowdrop.getState()` 提供模式、当前片段、待播放片段和可用动作。影片没有旋转视角，`look` 不受支持。

## 测试

`node --test test/life.test.cjs` 对真实影片构建临时文件，在 Playwright Chromium 中离线检验播放、触摸、休眠恢复、声音调用和小屏布局。缺片和解码失败路径使用临时夹具，结束后删除；环境变量 `PLAYWRIGHT_CORE` 可指定 playwright-core 路径。iOS 实机自动播放、解码性能与听感仍需在目标设备验证。
