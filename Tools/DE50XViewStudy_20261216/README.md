# DE-50X V2 与 V9 手臂的第一人称动作预览 R1

本版供挑选动作表现。使用已定稿的 [V2 美术母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2/DE50X_V2.blend)、项目 V9 表面与手臂姿势。镜头、节奏、手指校正、场景与转场在 Blender 预览中单独制作。未读取或导入 GMod 动画轨道。原件保留。尚未生成 UE 动画序列，未更改正式游戏资产或执行游戏测试。

| 片段 | 帧段（含首尾） | 时长 |
|---|---|---|
| [装备](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R1/01_Equip.mp4) | 1–96 | 1.6 秒 |
| [检视](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R1/02_Inspect.mp4) | 97–390 | 4.9 秒 |
| [换弹](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R1/03_Reload.mp4) | 391–552 | 2.7 秒 |

[60 fps 连播](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R1/DE50X_V9_R1_60fps.mp4) 为静音画面。各段计入回到待机后的停顿，时长仅用于动画预览。换弹片段使用无内部结构的临时外观道具，未改 V2 母版。[动图](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R1/DE50X_V9_R1.gif) 为 20 fps 的带分段标记版本。

## 可编辑源

[Blender 演示工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R1/DE50X_V9_Study_R1.blend) 保存三段时间轴标记。手部采用逐帧绝对形态键缓存，模型和镜头保留关键帧。模型在此场景合为展示网格，原始分件仍在 V2。工程默认停在检视段。以相机视图为准，未制作第三人称动作。

## 制作入口

- [v9.py](v9.py) 沿用 [V9 母版数据](../../SourceAssets/BareSkinV9M4_20261017) 和 [项目表面迁移脚本](../../SourceAssets/BareSkinV9Rollout_20261017)。由原始手臂骨架、权重、UV 和肘腕校正形状派生预览网格。
- [motion.py](motion.py) 用项目 M1911 双手姿势库作为动画起点，重新安排节拍并生成手部及镜头曲线。输入为项目内 ClipsSim2/M1911.json 的 Contact20260913 条目。
- [view.py](view.py) 生成展示场景、时间轴和 Cycles 帧。使用 Blender 5.1.2。制作中间文件写入工程 Work/DE50XViewStudy_20261216。
- [encode.py](encode.py) 生成 H.264 画面及 GIF。输出文件记录在 [Files.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R1/Files.json)。本地修订为 R1，尚无 NAS 备份批次。
