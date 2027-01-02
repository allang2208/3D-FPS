# 工程材料与《午后的笔记本》制作和复取

2027-01-02 收束，批次 `PackBook-20270102-01a2cd38`。沿用在用物品定义和已保存的 UE 包。此次只更新制作、入库、恢复和登记资料。

| 分支索引 | 正式输入与输出 | 保护边界 |
|---|---|---|
| [EM-PACK-R01](../../SourceAssets/ProductionMasters_20261228/PackBookEditions/EM-PACK-R01.json) | [工程材料 V2](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EngineeringMaterials/20261212-V2/) 含 Blender、GLB 和三档 FBX。三档依次为 11052、4744、1900 三角面 | 母版旁保留 Textures。新制作使用空目录 |
| [EM-IMPORT-R01](../../SourceAssets/ProductionMasters_20261228/PackBookEditions/EM-IMPORT-R01.json) | [工程材料制作与恢复](../../SourceAssets/EngineeringMaterials/README.md)，三张 2048 方形图集、512 透明图标、五个模型相关 UE 包 | 图标独立补缺，不调用旧卷轴联合发布 |
| [EM-USE-R01](../../SourceAssets/ProductionMasters_20261228/PackBookEditions/EM-USE-R01.json) | [村防报价](../UI/defense-workshop-prices-20261219.md)与[支付](../../Source/FPSGAME/WorldGeneration/VillageWorkshopPayment.cpp)。每组占 2×2 格，最多 5 包 | 旧单包上限按目录迁移，仓库倍率不放大。扣料依次查主背包、夹层和个人仓库，排除容器内部及焚烧炉弹药 |
| [AN-BIND-R01](../../SourceAssets/ProductionMasters_20261228/PackBookEditions/AN-BIND-R01.json) | [午后 R1](../../SourceAssets/AfternoonNotebook/20261226-R1/) 的实体书、三档 FBX、封面和图标。三档依次为 8280、3298、746 三角面 | `make.ps1 -OutputRoot <新目录>` 仅生成候选。字体、许可、封面、图册工具保留 |
| [AN-PAGES-R01](../../SourceAssets/ProductionMasters_20261228/PackBookEditions/AN-PAGES-R01.json) | [首版四篇](../../SourceAssets/AfternoonNotebook/20261226-R1/Pages/)、[八篇续写](../../SourceAssets/AfternoonNotebook/Entries/)、扉页和三张配图 | [单页及首版入口](../../SourceAssets/AfternoonNotebook/README.md)保留独立续写。首版恢复不删除新页 |
| [AN-PUBLISH-R01](../../SourceAssets/ProductionMasters_20261228/PackBookEditions/AN-PUBLISH-R01.json) | [专用入库](../../Tools/Items/AfternoonNotebook/import.ps1)写七个合书包。[阅读器](../../Source/FPSGAME/UI/AfternoonNotebookReader.cpp)本机打开，酒馆按单册交易 | 展开书模沿用 BK-FOLIO-R01，书签、纸张与书页沿用 BK-COOK-R01 和 BK-LEAF-R01。共享图册五份工具散列保持不变 |

## 从现行入口恢复

从 FPSGAME 根目录运行[复取工具](../../Tools/AssetHygiene/SourceConsolidation/PackBookCloseout/recover.py)，使用本机 Python 3.11、NumPy、OpenCV、Pillow、Windows PowerShell 和 Blender 5.1。每次指定不同的空白路径。只重建其中一项可追加 `--only pack` 或 `--only book`。

~~~powershell
py -3.11 -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/PackBookCloseout/recover.py Work/PackBookRecoveryNew
~~~

制作进程只使用索引指定的输入。先生成贴图、模型和图标，再读正式产物比较几何、材质、纹理与图标。复取过程只向新工作区写入，物品目录使用独立样本。书页恢复按当前十二篇基线核对，续写后应重新登记对应增量。正式图片保留原位，重制时的浮点和编码差异不会替换定稿。

## 入库中断

两个专属 `import.ps1` 通过 V4.2 排队。只在确需重导时使用。当前工程的 FBX 和贴图按认可摘要放行。已有版本、脏包、重定向、文件占用风险、材质及细节层级不满足条件时停止。保存前在 F 盘批次内生成原包副本及 `before.json`，在内存集齐目标组后才请求批量保存。工程材料在 [Imports](F:/FPSGAMEData/ArtProduction/EngineeringMaterials/20261212-V2/) 按运行编号记录，笔记本在 [R1](F:/FPSGAMEData/ArtProduction/AfternoonNotebook/20261226-R1/) 按队列票号记录。跨包保存无法保证同时成功。若磁盘中断，逐包核对当前所有权、写前副本和保存回执，确认差异后再恢复，禁止自动重放。此次未启动 UE、未重导、未做游戏和联机验收。

## 证据与归档

[逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/PackBook-20270102-01a2cd38/)按六个编号保存。[隔离重建](F:/FPSGAMEData/ArtProduction/StorageLayout/PackBook-20270102-01a2cd38/Common/Isolated.json)、[切换后复取](F:/FPSGAMEData/ArtProduction/StorageLayout/PackBook-20270102-01a2cd38/Common/Official.json)、[资产绑定](F:/FPSGAMEData/ArtProduction/StorageLayout/PackBook-20270102-01a2cd38/Common/Bindings.json)和[移交后复取](F:/FPSGAMEData/ArtProduction/StorageLayout/PackBook-20270102-01a2cd38/Common/AfterHandoff.json)保留在 Common。

[F 盘待转存卷](F:/FPSGAMEData/RetiredSources/待转存NAS/工程材料与午后笔记本/PackBook-20270102-01a2cd38/)按编号定位。Baseline 是原始工程，Support 是依赖和补充版本，Approved 是当前制作资料。按各卷 verified.json、manifest.json 和 sources.zip 核对，候选路径依[正式映射](F:/FPSGAMEData/ArtProduction/StorageLayout/PackBook-20270102-01a2cd38/Common/ApprovedMapping.json)还原至新目录，不覆盖现有项目。原图、共享字体、魔法卷轴和已结项图册资料均不清退。
