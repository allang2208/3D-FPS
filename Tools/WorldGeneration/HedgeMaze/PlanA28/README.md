# 树篱迷宫 V28 · 墙根疏密与叶缘精修

2026-12-15　[功能索引](../../../../Docs/Production/README.md) · [V27 基线](../PlanA27/README.md) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA28/) · [批次和恢复副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA28/)

## 沿墙布置

[HedgeMazeLeafLitter.cpp](../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp) 从实际墙面和石沿的平面位置、朝向及地图种子取得沿线随机序列。每段只接收落入自身半开区间的候选点。共线相邻段共享波形和点位序号，取消每格两堆和必补一堆的规则。落点位置、堆高和外溢量同时受沿线起伏和风向影响。疏段允许留出砖面，局部配零散单叶。保留原有凳脚、石钵、火盆等锚点，内角和两条石沿交会处另行安排。降级成短簇时恢复本身高度，避免把转角的高度系数带给散叶。

[recipe.json](recipe.json) 的参数分别用于随机区和固定区的制作。实际随机区读取 [hedgemaze_catalog.json](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 的 leaf_litter 字段。

| 参数 | 设置 | 含义 |
| --- | ---: | --- |
| bank_spacing_cm | 133 | 平均候选间距的基准。每条墙单独取间距，每个落点再偏移 |
| bank_wave_cm | 816 | 主要积叶带的疏密周期，叠加短周期及局部随机量 |
| bank_gap_floor | 0.205 | 低于此值时不放主堆，偶尔留散叶 |
| approach_clear_cm | 162 | 保留门洞避让半径，另计叶堆尺寸 |
| max_bunches | 5000 | 随机区原有的实例预算上限 |

[固定区域](build.py) 采用同样的风向和波形参数，使用固定随机流。入口和前庭共生成 292 组积叶，保留 14 个独立分区。配置里没有硬编码特定游戏种子或摄影机位置。

## 近景造型

- 高精度外缘、堆顶和独立叶片采用 9 道横截面，堆面叶片采用 7 道。中脉和叶缘分开分配顶点，按扫描轮廓的轴向比例控制肩宽、圆度和不对称程度。叶缘随卷曲方向小幅弯曲，减小锯齿振幅。
- 每片叶的色调、叶龄和叶尖渐变保存在网格属性中。按几何连通边平滑部分烘焙遮挡，独立叶片之间不混合顶点。[材质](autumn.ush) 连续混合深褐、铜棕和赭黄，控制极亮和极暗纹理，减轻斜视下的叶脉高光。保留雨天响应、V27 压实叶层和浅视差。
- 沿用 16 个 HISM 池、四档模型、LOD 距离、单一不透明材质槽与无碰撞设置。近景轮廓增加了部分几何成本。网格参数见 [lods.json](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA28/lods.json)。没有实测帧率或视觉验收，本批无新增审片图。

## 制作和恢复

1. [stage.py](stage.py) 在 Work/HedgeMazeCamp/A28Stage 隔离目标包及地图，保存改动前的 V27 基线。Blender 5.1 后台运行 [build.py](build.py)。外置源包括 Autumn28.blend、Meshes、kit.json 和 approach.json。
2. [author.py](author.py) 和 [level.py](level.py) 由 UE 5.8 后台执行。[stage_catalog.py](stage_catalog.py) 更新副本资源索引，[publish.py](publish.py) 按限定清单、源摘要和编辑器占用状态接入正式工程。D:/FPS3D/FPSGAME/Content/ 联接 F:/FPSGAMEData/Content/。/Game/Dungeons/HedgeMaze/PlanA28/ 供 /Game/GameMaps/Design/L_HedgeMaze_Subject 和随机迷宫生成器使用。V23 扫描图和 V27 的两张 2K 叶丘贴图为共享输入，保持原样。
3. [Before](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA28/Before/) 保留 V27 原地图、目录和 HedgeMazeLeafLitter.cpp。需回退时按差异还原入口的 14 个网格绑定、目录叶层和沿墙生成代码，保留后续其他改动，再编译 FPSGAMEEditor。V27 资产留库。NAS 待备份。
