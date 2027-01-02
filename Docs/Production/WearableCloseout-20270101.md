# 衣物装备制作源与恢复入口

本批 `WearCloseout_01a2cd38`，自 2027-01-01 开始。以[唯一台账](outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)“收束待办”里的 `WR-` 编号为准。每件分制作源、穿戴引用、物品引用三项。公共供体、不同使用者的改动及例外另列。静态引用勾不代表制作收束、联机或画面验收。

**2027-01-01 结项回读**　衣物组 287 项均有独立回执，含 109 项制作收束和 178 项专项核验。82 件物品各有制作源、穿戴、物品消费三份签收。另有 41 项覆盖共享母版、工具、供体、正式包、退役、引用差量和使用者修订。其他会话的工作不计在内。

- 82 件物品母版及 1 份公共母版共含 1,976 个唯一模型输入，1,632 个归单件，344 个归公共入口。按每个入口生成可编辑文件并复开，最终签收的 2,849 次模型取用中有 873 次跨入口复用。重建目标为 LOD0，原生 LOD 和运行时材质仍保留在 UE 包中。
- 每个索引与各自封存卷的散列一致。按物品编号排序后的签收摘要指纹为 `fc56dff76143d949b35b68d72d86332cd386cfcfcd67ac5a24d6eca165ba8d9c`。签收依据为相应物品的正式输入、绑定、重新生成文件及复开记录。
- 修改了拾取、旧档表现、角色穿戴、工位手臂、备用武器袖料及 QA 动态包引用。未调整玩法数值或设计源表。已后台构建 FPSGAMEEditor，未进行交互画面、玩法、联机或打包验收。F 盘恢复卷按本轮约定待转存 NAS。

## 本轮临时工作副本移交

2027-01-01 复核后，按本会话独占范围将 34,316 个临时文件移到各自卷的 `trash/WearCloseout_01a2cd38/WorkCleanup-20270101-1429`，移交时逐组回读身份和 SHA-256。用户已确认亲自清退 D 盘这批 34,228 个文件。C 盘另有 88 份表格生成脚本副本，单独记录。助手未执行删除，不将同盘移动计为释放量。见[逐件清单](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WorkCleanup-20270101-1429/移交清单.csv)、[移交时状态](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WorkCleanup-20270101-1429/transfer.json)和[留置文件](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WorkCleanup-20270101-1429/retained.json)。

正式母版、当前取用程序、活动输入、有效恢复卷、共享运行库联接及历史回执仍按原位置读取。历史签收中的 Work 路径仅记录当时的生成位置。再次编辑请按下方制作目录从母版取用，在新工作目录生成文件。移交不替换正式版本，也不改变唯一台账结论。

### 两份中断卷的同卷移交

2027-01-01 已核对分卷计划、签收回执、ZIP 内外清单及正式输入。骑士板甲胸铠使用 `Release001B.zip`，覆盖 31 项。破阵近战腰带使用 `Release001.zip`、`Release002.zip` 和 `Release003B.zip`，共 35 项，其中第三卷 16 项。四卷均逐件回读并比对正式文件。骑士旧第一卷末件的压缩流中断，腰带旧第三卷末件只写入前 96 MiB，均无独有内容。

仅将这两个中断卷移交到 F 盘 `trash/WearCloseout_01a2cd38/Interrupted-20270101-1455` 下各自编号的子目录，保留所有有效卷。见[移交前证据](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/Interrupted-20270101-1455/before.json)、[移动后回读](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/Interrupted-20270101-1455/transfer.json)和[同期清单复核](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/Interrupted-20270101-1455/清单复核.md)。Trash 路径仅记录移交位置，最终删除由用户决定。

## 从物品找资料

打开[82 件穿戴制作目录](WearableEditions-20270101.md)，按中文名称或物品 ID 查找母版、双体型引用、包依赖和恢复卷。[模型取用说明](../../Tools/AssetHygiene/SourceConsolidation/WearableCloseout/README.md)同时提供按包名提取和整件生成的方法。

[切换后逐件引用](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-REFERENCES-R02/RefsFinal01/items/)覆盖 49,113 处物品、设计图、选型和包引用。对照[变更记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-REFERENCES-R02/RefsFinal01/comparison.json)查 637 个命中文件和[通用使用者](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-REFERENCES-R02/RefsFinal01/generic.json)。五款背包的物品表没有单列 world_mesh，当前拾取逻辑按 player_body 中的 world_static_mesh 回退，逐件列在 comparison.json 的 rows 内。

