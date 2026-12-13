松鼠小屋

先用浏览器打开 life/小屋.html。这个单文件可以单独复制到另一台电脑，断网也能用。
摸脸，它会举起双爪。点耳朵，它把脸贴向球。点彩球陪它玩，点左边的窝让它打盹，再摸一下叫醒。
长按进入或退出纯净模式。初次默认静音，可打开声音后轻触风铃。
想直接看连续动作，打开 小屋.mp4，13.5 秒，无声。

两个版本各自适合做什么

· 方屏动态版使用同一张定妆图导出的三段生成式视频。根据触摸切换动作，睡着后停在闭眼帧。
  更适合先试角色表情、陪伴感和触摸位置。镜头固定，不能随手旋转房间。
· 打开 player/companion.html 可以左右拖动相机，点松鼠、彩球、床窝与玻璃风铃。
  player/companion-lite.html 降到 640 × 480。按 Q 隐藏控件，按 Esc 或长按返回。
  这两份程序播放 Blender 实际渲染的 25 个机位与动作帧，不需要在设备上实时运算毛发。
· 在 viewer/full.html 里可以找到原来的互动彩蛋。保留的像素版和早期节日版在压缩包根目录。

继续制作

用 Blender 4.5 LTS 打开 scene/snow.blend。第 1 至 25 帧是相机移动，第 13 帧为正面。
30 和 31 是睡觉与举掌。100 至 111 是放球举掌，200 至 203 是呼吸，300 至 301 是眨眼。
400 至 402 是入睡，500 至 505 为风铃，600 至 607 是转球。每段可以独立预览。
scene/still.png 是三维场景正面大图。design/portrait-r1.png 是方屏版所用的 AI 美术参考。
两份作品由同一段录屏分别制作。方屏影片中的毛发和表情没有烘焙进三维工程。

如需重新生成三维素材，进入 scene，在可用的 Blender 命令行下依次运行
  blender -b -t 6 --python-exit-code 1 --python build_scene.py
  blender -b snow.blend -t 6 --python-exit-code 1 --python render.py -- all
  blender -b snow.blend -t 6 --python-exit-code 1 --python render.py -- motion
重建会写回同名工程和图片，请先另存自己的修改。

端内调用

支持在浏览器或兼容 WebView 中运行。方屏版需要支持 H.264 播放，旋转版需要 WebP。
两版都可由宿主调用 window.Snowdrop.command('greet')、window.Snowdrop.command('sleep')、
window.Snowdrop.command('wake')，并通过 window.Snowdrop.getState() 读取状态。
更多命令和构建方式见 life/README.md 和 player/README.md。
物理设备尚未选型，解码功耗、内存峰值和传感器响应仍需在目标机上测量。
