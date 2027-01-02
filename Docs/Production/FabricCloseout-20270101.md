# 裁缝面料制作、复取与退役

本批 `FabricClose-20270101-01a2cd38` 于 2027-01-01 登记，次日完成复取。正式入口采用 2026-12-29 晚间折叠版方案 B 和 12 月 30 日的五档配置。[面料表](../../Content/ColdSteelData/tailoring-fabrics.json)控制加成和工作台材质。[制衣配方](../../Content/ColdSteelData/tailoring-recipes.json)保留 75 条现役、7 条暂缓。未改玩法、正式 UE 包及正式图标。

|分支|物品标识|三档三角面数|制作加成|
|---|---|---|---|
|[粗亚麻布](../../SourceAssets/ProductionMasters_20261228/FabricEditions/TF-LINEN-R01.json)|tailor_fabric_linen|6822 / 2454 / 954|+2%|
|[加密帆布](../../SourceAssets/ProductionMasters_20261228/FabricEditions/TF-CANVAS-R01.json)|tailor_fabric_canvas|5118 / 1842 / 716|+4%|
|[熟制柔革](../../SourceAssets/ProductionMasters_20261228/FabricEditions/TF-LEATHER-R01.json)|tailor_fabric_leather|5244 / 1886 / 734|+6%|
|[符纹秘丝](../../SourceAssets/ProductionMasters_20261228/FabricEditions/TF-RUNESILK-R01.json)|tailor_fabric_runesilk|8186 / 2946 / 1146|+8%|
|[星银织锦](../../SourceAssets/ProductionMasters_20261228/FabricEditions/TF-STARWEAVE-R01.json)|tailor_fabric_starweave|9516 / 3424 / 1332|+10%|

## 共用制作入口

[共用索引](../../SourceAssets/ProductionMasters_20261228/FabricEditions/TF-SHARED-R01.json)用 Project、Source 和 Finishing 分别指向工程根、[五款可编辑母版和 PBR](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/TailoringFabrics20261225/)及[皮革和面料共用图标库](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/LeatherAndFabric2x1Icons_20261229/)。每款使用三个 FBX、BaseColor、NormalGL、ORM 和 768×384 横向透明图标。制作输出、认可的安装输入、运行时读取路径分开。原 22:17 渲染和 22:18 安装记录早于 22:46 至 22:49 定稿，仅作历史对照。原 UE 导入回执包含退役行，按现役五款包名取用。

从 FPSGAME 工程根使用带 Pillow 的 Python 和 Blender 5.1 执行[独立重建](../../Tools/AssetHygiene/SourceConsolidation/FabricCloseout/rebuild.py)，指定未使用的工作目录。默认从母版重新导出、比对并重拍五张图，`--reauthor` 另从制作程序生成几何、贴图和图标。输出仅供隔离取用，不自动替换定稿。

~~~powershell
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/FabricCloseout/rebuild.py Work/FabricRecoveryNew --reauthor
~~~

- [模型制作](../../Tools/TailoringFabrics20261225/author_tailoring_fabrics.py)需要 `FPS_FABRIC_SOURCE` 指向空工作目录。[重拍](../../Tools/Items/reprocess_leather_fabric_2x1_icons.py)使用母版目录和独立的 `FPS_FABRIC_ICONS`，可用 `--only` 选择单件。皮革由 WL-TROPHY-R01 独立管理。
- [图标恢复](../../Tools/TailoringFabrics20261225/install_fabric_icons_and_config.py)默认只核对。需要恢复缺失图标时，显式使用 `--restore-missing`。已有异版停止，先核准再替换。旧的 256×256 生成入口、木芯占位和早期工作台整目录发布已停止。图册仍可调用轮廓函数。
- [UE 入库](../../Tools/TailoringFabrics20261225/import_tailoring_fabrics_ue.py)仅在明确需要时走 V4.2 的 Invoke-UEPython.ps1。入口核对五档、15 个 FBX 和 15 张贴图的认可摘要，检查三档细节和材质后才请求保存。导出时间等可改变 FBX 字节，不以重建件覆盖已批准的摘要。UE 写盘失败需按票核查，禁止直接重放。本次仅核对现有包与回执，未执行 UE 重导或游戏验收。

## 退役、例外与恢复

[精纺呢绒退役记录](../../SourceAssets/ProductionMasters_20261228/FabricEditions/TF-WOOL-R01.json)沿用 12 月 30 日六个 UE 包及图标的退役回执。旧个人存档和共享库存仍把 `tailor_fabric_wool` 映射到熟制柔革。保留工作台装饰布卷、共用图集、五档皮革及装备图册首次恢复快照。WL-TROPHY-R01 固定了野生动物脚本的散列，其中旧配方键只对已有配方生效，当前无匹配行。避免运行历史发布脚本覆盖当前数据。

[分组恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/裁缝面料/FabricClose-20270101-01a2cd38/)按编号存放。Baseline 为改前资料，Inputs 为补充调用者，Approved 为定稿，按 [ApprovedMapping](F:/FPSGAMEData/ArtProduction/StorageLayout/FabricClose-20270101-01a2cd38/Common/ApprovedMapping.json) 把候选位置映射到正式入口。先核对每卷 verified.json、manifest.json、sources.zip 和逐件 SHA-256，再在新目录取回。历史资料仅用于溯源。共用图标 Before 中面料旧件的恢复路径见[移交记录](F:/FPSGAMEData/ArtProduction/StorageLayout/FabricClose-20270101-01a2cd38/TF-WOOL-R01/Retirement.json)。[脚本切换](F:/FPSGAMEData/ArtProduction/StorageLayout/FabricClose-20270101-01a2cd38/Common/Published.json)、[生产依赖](F:/FPSGAMEData/ArtProduction/StorageLayout/FabricClose-20270101-01a2cd38/Common/Runtime.json)及[正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/FabricClose-20270101-01a2cd38/Common/Official.json)随批保留。Trash 由用户手动删除。
