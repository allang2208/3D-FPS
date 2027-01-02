# 弹药轮盘分档图的恢复

`AmmoWheel-20270102-01a2cd38` 只覆盖三个口径的轮盘用图和各自的制作入口。保留原名、原目录和原字节。不生成新图，不改弹药规则、占格或背包图。沿用 AB-PACK-R01 及 AB-GEOM-R01 既有交接，未启用已暂停的数字弹药袋，也未恢复旧手枪占位图。

| 轮盘入口 | 在用分档 | 可独立恢复的原件 |
|---|---|---|
| [AW-556-R01](../../SourceAssets/ProductionMasters_20261228/AmmoWheelEditions/AW-556-R01.json) | M193、M855A1、M995 | 三条路径共用本口径 [5.56 底图](../../Content/ColdSteelData/Icons/ammo_556.png)。保留旧清单中的占位标记，尚无独立分色美术 |
| [AW-58-R01](../../SourceAssets/ProductionMasters_20261228/AmmoWheelEditions/AW-58-R01.json) | DBP87、DBP10、DBP191 | 三条路径共用本口径 [5.8 底图](../../Content/ColdSteelData/Icons/ammo_58.png)。保留旧清单中的占位标记，尚无独立分色美术 |
| [AW-762-R01](../../SourceAssets/ProductionMasters_20261228/AmmoWheelEditions/AW-762-R01.json) | LP 绿、PS 蓝、AP 红 | [三份定稿母图](../../SourceAssets/ProductionMasters_20261228/AmmoWheelEditions/Source762/)。母图取自现役 PNG，与原生成定稿及旧清单散列逐份一致。复取无需用户缓存或重新生成 |

## 区分两个入口

[弹药运行时](../../Source/FPSGAME/UI/ColdSteelAmmoRuntime.cpp)读取 [ammo_types.json](../../Content/ColdSteelData/ammo_types.json) 的 icon。[轮盘](../../Source/FPSGAME/UI/ColdSteelAmmoWheel.cpp)通过 [AmmoIcon](../../Source/FPSGAME/UI/ColdSteelAmmoPresentation.cpp) 直接加载对应 PNG。即使三条路径内容相同，少一张仍可能让对应档位缺图。保留全部九条路径。背包物品从 [items.json](../../Content/ColdSteelData/items.json) 指向 AmmoCartons_20261231，独立保留九张弹盒图。旧说明里的首次接入方式仅供追溯。

## 按口径复取

在 FPSGAME 工程根调用[复取程序](../../Tools/AssetHygiene/SourceConsolidation/AmmoWheel/restore.py)，参数可选 `556`、`58`、`762`。每次使用新的 Work 子目录，三张候选回读后输出 recovered.json，程序不写回 Content。

```powershell
$target = Join-Path $PWD ("Work/AmmoWheel-" + [Guid]::NewGuid().ToString("N"))
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/AmmoWheel/restore.py 762 $target
```

[取用与复核回执](F:/FPSGAMEData/ArtProduction/StorageLayout/AmmoWheel-20270102-01a2cd38/) · [F 盘分项归档](F:/FPSGAMEData/RetiredSources/待转存NAS/弹药轮盘/AmmoWheel-20270102-01a2cd38/)。按编号选择对应卷，依据 manifest.json 和 verified.json 核对。现役入口的存放位置见 Common/ApprovedMapping.json。图片只在本地制作与恢复，禁止公开提交。
