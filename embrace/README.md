# 松鼠小屋 · 抱球

**打开 [离线试玩](client/index.html)，先把鼠标放在一边。** 等它把球往脸颊边藏，再从它怀里轻轻抽出来。

| 试一试 | 留意它的反应 |
| --- | --- |
| 点一下脸颊 | 它抬头看你，慢慢回到原来的姿势。 |
| 按住球往一侧拖，突然换方向 | 球跟着手走。两爪松开，眼睛和头追过去。 |
| 在一旁松手 | 球落地，轻弹后停在原处。 |
| 把球送回两只脚中间，松手 | 它伸爪把球捧回怀里。举到一半还能再拿走。 |

用启用 WebGL 2 的浏览器直接打开 HTML 即可。模型、图片与程序都嵌在文件里。鼠标和触摸使用同一套指针输入。没有联网服务。单独拷贝 HTML 也可以试玩。

## 看成片和模型

[约 9 秒的交互实录](../evidence/embrace-motion/final/play.mp4)取自实际页面，使用 Chrome 模拟时钟逐帧采集，画面大小为 512 × 512。操作由测试程序驱动，片中没有叠加鼠标图标。触摸取消单独验证。

| Blender 正面 | Blender 歪头 |
| --- | --- |
| ![安静抬眼](generated/renders/01-neutral-hold.png) | ![把球拢近脸颊](generated/renders/02-tilt-guard.png) |

[精修模型](blend/snow-soft.blend)含两帧可编辑的姿势。用 Blender 4.5 打开，切换到第 1 或第 2 帧后按 F12，房间会在合成阶段出现。程序在浏览器中驱动骨架和动作，两帧用于美术检查。模型与实时版都使用固定机位，房间是影像底图，角色是带投射纹理的可变形网格，眼、耳、爪、球为独立部件。实时版对毛发数量、光照和阴影做了简化。

## 复现工程

仅在需要重建时使用以下命令。完整重建会更新同名的模型、贴图、渲染和 HTML，建议先复制一份工程。测试环境为 Blender 4.5.17、Node.js 25.9.0、Three.js 0.180.0 与 esbuild 0.25.10。将 Blender 可执行文件放在命令搜索路径。先在本文件所在的目录运行。

```sh
cd blend
blender -b -t 6 --python-exit-code 1 --python build_scene.py -- --fur-scale 1.0 --out snow.blend
blender -b -t 6 --python-exit-code 1 snow.blend --python polish.py
blender -b -t 6 --python-exit-code 1 snow-soft.blend --python render.py -- stills
blender -b -t 6 --python-exit-code 1 snow-soft.blend --python export_web.py
cd ../client
node build.cjs
```

浏览器版的源码在 `client/app`。已有的场景数据放在 `web/assets`，只调整交互时直接在 `client` 运行最后一行即可。在原工作区外构建时，将环境变量 `SNOWDROP_NODE_MODULES` 指向包含 three 和 esbuild 的 node_modules 绝对路径。重建所用的三张画面位于 `../plates`。

## 适用范围

本轮只验证一个方屏镜头。动作由本地状态和插值控制。空手时的指尖、快速脱手时的遮挡和脸颊碰球时的毛发压缩仍可改进。浏览器模拟输入不能证明实体设备的触控延迟、帧率、功耗或几何碰撞精度。其他生活场景、长期记忆和自主决策留在后面的产品设计阶段。
