# 第十三轮 · 六组历史版本退役与依赖迁移

2026-12-31 · `Retirement-20261231-1701` · [原候选表](../../../Docs/Production/VersionRetirement-20261231.md) · [逐组回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Retirement-20261231-1701/completed.json) · [Y 盘六组恢复目录](Y:/备份/FPSGAME_Retirement_20261231_1701/)

本批只接手 A-01 至 A-06。清单内原件 312 份共 887.79 MiB。另有仅对应四份旧场景的 4 份还原配方，以及 4 份被新索引取代的历史索引随原版归档。临时工作、同卷隔离和 Y 盘体积不计作净释放。索引和工具、核对记录占用均已扣除。

| 组与现行输入入口 | 原件数 | 原件 MiB | 独立生产及保护边界 |
|---|---:|---:|---|
| [A-01 沙鹰](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/SourceRetirement13/Eagle.json) | 3 | 333.16 | 仅退役 ViewStudy R1–R3 三份试摆场景。保留 R4、V2.2、Thumb R12 和 Index R13。从这四份已保存的可编辑源重导 FBX 网格和动作通道，保留 R13 时间表。Ferro、传说枪身与 12 月 30 日后置瞄具均作为独立基线保护。 |
| [A-02 201 旧金属弹链](../../../SourceAssets/ProductionMasters_20261228/SourceRetirement13/LMG.json) | 20 | 201.90 | 按 `retired_restore.json` 确认原厂及四握把各 4 个已撤回的 ArmHinge55 v1 包。以 ArmHinge55b 的 140 个有效输入重新解算左臂，201 共 80 条、PKM 共 60 条，全部解压轨道与留存数据一致。Magazine24 与后续 MW19 R5 正式分支受保护，未重新导入或重做 R5。 |
| [A-03 近战图标](../../../SourceAssets/ProductionMasters_20261228/SourceRetirement13/Icons.json) | 260 | 131.79 | 移除改色前的 130 对 PNG 和旧包。78 个图像母版生成 130 张现役图，逐像素与正式图核对。其中 118 张来自统一加框版，11 张来自 RuneSymbolIcons，1 张来自 HighlandRidgeIcon。保留灰阶场景和当前 UI 包。 |
| [A-04 学徒法杖](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/SourceRetirement13/Staff.json) | 2 | 103.78 | 仅退役 QuartzTransparencyRestoreV29/Before 两份改前快照。保留当前树皮 V21、挥击 V28、12 月 4 日升级与 12 月 6 日冠部 V8。四份工程在脱离快照后重导网格和动作通道。 |
| [A-05 战锤](../../../SourceAssets/ProductionMasters_20261228/SourceRetirement13/Hammer.json) | 26 | 94.76 | 仅退役 Backup 内的 25 份改前文件及其清单。V7 原始供体原位保留。按现役 V8 原生轨道与绑定数据烘焙 157 帧，比较 0、18、28、34、96、156 帧的骨骼矩阵，最大分量差约 0.000014。保留镜头与接触标定。 |
| [A-06 M4 弹鼓](../../../SourceAssets/ProductionMasters_20261228/SourceRetirement13/M4.json) | 1 | 22.39 | 仅退役原先明确拒绝的 M4_DrumGrip_Editable.blend。12 月 30 日认可的六条 M4A1 换弹以 FinalSource 为准，核对正式包散列；重新构造逐骨骼变换通道和导入用 NPZ，逐数组一致。涵盖常规、扩容、弹鼓及各自空仓，保留其他枪与历史独立分支。 |

## 使用当前入口

从 D 盘工程根运行[独立导出工具](Round13/export_current.py)，使用全新的 Work 子目录。首参数可选 `Eagle`、`LMG`、`Icons`、`Staff`、`Hammer`、`M4`。每组只读取本表入口列明的现行文件。若后续修订使散列变化，先登记新的认可状态，不可强行复用此批清单。

```powershell
python -B Tools/AssetHygiene/SourceConsolidation/Round13/export_current.py M4 Work/M4-Current-Export
```

- 只向指定新目录导出。图标生成 RGBA 图，M4 生成原生 NPZ 与骨骼通道，201/PKM 在 `RigAuthor/Tracks` 下解算轨道。Blender 组生成网格 FBX 和独立动作通道文件，纹理和可编辑绑定仍由配套母版提供。工程导出需要当前 Python、NumPy、SciPy、Pillow 或 Blender 5.1 等对应工具。
- 历史试摆、已拒绝动画的预览和旧回退脚本仅供历史版本回放。M4 旧 `export_preview.py`、Revision2 旧形变对照等若要复现首版，必须在隔离恢复目录配合当时文件运行。不要再由这些脚本向当前目录生成旧版。旧文档内 `Before`、`Backup` 等历史路径保留溯源含义。
- 沙鹰现用导出从已定稿的可编辑源开始，不要求旧 Work 缓存或 R1–R3 试摆。此前单列的跨枪 V9 原始 `bind.npz` 制作链涉及其他枪的早期求解器，仍需独立追溯，不能把本批导出结果推广到这些历史工具。战锤按保存的 V8 原生输入重烘焙，不使用缺少 Review 中间文件的旧拍摄分析入口。

## 验证及回退

1. 六组各有 `Originals.zip`（所在制作目录）、`Inputs.zip`（外部依赖、正式包、工具及改前索引）、`Master.zip`（独立制作输入和生成记录）。18 个包均已回读，含 3,227 份原始文件、3,347 份配套和 386 份独立母版成员，分组计数含重复保护。法杖配套中的两个附加流另计。根据各自 manifest 按成员名提取到新目录，核对散列、相对位置、附加流与原文件身份。旧配方与对应旧索引从 Inputs 找回，不覆盖后续修订。
2. 先将清单声明的输入按散列放入空目录；检查 Blender 外链是否限于目录内，禁用用户脚本自动执行；生产脚本记录 Python 文件访问，阻止从工作区以外的 D、F、Y 和网络路径取源。通过后单独封存新母版，再同卷按清单隔离原件，更新四个集合索引。从正式入口再取到全新目录重建并比较。FBX 比较几何、绑定、动作与图像信息，排除时间戳等非确定字段。未重编 UE、运行 PIE、烘焙游戏包或验证实机画面。
3. 每组的 `Builds` 保留输入、生成结果、诊断与重建日志，`protected.json` 记录正式库和生产输入基线，`quarantine.json` 按 approved、recipe、index 区分本次隔离内容，`retired.json` 和 `scratch-released.json` 分别登记人工清退及本轮临时文件。退役操作入口带历史批次，不作为日常生成命令。
