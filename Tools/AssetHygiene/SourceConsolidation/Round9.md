# 第九轮制作源收束 · AKM · 2026-12-31

[制作索引](../../../Docs/Production/README.md) · [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1316/completed.json) · [Y 盘原件和独立母版](Y:/备份/FPSGAME_Consolidation-20261231_1316/)

## 取用范围

按 `Consolidation-20261231-1316` 登记。只把多次内嵌的同内容图像转为同盘只读纹理，保留每份工程的路径、独立几何、材质绑定和动作数据。原始目录含其他枪械的工程，仅 AKM 指定分支参与切换。日常修改请先取出整组工作副本，再按索引的 `groups` 和 `primary` 选择分支。改图时用另存的独立纹理。

| 集合入口 | 实盘 | 切换 / AKM 范围 | 贴图引用 | 本组复用 / 新增 | 制作源净减 GiB |
|---|---|---:|---:|---:|---:|
| [主体、装配与换弹](../../../SourceAssets/ProductionMasters_20261228/Editions/AKMCoreCollection_20261231.json) | D | 74 / 106 | 1,615 | 26 / 3 | 6.491 |
| [拇指、扩容与快击](../../../SourceAssets/ProductionMasters_20261228/Editions/AKMHandChannelsCollection_20261231.json) | D | 36 / 41 | 897 | 22 / 0 | 3.950 |
| [枪托与握把](../../../SourceAssets/ProductionMasters_20261228/Editions/AKMFurnitureCollection_20261231.json) | D | 18 / 23 | 181 | 31 / 3 | 0.989 |
| [铁鲟·赤脊与火铳](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/AKMFireLanceCollection_20261231.json) | F | 18 / 20 | 193 | 0 / 23 | 1.117 |

备份目录共含 277 份 Blender 工程。190 份属于 AKM 本轮盘点范围，其中 146 份切换，44 份原位保留。另有 87 份非目标工程只备份。2,886 处图像引用对应 61 种不同内容，分卷保留 65 份实体，本批新增 29 份。原分配 27,412,357,120 字节，新母版、共享原图、配方与索引占 13,940,887,552 字节，制作源净减 13,471,469,568 字节。工作盘净额还需扣除工具、说明和回执，详见逐项汇总。临时检查副本不计入净收益。

## 两把枪的动作来源

- [切换前](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1316/routes-before.json)和[切换后](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1316/routes-after.json)按来源和消费者逐条记录。两枪共用 `SK_M4_HK416_Skeleton`。现用网格分别为 `SK_AKM_MannyNative`、`SK_A762_Manny`。[MW19 轨道清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKM_MW19_20261218/Game_R1/Receipts/tracks_manifest.json)与实际 `/Game/Weapons/AKM_MW19_R1` 分枪包对应。各有 34 份基础动作及握姿，AKM 另有火铳命中、落空两份。两套正式包、上游输入、FBX 和导入记录保持原样。
- A762 旧制作链的 61 条引用对应 46 份直接来源。保留基础换弹 2、弹鼓下落 10、战术冲刺 5，以及 `VREGripExtensions` 14、`MannyGraspDonor` 7、`CantedGripMigration` 7、`AKMSoviet` 1。不要按 AKM 文件名前缀选择这些文件。
- [V4 拇指修正](../../../SourceAssets/AKMA762GripTwist20260925/authoring4.json)按枪型、弹匣、握把、动作区分。只取 AKM 标准 10 和扩容 10。A762 标准 10、`RifleMagazineGrip20260922/IndexClearanceV4` 及其他武器保留原样。长弹匣接触另有 11 份，快速近战 5 份。动作目录内其余 26 份非目标工程及 5 份共享冲刺未切换。

## 版本与保留项

