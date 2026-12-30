# 第五轮制作源母版与恢复

版本 `Consolidation-20261229-2005`。四个集合各保留一个标准索引。按枪型、动作、配件和修订选取对应场景。正式 UE 包、枪械参数和动画运行时入口不变。

| 集合 | 更新工程 | 共用图像引用 | 制作源减少 GiB | 当前取用与修订边界 |
|---|---:|---:|---:|---|
| [M4](../../../SourceAssets/ProductionMasters_20261228/Editions/M4Collection_20261229.json) | 57 | 1,504 | 3.709 | 快速近战沿用 [N 版和运行时收势](../../../Docs/Weapons/quick-melee-publication-20260919.md)，参考版和 K 版是上游。大弹鼓保留第七版手型和[第八版空仓时序](../../../SourceAssets/M4DrumGrip20260910/Revision8/README.md)。基础、全息、扩容格纹、冲刺和各握把分别保留。 |
| [M16](../../../SourceAssets/ProductionMasters_20261228/Editions/M16Collection_20261229.json) | 70 | 831 | 3.654 | [制作顺序](../../../Docs/Weapons/m16-publication-20260920.md) 从迁移、Manny 基础和通用配件，到 Refinement、M4Insert、RemovalMelee。[插匣精修](../../../SourceAssets/M4M16ReloadGripFix20260925/README.md) 的 m16_cache 保存五种握把的普通与空仓作者输出。保留后续冲刺及开门手腕、提把瞄具座、枪托接口与材质修正。 |
| [Stocks](../../../SourceAssets/ProductionMasters_20261228/Editions/StocksCollection_20261229.json) | 24 | 147 | 0.904 | 骨架、QR 高性能、战术伸缩和[镂空轻型枪托](../../../SourceAssets/CoreStock20260914/README.md) 保留独立 ID、轮廓和安装接口。骨架枪托沿用 ReferenceStock5080 的 DetailRefine。镂空轻型沿用 CoreStock/Meshy0914005605，不用旧候选覆盖。 |
| [Grips](../../../SourceAssets/ProductionMasters_20261228/Editions/GripsCollection_20261229.json) | 36 | 755 | 2.220 | 棱镜保留 Polish 外形、[水平包握](../../../SourceAssets/PrismGripContact20260911/README.md) 和九个动作。共振的 [Meshy 接入](../../../SourceAssets/ResonanceGrip20260913/MeshyIntegration/README.md) 仍使用上游 Repaired91871、Integration 材质分区。幻影保留后续 SeamFit 各枪贴合，不改现役跨枪接口。 |

## 哪些文件保持原状

- AKM 独立分支及发现有 AKM 内容的混合场景未更新。M4WrapGrip 的 M4_Hand_MAT_Editable 是 AKM 旧配件的直接输入，M4Replacement 的 SK_M4_Candidate_Source 带 AKM 物件，均保留原件。也保留通用适配底模、原始骨架、涉及 AKM 材质的 QBZ191 场景和原有硬链接。两个旧 ImportHost/Content 联接只登记目标，未进入制作源备份或清退范围。
- [三份枪托装配审阅场景](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261229-2005/Stocks/original-check.json) 在第五轮整合时复现了同一项库覆盖层级错误。该轮按原样保留，未计入 187 份工程。原始版次的 held 字段及回执保留历史状态。2026-12-30 已单独修复，现用版本见下方记录。
- M4_ExtMag_Remodel_Editable 旧路径中缺少四份 TGA。按 Manny 材质角色从已登记的 Infima 原图恢复 T_Manny_01_D、01_N、02_D、02_N 的引用。原图散列符合项目共用库，隔离副本能读取。旧缺失文件的内容无法再作字节比较。回放历史数据流会还原历史路径。
- 新增图像通过 SHA-256 复用，图像名、色彩空间、材质槽与场景绑定独立。169 份不同图像中有 23 份在原库已存在。不要给共享原图取消只读或覆盖内容，需要改图时另存并重新绑定。

## 取用和恢复

从工程根调用现有工具。按需将 M4 换为 M16、Stocks 或 Grips。输出路径须全新。整套取出不传 `--group`。

