# 第七轮制作源母版与恢复

批次 `Consolidation-20261230-1026`。本轮按功能保留五个制作入口。旧场景沿用原文件名，外链图片按各实盘 SourceAssets 下的 `ProductionMasters_20261228/Textures` 目录取用。图片内容共用，贴图槽、色彩空间、结构、动画与左右手变体独立保留。

| 集合与索引 | 实盘 | 更新场景 | 图像引用 | 取用边界 |
|---|---|---:|---:|---|
| [沙鹰](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/DesertEagleCollection_20261230.json) | F | 27 | 265 | DE-50X V2.2、空仓拇指 R12、普通检视右食指 R13、Ferro F 版与赤脊、重锤、金弹、战术冲刺和最新后置瞄具分开。 |
| [夜鹰与双持适配](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/NightjarCollection_20261230.json) | F | 9 | 147 | R2 模型、R4 动作、R5 右食指修正、Daemon 原始参考和 DualPistolFit 的 R1～R3 保留。区分 M1911 现役分支与历史 N9。 |
| [725 秋林飞雉](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/AutumnPheasantCollection_20261230.json) | F | 11 | 337 | R6 枪身、Motion_R4、Game_R1 与 Game_R2、折开联动、短管、木握把与竞赛托、前握把和图标按各自角色使用。 |
| [双持手枪](../../../SourceAssets/ProductionMasters_20261228/Editions/DualPistolCollection_20261230.json) | D | 28 | 714 | 分枪型与手别保存姿态、奔跑、甩仓、握把外形及近战恢复。旧分支仍是部分动作的供体。 |
| [皮手套与服装细节](../../../SourceAssets/ProductionMasters_20261228/Editions/GlovesCollection_20261230.json) | D | 46 | 233 | 黑皮手套袖口 V2、表面 V3、缝线磨损 V4，半指、钢制、战术和蓝色法师手套保留各自版型、装备图标与按枪适配。 |

## 正式版本和保留项

- 沙鹰与夜鹰的[右食指修正](../../IndexFit_20261217/README.md)分开。沙鹰 R13 沿用 R12 的整套动作、镜头与音轨，时间轴为 180 Hz。夜鹰 R5 沿用 R4 的 60 Hz 动作，保留普通和空仓检视修正。作者工具会读取 `T_R10_IndexDetail.png` 的内嵌记录，所以这处细节图保留内嵌。声音数据块未抽离。
- [Ferro 霰弹手炮](../../../Docs/Publication/DesertEagleFerroCloseout_20261228/README.md) 一直保留 Game_R6/F/FBX_Published 的单持和双持输入。[后置瞄具导入回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleRearOptic_20261230/ue5_import_receipt.json)覆盖原厂、金弹和 Ferro。以 12 月 30 日更新后的正式包为准，不用旧发布清单中的同名散列回填。R12 适配 109 通道的[单持战术冲刺](../../DE50Tactical_20261228/README.md)保留独立动作和空仓时序。
- 夜鹰的模型及动作由 [Game R3](../../PistolFamily_20261217/README.md) 的 M1911 继续使用。[死眼赏金与专属握把](../../../Docs/Publication/M1911DeadeyeBountyCloseout_20261228/README.md)、[裂栓协议与金弹后续调整](../../../Docs/Publication/M1911SplitBoltAndWeaponsCloseout_20261228/README.md) 独立保留。不要将旧 N9 作为单独新武器重新接入。
- [725 发布记录](../../../Docs/Publication/AutumnPheasantCloseout_20261229/README.md)中的 15 份跨平台 QR 接座保留原件。共用 Core 与各枪的专用连接件不能互换。没有修改 AKM 或 A762 的输入，也没有改动 AKM 和 725 共同读取的沙鹰 V9_Retarget_Base_A。
- [双持手枪作者入口](../../../SourceAssets/PistolDualWield20260914/README.md)保留 NaturalAimV3、SprintSmoothV5、DW715 的 RevolverReloadFlickV6 以及[转枪恢复 V5](../../../SourceAssets/DualPistolQuickCombat20260920/SpinRecoveryV5/README.md)。M1911 与 DW715、左右手和不同握把间不共用几何或时钟。
- 手部版本以 [V10、T11 与 R12 交接](../../../Docs/Publication/ArmsV10_T11_R12_20261228/README.md)及后续正式修正为准。保留角色、武器、袖口、手套与关节形变表的组合关系。AKM 和 A762 专用手套不切换。

