# DE-50X 外观 V2.1 与第一人称动作预览 R2

以用户[红圈标注图](../../SourceAssets/DesertEagleConcept20261216/V2_1/DE50X_Redline.png)为造型依据，修改下沿两端弧线、正面转折、底面凹区和细亮边。V9 手模比例、相机焦距与 R1 相同。道具相对 V9 放大 20%，调整了双手的画面位置及检视、换弹高点。放大倍率已写入独立母版，使用此版无需再次缩放。仅交付游戏外观和 Blender 展示动画，没有写入 UE 数据。

## 可编辑文件

- [V2.1 分件母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_1/DE50X_V2_1.blend) 与 [两套 4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_1/Maps/)。161 个网格共 70,430 个三角面，按材质分为两套图集。见 [UV 排布记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_1/UV.json) 和 [网格清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_1/geometry.json)。
- [R2 动画工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R2/DE50X_V9_Study_R2.blend) 保留时间轴分段，V9 手部为绝对形态键缓存。道具只在动画工程中合并显示。沿用 R1 的临时外观道具和手部姿势库，未迁移 GMod 动画轨道。
- [R2 连播](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R2/DE50X_V9_R2_60fps.mp4) 与 [同步对照](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R2/R1_R2_Sync.mp4) 均按 60 fps 输出。装备、检视、换弹分别为第 1–96、97–390、391–552 帧。预览无音轨。
- [新旧比例](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R2/Grip_Comparison.png) 并列展示第 157 帧和第 76 帧。 [下沿三视角](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R2/LowerEdge_Comparison.png) 采用相同取景突出形状变化，静物图对齐显示尺度，实际放大效果见动作对照。
- [归档清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R2/Files.json) 记录各文件哈希。上一版由 [V2 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2/DE50X_V2.blend) 与 [R1 演示工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R1/DE50X_V9_Study_R1.blend) 保留。未登记 NAS 快照。

## 制作路径

本目录的脚本从工程根解析工作区 `Work/DE50XViewStudy_R2_20261216`。沿用 [V2 造型与表面流程](../DesertEagleArtV2_20261216/README.md)，由 sculpt、layout、prepare、paint、bake、maps、finish 生成原单位下的工作源与渲染，release_scale 写出放大后的分件母版。Blender 的工作源在 Art 中，放大后的独立母版在 Release 中，着色贴图已内嵌。

动画入口沿用 [R1 数据来源](../DE50XViewStudy_20261216/README.md)。工作区 bind.npz 复用 R1 的 V9 绑定数据，可由 v9.py 恢复。motion 负责动作缓存，view 生成帧与演示工程，encode 和 compare_clips 输出视频与动图，compare_original 和 comparison 生成对比图。