- **主体与装配**　集成 7、附件 19、支撑 19、瞄具桥接 3、握把回正 16、换弹细化 10。除 12 份跨枪输入外，保留 18 份 Runtime 场景、Wood051 供应源和 SharedArms 工程。四份安装座或瞄具场景的 28 处图像绝对路径改为相对路径。随取安装座四图及 LPVO、全景红点、棱镜瞄具共十二图。
- **枪托和握把**　从第五轮明确留置的 23 份 AKM 工程取用 18 份。保留两份没有合适重复图像的工程及三份库覆盖层级异常的审阅件。后者是 `ReferenceStock5080_20260912/akm_assembly_review.blend`、同目录 `DetailRefine/akm/Assembly_Review.blend` 和 `SkeletonStock20260912/akm_assembly_review.blend`。Y 盘原件和候选在相同依赖下均报 `Missing library override hierarchy root data`。额外把最后一份参考副本的 4 条绝对路径重定向到本地等值图，结果仍相同。[层级、父子关系与引用对照](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1316/Furniture/Checks/ReviewLocal.jsonl)。三份原件未修复，未计入成功数。
- **铁鲟·赤脊与火铳**　保留各版外形、R23、R24、V4 和两份独立 PSO 小工程。V4 既有五张外链图改用相对路径。未改火铳命中、落空、音效、晶盾和其他传说分支。
- 三个 D 盘集合按第五轮登记的映射取出修正版步枪骨架、Manny 及六张 TGA。原始公共库及注册版本分别保留。115 份工程中仍有 M4 模板动作数据块，检查对象的当前动作槽时没有发现 M4 绑定。保留这些数据块及其原有关键帧。程序通过 `shared` 中的 `source` 找到登记文件，放回副本里各工程实际引用的相对位置。

## 从工程根取用与恢复

```powershell
$tools = 'Tools/AssetHygiene/SourceConsolidation'
python -B "$tools/checkout.py" AKMCoreCollection_20261231 Work/AKM-Core-R9
python -B "$tools/checkout.py" AKMHandChannelsCollection_20261231 Work/AKM-Hand-R9
python -B "$tools/checkout.py" AKMFurnitureCollection_20261231 Work/AKM-Furniture-R9
python -B "$tools/checkout.py" AKMFireLanceCollection_20261231 Work/AKM-Lance-R9 --source-root F:/FPSGAMEData/ArtProduction/SourceAssets
python -B "$tools/restore_collection.py" AKMCoreCollection_20261231 --root Work/AKM-Core-R9/SourceAssets --out Work/AKM-Core-R9-Packed
```

1. 目的目录须为新目录。集合整取，无需传 `--group`。最后一条命令示范恢复原始解压数据流，包括原始绝对路径。换机使用可编辑版。要恢复最初压缩文件的逐字节版本，从相应 `Originals.zip` 按完整成员名提取到新位置，对照清单散列、文件属性、链接及附加数据流，不覆盖后续修订。
2. Y 盘 `Core`、`Motion`、`Furniture`、`Lance` 分组保存 `Originals.zip`、`Inputs.zip`、`Master.zip`。另有 `Donors/Inputs.zip` 和 `Optics/Inputs.zip`。各包保留 manifest 和 verified 回执。全目录包括 2,355 个原始文件，配套输入按包计 2,630 个文件，部分在不同组重复保护。宿主 Content 联接单独登记，不递归复制外部工程。枪托组当时使用的两份检查脚本保留在该组母版和 [ToolsAtRun](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1316/Furniture/ToolsAtRun/)。
3. `Master.zip` 已经按可编辑副本的目录结构放好依赖。独立恢复时直接在新位置解开，保留整个 `SourceAssets` 层级。批次制作用的[辅助工具](Round9/)保留历史版本与操作范围，勿重跑历史切换。
4. 在隔离目录用 Blender 5.1 禁用自动脚本，分别打开可编辑版、重建版、切换后正式取回版。对比骨骼静止矩阵、父子关系、对象变换、动作槽、关键帧与手柄、材质节点、图像解码及场景时钟。重建版先对原始解压流逐份做 SHA-256 比对，再仅在检查副本重定位既有外链。三轮共 438 次通过的场景打开检查。未启动 UE，未做导入、运行或画面验收。
