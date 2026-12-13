# 城镇能源系统 · 金色悬浮魔晶

[Blender 5.1 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/GoldenCrystal_Master.blend) · [V2 概念图](F:/FPSGAMEData/ArtReviews/TownEnergy/20261212-GoldenCrystal-V2/) · [Cycles 成图](F:/FPSGAMEData/ArtReviews/TownEnergy/20261212-GoldenCrystal-ModelR2/)

R2 调整了金色透射、锻铁及老石板色调、局部灯光、碎石边缘和俯视机位。保留 [R1 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR1/GoldenCrystal_Master.blend) 与 [R1 成图](F:/FPSGAMEData/ArtReviews/TownEnergy/20261212-GoldenCrystal-ModelR1/)，各自的制作脚本已嵌入对应母版。

## 编辑

- 本批为 `20261212-GoldenCrystal-ModelR2`。以 V2 的中段交叉链为准，四个地环呈正方形分布。正面朝 −Y，Z 向上，地基底面中心为原点。
- 图中没有绝对标尺。暂定晶体全高 3.00 m、对角宽 1.00 m、正六棱柱直段高 1.722 m。石台直径 4.00 m、名义厚度 0.24 m。晶尖至中央石面约 0.45 m。链带中心距地面 2.19 m。含地基总高约 3.69 m。
- 选中 `Golden Crystal  |  SCALE` 做整组等比缩放。00 集合是模型，90 集合单独收纳渲染布景、照明和相机。主体的中心、地环高度或间距需要联动调整时，改 [sculpt.py](sculpt.py) 和 [restraints.py](restraints.py) 后另起批次重建。链节是独立网格，悬浮姿态固定，未做物理解算或动画。
- [finishes.py](finishes.py) 从 [MagicCrystalOre_Master.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/MagicCrystalOre/MagicCrystalOre_Master.blend) 追加 `Mat_MagicCrystalOre_Crystal` 的独立副本。保留分区裂纹、掠射高光与微法线，调整为折射率 1.544 的金色透射和体积吸收。内部晶脉由可编辑曲线与微小晶粒构成。中央圆石的局部聚光纹由 `receiver` 材质和灯光辅助表现。
- [foundation.py](foundation.py) 生成中央圆石、内圈 12 块、外圈 16 块、铜嵌条及接缝碎石。四条斜链和两道交叉缠链按曲线排布，弯曲和链环朝向已写入几何。
- [atelier.py](atelier.py) 设置四个机位。01 主视角、02 斜俯视、03 中段铁链、04 地环特写。图像编辑器内有已打包的 V2 参考图，文本编辑器内有重建用 Python 源码副本。正式脚本从本目录维护。

## 按原配方重建

从 FPSGAME 工程根运行。目标批次改为新的空目录，保留现有母版及成图。输入包括 F 盘原矿母版、V2 两张概念图和 Blender 自带的 courtyard.exr。渲染写入同名的 ArtReviews 批次。

~~~powershell
& 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --background --factory-startup --disable-autoexec -t 8 --python-exit-code 1 --python 'Tools/WorldGeneration/TownEnergy/build.py' -- --data 'F:/FPSGAMEData' --batch 'GoldenCrystal-Rebuild-01' --samples 128
~~~

以上两批为作者母版，城镇内引用下面的游戏资产。

## 城镇当前游戏版 · 20261212-AmberR4

[造型参考](F:/FPSGAMEData/ArtReviews/TownEnergy/20261212-GoldenCrystal-ModelR2/01_GoldenCrystal.png) · [地锚参考](F:/FPSGAMEData/ArtReviews/TownEnergy/20261212-GoldenCrystal-ModelR2/04_Mooring.png) · [网格与表面数据](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/AmberR4/) · [全量导入记录](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-AmberR4/imported.json) · [石台原件](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/AmberR4/InlaidPlinth/SM_TE_Stone.fbx) · [嵌铜石台](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-AmberR4/InlaidPlinth/imported.json) · [最终切线与保存](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-AmberR4/NativeFinish/imported.json)

