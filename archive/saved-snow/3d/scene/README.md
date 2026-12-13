# 《替你留了一场雪》3D 版 — Blender 场景

《替你留了一场雪》像素互动版的写实 3D 场景。全部几何、材质、灯光由本目录下的脚本程序化生成，
不依赖任何外部贴图、模型库或网络资源；`snow.blend` 自包含，可独立打开编辑。

## 交付物

| 文件 | 说明 |
| --- | --- |
| `snow.blend` | Blender 4.5.17 工程，含模型、材质、灯光与相机弧线关键帧 |
| `preview.png` | 960×540 正面快速预览（自查用） |
| `still.png` | 1920×1080 高清正面成片，Cycles 64 采样 + 降噪 |
| `sleep.png` | 正面闭眼抱球睡姿，与 `frames/12.png` 同机位、同尺寸 |
| `wish.png` | 正面睁眼、球体微微发光、树上彩灯更亮 |
| `frames/00.png` … `frames/24.png` | 25 张 1152×648 相机弧线视差帧 |
| `projections.json` | 球心归一化坐标，供前端叠加雪粒子与文字 |
| `build_scene.py` / `render.py` | 确定性构建与渲染脚本 |
| `snowlib/` | 几何、材质、毛发、角色、布景、灯光模块 |
| `verify_framing.py` | 校验各视角主体是否被裁断 |
| `diagnose_frame.py` | 逐像素射线检测，用于定位画面中的意外几何 |
| `probe_api.py` | 一次性 API 探测脚本（构建前确认 Blender 4.5 特性） |
| `logs/batch.log` | 批渲日志 |

## 重建与渲染

将 Blender 4.5 的可执行文件加入 PATH。

```sh
BL=blender
$BL -b -t 6 --python build_scene.py          # 生成 snow.blend
$BL -b snow.blend -t 6 --python render.py -- all   # 批渲全部交付物
$BL -b snow.blend -t 6 --python verify_framing.py   # 裁断校验
```

`render.py` 支持 `preview` / `still` / `frames` / `states` / `projections` / `all` 六种模式。

## 场景约定

- 坐标：Z 轴向上，相机位于 −Y 方向看向 +Y，窗台表面为 z = 0。
- 相机：65mm 镜头，绕主体中心沿半径 7.74 的圆弧从 −12° 扫到 +12°，逐帧关键帧；
  帧 13 为正面（对应 `frames/12.png`），帧 30 为睡姿，帧 31 为许愿。
- 对焦：f/2.0，焦点空物体位于面部与球之间；背景村庄灯光因此自然散景。
- 文字留白：画面顶部 6%–21% 为夜空，横向 30%–70% 无主体遮挡。
- 主体占比：头顶到脚底约占画高 66%（要求 62%–70%）。

## 角色做法要点

- **毛发**：`bpy.data.hair_curves` 直接写入控制点，Cycles 以真实曲线几何渲染，
  无贴图卡片、无粒子缓存，`.blend` 自包含。共约 107,000 根。
- **眼睛**：按头部椭球解析求交定位，嵌入面部并留出高光，眼周毛发用「到眼轴距离」
  判定排除，因此不会出现秃圈或悬空。
- **嘴**：拆成「鼻下竖线 + 左右两段笑弧」三条独立笔画，共用底部中心点，
  避免一条折线横跨口鼻而被实体遮断。
- **实体网格与毛发分离**：实体使用哑光 Principled 绒面底材，毛发单独使用
  Principled Hair，底材只负责在毛发稀疏处兜底。

## 校验记录

- `verify_framing.py`：27 个交付帧（25 角度 + 睡姿 + 许愿）主体裁断数为 0。
- `projections.json` 由 `bpy_extras.object_utils.world_to_camera_view` 计算，
  图像左上为原点、向下为正，与前端叠加层坐标一致。
- 运行设备：Apple M5 / Blender 4.5.17 / Cycles Metal GPU，单进程 6 线程。