[物品表](../../Content/ColdSteelData/items.json)中的 82 件玩家装备包含上身 14、下身 15、手部 14、鞋靴 14、头部 14、腰带 4、背包 7。按物品 ID 查[逐件声明和消费引用](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/baseline/refs01/items/)，文件名为物品 ID 加 `.json`。例如[密陵守卫胸铠](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/baseline/refs01/items/ue_priestess_guard_cuirass.json)。[包路径和复用对象](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/baseline/Evidence/declared.json)同时收录作为选择键的网格。此处证据记录改动前的基线。

| 使用分支 | 正式入口 | 基线及边界 |
|---|---|---|
| 第一人称独立手臂 | [穿搭表](../../Content/ColdSteelData/modular_outfits.json)和[手部切换](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp) | [宿主、袖口、手套和卸下组合](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/firstPerson/arms/readout.json)分别按双体型和 159 个宿主展开。保留 M4 原厂手套和 G18 单持、左右手分支。 |
| 低头、第三人称、预览、远端与 AI | [角色配置](../../Content/ColdSteelData/player_body.json)、[资源选择](../../Source/FPSGAME/Characters/FPSBodyOutfitResources.h) | [腰线、靴型、背带、腰带、头饰和发型](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/baseline/world/)。坐骑的四件马具使用独立槽位。 |
| 物品、裁缝与图册 | [裁缝表](../../Content/ColdSteelData/tailoring-recipes.json)、[套装与设计图](../../Source/FPSGAME/Items/TacticalPlans.cpp) | [逐件属性、旧档、掉落和图页](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/generic/rules/README.md)。75 件在用，7 件暂停制版。暂停图纸不撤销成衣。 |
| 旧手臂宿主 | [角色初始化](../../Source/FPSGAME/FPSGAMECharacterInitialization.cpp) | [11 条备用路径的骨架和材质](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/tracing/fallback/summary.json)。保留原备用分支，不能凭共用骨架直接套用当前换装。 |

## 制作源与恢复

- [22,858 份原件的逐包回读汇总](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/lineage/originalsReadback.json)对应 127 个已核对的压缩包，原文件 101,935,377,137 字节。原始盘点见 [B-05 / B-06](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/lineage/robe_pants/README.md) 与 [B-08](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/lineage/vest/Evidence/handoff.md)。涉及切换时以各专项的最新回执为准。
- [现代战术套](../../SourceAssets/ProductionMasters_20261228/Editions/ModernTacticalSet20261113.json)保留 45 个场景，平裁、土棕材质、颈部、手套标定及贴图供体不变。14 个旧场景、14 份配方和旧审图程序按 [B-08 回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-TS01-B08-R01/receipt.json) 清退。恢复包在 [WR-TS01-B08-R01](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-TS01-B08-R01/01a2cd38/)，按 `Before001.json` 取历史原件和 `ReplayKit`。恢复前核对现役索引及两个脚本，历史审图只在独立解出目录使用。
- [蓝袍](../../SourceAssets/ProductionMasters_20261228/Editions/BlueMageRobe20261018.json)和[皮裤](../../SourceAssets/ProductionMasters_20261228/Editions/RangerLeatherPants20261021.json)共同使用 [checkout.py](../../Tools/AssetHygiene/SourceConsolidation/checkout.py) 的 `input_routes`。按旧键取用时读投影索引中的实际输入。十位配腿 ID 保留，源采样用十二位键核对。四套身体从 Authored/Body 取用，三份裤身从 RealisticCutV3/Authored 取用，两份扎腰上衣从 ShirtPair/Authored 取用。独立派生的内层仍有自己的源文件。见 [25 处改动及复取](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-B05B06-ROUTES-R01/receipt.json)、[900 条蓝袍配裤选择](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/RoutesAttached01/robe_stage/Evidence/current-01.json)与[20 条 WorldR2 选择键补录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/RoutesAttached01/ResumeEvidence/WorldR2.json)。旧发布器的 62 个历史采样不齐，禁止将当前显示的 30 个实际内层当成全套旧采样重放。
- [密陵守卫材质恢复](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-PG-MAPS-R01/receipt.json)仅补回 [R7 的 21 张](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R7/Maps/)和 [R8 的 8 张](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R8/Maps/)现役贴图，保持 R9 八张法线。复建 14 个材质和 5 个图标源模型，未重绘图标或覆盖 UE 资产。[恢复版本](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-PG-MAPS-R01/01a2cd38/)。