[运行时入口](../../../Source/FPSGAME/WorldGeneration/TownEnergyVisual.cpp) 使用 `/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR4` 下的 `SM_TE_Plinth`、`SM_TE_Crystal`、`SM_TE_Veins`、`SM_TE_Harness`、`SM_TE_Link`、`SM_TE_Dust`。首轮导出的 `SM_TE_Stone` 为中间版本。尺寸、碰撞、4 组地锚、每侧 29 个活动链节、交互与能源消耗沿用 R3。

### 编辑位置

- [精细建模](amber_detail.py) 和 [导出](export_game.py) 保留 R2 主图的六边形切面、包裹体、不同粗细的分叉晶脉、黑铁链交叉缠绕、铜质止推环、压边与刻度。主晶体向内折射后，按六个侧面和十二个锥面的交点估算光程与背面反射。[晶体着色](QuartzOptics.ush) 在制作材质时嵌入 UE 包，游戏不读取作者脚本。
- [表面数据生成](bake_surface_fields.py) 按石台直径 540 cm、中心圆石直径 202 cm 以及脚板半径 221.94 cm 计算接触暗部、缺口、青苔与锈迹。调整地环时同步修改这几个尺寸及 [运动组件](../../../Source/FPSGAME/WorldGeneration/TownEnergyMotion.cpp)。晶体内纹复用矿洞裂隙图，石材复用教堂 01A 套图。
- [材质](amber_refined.py) 使用四张新的线性数据贴图。2K 的 Masonry 记录表面磨损与污迹，1K 的 Forged 记录锻造法线和磨亮程度，1K 的 Caustic 记录两层聚光及散射，1K 的 Silk 记录晶体絮纹与微粒。通道表见 [channels.json](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/AmberR4/Surface/channels.json)。开关仍由世界生命值决定，损毁时无呼吸、金尘和地面聚光，保留静态琥珀切面。
- 细化层只在近处保留。石台五档、缠链及晶脉四档、实例化牵引链三档。新增纹理可流送，未增加光源、额外物理实体或网络状态。

### 重建流程

1. 在 FPSGAME 工程根执行 Python 3.11 的 `Tools/WorldGeneration/TownEnergy/bake_surface_fields.py`，传入新的 F 盘输出目录。需要 NumPy、SciPy 和 OpenCV。
2. Blender 5.1 加载上方 R2 母版，后台执行 `export_game.py`，在双横线后传同一输出目录和 `--amber-r4`。旧的 `--amber` 仍生成 R3。近景晶体、锻造接触区和整圈石板的第二组 UV 各有用途，导入时不重排。
3. 通过 `TOWN_SOURCE` 指定含 parts.json、placement.json 和 Surface 的目录，`TOWN_BATCH` 指向独立回执目录，设置 `TOWN_MESH_ONLY=0`。用 UE 5.8 PythonScript 无界面命令执行 [导入脚本](import_game.py)，启用 D3D12 SM6，使用传统 FBX 导入。正式包使用 TownEnergyAmberR4 标记。
4. 将 `TOWN_BATCH` 指向单独的完成批次，按 [finish_plinth.py](finish_plinth.py) 在 UE 中对嵌铜石台使用第一组 UV 生成原生切线并保存。该步骤保留材质分区和碰撞。历史 R3 包及作者母版保留。

## 城镇游戏版 · 20261212-AmberR3（历史版本）

