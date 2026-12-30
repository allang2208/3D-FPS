# 制作源整合与 M4 枪托审阅工程交接

本次发布包含[清理工作流](../../../skills/fpsgame-storage-cleanup/SKILL.md)、[七轮制作源取用与还原](../../../Tools/AssetHygiene/SourceConsolidation/README.md)、[D 盘制作版次](../../../SourceAssets/ProductionMasters_20261228/Editions/)和[手部 V10 独立制作说明](../../../SourceAssets/BareSkinV10_20261226/Independent.md)。本机工程和外置资产库承担完整制作。Git 仅提供文本工具、说明与版本索引。链接中的本地盘符供制作机恢复使用。

## 取用版本

- [枪托修复版](../../../SourceAssets/ProductionMasters_20261228/StockReviews_20261230.json)独立于第五轮的历史清单。三份 M4 审阅场景保留各自的几何、材质和装配位置。原始导出、游戏包和公共骨架库保持原状。恢复时按相对路径及散列取回两组骨架和贴图，保留场景外的根集合。见[装配审阅修复说明](../../../Tools/AssetHygiene/SourceConsolidation/Round5.md#m4-枪托装配审阅修复2026-12-30)。
- 手部 V10 对输入原始字节做散列校验。重建时使用同版制作机目录，或从既有 `HandMaster_20261229_0104/V10Independent.zip` 取回完整包到独立目录。Git 文本行尾可能与工作源不同。使用[输入清单](../../../SourceAssets/BareSkinV10_20261226/Foundation/inventory.json)确认版本，保留原始字节，不通过重写散列绕过不匹配。
- [背包、道路与庭院](../../../Tools/AssetHygiene/SourceConsolidation/Round3.md)依赖本地独立数据。外置的[四份版次](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/)分别为沙鹰、夜鹰、725 和溺亡修女。按[第六轮](../../../Tools/AssetHygiene/SourceConsolidation/Round6.md)和[第七轮](../../../Tools/AssetHygiene/SourceConsolidation/Round7.md)指定实盘源根。Blender 文件、网格、贴图、二进制配方、UE 包和供应商原始资料未公开分发。

## 本地退役和恢复

| 批次 | 隔离内容 | 恢复依据 |
|---|---|---|
| M4StockReview_20261230_1111 | D 盘三份替换旧件和 146 份临时文件 | [场景版本](F:/FPSGAMEData/ArtProduction/StorageLayout/M4StockReview_20261230_1111/published.json)与[副本清单](F:/FPSGAMEData/ArtProduction/StorageLayout/M4StockReview_20261230_1111/scratch.json) |
| SourceCloseout_20261230_1127 | D 盘 3,333 份试导出、过程记录和工作副本，F 盘 36 份临时探针及扫描分片 | [逐文件路径与散列](F:/FPSGAMEData/ArtProduction/StorageLayout/SourceCloseout_20261230_1127/plan.json)与[移动后回读](F:/FPSGAMEData/ArtProduction/StorageLayout/SourceCloseout_20261230_1127/verified.json) |

隔离位置分别为 D 盘工程和 F 盘 FPSGAMEData 下的 `trash/<批次>/`。按清单查找同卷旧件，先恢复到独立目录并核对 SHA-256。D 盘第二轮 Proof 和 ProofCloth 中 73 份追溯记录仍留原位。F 盘保留最终报表、依赖记录和恢复回执。历史记录中的 Work 暂存目录已经退役，不能作为制作输入。同卷移动不计入释放量。

三份修复工程已在 Blender 中独立打开、另存再开，并在切换后按原路径回读。本次收尾未启动 UE、渲染或执行游戏测试。编译队列 V4.2 和 AKM 现役制作分支未改动。
