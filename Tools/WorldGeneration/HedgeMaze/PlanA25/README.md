# 树篱迷宫 V25 · 扩大落叶覆盖

2026-12-15　[功能索引](../../../../Docs/Production/README.md) · [上一版](../PlanA24/README.md) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA25/) · [V24 原件和保存记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA25/)

## 铺撒控制

[recipe.json](recipe.json) 是本批制作配方。[HedgeMazeLeafLitter.cpp](../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp) 从 [正式迷宫配置](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 的 leaf_litter 读取运行参数，复用原房间、路沿、泥床、门口和摆件变换。种子盐及布局求解保持原样。

| 参数 | V24 | V25 | 影响 |
| --- | --- | --- | --- |
| edge_chance | 0.75 | 0.90 | 路沿叶带抽取基准，叠加风向权重。整段石沿两处均未抽中时补一处候选 |
| wall_chance | 0.63 | 0.78 | 墙根积叶基准概率 |
| object_chance | 0.74 | 0.86 | 次要摆件参与概率 |
| sparse_chance | 0.25 | 0.34 | 零散叶与末端过渡 |
| return_chance | — | 0.82 | 主摆件侧面向相邻面延伸的概率下限 |
| edge_spill_chance | — | 0.36 | 随机挑一侧向外摊开 |
| spill_cm / corner_return_cm | — | 32 / 39 | 沿外侧和转角放置短叶簇的参考偏移，单位 cm |
| max_bunches | 4200 | 5000 | 每次生成的总簇数上限，优先保留摆件和转角 |

- blade_patch_cm 控制制作时的局部长度与深度，单位 cm。石沿 160 × 42，脚边 74 × 40，外缘 68 × 35，散叶 17 × 14。保留 V24 的三倍单组叶片数配方、叶片原始长度范围和材质。叶片从接触面向外分散，扫描底层随轮廓变化。实际投影受随机缩放和剔除影响。调整这些尺寸需重制模型，并同步考虑 C++ 中用于门口净空和泥床贴合的 Span 包络。
- 动态叶带按新尺寸避让 162 cm 门口净空。长叶带放不下时尝试短簇。泥地沿用三角面高程和坡度约束。保留 16 组 HISM、三级 LOD、原剔除距离和无碰撞设置。固定入口使用 294 组贴地组合，入口三档面数为 249360 / 68043 / 18870。
- 审片图仍归 [V24](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA24-Selected/index.html)。本批未运行游戏、截图或测试，未测定覆盖面积增幅及实际性能。

## 制作和恢复

- [baseline.py](baseline.py) 保存本次改动前的地图、迷宫目录和积叶源码。Blender 5.1 后台执行 [build.py](build.py)，以 V24 固定区域锚点和 V23 原始轮廓制作 Autumn25.blend、Meshes、kit.json 和 approach.json。UE 5.8 无界面执行 [author.py](author.py) 保存 17 个网格及入口地图。[publish.py](publish.py) 保留实测底座、泥地及其他配置，仅合并叶层与相关网格路径。
- D:/FPS3D/FPSGAME/Content/ 联接至 F:/FPSGAMEData/Content/。正式包 /Game/Dungeons/HedgeMaze/PlanA25/Meshes/，使用者为 /Game/GameMaps/Design/L_HedgeMaze_Subject 和随机区生成器。材质复用 /Game/Dungeons/HedgeMaze/PlanA24/Materials/M_HM_A24_Litter。
- [FPSGAMEEditor 构建](../../../../Saved/BuildEditor/build-20261215-165242.log) · [导入与保存](../../../../Work/HedgeMazeCamp/A25_author_165323.log) · [V24 恢复原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA25/Before/)。恢复时按差异还原积叶配置、网格绑定、地图中的 HM_A19_EntryDrift 和本批源码，保留其他并行改动。新资源可独立留库。NAS 待备份。
