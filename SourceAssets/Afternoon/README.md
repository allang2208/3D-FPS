# 午后 · 双形态终稿

游戏内同一角色共用 Kaitlin 骨架。旅行时头罩内有一片海，战斗时显露白鳞、龙角和蓝眼。纸船胸针、黄铜手与斜挎包贯穿两个形态。

## 编辑入口

| 内容 | 保留版本与制作源 | 正式包 |
|---|---|---|
| 旅行装和双点背带 | [R15 母版](Garments/R15/Author/Afternoon_Carry.blend)、[承重数据](Garments/R15/Author/Carry.json) | `/Game/Characters/Afternoon/Garments/R15/SK_Afternoon_Traveler_Carry_Kaitlin` |
| 弧面天气屏 | [R14 头罩](Heads/R14/Game/Hood.json)、[天气材质](Heads/R14/Author/Weather.ush) | `/Game/Characters/Afternoon/Heads/R14/SK_Afternoon_Hood_Wisp_Kaitlin` |
| 白龙头模 | [R2 头模](Heads/R2/Game/WhiteDragonHead.glb)，原创设计和用户提供的 Meshy 源仅本机保留 | `/Game/Characters/Afternoon/Heads/R2/SK_Afternoon_WhiteDragonHead_Kaitlin` |
| 白龙衣装 | [R11 母版](Garments/R11/Author/Afternoon_WhiteDragon.blend)，含 592 片鳞甲，作为战斗装编辑源 | `/Game/Characters/Afternoon/Garments/R11/SK_Afternoon_WhiteDragon_Bias_Kaitlin` |
| 《引星》 | [03 精修动作母版](Tideline/R2/Masters/Afternoon_Star.blend)、[60 Hz 曲线](Tideline/R2/Tracks/Star.npz)、[原速成片](F:/FPSGAMEData/ArtReviews/Afternoon/20261227-Tideline-R2/Star.mp4) | `/Game/Characters/Afternoon/Tideline/R2/A_Afternoon_StarTide_R2` |
| 《潮线》 | [R3 配方](Tideline/R3/Tide.json)、[去重复包体的战斗装](Tideline/R3/Game/TideArmor.json)、[正向演出](F:/FPSGAMEData/ArtReviews/Afternoon/20261228-Tideline-R3/Tideline.mp4) | `/Game/Characters/Afternoon/Tideline/R3/SK_Aft_TideArmor` 与 `Materials/M_Tide_*` |

使用 [AfternoonTraveler 源码](../../Plugins/AfternoonTraveler/Source/AfternoonTraveler/Private/)。主神空间房主或单机开发控制台的 `Afternoon.Tide 1` 触发正向演出，`Afternoon.Tide 0` 直接复位。角色与演出时刻由服务器决定，个人招手和注视在本地响应。左手扶包由动画代理按包体坐标处理，在第 79 帧开始松手，至第 122 帧交还原动作。离线短片不含后续的运行时手部修订。

## 制作链与恢复

- [服装与动作工具](../../Tools/GarmentLab/Afternoon/)保留制版、布料与表面、肩髋权重、LOD、原生骨架导出、UE 导入与动作精修。R15 与 R3 共用 R15 包体和背带。不要在显形时重复挂 R11 的旧背带。R3 的水线数据由 `Tideline/Revelation/stream.py` 从 R2 轨迹生成，运行副本放在 `Plugins/AfternoonTraveler/Resources/TideR3.bin`。
- 原游戏内头模和服装从 [Heads](Heads/) 与 [Garments](Garments/) 进入。R6 表面和绑定、R9/R10 裁片及姿势数据、R13 头罩输入、R14 旅装中间数据、选定的 R1 第 03 条轨迹和 Carry05 锚点仍有读取者，不能按旧编号整批移除。头部和衣装的旧版复现或历史横评要先按归档清单恢复所需批次。重新制作请使用新批次，避免覆盖终稿。
- 本机 `SourceAssets/Afternoon` 下分版联接到 `F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon`。内容根为 `F:/FPSGAMEData/Content`。[收尾结论](../../Docs/Production/Afternoon-Closeout-20261228.md)记录联机和性能边界。[清理与源码发布](../../Docs/Publication/Afternoon-Final-20261228.md)记录归档与恢复路径。正式版本是否实机验收以收尾结论为准。