```powershell
$tools = 'Tools/AssetHygiene/SourceConsolidation'
$edition = 'M4Collection_20261229'
python -B "$tools/checkout.py" $edition 'Work/M4-Editable'
python -B "$tools/restore_collection.py" $edition --root 'Work/M4-Editable/SourceAssets' --out 'Work/M4-Packed'
```

第一步不依赖 NAS，取出本次更新的可编辑场景、共享贴图、配方和必要的库。不要单独移动某个场景破坏相对路径。第二步可选，用于重建改前的未压缩内嵌数据流。独立工作副本使用已登记的 Shared/M4Infima 修正骨架，原始发布者骨架保留在原地及改前备份。新包中发生同路径冲突的原始供应商版本放在 ProviderOriginal。

- [Y 盘备份与母版](Y:/备份/FPSGAME_Consolidation_20261229_2005/) 各集合下的 Master.zip 为工作副本及配套材料，排除明确的 AKM 分支和正式资产。未被收录的旧路径仍以原项目为准。整包散列见 [completed.json](Y:/备份/FPSGAME_Consolidation_20261229_2005/completed.json)。
- 原始压缩文件从 Originals.zip 按 manifest.json 的 member 单项恢复，核对散列后再决定使用。各族 Inputs、SharedInputs、M4Corrections、M16Corrections、M16Linked 分别备份相关输入、外链原图和后续修正。附加数据流、硬链接身份和跨盘联接位置见原件清单。旧安装脚本只用于查阅来源，不要在副本运行发布或覆盖活动工程。
- [分组回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261229-2005/) 保存改前身份、独立打开、还原、实际替换、保护文件与空间核对。187 份更新工程均通过独立打开和原始数据流比对。从本地母版另取出的 668 份文件也已核对。未重导 UE 包或重新验收游戏、动画表现和联机。


## M4 枪托装配审阅修复（2026-12-30）

三份工程的[现用清单](../../../SourceAssets/ProductionMasters_20261228/StockReviews_20261230.json)另列各自的相对路径、修复前后散列、依赖和核对项。取用时按 `scenes[].dependencies` 从制作源根复制依赖，并按 `shared` 的散列核对。原版次的 checkout 不包含这三份另行修复的场景。

[M4 初版](../../../SourceAssets/SkeletonStock20260912/m4_assembly_review.blend)、[5080 版](../../../SourceAssets/ReferenceStock5080_20260912/m4_assembly_review.blend)、[精修版](../../../SourceAssets/ReferenceStock5080_20260912/DetailRefine/m4/Assembly_Review.blend) 分别沿用各自的枪托网格、材质、灯光、相机和安装矩阵。正式枪托制作仍从 DetailRefine 进入。

- 以 [M4 装配参考](../../../SourceAssets/SkeletonStock20260912/m4_fit_reference.blend) 恢复缺少的两组覆盖根。场景外的 `Review_Rig_Roots` 集合启用保留标记，持有 `RIG_UE5_Manny` 和 `RIG_AssaultRifle`。重做时保留该父集合及根引用，维持审阅场景仅包含 12 个对象。原始出图脚本还包含 AKM 分支，不宜用于覆盖这三份修复版。
- 步枪链接现有 `ProductionMasters_20261228/Shared` 修正版，人物沿用 Manny 原库。供应商旧绝对路径无法读取的步枪漫反射贴图与项目分发原图按内容核对。其余图像沿用同内容的相对路径。两套公共库及游戏资产均未写入。
- [替换前逐项记录](F:/FPSGAMEData/ArtProduction/StorageLayout/M4StockReview_20261230_1111/approved.json)含制作源相对路径、依赖散列、材质贴图和另存回读结果。取用时将选定工程和对应 cold_open.dependencies 下的文件按 SourceAssets 相对层级传递。三份均通过独立打开、另存再开和[原位回读](F:/FPSGAMEData/ArtProduction/StorageLayout/M4StockReview_20261230_1111/published.json)。检查涵盖骨骼、姿态、动作曲线、绑定、材质、贴图、网格和安装坐标，未渲染或启动 UE。
- 恢复旧版时从 [D 盘旧件](../../../trash/M4StockReview_20261230_1111/SourceAssets/) 按同名相对位置取出，或从第五轮 Stocks/Originals.zip 按 approved.json 的 restore_member 提取，先比对 old_sha256。旧版保留原始层级故障。
