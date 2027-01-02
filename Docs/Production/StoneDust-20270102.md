# 强化石与魔法粉尘的制作和恢复

本批 `StoneDust-20270102-01a2cd38` 仅收束两个物品的在用制作源、着色配方、导出和候选入库。未改配方、价格、强化消耗、背包容量、掉落或存档。旧高精度对比工作继续暂停。

| 分支 | 现役版本 | 恢复边界 |
|---|---|---|
| [MAT-AMETHYST-R01](../../SourceAssets/ProductionMasters_20261228/StoneDustEditions/MAT-AMETHYST-R01.json) | 强化石 `enhancement_stone`，20,000 个三角面，拾取高度 14 cm | 可编辑源保留基础色。UE 物品绑定紫晶材质，保留四张表面图、原材质和法线 |
| [MAT-DUST-R01](../../SourceAssets/ProductionMasters_20261228/StoneDustEditions/MAT-DUST-R01.json) | 魔法粉尘 `magic_dust`，手工分件版，12,070 个三角面，拾取高度 16 cm | 粉末和晶粒分别应用蓝色材质。玻璃与瓶盖沿用原绑定，保留八张表面图 |
| [MAT-IMPORT-R01](../../SourceAssets/ProductionMasters_20261228/StoneDustEditions/MAT-IMPORT-R01.json) | 两组共用导出与入库 | 制作、入库和正式文件分开。先核对五个槽和全部输入，再集中请求保存两组共 22 个候选包 |

## 当前入口

- [定稿和可编辑母版](../../SourceAssets/EnhancementMaterials5080_20260911/Delivery/)与[现役 FBX、贴图和通道记录](../../SourceAssets/EnhancementMaterials5080_20260911/UE/)分开保留。Metallic 与 Roughness 可共用相同原图字节，但分别读取 B 和 G 通道，保留独立文件和 UE 参数。
- [重建程序](../../Tools/AssetHygiene/SourceConsolidation/StoneDust/rebuild.py)只读取登记的两份低模输入、两张三视图和本地工具。文件名带 `_lod0_candidate.glb` 的两份输入仍是作者程序实际使用的低模，禁止按名称清退。原始高模、手工分件和历史对比均不参与此次移交。
- [紫晶配方](../../Tools/AssetPipeline/apply_amethyst_stone.py)和[蓝粉配方](../../Tools/AssetPipeline/apply_blue_magic_dust.py)不再单独保存正式网格。[物品绑定](../../Tools/AssetHygiene/SourceConsolidation/StoneDust/edition.json)记录语义槽、变体、通道和入库摘要。基础 GLB 不烘入后续 UE 染色。
- [拾取代码](../../Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp)通过物品标识拼出 `/Game/Items/EnhancementMaterials/<id>/SM_<id>`。物品表没有单独填写 world_mesh。图标按原 PNG 路径读取。场景矿石另走 VM-MILLS-R01。矿工装饰副本内的 FBX 相对路径已经不能按新目录定位，恢复时按导入 MD5 使用[物品原始 FBX](../../SourceAssets/EnhancementMaterials5080_20260911/UE/enhancement_stone.fbx)，不移动原件。SMT-INGOT-R01、SMT-SULFUR-R01、SMT-METALS-R01 的共用矿石和材质输入只读。

## 离线重建

在 FPSGAME 根目录用 Python 3.11、NumPy、Pillow 和 Blender 5.1.2，传入尚不存在的 Work 子目录。制作过程从低模重新装配可编辑母版和 GLB，再导出 FBX、PNG、材质清单和变体配方。对照阶段读取认可版，核对网格数组、材质顺序和表面图。命令不会启动 UE、远程生成或写入正式目录。

~~~powershell
py -3.11 -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/StoneDust/rebuild.py Work/StoneDustRecoveryNew
~~~

## 隔离入库

需要生成 UE 候选时，使用[专用入口](../../Tools/AssetHygiene/SourceConsolidation/StoneDust/Invoke-Import.ps1)并提供 `-HostDirectory Work/StoneDustHostNew`。必须是未使用的目录。入口从认可的 UE 导出件创建空白宿主，经 V4.2 启动。新生成的 FBX 可能因导出时间不同而改变文件摘要，不能直接替换正式输入。

按票号检查宿主的 Saved/StoneDust 目录。prepared.json 仅表示准备完成。只有全部目标成功保存并回读后才写 saved.json。磁盘层面仍可能中断，发生异常时保留候选，禁止直接复制到正式工程或自动重放。本次未启动 UE，未进行实机、联机或画面测试。

## 记录

[分项证据](F:/FPSGAMEData/ArtProduction/StorageLayout/StoneDust-20270102-01a2cd38/)保留包绑定、独立重建、切换后复取和移交清单。[F 盘恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/强化石与魔法粉尘/StoneDust-20270102-01a2cd38/)按编号分组。Baseline 对应改前版本，Approved 对应本轮索引和制作程序。按 verified.json、manifest.json 及 sources.zip 逐项核对后解至独立目录，按[路径映射](F:/FPSGAMEData/ArtProduction/StorageLayout/StoneDust-20270102-01a2cd38/Common/ApprovedMapping.json)将候选路径对应到正式入口。历史描述保留当时结果，不作为现版游戏验收结论。
