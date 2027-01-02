# 高炉冶炼与铸造系统

2027-01-01 · `SmeltClose-20270101-01a2cd38` · [收束台账](outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx) · [九条现役冶炼配方](../../Content/ColdSteelData/smelting-recipes.json)

## 两件 FBX 的取用

| 对象 | 后续使用 | 原因与边界 |
|---|---|---|
| 通用锭 | [可编辑 Blender 工程](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-INGOT-R01/VerifiedExports/SM_Ingot.blend) · [复建 FBX](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-INGOT-R01/VerifiedExports/SM_Ingot.fbx) · [逐件来源](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-INGOT-R01/SourceMap.json) | 原包记录的 `Saved/IngotPipeline/SM_Ingot.fbx` 已失效。由原配方重建，68 个顶点和 128 个三角面与 UE 源几何对应，最大位置差约 0.00000127 cm。保留原始导入摘要，未找回原件字节。 |
| 淬火水面 | [现役 FBX](../../SourceAssets/CastingStationRealism20260927/Authored/SM_CoolingWater.fbx) · [复建对照](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-QUENCH-R01/VerifiedExports/SM_CoolingWater.fbx) · [逐件来源](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-QUENCH-R01/SourceMap.json) | 2026-09-27 18:06 导入，20:31 重导出。20:37 的工具架保存记录未包含独立水面。11 组 FBX 数组与现存文件相同，UE 的 1153 个顶点位置及 2208 个有向三角面一致，最大 UV 差约 2.98×10⁻⁸。 |

后续制作从下表操作说明进入。保留正式包内的历史导入信息。重导前还需按各分组的材质槽、挂点及 UE 角点颜色记录处理，禁止直接用整批 FBX 覆盖已保存修订。沿用 WR-FORGE-R01 的双臂、FX-WORLD-R01 的公共特效、SD-QUARRY-R01 的矿洞和 IC-INVENTORY-R01 的公共图标。

## 八组制作入口

| 操作说明 | 取用索引 | 复用与保留范围 | 复取证据 |
|---|---|---|---|
| [高炉与炉口黑烟](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/FURNACE/README.md) | [SMT-FURNACE-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-FURNACE-R01.json) | 炉体、35 张贴图和村庄炉棚。保留 V4 烟雾回退件。原 FBX 有 26204 面，UE 保留 26146 面，58 个小面详见复取记录。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-FURNACE-R01/Official.json) |
| [铸造台与工具架](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/STATION/README.md) | [SMT-STATION-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-STATION-R01.json) | V3 砧、整台、空架、四件工具和锻钳。整台和空架各有 8 个共面四边形的剖分对角线不同。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-STATION-R01/Official.json) |
| [冷却桶与淬火](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/QUENCH/README.md) | [SMT-QUENCH-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-QUENCH-R01.json) | 写实水面、桶体和 5.8 秒动作。矿洞复用桶和砧，炼药台复用水面。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-QUENCH-R01/Official.json) |
| [出铁口与浇铸](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/FLOW/README.md) | [SMT-FLOW-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-FLOW-R01.json) | 出口、浇铸池与液流用 Buffered 材质，成品架为四道。保留复用的喷流制作函数。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-FLOW-R01/Official.json) |
| [金属锭与专用图标](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/INGOT/README.md) | [SMT-INGOT-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-INGOT-R01.json) | 铁铜银金、魔晶及铅钨共用锭体。铂金和旧档钢锭使用独立网格。保留六张定稿图。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-INGOT-R01/Official.json) |
| [魔晶冶炼](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/CRYSTAL/README.md) | [SMT-CRYSTAL-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-CRYSTAL-R01.json) | 原矿三档及四张 PBR 图。成品使用专属蓝晶材质，金色中枢另管。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-CRYSTAL-R01/Official.json) |
| [硫磺饼](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/SULFUR/README.md) | [SMT-SULFUR-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-SULFUR-R01.json) | V6 双圆饼横放与两档导出，原矿复用强化石。场景脚本另有取用。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-SULFUR-R01/Official.json) |
| [铅钨与高炉预加载](../../Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/METALS/README.md) | [SMT-METALS-R01](../../SourceAssets/ProductionMasters_20261228/SmeltingEditions/SMT-METALS-R01.json) | 两种矿、两种锭和矿场升级组合图。母材质和预载取用以下方修订为准。 | [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-METALS-R01/Official.json) |

## 铅钨预加载及恢复

[高炉显示系统](../../Source/FPSGAME/WorldGeneration/FluidPresentationSubsystem.cpp)在世界开始时读取 [冶炼目录](../../Source/FPSGAME/Building/SmeltingSystem.h)。跳过篝火配方，按拾取路径去重预载各产物的模型和材质，保留旧档钢锭。浇铸和货架均沿用异步加载，专服跳过。未改配方、存档和数值。V4.2 将三个请求合并，实际编译该源文件并链接模块。[编译凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-METALS-R01/Build.json) · [队列回执](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-METALS-R01/Editor.json)。本轮没有游戏内或联机验收。

[恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/生产/冶炼与铸造/)按分项编号查找本批目录。先核 `verified.json`、`manifest.json` 和归档摘要。把 `Baseline` 与 `Tools` 解到不同空目录，逐件核对后按当前分组取用。两卷均不可直接覆盖工程。铅钨的 `Baseline` 包含预载修订前的源码及并行任务更新前的母材质。恢复时使用 `SMT-METALS-R01/SmeltClose-20270101-01a2cd38/Tools` 里的新源码、两件实例所依赖的新版母材质和 [Nanite 修订回执](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-METALS-R01/NaniteDelta.json)。两个子实例本身仍按原件保留。
