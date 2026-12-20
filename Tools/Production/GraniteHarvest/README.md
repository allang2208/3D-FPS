# 丘陵采集石块 · GraniteHarvest_20261219

**当前普通石块由两批来源共同提供。** 本页为首批迁移记录，现仅沿用 00A 和共享父材质。01A、02A、03A 的现行来源、分段碰撞、接地和恢复方法见 [GraniteSetABC_20261219](GraniteABC.md)。重建时按槽位读取对应批次。

从工程根进入 [图生 3D 工坊](../../Direct3DPipeline/README.md) 和 [模型技能](../../../skills/_shared/asset-model-workflow/references/direct3d-colab-r3.md)。正式引用为 `/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_Stone`。保留原 PCG 点、采集标识和材质实例名称。切换这一组路径会同步影响溪流、采石场和其他引用同名网格的场景。

## 制作文件

- [选定的三视图母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Environment/GraniteMV_20261219/Granite_MV_1536.blend) 来自作业 `mv_20261219_114035_526ff3008313`。保留原始母版、原始 GLB 及生成回执。
- [当前重导源](F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/GraniteHarvest_20261219/Granite_Harvest.blend) 和 [四个朝向](F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/GraniteHarvest_20261219/variants.json)。四个资产的网格来自同一母版。00A、01A、02A、03A 分别为 0°、180°、90°、−90°，水平最大跨度按原槽位实测值，保留 36 cm 入土与三个分段 UCX。应用前先确认实际横向跨度和露出高度会怎样影响对应尺寸档。
- [独立UE宿主](F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/GraniteHarvest_20261219/Host/GraniteStage.uproject) · [导入记录](F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/GraniteHarvest_20261219/imported.json) · [发布记录](F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/GraniteHarvest_20261219/published.json)。普通石块使用单槽材质实例 `MI_OreHost_Stone`，父材质为 `M_HillsGraniteMV`。四档非 Nanite LOD 相对面数目标为 100%、25%、6.7%、1.8%。
- [候选三视图与提示词](F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/GraniteHarvest_20261219/Concepts/selection.json) 仅作选型，尚未提交生成。
- 源文件从 [逻辑入口](../../../SourceAssets/OreVeinUpgrade20261204/README.md) 定位。当前源目录为 `F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/GraniteHarvest_20261219`，下属 `FBX` 和 `Textures` 是重导依赖。旧脚本继续负责金属矿，共享母版的历史轮廓仍供矿洞和蜘蛛脚本使用。

## 重建

在新批次准备独立目录，传入实际 Blender、UE 命令行路径和所选母版。下列命令用于本母版，其他模型需调整坐标、绑定、入土和碰撞分段。宿主地址与 import 回执必须是同一个批次，脚本不向主项目直接写包。

```powershell
$tools = Join-Path (Get-Location) 'Tools/Production/GraniteHarvest'
& $blender --background --factory-startup --disable-autoexec $master --python-exit-code 1 -P "$tools/bake.py" -- $src
& $blender --background --factory-startup --disable-autoexec "$src/Granite_UV.blend" --python-exit-code 1 -P "$tools/export.py" -- $src
$env:HARVEST_AUTHOR_ROOT = $src
$env:HARVEST_RECEIPT = "$batchdir/imported.json"
& $ue "$batchdir/Host/GraniteStage.uproject" -run=pythonscript "-script=$tools/import_stone.py" -NullRHI -unattended -nop4 -nosound -nosplash
```

[publish.py](publish.py) 记录了从 V2 首次迁移的明确文件集合，只适用于该迁移。已有批次、目标状态不同或文件在导入后被改动时停止。后续替换前重新确定来源、保留集、文件名和新增依赖，勿直接重放首次迁移。

## 回退

旧文件在 `F:/FPSGAMEData/trash/OreVeinUpgrade20261204/GraniteHarvest_20261219/`。按 published.json 中每项的 archive、path 与 prior_sha256 定位并恢复。先保护当前工作，停止占用并保存当前版本，恢复旧网格、专属材质实例、四个 FBX 和两份元数据。仅在确认没有其他引用后隔离新增贴图和父材质。旧脚本副本见 [LegacyRecipe](F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/GraniteHarvest_20261219/LegacyRecipe/)。本批没有修改地图或存档，未进行实机验收。