- [作者工程、制作脚本和修订分支](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/history/authors/authors.json)按物品列出原件。[版本依据](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/history/authors/approval.json)和[仅路径证明的 42 个包](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/history/authors/path_records.json)分列。旧勾只沿用原范围。
- 正式资产使用 `/Game/…`，从工程 `Content` 进入。常规物理根为 `F:/FPSGAMEData/Content`，个别跨盘目录在 `D:/FPS3D/FPSGAMEData/Content`，以[逐包实盘位置](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/history/authors/lineage.json)为准。
- [本批归档](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/)按编号和 `01a2cd38` 分开。[公共原件](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-SHARED-R01/01a2cd38/)的 Authors001–064 和 Extra01–03 共 18,489 份。对应 JSON 记录源路径、文件身份、附加流、压缩包和成员 SHA-256。按原路径查成员，先解到空工作目录并复核，按当前在用版逐项合并。归档不作生产输入，待用户转存 NAS。
- [密陵守卫 R9 分件](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R9/)已精确补回 36 份。[恢复与独立重建](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-PG-DONOR-R01/receipt.json)覆盖 18 份女体分件、碰撞和腰线。保留后续世界胸铠 R4 与本人身体 Panel R01。[分件完整恢复包](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-PG-DONOR-R01/01a2cd38/)含 3 份仅备查 GLB 和 9 份关联记录。
- [历史来源核对](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/tracing/locate/exact-history.json)对应 Y 盘 `FPSGAME_AssetClean_20261227` 下 136 份密陵守卫源、衣柜 Hip01 和现役 Hip02。另有 [26 份已退役衣柜包](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/tracing/locate/retired26.json)，只用于历史还原。不得覆盖现役袖口和内衬。

## 使用者修订与原生采集

[第一人称改动后差量](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/links/arms_after/readout.json)覆盖 71,550 条独立选择。仅 Kaitlin 的 12 条 G18 裸臂空槽路径改变。锻造、组装工位接入已登记的 M4 双臂。手枪和长枪适配结论仍以各枪任务为准。

[分支复取记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/recheck/Reconciliation/delta.json)记录镜像头饰、未知人形帽发、火法师裤型、伐木工预载、背包空路径与旧黑手套外观。新旧源码按编号保存在各自的 `Before.zip` 和 `After.zip`。M24 的现役双臂宿主与十二个关联动作在 [QA 动态清单](../../Config/Packaging/QADynamicPackages.txt) 中，未打包。QA_000003 原始清单已不在原路径，历史清单仅作排查依据。黑手套仍按物品表现行基础防御 4、无付费成长处理，未擅改战斗表中的差异。

[包依赖](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/links/nativeGraph/summary.json)覆盖 2,236 个入口、5,541 个包、21,357 条依赖和 55,034 条反向引用。另有 [88 份图册页](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/links/nativeGraph/pages.json)。[分支取用工具](../../Tools/AssetHygiene/SourceConsolidation/WearableCloseout/README.md)与[按包名复取 Pavel 长袍的记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-SHARED-R01/SingleModel.json)均已落盘。

### 共享取用工具与旧输入处置

1. [新工具复取现代战术套](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-TS01-B08-R02/receipt.json)沿用相同的 314 项输入和正式索引。旧件已退出生产树，45 个场景和 10 个 FBX 重新制作，几何、材质、骨架和绑定均满足原对照要求。FBX 容器散列未作为等价条件。
2. [蓝袍 B-05](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-B05-INPUTS-R01/receipt.json)已清退四份重复身体和 27 份重复采样。[皮裤 B-06](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-B06-INPUTS-R01/receipt.json)已清退三份重复主裤和两份重复扎腰上衣。隔离前后 36 个键都解析到相同保留源，[复取对照](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/B05Held01/robe_stage/ProofHeld01/summary.json)包含 27 份配腿内层、四套身体的 862 个骨骼与绑定簇、八条整合记录及两款扎腰衣。上衣比较只统一了 `tucked_pair.pants_source` 的隔离目录前缀。
3. 需要恢复历史键时，分别按 [蓝袍](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-B05-INPUTS-R01/01a2cd38/)、[皮裤](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-B06-INPUTS-R01/01a2cd38/) 各卷清单取 `Before` 成员。旧索引和读写脚本见[工具迁移卷](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-B05B06-ROUTES-R01/01a2cd38/)。旧版在空目录成套解出，不能把旧读取者或输入回填到当前生产根。

