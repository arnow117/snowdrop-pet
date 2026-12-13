# 小屋 · 可实时操作的方屏作品

只在 archive/saved-snow/realtime 新建，各目录互斥，旧 snowdrop/ 所有内容只读。按项目上一阶段持续限流和 2056 未有恢复证据的授权，继续 codex / gpt-6.1-terra / xhigh worker。以成品质感为判据，不能用视频或平面贴图做替身。场景实时光照、几何、遮挡、独立交互。原画与几何分区匹配的 UV 材质采样可用。不做对照片的平面变形。对照 ../snowdrop/design/portrait-r1.png （主外观）和 ../snowdrop/reviews/life/*.png。允许读 workspace/20261207-hamster-diorama 的 Three.js 旧工程作技术参考，视觉目标大幅超过它。

## 统一尺寸

Three.js 0.180，ESM import * as THREE from 'three'。右手，Y朝上，X向画面右，Z朝镜头；飞行/转向 yaw>0 角色向右看。地板 y=0。内墙 x=±2.05，后墙 z=-2.45，天花板 y=3.6。前方开口。方形画面。摄影机初始参考 pos=(0,1.75,6.25)，target=(0,1.14,0.50)，FOV 28°，近处确保脚趾和玩具完整；漫游稍拉远或跟随。主角脚底原点 (0,0,0.62)，高1.88含头顶爱心，宽约1.23；朝 +Z。抱球局部中心 (0,.665,.66) 半径 .218，球在手里跟随宠物的局部抓握点。小窝中心 (-1.14,-.72) 指 x,z，外半径 .81,.73，睡面 y=.24，前沿低便于跨入；睡姿可略蜷缩。左篮及叠枕 x<-1,z<-1.59。右后矮架及绿植 x>.82,z<-1.4。互动地面球活动区 x±1.55，z[-1.25,1.11]，排除窝。宠物可走区 x±1.28,z[-.85,.82]。地板向镜头延伸保证无穿帮。球半径不可忽略，角色移动要优先防出界穿插。订妆阶段环境颜色管理为 renderer.outputColorSpace=THREE.SRGBColorSpace，THREE.NoToneMapping，exposure=1，PCFSoftShadowMap；灯光由 world 创建，基本强度半球约1.7+左上暖阳约2+背面轮廓光，控制白毛不过曝。

## 交接接口，均同步创建

- pet/index.js 出口 createPet({quality}) 返回 {root,update,grip}，root、grip 为 Object3D，grip 为在root局部动态抓握的子锚点，球由 app 同步到其世界坐标、旋转。root 的 position、rotation.y 由 app 独占；内部其余姿态含压低睡姿均由 pet 处理。update(p,dt) 每帧输入秒 dt，p 是普通对象，字段均为数值，缺省0。time 累计秒，walk 0..1，phase 步态周期弧度，yaw、pitch、tilt 是头部局部左右、抬头、歪头角弧度，pitch>0抬头，yaw>0向右；blink 0开1闭，sleep 0..1 从站到蜷睡，hug 0..1 从自然放手到抱球，reach 0..1 向前下探爪捡球（=1双爪接近地面局部z=.68，grip.y=.218），wave 0..1 举起前爪打招呼，pat 0..1 亲昵蹭手，smile 0..1，ear 0..1 抖动，breath 幅度 -1..1。pet 负责脚步、腿、尾巴、表情及动态毛发等具体细节。pet根下网格可被整体拾取。quality 字符串 'high' 或 'low'。
- world/index.js 出口 createWorld({scene,quality,renderer}) 负责房间、灯光、独立球几何和风铃。返回 {ball,bed,chime,update}，前三者为可 raycast 的 Object3D（含子孙），均已添加到场景；ball 父为 scene，中心为其局部原点，实际位置、四元数由 app 控制；bed 和 chime 为对应可点击组。update({time,chime},dt)，chime 为弧度，数值带符号的钟摆角度由 app 驱动，场景可有轻微自然微风。静态接触影与灯光归 world，两个动态角色和球的脚底软阴影、镜头、色彩管理归 app。床前沿允许蜷在里面，不能挡住眼睛。
- app 写入 app/、qa/、根目录构建脚本和包配置、入口与自包含成品 小屋.html，负责整合、行为、键鼠触屏与测试。构建用 esbuild bundle，支持 import xxx from './asset.png' 及 jpg/webp 作为 dataurl；file:// 直开，不联网。用 scene.add(pet.root)，将 THREE 内 world 伙伴传入，不依赖未就绪的另一方自测可各用本目录临时 harness，最终必须实测真实合版。其他两人不要写根目录或 qa。无第三方下载。测试证据分别置于 pet/checks、world/checks、qa/。主会话管理 review/、contract.md 和交付材料。
- 在仓库根目录运行 `npm ci`，浏览器测试使用本机 Chromium。
