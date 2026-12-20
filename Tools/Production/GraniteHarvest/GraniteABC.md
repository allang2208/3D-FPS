# 丘陵采集石块 · GraniteSetABC_20261219

2026-12-20 起本页尺寸用于原始母版。正式 UE 采集石的网格及 UCX 统一放大 25%，使用 [HillsRiverHarvest 的 FBX 和入库流程](../RiverHarvest/README.md)。

本批采用玩家选定的三款 [Blender 模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Environment/GraniteABC_20261219/Granite_ABC.blend)。正式网格沿用 `/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_Stone`。00A 及公用主材质继续使用上批，01A–03A 本批直接替换，保留原始采集标识。仅处理普通石块。

| 槽位 | 造型 | 几何主轴与分段碰撞 | 模型底部的入土段 |
|---|---|---|---|
| 00A | 原花岗岩 | 上批 3 凸包 | 保持不变 |
| 01A | A 层状扁岩 | 沿长轴分离薄沿、中段、上下两道岩阶，共 4 凸包 | 高度下部 7.2% |
| 02A | B 纵裂立岩 | 基部、低肩、峰体和侧片，共 4 凸包 | 高度下部 6.8% |
| 03A | C 水蚀圆岩 | 圆背、中部及断面，共 3 凸包 | 高度下部 11.7% |

比例表示从批准网格上选取的底部范围。导出时按每款的底部轮廓连续延伸至本地 Z = −36 cm。Z = 0 接地线以上保持原比例。模型的地下段与场景摆放偏移分别处理。河岸布点在原有五点取低后下沉 10 cm，采石场使用九点拟合、地形落差限制与额外下沉。无需在导出脚本重复施加场景下沉值。A 和 C 按旧槽位最大水平跨度定标，B 按 98 cm 露高与 165 cm 跨度的分档比例换算。采石场动态缩放与静态溪边实例的最终尺寸不一定相同。

## 制作与恢复

- [ABC 含碰撞源工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/GraniteSetABC_20261219/GraniteABC_Harvest.blend) · [各槽位及来源](F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/GraniteSetABC_20261219/variants.json) · [隔离宿主导入回执](F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/GraniteSetABC_20261219/imported.json)
- [原花岗岩制作方法](README.md) · [四款的正式源索引](../../../SourceAssets/OreVeinUpgrade20261204/README.md)
- [烘焙](bake.py) 从每份单体工程读取可编辑材质。三个文件夹分别为 A_Slab、B_Fin、C_Erratic。每款独立的 2K 基色、法线及粗糙度贴图写至批次源目录 Textures。
- [适配与导出](export_abc.py) 读取三款 UV 工程并导出 FBX。UCX 在完成接地修改后生成，分段取轮廓极点。导入保留四级 LOD 与单材质槽，母材质使用 M_HillsGraniteMV。每款绑定自身贴图，保留 00A 的默认材质实例。

下列命令以项目根为工作目录。`$models` 为批准模型目录，`$src` 为新的制作源目录，`$batchdir` 为独立生产批次。按本批目录结构准备 `Host/GraniteStage.uproject`，仅复制已有 M_HillsGraniteMV 和三个默认贴图到宿主相同包路径，不把主项目 Content 联接至写入端。

```powershell
$tools = Join-Path (Get-Location) 'Tools/Production/GraniteHarvest'
foreach ($key in 'A_Slab','B_Fin','C_Erratic') {
    & $blender --background --factory-startup --disable-autoexec "$models/$key/${key}_1536.blend" --python-exit-code 1 -P "$tools/bake.py" -- $src $key
    if ($LASTEXITCODE) { throw "Bake failed for $key" }
}
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -P "$tools/export_abc.py" -- $src
if ($LASTEXITCODE) { throw 'Export failed' }
$env:HARVEST_AUTHOR_ROOT = $src
$env:HARVEST_RECEIPT = "$batchdir/imported.json"
& $ue "$batchdir/Host/GraniteStage.uproject" -run=pythonscript "-script=$tools/import_stone.py" -NullRHI -unattended -nop4 -nosound -nosplash -Multiprocess -NoTurnkey -NoAutoSDK
```

[publish_abc.py](publish_abc.py) 专用于从 GraniteHarvest_20261219 切换到本批。先用上批哈希匹配旧网格和 FBX，拒绝覆盖未知文件或编辑器内未保存的目标。正在使用主工程时通过项目 MCP 互斥桥运行，遇到 PIE 则暂停，不停止用户预览。仅在主工程关闭时使用 --editor-closed。回退时先保留后续变动，按 [发布清单](F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/GraniteSetABC_20261219/published.json) 中的 archive、path 和 prior_sha256 还原旧版及元数据。此前三个方向专属旧件位于 [trash](F:/FPSGAMEData/trash/OreVeinUpgrade20261204/GraniteSetABC_20261219/)。仅在没有其他引用时隔离本次新增的专用贴图与材质实例。
