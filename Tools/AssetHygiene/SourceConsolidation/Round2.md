# 第二轮制作源整合

本轮位置以 `FPSGAME.uproject` 所在目录为根。可编辑源继续从原路径读取。跨目录复用的图像、独立重建配方和当前版本索引放在 [ProductionMasters_20261228](../../../SourceAssets/ProductionMasters_20261228/)。任何一次完整备份都需一并收录该目录和公共骨架。

[本轮回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261229-0013/) · [Y 盘整合前原件](Y:/备份/FPSGAME_Consolidation_20261229-0013/) · [命令与历史恢复](README.md)

## 制作入口

同名动作可能来自不同手型、握把高度、枪型或取样频率。每份 `Editions/*.json` 的 `sources` 和 `inputs` 分别登记本轮收录的可编辑场景与 JSON 数据，`groups` 保留原分组。按整套索引或单个分支取用。未收录和 `held` 中的文件继续走原制作入口，禁止据此推断文件可清除。

| 项目索引 | 依赖边界 |
|---|---|
| [VerticalForegrip20260911](../../../SourceAssets/ProductionMasters_20261228/Editions/VerticalForegrip20260911.json) | 五套 M4 垂直握把制作分支。保留 Integration、Compact75、TightGrip、WristNatural、LeftSupport 与下游测量路径。 |
| [VREGripExtensions20260912](../../../SourceAssets/ProductionMasters_20261228/Editions/VREGripExtensions20260912.json) | M4 与 AKM 各两种握把。保留 Final、Static 及 VRE 输入，M4 Prism 仍需 VerticalGripErgonomic，其他分支需 CantedGripMigration。 |
| [VerticalGripFront20260911](../../../SourceAssets/ProductionMasters_20261228/Editions/VerticalGripFront20260911.json) | 前移版 M4 和 AKM 双握把。MannyGraspDonor 仍用其脚本；保留既有 delivery_manifest 和 opposed 版本，当前散列见本索引。 |
| [AngledForegrip20260910](../../../SourceAssets/ProductionMasters_20261228/Editions/AngledForegrip20260910.json) | M4 倾角握把。GameIntegration、Compact75、WristNatural 分开，保留握点坐标。 |
| [CantedForegrip20260911](../../../SourceAssets/ProductionMasters_20261228/Editions/CantedForegrip20260911.json) | 早期斜握把的 FirmGrip、Integration 与 ThumbClose。独立于已整合的 CantedGripMigration，保留支撑手输入。 |
| [MannyGraspDonor20260912](../../../SourceAssets/ProductionMasters_20261228/Editions/MannyGraspDonor20260912.json) | Manny 握姿参考。原始 Donor、两级开合基准和两套武器动作各自保留。 |
| [VerticalGripErgonomic20260911](../../../SourceAssets/ProductionMasters_20261228/Editions/VerticalGripErgonomic20260911.json) | M4 棱镜和垂直握把的人体工学分支，保留 VRE 仍读取的 prism。 |
| [VerticalGripRaised20260911](../../../SourceAssets/ProductionMasters_20261228/Editions/VerticalGripRaised20260911.json) | 抬高分支，垂直和棱镜的动作与高度保持独立。 |
| [VerticalGripClass20260911](../../../SourceAssets/ProductionMasters_20261228/Editions/VerticalGripClass20260911.json) | 分类分支，保留两套动作及各自贴合基准。 |
| [HighlandClaymoreMeshy20260922](../../../SourceAssets/ProductionMasters_20261228/Editions/HighlandClaymoreMeshy20260922.json) | 高地双手剑按剑刃、接合、护手、剑首保留各稿。合法原件、选定造型和现役导出保持原路径。 |
| [MeleeAttachmentIconsGray20260927](../../../SourceAssets/ProductionMasters_20261228/Editions/MeleeAttachmentIconsGray20260927.json) | 近战改造图标。保留灰白配色、构图、相机和源模型；不改 130 张已交付图标。 |
| [ThunderGodHammer20261028](../../../SourceAssets/ProductionMasters_20261228/Editions/ThunderGodHammer20261028.json) | 雷神锤按部件保留静电、贯雷、积雷、投掷和召回。跳过宿主联接，保留历史交付与原版材质。两份历史动作输入保持原件字节，使用下方专用参数提取。 |
| [KaitlinPlayer20261023](../../../SourceAssets/ProductionMasters_20261228/Editions/KaitlinPlayer20261023.json) | Kaitlin 原生几何、FitInputs、背包、WorldGarments 维持独立输入，按需取单个文件。 |
| [BlueMageRobe20261018](../../../SourceAssets/ProductionMasters_20261228/Editions/BlueMageRobe20261018.json) | 蓝法师长袍按骨架与下摆、腿部、转身、腕部修复分开。保留原生袖子和模拟依赖。 |
| [BareHandAudit20261016](../../../SourceAssets/ProductionMasters_20261228/Editions/BareHandAudit20261016.json) | 裸手的 Snapshots、Final 和 M870 分支独立，供后续手掌修补、裸肤迭代继续取用。 |
| [RangerLeatherPants20261021](../../../SourceAssets/ProductionMasters_20261228/Editions/RangerLeatherPants20261021.json) | 游侠皮裤的精裁、基础版、衣裤套装分开。只压缩大型 JSON，保留各自独有贴图与工程。 |
| [WorkwearSet20261024](../../../SourceAssets/ProductionMasters_20261228/Editions/WorkwearSet20261024.json) | 工作服区分夹克、帽子和不同角色，保留各自的贴合、图标和源数据。 |

