# 工作台与探照灯的 LOD 恢复

本批 `LodRestore-20270102-01a2cd38` 修订制作入口。五个经过 2026-12-16 优化的包均与[原始优化回执](F:/FPSGAMEData/ArtProduction/HillsTavernPerfOpt20261216/receipt.json)登记的改后散列一致。现有模型、游戏数据、动作和材质没有重新发布。

| 现役分件 | 各档屏幕尺寸 | 恢复范围 |
|---|---|---|
| [制药台 R3 转子](../../SourceAssets/ProductionMasters_20261228/LodRestore/FW-POTION-R02.json) | 1 / 0.48 / 0.20 | 仅转子采用优化值。台身保持 1 / 0.30 / 0.10，盖保持 1 / 0.28 / 0.10 |
| [十二芯探照灯 R2](../../SourceAssets/ProductionMasters_20261228/LodRestore/VM-DEFENSE-SL12-R02.json) | 灯头与预览均为 1 / 0.55 / 0.25 / 0.10 | 底座和支架保持 1 / 0.42 / 0.18 / 0.067，保持各自碰撞与转轴 |
| [制衣台 R2](../../SourceAssets/ProductionMasters_20261228/LodRestore/FW-STATIONS-LOD-R02.json) | 1 / 0.52 / 0.22 | 从已保存模型复取三档。只调整独立宿主中的网格副本，不运行会回写旧参数的整台安装程序 |
| [木工台台身](WoodworkingCloseout-20270101.md) | 1 / 0.55 / 0.24 | 已由 WD-MODEL-R01 处理，整台沿用其独立设置 |

## 独立复取

在 FPSGAME 根目录用已有的 Python 3.11、NumPy、Pillow 和 Blender 5.1.2 执行下列命令。目标须为 Work 下的新目录。制衣台数据读取还需要项目原有 UE 5.8 CPU 编解码库。

~~~powershell
py -3.11 -B -I -X utf8 Tools/AssetHygiene/SourceConsolidation/LodRestore/rebuild.py Work/LodRecoveryNew
~~~

- 制药台沿用 [FW-POTION-R01](../../Tools/AssetHygiene/SourceConsolidation/FieldWorks/FW-POTION-R01/README.md) 的源指纹和通道修正。先由可编辑工程生成，再从已登记的修正数据还原 UV 与切线。Approved 下仅选 R3 的九份 FBX。台身使用 ThermometerV9，转子和盖使用 RuntimeV2。重建命令不会发布药液材质。
- 原始 FBX 的三角面计数与 UE 入库面数分别登记。三个台身层级各含 348 个零面积面。盖和转子的 LOD0 与已保存 MeshDescription 相差 48 和 58,372 个极小三角面。转子差异约占原始表面积的 0.0196%。[逐档几何对应](F:/FPSGAMEData/ArtProduction/StorageLayout/LodRestore-20270102-01a2cd38/FW-POTION-R02/MeshCorrespondence.json)保留实盘来源及计数，没有改变几何或碰撞。
- 探照灯从[独立母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Searchlight12/20261212-V1/Searchlight12_Master.blend)导出四件及候选工坊卡片。DefenseR2 为分件来源，Defense 是旧版，GridBeam 是独立光束记录。保留原始三视图、正式卡片和光束。场景构件沿用 VM-DEFENSE-R01。
- 制衣台沿用 [FW-STATIONS-R01](../../Tools/AssetHygiene/SourceConsolidation/FieldWorks/FW-STATIONS-R01/README.md) 的三个几何摘要。LOD0 有原始导入指纹，LOD1 和 LOD2 以实际保存数据为准。导出的 GLB 只用于几何复取。保留可编辑工程、五档面料、插槽与 TF-SHARED-R01 固定的全部脚本。

## 需要制作 UE 候选时

只使用[独立宿主入口](../../Tools/AssetHygiene/SourceConsolidation/LodRestore/Invoke-LOD.ps1)。参数 `-Branch` 可为 `potion`、`lamp` 或 `tailoring`，`-HostDirectory` 指向工程 Work 下尚未创建的目录。程序按[分件清单](../../Tools/AssetHygiene/SourceConsolidation/LodRestore/profiles.json)核对输入，将对应材质或已保存工作台文件复制进独立工作目录，经 V4.2 排队。旧 SL12_SOURCE、SL12_BATCH 环境变量不再决定写入位置。

保存前按分件核对档数、面数及屏幕尺寸。仅当整组就绪时请求批量保存。UE 跨包写盘可能中断，只有宿主 Saved/LodRestore 下对应票号的 saved.json 表示该组候选完整写出。不得自动重跑或整目录覆盖正式工程。本次只做离线复建、依赖复取及回执核对，没有运行 UE 导入、游戏或联机测试。

## 归档

[各分支恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/工作台与探照灯/LodRestore-20270102-01a2cd38/)保存原件和新工具。Baseline 是改前源及历史回执，Approved 是现役程序、配方和所需公共输入，Documentation 是本轮说明。按 verified.json、manifest.json 和 sources.zip 核对后提取至新工作区。候选文件按[路径映射](F:/FPSGAMEData/ArtProduction/StorageLayout/LodRestore-20270102-01a2cd38/Common/ApprovedMapping.json)复位。以[分支回执](F:/FPSGAMEData/ArtProduction/StorageLayout/LodRestore-20270102-01a2cd38/)记录的认可输入和正式复取结果为准。手工删除只涉及对应的 Trash 批次。
