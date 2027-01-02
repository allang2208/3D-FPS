# 锻造系统制作与恢复

2027-01-01 · `ForgeClose-20270101-01a2cd38` · [正式台账](outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx) · [工胚参数](../../Content/ColdSteelData/forge-blanks.json) · [锻造配方](../../Content/ColdSteelData/forging-recipes.json)

## 七组入口

| 制作方法 | 正式索引 | 取用范围 | 复取记录 |
|---|---|---|---|
| [基础剑胚](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/SWORD/README.md) | [FG-SWORD-R01](../../SourceAssets/ProductionMasters_20261228/ForgingEditions/FG-SWORD-R01.json) | 高地双手剑、锻钢双手剑、符文剑、魔晶剑和玄螭镇岳。沿用基础三阶段。 | [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SWORD-R01/Official.json) |
| [长刀胚](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/DAO/README.md) | [FG-DAO-R01](../../SourceAssets/ProductionMasters_20261228/ForgingEditions/FG-DAO-R01.json) | 唐刀、斩马刀。保留 10 月 15 日三阶段、共享可编辑工程、刀尖淬火修正。 | [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-DAO-R01/Official.json) |
| [精修战锤胚](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/HAMMER/README.md) | [FG-HAMMER-R01](../../SourceAssets/ProductionMasters_20261228/ForgingEditions/FG-HAMMER-R01.json) | 锻钢战锤、符文战锤、雷神之锤。锤眼、导向载体、落点及淬火按 10 月 24 日修订。 | [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/Official.json) |
| [单手胚](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/SINGLE/README.md) | [FG-SINGLE-R01](../../SourceAssets/ProductionMasters_20261228/ForgingEditions/FG-SINGLE-R01.json) | 尼泊尔弯刀、碳钢战斧和晶牙匕首。共用精修版锤形导向面。 | [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SINGLE-R01/Official.json) |
| [手持锻锤和铁钳](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/TOOLS/README.md) | [FG-TOOLS-R01](../../SourceAssets/ProductionMasters_20261228/ForgingEditions/FG-TOOLS-R01.json) | 沿用 V7 握持与腕指修订，落锤周期 0.73 秒、接触 0.25 秒。 | [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-TOOLS-R01/Official.json) |
| [红热钢、目标环、火星与击打声](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/FX/README.md) | [FG-FX-R01](../../SourceAssets/ProductionMasters_20261228/ForgingEditions/FG-FX-R01.json) | 六款材质、20 个代码层。保留原录音、旧窄环、改前材质和首次存盘。 | [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-FX-R01/Official.json) |
| [制作和导入入口](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/RECIPES/README.md) | [FG-RECIPES-R01](../../SourceAssets/ProductionMasters_20261228/ForgingEditions/FG-RECIPES-R01.json) | 13 条现役配方、9 份旧工件返料关系。火把单独走普通工作台。 | [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-RECIPES-R01/Official.json) |

## 七件导入摘要差异

七件模型在 UE 中保留 2026-09-27 10:40 的导入记录。当前项目、11 月完整工程备份及瞄准环前版均未找到与历史导入 MD5 完全匹配的原件。下表的复建件用于几何及版本比对，历史导入信息不改写。需要修改时从上表当前作者入口进入，保留认可的材质、磨损色和导向分支。