- [游戏源和网格清单](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/AmberR3/) · [完整导入回执](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-AmberR3/imported.json) · [最终石板源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/AmberR3/StoneJoints/) · [石板更新回执](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-AmberR3/StoneJoints/imported.json)。运行时加载 `/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR3`。原 ShrineFitR2 包、母版及其截图均保留。
- 在米制 R2 母版上运行 [export_game.py](export_game.py)，在输出目录参数后追加 `--amber`。一次性将 ShrineFitR2 的厘米坐标围绕地面等比放大 1.5 倍。石台直径约 5.40 m，含石台静止高度约 6.44 m，碰撞同步调整。固定端并入石台，腰部扣件与缠链使用独立网格。单链节以长轴为局部 X 轴、中心为原点。
- [import_game.py](import_game.py) 根据 placement.json 的版本选定子目录。全量制作使用 TOWN_MESH_ONLY=0；沿用材质只更新石板时使用 TOWN_MESH_ONLY=1 和 TOWN_PART=Stone。石缝碎石与青苔保留整块几何，避免对亚毫米倒角做减面。材质见 [amber_materials.py](amber_materials.py)，复用原矿分叉裂纹图与教堂矮墙 01A 套图。
- [运动](../../../Source/FPSGAME/WorldGeneration/TownEnergyMotion.cpp) · [世界与灯光](../../../Source/FPSGAME/WorldGeneration/TownEnergyVisual.cpp)。调整吊点时同步修改 restraints.py 的角件与地环位置、运动代码的端点。四条链共用一个实例化组件，每条 29 节，重力、阻尼和固定端长度约束在本地解算。晶体、内部脉络、浮尘和腰链共用位移。碰撞和导航固定，专服无需视觉模拟。
- [交互](../../../Source/FPSGAME/UI/ColdSteelWorldInteraction.cpp) · [绿色轮廓](../../../Source/FPSGAME/UI/ResidentHighlightSubsystem.cpp)。使用 NPC 交互同款描边，只勾勒晶体外沿。损毁后使用静态暗琥珀，关闭供能光、金尘和石板聚光；恢复供电后使用蜜金色透光表面和动态晶脉。不改玩家和世界存档。

## 游戏尺寸 · 20261212-ShrineFitR2（历史版本）

- 以[原城镇随机神像制作记录](../../../SourceAssets/ChapelShrineForecourt20261116/authoring-receipt.json)的常见尺寸为基准。神像通常高 400 cm，石座高 34 cm，埋入 4 cm，神像下沉 1 cm，地面以上合计约 429 cm。常用底座半径为 180 cm。
- [重排后的游戏源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/ShrineFitR2/)以厘米写入 FBX，场景单位比例为 0.01。原 R2 作者母版保持米制。石台直径约 360 cm，台面距地面约 30 cm。晶体保持等比，晶脉、金色粒子与晶体对齐。腰链仍在中心，四段拉链随锚点重新生成。角色交互距离和夜袭数值不变。
- [几何配方](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/ShrineFitR2/placement.json)同时驱动五件网格和石台、晶体的简单碰撞。用 TOWN_MESH_ONLY=1 仅重导网格，沿用原有材质槽。原版的 [五个旧包](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-ShrineFitR2/Before/) 和 [独立制作宿主](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-ShrineFitR2/Staged/Host/) 单独保留。
- 下方 GameR1 仅供历史追溯。原导出已将米换成厘米，又在 FBX 里做了一次换算，造成游戏内放大 100 倍。后续导入用 ShrineFitR2 的 parts.json 和 placement.json。

## 游戏接入 · 20261212-EnergyR1

- [R2 派生 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/GameR1/) 和 [UE 后台导入回执](F:/FPSGAMEData/ArtProduction/TownEnergy/20261212-EnergyR1/imported.json)。正式包 `/Game/WorldGeneration/HillsNightRaid/TownEnergy` 沿用 HillsNightRaid 常驻烹饪目录，工程 Content 指向 F:/FPSGAMEData/Content。
- 从 FPSGAME 工程根，Blender 后台加载 R2 母版，以 [export_game.py](export_game.py) 为脚本，双横线后传入新批次导出目录。角度单位按 FBX 导入配置，几何坐标为厘米。游戏用石台和晶体的原点一致，不要将各自中心重置到网格中心。
- [import_game.py](import_game.py) 读取环境变量 TOWN_SOURCE（上述导出目录）和 TOWN_BATCH（本批保存记录目录）。UE 5.8 的 PythonScript 命令使用传统 FBX 导入、关闭自动生成碰撞和异步静态网格编译。脚本只更新带 TownEnergyR1 制作标记的同名资产。
- [世界绑定与灯光](../../../Source/FPSGAME/WorldGeneration/TownEnergyVisual.cpp) · [交互与成长数值](../../../Docs/UI/town-energy-plan-20261212.md)。地图中沿用现有守护目标的生成位置和网络对象。未手工放置第二个实例，旧神像和地牢选择资产保留。
