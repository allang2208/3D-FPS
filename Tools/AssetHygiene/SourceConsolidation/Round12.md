# 第十二轮制作源收束 · 2026-12-31

[制作索引](../../../Docs/Production/README.md) · [四组清单与清退记录](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1605/completed.json) · [Y 盘原始版本与独立母版](Y:/备份/FPSGAME_Consolidation-20261231_1605/)

本批次 `Consolidation-20261231-1605` 只处理[清单中的 43 份历史制作工程](Round12/scope.json)。保持各版场景原路径，同盘共享内容散列一致的重复内嵌图像。保留其余 47 份 Blender 工程，近期修订和现役游戏包单独登记。未重导 UE 包、改变游戏数据或修改 A762 历史配件外链。

| 集合 | 实盘 | 切换 / 原有工程 | 共享引用 | 复用已有 / 新增原图 | 制作源净减 GiB |
|---|---|---:|---:|---:|---:|
| [Pit Viper 2011](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/PitViperFitCollection_20261231.json) | F | 12 / 18 | 171 | 0 / 33 | 0.947 |
| [ASH12 蚀日](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/ASH12EclipseCollection_20261231.json) | F | 6 / 8 | 81 | 0 / 18 | 0.450 |
| [HK416 附件](../../../SourceAssets/ProductionMasters_20261228/Editions/HK416AttachmentsCollection_20261231.json) | D | 15 / 53 | 158 | 18 / 16 | 0.493 |
| [元素炼金魔法书](../../../SourceAssets/ProductionMasters_20261228/Editions/AlchemySpellbookCollection_20261231.json) | D | 10 / 11 | 130 | 0 / 20 | 0.375 |

7 个制作目录共 806 个原始文件，配套输入按分组存档计 3,667 份。43 份工程经过 129 次隔离打开。540 处图像引用共用同盘原图。旧场景分配 5,320,884,224 字节，替代场景、首次新增的共享图与 F 盘依赖、配方和索引共分配 2,888,437,760 字节，制作源净减 2,432,446,464 字节。工作盘净额扣除工具、说明和回执，临时检查副本不计入净收益。

## 使用对应版本

- **Pit Viper 2011**　处理 2026-12-18 的 V2 单持和左右手 3 份、SlideRear 4 份、PistolBlade 5 份。左右、单持、混搭和 V5 保持独立。V2、SlideRear 的 Body 与 Wrapped 和两份握把工程均原位保留。12 月 27 日的七套握把防闪动修复继续使用原 `Body.blend`。另核对 12 月 28–29 日的 `VenomBite_R5`、`VectorCalibration_R4` 以及[两份检视网格发布散列](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperInspectRound_20261229/published.json)，不从旧 Export 反向覆盖。见[现役版本回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1605/Viper/version-after.json)。
- **ASH12 蚀日**　只处理 Fit、Motion 各 1 份、Signal 3 份及 Solar 长弹匣 1 份。R3 的 `ASH12_EclipseX.blend` 和 `ASH12_EclipseX_Studio.blend` 保留原件。两份 Signal 换弹工程原有 4 条 D 盘绝对库路径。现按 F 盘本地 `ProductionMasters_20261228/Shared/M4Infima` 相对路径取用已登记的修正版步枪骨架、Manny 与六张 TGA。这 8 个文件已经计入新增占用。内置字体保留，14 处未识别为可抽取格式的图像继续内嵌。正式基线为 EclipseX_R3、Oden_R1/EX 和 Signature_20261217，对照 [Oden 分支](../../../Source/FPSGAME/Weapons/ASH12Oden.h) 与[现役版本回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1605/Eclipse/version-after.json)。未改蔷薇线。
- **HK416**　Reworked 主体与图标 9 份、CommonAttachments 模块化与动作 6 份。7 份带库场景共 280 条图片绝对引用，按原路径取出 40 张 jpg/png，另有 7 条步枪库引用改用第五轮登记的修正版。人物库及其六张 TGA 按原依赖取出，供应商原库仍在原位。12 月 30 日标准与扩容弹匣封补的 [6 份发布资产](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/HK416MagTopSealFix_20261230/ue5_import_receipt.json) 与修订母版受保护，六份换弹与[定稿回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json)逐文件核对。寂静猎手、液压重锤与原厂的记录见[现役版本回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1605/HK416/version-after.json)。
- **元素炼金魔法书**　保留 `source-import.blend` 和[授权信息](../../../SourceAssets/SpellbookEvildeer20261009/ATTRIBUTION.md)。处理基础书体、16 页、图标、快速近战、持书 V2/V3、专注、收回和掌心向上 V23/V24，随取 4 张原书页贴图。12 月 12 日包边的[制作版本](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/SpellbookEvildeer/20261212-Binding/)、16 页现役网格及材质和混搭持枪、冲刺修订独立保留。未更改学徒法杖参考目录的 D、F 盘联接。见[现役版本回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1605/Spellbook/version-after.json)。