| 当前原件 | 离线复建 | 复核结论 |
|---|---|---|
| [SM_ForgeBlank0.fbx](../../SourceAssets/ForgeInteraction20260927/SM_ForgeBlank0.fbx) | [导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SWORD-R01/VerifiedExports/SM_ForgeBlank0.fbx) · [来源](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SWORD-R01/SourceMap.json) | 首段 550 面，有向面、UV 与材质对应。 |
| [SM_ForgeBlank1.fbx](../../SourceAssets/ForgeInteraction20260927/SM_ForgeBlank1.fbx) | [导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SWORD-R01/VerifiedExports/SM_ForgeBlank1.fbx) · [来源](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SWORD-R01/SourceMap.json) | 中段 550 面，有向面、UV 与材质对应。 |
| [SM_ForgeBlank2.fbx](../../SourceAssets/ForgeInteraction20260927/SM_ForgeBlank2.fbx) | [导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SWORD-R01/VerifiedExports/SM_ForgeBlank2.fbx) · [来源](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SWORD-R01/SourceMap.json) | 末段 562 面，有向面、UV 与材质对应。 |
| [SM_ForgeHammer.fbx](../../SourceAssets/ForgeInteraction20260927/SM_ForgeHammer.fbx) | [导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-TOOLS-R01/VerifiedExports/SM_ForgeHammer.fbx) · [来源](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-TOOLS-R01/SourceMap.json) | 手持锻锤 1352 面，区别于被锻打的锤胚。 |
| [SM_ForgeTongs.fbx](../../SourceAssets/ForgeInteraction20260927/SM_ForgeTongs.fbx) | [导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-TOOLS-R01/VerifiedExports/SM_ForgeTongs.fbx) · [来源](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-TOOLS-R01/SourceMap.json) | 984 面中 32 个零面积面未进入 UE，其余 952 面逐一对应。 |
| [SM_ForgeRing.fbx](../../SourceAssets/ForgeInteraction20260927/SM_ForgeRing.fbx) | [导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-FX-R01/VerifiedExports/SM_ForgeRing.fbx) · [来源](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-FX-R01/SourceMap.json) | 10 月 24 日后为两面载体。现存导出和 UE 的对角线不同，边界及平面 UV 对应。正式网格取精修导向面。 |
| [SM_ForgeSpark.fbx](../../SourceAssets/ForgeInteraction20260927/SM_ForgeSpark.fbx) | [导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-FX-R01/VerifiedExports/SM_ForgeSpark.fbx) · [来源](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-FX-R01/SourceMap.json) | 188 面中 UE 保留 84 面，104 个极小面在回执逐件列出。 |

前五件在同日 11:02 重新导出，已从作者配方复建并与正式包的编辑源几何比对。火星也有同一时段的后续导出。普通目标环的后续修订见 [10 月 24 日回执](../../SourceAssets/ForgeContrast20261024/saved_assets.json)。离线复建的七件 FBX 共 89 组数据与现存定稿对应。重复环导出已[同卷移交](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-FX-R01/Retirement.json)。

## 版本边界

- 双手锤当前走 `HammerRefine20261024`。旧版与现役刀胚共用 `BlankVariants20261015`，禁止按整个目录恢复或移交。[UE 登记表](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/Registry.json)未检出三件旧包的外部引用。另根据[新旧工件及取用记录](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/RetirementGate.json)核对运行时动态分派。三件旧 UE 包和对应三份原始 FBX 已[移交同卷](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/Retirement.json)，保留三件现役刀胚、早期共用可编辑工程、作者来源和改前回执。移交后分别复取[精修版](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/HandoffReadback.json)、[长刀](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/DAO-AfterRetirement.json)和[13 条配方](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/RECIPES-AfterRetirement.json)。
- 保留 [近景动作](../../Content/ColdSteelData/forge-grip.json)。世界身体沿用[工位待机修订](../Characters/workstation-third-person-idle-20261029.md)，不恢复旧世界锤钳分支。铸造台、淬火和外部双臂分别沿用 SMT-STATION-R01、SMT-QUENCH-R01 和 WR-FORGE-R01。成品与装配沿用 WP-SW、WP-HM 和 WP-OH 各组。
- 五个旧脚本调用 [候选准备程序](../../Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/RECIPES/catalog.py)。核对通过才生成工作副本，未批准的版本在写入前停止。旧差量表中的尼泊尔弯刀、玄螭镇岳、斩马刀及符文战锤四项不再覆盖后续成本。需要 UE 候选导入时仅使用新空宿主和 V4.2 队列。未执行游戏内、联机或画面验收。
- [待转存 NAS 恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/生产/锻造系统/)按编号和本批目录定位。Baseline 为改前资料，Tools 为修订后的程序、证据和补充输入。依次核对 verified.json 和 manifest.json，在空目录解包后逐项比对长度和 SHA-256。仅按分支恢复，避免用历史程序和旧配置覆盖正式项目。
