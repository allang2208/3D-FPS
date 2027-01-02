# 木工制作系统 · 制作与恢复

2027-01-01 · `WoodClose-20270101-01a2cd38` · [正式台账](outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)

## 正式取用

| 分支 | 三档导出目录 | UE 构建三角面数 | 屏幕尺寸阈值 |
|---|---|---|---|
| 整台与放置预览 | [水晶版](../../SourceAssets/WoodworkingCrystalBench/GameReady/) | 157444 / 86457 / 37555 | 1 / 0.45 / 0.18 |
| 独立台身 | [水晶版](../../SourceAssets/WoodworkingCrystalBench/GameReady/) | 156164 / 85753 / 37248 | 1 / 0.55 / 0.24 |
| 动态锯片 | [V6 红刃](../../SourceAssets/WoodworkingBenchV6Controls20261013/GameReady/) | 1280 / 704 / 434 | 1 / 0.45 / 0.18 |

三件继续使用 `/Game/Building/WoodworkingBenchV6Controls20261013` 下的正式包名。整台和台身的锯轴位于 (86.5, 0, 88.8) cm。[导出契约](../../SourceAssets/WoodworkingCrystalBench/export-contract.json)逐件定义入口。水晶版只生成整台和台身的六份 FBX 及一份母版。历史 geometry-export.json 中锯片的旧文件名按 V6 取用，移交记录见[三档移交凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-SAW-R01/Retirement.json)与[移交后复取](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-SAW-R01/HandoffReadback.json)。

台身沿用[12 月 16 日性能修订](F:/FPSGAMEData/ArtProduction/HillsTavernPerfOpt20261216/receipt.json)。[导入器](../../SourceAssets/WoodworkingCrystalBench/import_bench.py)比对基线及逐件阈值，遇到新版不符时停止。[发布入口](../../SourceAssets/WoodworkingCrystalBench/publish.ps1)通过工程队列运行，并校验本批回执、文件和契约。旧批次不可用于恢复当前阈值。离线复核可从工程根用 Python 3.11 运行 [current_contract.py](../../Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/MODEL/current_contract.py)。本轮未重新导入 UE 包，未启动游戏。回执中台身修改前的 F 盘路径已迁移，[Y 盘原件](Y:/备份/FPSGAME_AssetClean_20261226/F_ArtProduction/HillsTavernPerfOpt20261216/Before/Content/Building/WoodworkingBenchV6Controls20261013/SM_WoodworkingBenchBody.uasset)与改前摘要相符。

## 分组入口

| 制作说明 | 现役索引 | 取用和保留 | 正式复取 |
|---|---|---|---|
| [母版与代际关系](../../Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/MASTER/README.md) | [WD-MASTER-R01](../../SourceAssets/ProductionMasters_20261228/WoodworkingEditions/WD-MASTER-R01.json) | V4 供料和布局重建 V5、V6 与水晶版。V2 独立源与 E 审查版保留。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-MASTER-R01/Official.json) |
| [整台和独立台身](../../Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/MODEL/README.md) | [WD-MODEL-R01](../../SourceAssets/ProductionMasters_20261228/WoodworkingEditions/WD-MODEL-R01.json) | 两件各三档、27 个凸包和 10 个材质槽。独立复建时保留各档零面积三角面剔除差异。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-MODEL-R01/Official.json) |
| [动态锯片与驱动水晶](../../Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/SAW/README.md) | [WD-SAW-R01](../../SourceAssets/ProductionMasters_20261228/WoodworkingEditions/WD-SAW-R01.json) | V6 三档 1280、704、434 面。保留红刃及动态切换和 11 月 21 日水晶材质。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-SAW-R01/Official.json) |
| [木板、木纹与切面](../../Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/STOCK/README.md) | [WD-STOCK-R01](../../SourceAssets/ProductionMasters_20261228/WoodworkingEditions/WD-STOCK-R01.json) | 整板与五种目标轮廓，端面、边带、倒角数据及标线代码。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-STOCK-R01/Official.json) |
| [六种木芯](../../Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/CORE/README.md) | [WD-CORE-R01](../../SourceAssets/ProductionMasters_20261228/WoodworkingEditions/WD-CORE-R01.json) | 四种常规木芯和两种分档木芯。赤纹、乌檀与金属分档共用作者源。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-CORE-R01/Official.json) |
| [切割样板与配方](../../Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/PATTERN/README.md) | [WD-PATTERN-R01](../../SourceAssets/ProductionMasters_20261228/WoodworkingEditions/WD-PATTERN-R01.json) | 三弓、学徒长杖、小圆盾。五套样板、设计图和产物一一对应。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-PATTERN-R01/Official.json) |

## 恢复和旧版边界

- V2 固定接收目录内现有 Core.zip 是 V4。保留 V2 自身的独立早期工程及[原始接收记录](../../SourceAssets/WoodworkingBenchV2/ProductionRecords/source_packages.json)。V4 的三个归档输入按[原交付](../Building/woodworking-bench-v4-import-20261008.md)保留。旧版 V6 远档重算各多 1 面，水晶版从可编辑工程衔接，不依赖这两份历史减面输出。[E 版仅供审查](../../SourceAssets/WoodworkingCrystalBench/Review_E_20261125.md)。
- 木工台与其他工作台共用底材，沿用 FW-MATERIAL-R01 的正式绑定。木芯与 SMT-INGOT-R01 共用作者源。武器成品按既有三弓、长杖和盾牌的 WP 编号取用。未修改数值、配方、存档或联机逻辑。
- 在[待转存 NAS 的恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/生产/木工制作/)中按编号与批次取用。Baseline 和 Tools 分别对照 verified.json、manifest.json 及归档摘要，在独立空目录按成员长度与 SHA-256 检查。当前制作脚本、导出契约和输入清单以 Tools 为准。不要用基线覆盖新版脚本、独立锯片与其他共用工程。
