# 篝火烤制系统制作与恢复入口

2027-01-01 · 批次 `RoastClose-20270101-01a2cd38` · [收束台账](outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)

## 七个失效导入项

旧路径指向四份 Fab 下载文件。未找到与历史导入摘要相同的 FBX 原件。下表链接到从制作母版复建并与 UE 保存的源网格逐件对照的导出。原包内的导入路径未改，后续重导需要按物品选取对应的替代文件。请勿直接执行沿用旧缓存路径的批量重导。

| 物品 | 复建 FBX | 原路径、原摘要、替代文件及材质 |
|---|---|---|
| 烤鸡腿 | [SM_RoastedChickenLeg.fbx](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-CHICKEN-R01/VerifiedExports/Roasted/SM_RoastedChickenLeg.fbx) | [Roasted](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-CHICKEN-R01/SourceMap.json) |
| 生羊肋排 | [SM_RawLambRibs.fbx](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-RIBS-R01/VerifiedExports/Raw/SM_RawLambRibs.fbx) | [Raw](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-RIBS-R01/SourceMap.json) |
| 烤羊肋排 | [SM_RoastedLambRibs.fbx](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-RIBS-R01/VerifiedExports/Roasted/SM_RoastedLambRibs.fbx) | [Roasted](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-RIBS-R01/SourceMap.json) |
| 生香肠 | [SM_RawSausage.fbx](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-SAUSAGE-R01/VerifiedExports/Raw/SM_RawSausage.fbx) | [Raw](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-SAUSAGE-R01/SourceMap.json) |
| 烤香肠 | [SM_RoastedSausage.fbx](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-SAUSAGE-R01/VerifiedExports/Roasted/SM_RoastedSausage.fbx) | [Roasted](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-SAUSAGE-R01/SourceMap.json) |
| 生大羊排 | [SM_RawLargeLamb.fbx](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-LAMB-R01/VerifiedExports/Raw/SM_RawLargeLamb.fbx) | [Raw](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-LAMB-R01/SourceMap.json) |
| 烤大羊排 | [SM_RoastedLargeLamb.fbx](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-LAMB-R01/VerifiedExports/Roasted/SM_RoastedLargeLamb.fbx) | [Roasted](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-LAMB-R01/SourceMap.json) |

七件模型的顶点位置和有向三角面一致。烤鸡腿的法线最大偏差约 0.048°。四款熟食各保留五张原始 JPEG，逐张匹配 UE 记录的导入 MD5。[来源核对和取图方法](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/CHICKEN/Audit/README.md)

## 八组制作入口

| 分组和操作说明 | 文件索引 | 取用范围 | 回执 |
|---|---|---|---|
| [烤架与挂点](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/RACK/README.md) | [CF-RACK-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-RACK-R01.json) | 三件网格和 48 个 UCX 凸包。烤叉源文件有 4160 个三角面，UE 保存 4096 个。矿洞仍使用支架和烤叉。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-RACK-R01/Complete.json) |
| [鸡腿](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/CHICKEN/README.md) | [CF-CHICKEN-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-CHICKEN-R01.json) | 生鸡腿保留原 FBX。烤鸡腿由图标工程复建。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-CHICKEN-R01/Complete.json) |
| [羊肋排](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/RIBS/README.md) | [CF-RIBS-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-RIBS-R01.json) | 生熟网格共用几何，分开选材质和挂点。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-RIBS-R01/Complete.json) |
| [香肠](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/SAUSAGE/README.md) | [CF-SAUSAGE-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-SAUSAGE-R01.json) | 保留原制作工程及恢复记录。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-SAUSAGE-R01/Complete.json) |
| [大羊排](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/LAMB/README.md) | [CF-LAMB-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-LAMB-R01.json) | 生肉沿用骨面修订后三张贴图，保留修订前对照。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-LAMB-R01/Complete.json) |
| [小肉块与大肉排](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/MEAT/README.md) | [CF-MEAT-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-MEAT-R01.json) | 生熟四款各三档。野生动物掉落与皮革分支继续沿用 WL-TROPHY-R01。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-MEAT-R01/Complete.json) |
| [徒手进食](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/GRIP/README.md) | [CF-GRIP-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-GRIP-R01.json) | 六种熟食的第一人称与第三人称分支，含双手大羊排。餐勺沿用 CK-EAT-R01。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-GRIP-R01/Complete.json) |
| [腐败及转换](../../Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/SPOIL/README.md) | [CF-SPOIL-R01](../../SourceAssets/ProductionMasters_20261228/CampfireFoodEditions/CF-SPOIL-R01.json) | 12 件食材与熟食的转换、掉落、图标和库存取用。 | [复取](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/CF-SPOIL-R01/Complete.json) |

本次做了制作源隔离重建和正式复取。进食动作核对了 Jason 采样、Kaitlin 已有的重定向记录和事件。未在 UE 内重新执行重定向、导入或试玩。

## 恢复

[待转存 NAS 的恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/物品/篝火烤制/)按分项编号存放。进入对应编号下的 `RoastClose-20270101-01a2cd38`。原始输入查 `Baseline`，复建程序、索引与证据查 `Tools`。分别对照 `verified.json` 和 `manifest.json`，在空目录解包并逐件按长度和 SHA-256 核对。按清单选择性恢复，保留跨组共用程序的相对路径。烤架卷另有一条 Zone.Identifier 附加流，恢复说明见对应清单。
