# 松鼠小屋 A2 · 被球挡住的画面

四张底图都用内置 imagegen 从现有片段的单帧做局部物体移除。没有重新生成整段视频。图中原本不可见的毛发、指尖和阴影是生成的推测，不能作为真实三维遮挡或球体深度的证据。实际试玩以浏览器运行时画面为准。

| 交互时刻 | 参考帧 | 空手底图 | 实际提示词 |
| --- | --- | --- | --- |
| 地面球移开 | [举爪](../prototype/checks/frames/key-02.jpg) | [胸腹、脚边和地面](ground.png) | [ground](ground.md) |
| 从歪头姿势拿球 | [侧抱](../evidence/reviewed/detail/078.jpg) | [歪头时的空爪](tilt.png) | [tilt](tilt.md) |
| 从正面姿势拿球 | [正面](../prototype/checks/frames/key-01.jpg) | [空爪与下巴投影](neutral.png) | [neutral](neutral.md) |
| 伸爪时扑空 | [低头](../evidence/reviewed/detail/038.jpg) | [趾尖与腹部暗面](reach.png) | [reach](reach.md) |

这几张是合成素材。评审时要看球离开后空出来的区域有没有残色、重复指尖、亮暗突变，也要看新位置的球是否贴地，尤其注意原片里球落地回弹的瞬间。