## 取用

从 FPSGAME 工程根运行，输出目录须全新。F 盘的三个索引需要指定源根。D 盘双持和手套使用默认源根。集合整套取出时不传 `--group`。

```powershell
$tools = 'Tools/AssetHygiene/SourceConsolidation'
python -B "$tools/checkout.py" DesertEagleCollection_20261230 Work/DE-New --source-root F:/FPSGAMEData/ArtProduction/SourceAssets
python -B "$tools/checkout.py" GlovesCollection_20261230 Work/Gloves-New
python -B "$tools/restore_collection.py" GlovesCollection_20261230 --root Work/Gloves-New/SourceAssets --out Work/Gloves-Packed
```

checkout 取出本轮转换的场景和所需输入，保持相对目录。动作工程使用原先登记的 M4Infima 共用库。另存修订时先拷贝工作副本，为变化的图片另取新路径并重新绑定。不要将散列图片改为可写后原位编辑。

restore_collection 可重建改前的完整内嵌数据流，包括当时的图像路径。原 Files.json 和发布记录保留当时的散列，当前制作源散列以本页索引为准。需要相同压缩字节时，从原件包按 manifest.json 单项提取。

## 备份与重建依据

- [Y 盘批次](Y:/备份/FPSGAME_Consolidation-20261230_1026/) 的 Deagle、Nightjar、Pheasant、Dual、Gloves 各有 Originals.zip 与 Master.zip。原始包保留完整目录映射；新包收录外链场景、共享图片、配方与配套资料。AKM 相关分支未纳入可发布集合。
- DeagleOptic 为后置瞄具导入资料快照，ProtectedRevisions 为本轮抽取前的重点正式包与手部数据，DualDonors 为上游动作供体，各组 Inputs 为相关工具与修正。备份不等同于新的游戏发布。不要从旧安装器整批回填当前工程。
- [本批回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261230-1026/) 按组记录原始身份、图像索引、独立打开、完整还原、本地取用与清退。未运行 UE 或游戏验收。

## 本批回执

[完成记录](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261230-1026/completed.json)记录 121 份已转换场景的结果。1,696 处图像引用使用 248 份实盘原图。每份工程均在独立目录内用 Blender 后台打开，重新嵌入图片并比对完整解压数据流。切换后从本机索引再次取出并核对 514 个文件。保护清单中的 480 个不同路径在切换前后内容一致。

| 工作组 | 变更场景原占用 GiB | 场景及新增共用文件 GiB | 减少 GiB |
|---|---:|---:|---:|
| 沙鹰 | 7.157 | 3.517 | 3.640 |
| 夜鹰 | 2.772 | 0.870 | 1.902 |
| 725 | 3.022 | 1.069 | 1.952 |
| 双持 | 7.434 | 5.435 | 1.999 |
| 手套 | 3.940 | 2.471 | 1.470 |

本批按处理顺序计入新增图像的物理分配，跨组共用只计一次。结果未计入工作副本的清退量，Y 盘的备份单列。原 25 份不需转换或因共用边界保留的工程完整保留。

另一个任务的后置瞄具 D3D12 采集在 10:53 生成了资产回执。当时列出的 12 张图在 10:58:59 核对时未在指定目录找到，v3 日志有渲染目标已释放的警告。以该任务后续实际落盘的画面为准，本批不据此宣称视觉验收通过。