4. [战术套历史回放](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-TS01-REPLAY-R01/receipt.json)与[蓝袍、皮裤工作副本](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-B05B06-WORK-R01/receipt.json)都是本次生成的独立临时资料，按专项清退。蓝袍与皮裤 18 次独立取用或复建共 775 个文件，回读的 219 个独立对象通过 [RunMap.json](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-B05B06-WORK-R01/01a2cd38/RunMap.json) 映射回各自路径。先校验 `IsolatedRuns01.zip`，在新目录内按 `RUNS.json` 提取并逐件核对。

### 背包与配套穿戴

[Carry 现行生产清单](../../SourceAssets/ProductionMasters_20261228/Shared/Family20261229/Carry/catalog.json)沿用七款背包、双体型和 Hand27 的 32 条发布选择。新清单从 13,204 条收至 13,166 条。原始签名以 `39846858002e` 开头，当前签名以 `1a37dda17ad3` 开头。按 [恢复说明](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-C08-R01/恢复说明.md) 分开取现行卷、历史整卷或 C-08 回放卷。原始发布件另按各物品的正式输入卷恢复。

[正式重建](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-C08-R01/official.json)覆盖远界、开拓者、特勤共 114 个输出及 R5 的 112 个穿搭、48 个包体。[38 件原始清单](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-C08-R01/eligible.json)排除了远界的两份冲突校验、ST6 的两份首次写入条件、两份签名目标和 57 个庭院领主文件。

本次助手只将文件移到各自卷的 Trash。用户已确认亲自清退 D、F 两处 C08，详见[人工处置回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-C08-R01/retirement.json)。D 盘有 24 份旧件和 38 份[历史回放副本](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-REPLAY-R01/receipt.json)，F 盘有 14 份旧件。[移交清单](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-TRASH-R01/移交清单.csv)与[移动后回读](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-TRASH-R01/transfer.json)中的路径是移交时的位置。清退后已确认 76 个路径均无原件，六份保护资料与现役索引仍匹配，并从 [C-08 恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-CARRY-C08-R01/01a2cd38/Recovery/) 重读了全部 38 个独立成员。不从移交量推算净释放。

### 现行制作入口与恢复凭据

从 [WearableEditions](../../SourceAssets/ProductionMasters_20261228/WearableEditions/) 按物品 ID 取用。每件的 `index.json` 记录版本、体型、选型和输入，`PackageGraph.json` 记录正式包及依赖。模型输入列在 `geometry` 的 `input` 字段。按原生包名追溯时保留大小写，同一模型在多件装备上使用时从公共目录读取。当前制作入口重建可编辑的 LOD0 模型和绑定，其他 LOD、布料、插槽、物理与运行时材质仍以正式 UE 包为准。历史源路径只作出处记录。

按 [82 件独占正式输入回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/compiled/ResumeEvidence/release.json) 选卷，101 个有效卷含 2,523 项，原始长度合计 38,920,869,932 字节。骑士胸铠取 `Release001B`，破阵近战腰带取 `Release003B`。同名无 B 后缀的两份中断卷没有有效回读，禁止用于恢复。各项 `sealed.json` 列出制作源、正式发布及母版各卷，`official.json` 记录从正式目录再次生成和重新打开的结果。最终处置只认对应行的 `receipt.json`。

共用正式包从 [WR-SHARED-RELEASE-R01](F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备/WR-SHARED-RELEASE-R01/01a2cd38/) 的 27 个 Release 卷取用，合计 3,383 项、26,295,966,319 字节。根据[按路径查卷](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-SHARED-RELEASE-R01/migration.json)和[正式目录签收](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-SHARED-RELEASE-R01/official.json)恢复。每项先在新目录解出，复核字节与 SHA-256 后再使用。不要向联接写回。背包与腰带的 `Carry20261226` 在联接内还有 D 盘目标，[221 份实盘映射](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-CARRY-PHYSICAL-R01/carry-mounts.json)覆盖 219 项独占资料及背带材质、法线贴图两项共用资料。

