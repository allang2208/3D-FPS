# 树篱迷宫 V26 · 墙根堆叶

2026-12-15　[功能入口](../../../../Docs/Production/README.md) · [V25 恢复基线](../PlanA25/README.md) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA26/) · [资产回执与原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26/)

## 近景轮廓与成本分配

[旧网格输入](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26/before_meshes.json)中，V25 EdgeA 以屏幕尺寸 0.390 和 0.154 切换，PocketA 与 FanA 共用 0.224 和 0.084。原制作程序在主堆的中远档仅保留三分之一和九分之一立体叶片。透视压缩后，贴地扫描层在画面中占比增加。

本批采用项目地编的连续边界、完整单叶和分区实例化方法，按用途分配近景几何。输入仍是 V23 的 17 个 Quixel 干叶轮廓和三张单叶 PBR 纹理。叶色保持赭棕和枯黄。每片叶沿纵轴建立尖端、叶脊和折面。沿墙方向使用不同相位的高低峰，密集内层压暗，外缘用低卷叶形成散口。高程随离墙距离衰减，贴地散叶延伸到叶堆以外。

- 三级改为四级几何。第一档降级时完整保留表面叶子的位置和数量，优先减少被覆盖的内层和每片的分段。再远一级省略内部叶片，表面仍保留独立网格。最远级进一步简化平缓区域，保留堆顶和边缘。近中景不再依赖透明底图。[专用材质](autumn.ush)采用不透明双面着色、单叶色差和叶脊明暗，跟随 WeatherWetness。
- [作者脚本](author.py)按各网格实际包围球半径和 [配方](recipe.json) 的 lod_reference_cm 分别设置屏幕阈值。默认参考距离为 805、1540、2250 cm，受相机视场、实例缩放、引擎细节设置和剔除距离影响。以 EdgeA 为例，三次切换值为 0.10833、0.05663、0.03876。未强制 LOD0，未调整全局纹理、抗锯齿或植被设置。
- 运行区沿用 16 组 HISM、5000 簇上限与现有遮挡和门口避让。固定区划为 14 组局部网格，共 305 个落点，便于分别剔除。各级三角面与设置见 [lods.json](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26/lods.json)。近中距会保留更多几何，分区也增加固定区的独立组件数。没有实测帧时间，不据此推断净性能收益。

## 形态与布置

| 形态 | V25 长 × 深 | V26 长 × 深 | V26 主体堆高参数 |
| --- | --- | --- | --- |
| 石沿及墙根 | 160 × 42 cm | 176 × 66 cm | 11.5–14.5 cm |
| 墙角及底座 | 74 × 40 cm | 90 × 59 cm | 13.5–16 cm |
| 外沿散叶 | 68 × 35 cm | 78 × 48 cm | 低矮散铺 |
| 零散叶片 | 17 × 14 cm | 20 × 16 cm | 贴地 |

尺寸是制作范围，实际形状由风向、局部高低、贴地和实例缩放决定。edge_chance 从 0.90 调到 0.97，wall_chance 从 0.78 调到 0.87。edge_spill_chance 从 0.36 调到 0.64，外扩偏移由 32 增至 44 cm，转角延伸由 39 增至 46 cm。生成器沿用 [HedgeMazeLeafLitter.cpp](../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp) 的尺寸包络和主路留白。制作程序在外缘限制顶点半径，避免穿入已保护的门口。

## 制作和恢复

1. [baseline.py](baseline.py) 保存 V25 地图、落叶配置、旧入口网格与生成器源码。[read_live.py](read_live.py) 读取旧材质与 LOD。Blender 5.1 运行 [build.py](build.py)，生成 Autumn26.blend、Meshes、kit.json 和 approach.json。
2. [author.py](author.py) 导入分级网格和材质。[level.py](level.py) 沿用原关卡落叶锚点变换，首块使用既有 HM_A19_EntryDrift，其他 13 块使用 HM_A26_Entry 前缀。[publish.py](publish.py) 合并 [正式迷宫目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 的落叶网格及参数，保留 V24 泥床、实测底座和其他资产绑定。
3. D:/FPS3D/FPSGAME/Content/ 联接至 F:/FPSGAMEData/Content/。正式包 /Game/Dungeons/HedgeMaze/PlanA26/，由 /Game/GameMaps/Design/L_HedgeMaze_Subject 和随机迷宫生成器使用。恢复 V25 时按 [Before](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26/Before/) 和 map.json 还原原锚点、移除本批新增的入口分块并恢复目录中落叶参数及引用，保留后续其他修改。新包可独立留库。NAS 待备份。
4. 本次未运行游戏、拍摄或做性能测试。旧版截图不代表当前效果。