## HK416 重定位记录

核对临时副本时，发现 7 份工程各有一个路径字段在文本结束符之后保留 24 个非零字节。初版检查器按字符串补零，导致一次散列误报。恢复配方始终保留完整的 1,024 字节字段。对照隔离原件后，改用配方原字段核对 287 处路径，完整数据流散列一致。正式母版、还原工具和 Y 盘原始归档没有因此重写。见[逐字段回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1605/HK416/rebased-fields.json)和[本次复核使用的脚本](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1605/HK416/Checks/proof12-raw-field.py)。各组母版归档中的旧清退检查器仅作历史保留。

## 取用和回退

在工程根选择未存在的工作目录，按集合整取，按索引的 `groups`、`primary` 选择需要的分支。可编辑版依赖集合内的共享纹理、相对目录和外链库。修改共用图像时，在工作副本另存并重定向后再编辑。

```powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation'
$external = 'F:/FPSGAMEData/ArtProduction/SourceAssets'
python -B "$tool/checkout.py" PitViperFitCollection_20261231 Work/Viper-R12 --source-root $external
python -B "$tool/checkout.py" ASH12EclipseCollection_20261231 Work/Eclipse-R12 --source-root $external
python -B "$tool/checkout.py" HK416AttachmentsCollection_20261231 Work/HK416-R12
python -B "$tool/checkout.py" AlchemySpellbookCollection_20261231 Work/Spellbook-R12
python -B "$tool/restore_collection.py" ASH12EclipseCollection_20261231 --root Work/Eclipse-R12/SourceAssets --out Work/Eclipse-R12-Packed
```

1. Y 盘按 `Viper`、`Eclipse`、`HK416` 和 `Spellbook` 分目录。每组的 `Originals.zip` 保存改前完整制作目录，`Inputs.zip` 保存外部输入、配套工具和近期正式基线，`Master.zip` 保存已按工作副本布局放好的可编辑版、依赖、恢复配方及证据。每包有独立清单与整包及逐文件回读结果。恢复单个原始文件请按成员名从原件包取出，在新目录核对原始散列，不覆盖后续开发。
2. 最后一条示例恢复原始解压流，旧绝对路径也会还原。异机编辑使用可编辑版。独立重建时先核对完整原始数据流，随后只在对照副本按登记的 `rebase` 重定位旧路径。核对可编辑、重建、切换后再次独立取回三个版本的图像解码、材质节点、骨骼静止矩阵、动作槽、关键帧及手柄、对象变换、网格规模、UV 层与场景时钟。检查使用 Blender 5.1 后台禁用自动脚本。未启动 UE 或进行游戏验收。
3. F 盘每组的 `version-before.json` 与 `version-after.json` 记录受保护升级版本。正式工程替换前逐一比对原件及支持文件。隔离原件与临时工作目录分别按 `quarantine.json`、`scratch.json` 复核，`retired.json`、`scratch-released.json` 记录人工清退结果。仅以已退役原件减去新增文件计算收益。[本轮处理工具](Round12/) 固定了本次边界，日常取用请使用上面的通用入口。
