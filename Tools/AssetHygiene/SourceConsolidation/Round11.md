# 第十一轮制作源收束 · A762 空仓换弹 · 2026-12-31

[制作索引](../../../Docs/Production/README.md) · [可编辑集合](../../../SourceAssets/ProductionMasters_20261228/Editions/A762EmptyReloadCollection_20261231.json) · [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1538/completed.json) · [Y 盘备份](Y:/备份/FPSGAME_Consolidation-20261231_1538/)

本批 `Consolidation-20261231-1538` 只处理 [14 份 A762 动作工程](Round11/scope.json) 内重复的图像载荷。三目录 107 份 Blender 工程中，A762Meshy 的 93 份全部保留。未合并模型、动画、FBX 或独立标定，未修改 UE 包、游戏代码或数值。

原件 5,102,403,584 字节，14 份原始文件均为未压缩 Blender 工程。将 46 处引用转换为同盘 4 张只读原图，使用 Blender 支持的 Zstandard 无损压缩。新场景、原图、配方及索引共分配 652,902,400 字节，制作源净减 4,449,501,184 字节。计入工具与回执后工作盘净减约 4.14 GiB。临时副本不计入收益。

## 动作来源和改动边界

| 制作阶段 | 取用位置 | 适用范围 |
|---|---|---|
| 上游手指修正 | [IndexClearanceV4](../../../SourceAssets/RifleMagazineGrip20260922/IndexClearanceV4/authoring.json) | 从 A762 的 standard 分支读取。主手拇指修订、AKM 的 standard 和 extended 分支、两枪各自的 FBX 和导入记录都保持独立。 |
| 左手托枪 | [A762EmptySupport20260922](../../../SourceAssets/A762EmptySupport20260922/authoring.json) | 五款握持的左侧 27 根骨骼，第 254–440 帧。保留 Support_Working、Support_Draft 和 5 份带托持动作的工程。 |
| 右手拉栓 | [A762RightCharge20260922](../../../SourceAssets/A762RightCharge20260922/authoring.json) | 继承上一阶段，右侧 27 根骨骼，第 270–402 帧。保留 Working、Draft 和 5 份后续拉栓修订。 |

两个动作阶段均为 120 fps、第 0–515 帧，基础、斜握把、垂直握把、棱镜和 45° 五种握持逐一对应。历史作者源中标准与扩容弹匣共用空仓动作。两阶段保留相同的原导入目标和各自的输入记录，不要用左手阶段覆盖后续版本。现行动作库仍从 [AKMMW19Assets.h](../../../Source/FPSGAME/Weapons/AKMMW19Assets.h) 分枪选用。此批没有导入或发布游戏包。

### AKM

- [第九轮分枪记录](Round9.md) 仍适用。A762 旧制作链 61 条引用对应 46 份供体。共用骨架的两枪分别保留 AKM 36 份和 A762 34 份正式动作与握姿包。核对 30 条 V4 映射、源工程与 FBX，以及 AKM 特有的火铳命中、落空分支。
- [混合模型及失效外链清单](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1538/A762/preserved.json) 记录 7 份同时含 11 条 AKM 和 11 条 A762 动作的工程，均保持原件。
- [弹匣接触读取工具](../../Weapons/ReloadStages20260922/read_akm_contacts.py) 按枪种和动作分别读取。只有 A762 标准基础空仓分支指向右手拉栓目录下的 `base/A_A762_reload_empty.blend`。按该工具的枪根与弹匣插槽相对矩阵计算，第 120–270 帧每隔两帧采样，以第 515 帧为基准，共 76 点。可编辑版、重新内嵌版与正式取回版的距离和角度相对原记录最大偏差均为零。

### SVD

[SVD 完整制作](../../../SourceAssets/SVDCompletion20260923/author_svd.py) 和[手部修订](../../../SourceAssets/SVDHandRepair20260923/prepare_inputs.py) 都读取 [fitted_contact.json](../../../SourceAssets/A762RightCharge20260922/fitted_contact.json) 和 [reference_poses.json](../../../SourceAssets/A762RightCharge20260922/reference_poses.json)。拉柄接触矩阵按 SVD 拉柄位置做平移补偿，手指姿态取 ASH12 记录中的 140.4 帧。与留存输入相比，矩阵最大分量误差约 2.57 × 10⁻⁸，19 项手指骨姿态一致。SVD 的 60 个动作和 4 个握姿包单独核对。

[切换前](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1538/A762/routes-before.json)及[切换后](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1538/A762/routes-after.json)记录三个武器的正式包、源引用与标定。两份记录逐字节一致。

### 未修复的历史外链

均衡后握把、手电、激光三份旧配件工程共缺少 4 条指向 AKM `textures/packed` 的图像引用，切换前已存在。[关联清单](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1538/A762/accessories.json) 记录旧路径、同名内嵌图的来源和正式 UE 包散列。没有缺失文件的原始散列，同名图仅作恢复线索。三份工程未修补、未替换，未列入独立重建通过数。

## 独立取用与恢复

从 D 盘工程根使用未存在的工作目录。按整组取出，保留两阶段的相对路径和 Manny 依赖。共享纹理需要另行修改时，在工作副本里另存并重新指定图像。依赖打包状态的历史工具使用还原版。

```powershell
$tools = 'Tools/AssetHygiene/SourceConsolidation'
python -B "$tools/checkout.py" A762EmptyReloadCollection_20261231 Work/A762-R11
python -B "$tools/restore_collection.py" A762EmptyReloadCollection_20261231 --root Work/A762-R11/SourceAssets --out Work/A762-R11-Packed
```

- 可编辑版和重建版只依赖集合内场景、共享纹理、配方、Manny 库和六张 TGA。每份先比对完整解压流散列，另在 Blender 5.1 后台禁用脚本自动执行，打开可编辑版、重建版和正式切换后再次取回的副本。比较图像、网格规模、骨骼、材质节点、动作槽、关键帧与手柄，另比对十份分支工程的手部、枪根、弹匣插槽采样。共 42 次打开，核对了 94 条动作数据记录和 100 组采样姿态。未启动 UE，未做实机或联机验收。
- Y 盘 `A762/Originals.zip` 保存三个完整目录。恢复旧压缩文件的精确字节时按成员名提取到新位置，并对照清单。上面的命令恢复原始解压数据流。`A762/Inputs.zip` 包含上游、配套脚本、供体、标定和正式基线，`A762/Master.zip` 保存独立可编辑版、配方、工具及核对记录。`Related/Inputs.zip` 另存关联配件的六个源文件。各包有单独清单与回读凭据。
- [本轮工作记录](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1538/A762/) 保留取回检查、原件清退和工作副本清退回执。[历史工具](Round11/) 的范围和批次固定，后续取用请使用上面的通用入口。