[9 处使用者修订的编译记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/compiled/ResumeEvidence/code.json) 对应 V4.2 批次 `0639343681986280500-5b0c36d09aa94eceb221d1fddc6fe813`，当次实际链接并发布蓝槽。构建回执只签收当时的快照，不代表后续并行构建的 DLL 身份。未测试玩法、联机或画面。

### 原生模型、导入标签与有效分段

| 问题 | 查阅位置 | 结果与处理 |
|---|---|---|
| 某件衣物有哪些原生使用者？ | [原生对象](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-NATIVE-R01/nativeFull/bindings.json) 与[反查表](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-NATIVE-R01/nativeFull/uses.json) | 1,939 个骨骼网格、210 个静态网格，另按 82 件装备及公共分支反查。保留 82 件装备之间的多对多关系。 |
| 导入记录缺文件怎么办？ | [逐包导入清单](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-IMPORT-LINKS-R01/ImportResolution02/model-origins.csv) 与[标签分类](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-IMPORT-LINKS-R01/ImportResolution02/paths.json) | 556 个不同标签中，436 个原位，58 个存在工程内同相对路径候选，62 个只有历史标签。816 个模型没有导入标签。以实装包和当前制作输入为准，不能用同名候选倒推旧文件身份。173 个外部武器、工具和图纸宿主保留所属功能入口。 |
| 哪些模型是重建的？ | [1,966 个穿戴模型](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-FBX-STREAM-R01/Supplement/Evidence/individual.json) 与[另外 10 个模型](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-FBX-ACTORS-R01/ActorsSigned/coverage.json) | 另含 Pavel 独立袍、攀爬手臂、四种马具的挂载形态和静态形态。三份静态马具的双面分段按原 FBX 的 8 位色逐角保留，见[重开记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-FBX-COLOR-R01/official.json)。 |
| 怎样解释材质槽 `-1`？ | [只读原生取证入口](../../Source/FPSGAME/Development/WearableSectionBindingsCommandlet.cpp) 和[有效材质表](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-NATIVE-R01/sectionFull/sections.json) | 6,486 个 LOD 共 33,027 处分段。骨骼模型共 30,752 段，覆盖槽有效才替换原生渲染槽。122 个包的 553 处显式 `-1` 均沿用渲染槽。Kaitlin 黑色法师长裤四款的 LOD2 前两段都取 BlackWorsted 和 CobaltPiping，不应强填映射。 |
| UE 载入提示是否已经改包？ | [逐项处置](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-NATIVE-R01/sectionFull/disposition.json) 与[生成器回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-LOD-BINDINGS-R01/receipt.json) | 100 个网格共 157 层出现载入时修正提示，48 个网格同时含负值回退。已核对载入后的引用，未将自动变化持久化。原始脚本附带的投影和光追字段不作渲染依据。 |

[备用 AKM](../../Source/FPSGAME/Weapons/WeaponPresentationMaterials.h) 的第 5 槽按 `M_ArmsReplacement_OliveFabric` 和对应 PBR 变体识别，角色武器、拾取与图标共用。见[两处绑定记录及构建回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/WR-OLIVE-R01/receipt.json)。不替换枪械源、手套或手臂。

### 历史中断节点

[首次中断](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/stop01/progress.json)时原生网格读取 1,317 / 2,149。经授权只结束卡死的只读导出子进程，原队列自行回收。原票没有成功结项，保留按行封口的原始输出，接续批次分开记录。

#### 首次中断前的两次阶段记录

[正式资产分卷阶段记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/stop03/Checkpoint/partial03.json)当时记录 62 个完整分卷，1,477 个文件，共 24,931,944,553 字节。另有骑士胸铠 `Release001.zip` 和破阵近战腰带 `Release003.zip` 两份无效分卷，后续已由带 B 后缀的完整卷替代并移交 Trash。恢复时仅用具有完整 JSON 和 `.verified.json` 回执的成员。当时两个独立目录共生成 17 件候选，涉及 406 个模型。

[原生读取与未取回清单](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/stop02/Outstanding/Frozen01/inventory.json)和[独立重建记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/stop02/Checkpoint/geometry01.json)分开维护。808 个模型有封闭读取记录，未纳入中断进程未封口的结果。[区段修正提示](F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38/sectionRecords/Checkpoint/sectionsByOwner.json)涉及 44 个网格、20 个物品与公共资源。43 个有读出记录，1 个停在加载中。13 个在装备声明里只作为配对键，须结合实际读者处理。未将加载时的自动修正存回任何包，未据提示判定游戏中必然可见异常。
