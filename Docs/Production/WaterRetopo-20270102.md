# 矿泉水瓶精细重拓扑与四级 LOD

2027-01-02 · `IT-DRINK-WATER-R02`，接续 [R01 饮品生产记录](../../SourceAssets/ProductionMasters_20261228/DrinkEditions/IT-DRINK-WATER-R01.json)。本次只处理 `mineral_water` 的 5 个网格。野战水壶、其他饮品、材质、贴图、原图标、物品数据、动作和代码均未替换。

## 现役入口

- [四档游戏模型与打包瓶标](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/MineralWaterRetopo_20270102/MineralWater_Game.blend) · [二十个明确级别的 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/MineralWaterRetopo_20270102/FBX/) · [分部件数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/MineralWaterRetopo_20270102/edition.json)
- [Blender 生成程序](../../Tools/AssetHygiene/SourceConsolidation/WaterRetopo/author.py) · [分档预算和输入摘要](../../Tools/AssetHygiene/SourceConsolidation/WaterRetopo/production.json) · [隔离复取](../../Tools/AssetHygiene/SourceConsolidation/WaterRetopo/rebuild.py)
- [游戏资产](../../Content/Items/Consumables/MineralWater20261003/)仍在 `/Game/Items/Consumables/MineralWater20261003`。五件沿用 `SM_MineralWater_` 名称和原对象空间，液体以移动顶点控制水位，瓶高 22 cm，握持高度 17.2 cm，水底 0.35 cm，整瓶液面 18.4 cm，半瓶液面 9.375 cm。
- [原瓶体高模](../../SourceAssets/MineralWater20261003/MineralWater_Authored.blend)和 [现役瓶标](../../SourceAssets/MineralWater20261003/Textures/T_MineralWater_Label.png)继续作为制作输入。R01 导出记录及其五份高模 FBX 仍用于高模精确复取时比对原始数组。游戏网格请从 R02 的 FBX 恢复。早期 Fab 缓存路径已失效，旧工程里打包的早期瓶标不能用于本次重导。

## 形状、材质与几何

近景优先保留颈口、瓶肩曲率、环形压纹、透明壁和瓶盖连接细节。按原网格连通区域独立减面，保护开口边界，对瓶体顶点局部回投和约束包围盒，转移来源法线。盖底的 27 个微小连接点逐个保留，分开调整其密度和其余凸纹的密度。所有层级都保持瓶标原 192 个三角面及 UV。液体采用独立旋转截面，持有时保留动态液面所需的各高度环，半瓶静态水面只封一次。透明件采用传统 LOD，未开启 Nanite。

| 包名后缀 | 原始三角面 | LOD0 | LOD1 | LOD2 | LOD3 |
|---|---:|---:|---:|---:|---:|
| Shell | 103,966 | 21,912 | 12,262 | 5,382 | 1,936 |
| Cap | 111,108 | 5,994 | 2,617 | 1,198 | 544 |
| Liquid | 2,108 | 2,108 | 1,404 | 700 | 348 |
| Full | 217,182 | 30,014 | 16,283 | 7,280 | 2,828 |
| Half | 217,182 | 29,054 | 15,643 | 6,960 | 2,668 |

各层级切换屏幕尺寸为 1、0.19、0.075、0.028。整瓶和半瓶是两个替换状态，饮用时的三件分离物也不与闭合瓶叠加计算。满瓶材质顺序为 PET、Label、Cap、Liquid，半瓶保留 PET、Label、Liquid、Cap。拾取物继续由独立盒体处理碰撞，不向透明表面添加物理形状。

近景瓶体和瓶盖取原顶点对新表面、新顶点对原表面的最大采样距离分别约 0.258 mm、0.0092 mm。这些是制作时的几何采样记录，不能代替屏幕效果或实机性能数据。

## 复现与恢复

在 FPSGAME 根目录使用 Python 3.11 与 NumPy 运行下列命令。目标目录须为新的 Work 子目录。
```powershell
$job = Join-Path $PWD ("Work/WaterRebuild-" + [guid]::NewGuid().ToString('N'))
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/WaterRetopo/rebuild.py "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" $job
```
复取仅从两份已登记输入和脚本复制到独立目录，Blender 5.1.2 无界面运行，输出结束后再对照正式制作 FBX。20 份文件、180 组数组相等，未依赖旧导出目录、个人缓存或备份卷。

[正式入库脚本](../../Tools/AssetHygiene/SourceConsolidation/WaterRetopo/install.py)只适用于本次迁移，预置旧包、工具、输入和备份摘要保护，拒绝在同一目标重复发布。入口由 V4.2 `Invoke-UEPython.ps1` 排队。需要再次改版时重新登记新基线并预留独立回执，不能移走原凭据重放。保留 [读盘入口](../../Tools/AssetHygiene/SourceConsolidation/WaterRetopo/read_saved.py)和 [生产证据](F:/FPSGAMEData/ArtProduction/StorageLayout/WaterRetopo-20270102-01a2d566/)。

[恢复卷](Y:/备份/FPSGAME_WaterRetopo-20270102-01a2d566/)保留旧版和制作记录。需要回退时按 manifest.json 与 verified.json 核对 Originals.zip，只选择矿泉水相关成员。其他饮品及共享代码、配置的归档只用于追溯。不可用整卷覆盖后续更新。

入库票 `0639344739854884315-0f62daf5e2a24784b2dd592235d2f9a1`。正式包冷读取票 `0639344742770512291-d409ace76d5e432fb3cf49413c5f3f28`。五份网格的包围盒中心、半尺寸、原材质槽和原碰撞保持一致，原有 UE 包总计 15,469,831 字节，现有 5,961,569 字节。模型数量及工作集变化未折算为显存或帧耗。未启动交互编辑器或游戏，未进行画面、联机或性能测试。