## 计时、导出与恢复

- 制作握把时，先在索引中锁定动作的相对路径与分支。M4 和 AKM 分别沿用各自的工程帧率与记录的采样率。动作文件旁的 `step` 给出 FBX 烘焙间隔。`reference` 是原 FBX 的 SHA-256，不直接拿它和新导出的容器字节比较。导出对照覆盖对象、连接关系、时间、曲线值和设置。
- 垂直前移握把原动作存在两轮交付。按相对路径合并 `delivery_manifest.json` 与 `opposed_delivery_manifest.json` 后，整合前 76 份记录全部对应原件。旧清单保留历史含义，新的工作源散列以本轮索引为准。VRE 与 Manny 的当前交付清单随同已验证的工作文件更新。
- 蓝法师长袍和工作服的 `native_cloth` 条目只导出可穿戴网格和变形骨架，保留原来的面平滑设置，模拟代理、烘焙表面及其他编辑对象仍在工程内。工程的完整还原以原始数据流 SHA-256 校验，覆盖模型、动作、图标相机和材质。未重导的正式文件继续使用原件。
- 雷神锤的召回和投掷旧输入多嵌套了一层。用 `--preserved` 取出时，工具仅在新工作目录内按原场景需要的深度放置两份骨架库和配套贴图。直接打开原历史文件仍沿用它当时的相对路径。
- JSON 采用 NTFS 透明压缩。脚本仍可用原文件名直接读取。命令行取用时，需要带 `--inputs` 并显式选文件或分组，避免把几 GiB 的衣服适配数据无意间带进小任务。单独取用 JSON 不会触发 Blender 或 UE。
- 查看证据用本轮 `Evidence/<项目>`。项目原档案在 Y 盘 `<项目>/SourceAssets.zip` 和 `manifest.json`。备份中的原文件可通过 `recover_one.py` 单独取回，不直接覆盖现场。共享库与本轮工具另存于 Y 盘 `SharedLibrary/Shared.zip`。早期归档仍保留自己的工具与共享库版本。

### 示例

在工程根使用 Python 3.11+ 和 Blender 5.1。为每次重建选择一个不存在的 Work 目录。以下示例只写入工作副本。

```powershell
$tool = "Tools/AssetHygiene/SourceConsolidation"
$task = "Work/GripWork_" + (Get-Date -Format "yyyyMMdd_HHmmss")
$name = "VerticalForegrip20260911"
python -B "$tool/checkout.py" $name "$task/Input" --group TightGrip
$index = "$task/Input/SourceAssets/ProductionMasters_20261228/Editions/$name.json"
& "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup --disable-autoexec -t 1 --python-exit-code 1 --python "$tool/build_sources.py" -- --index $index --out "$task/Output"
python -B "$tool/checkout.py" KaitlinPlayer20261023 "$task/Character" --inputs --group NativeGeometry
python -B "$tool/checkout.py" ThunderGodHammer20261028 "$task/References" --preserved
```

共享贴图按内容散列命名。修改单项时先在工作副本中另存并重新绑定。发布变更需要更新对应的版本索引和恢复配方，不应把旧的配方套到已经修改过的场景。
