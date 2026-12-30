# 五项制作源的统一入口

新批次入口见[清理标准工作流](../../../skills/fpsgame-storage-cleanup/SKILL.md)和[唯一源整合方法](../../../skills/fpsgame-storage-cleanup/references/unique-source.md)。下列各轮索引用于取用与恢复，历史清单不得直接用作清退名单。

另见[第二轮 17 项制作源和数据取用说明](Round2.md)，含角色适配数据、历史握姿、近战部件与图标场景。

[第三轮背包、丘陵道路与方尖碑庭院领主](Round3.md) 使用 `family_source.py` 和独立工作副本。读取旧批次时保留只读共享源。

[第四轮工作台、战锤、寒晶双手剑、巫婆与手脑](Round4.md) 提供按功能取出的外链工程和逐字节还原的内嵌工程。

[第五轮 M4、M16、通用枪托与握把](Round5.md) 记录四套制作入口和 AKM 保护边界。三份 M4 审阅工程另见[覆盖层级修复与恢复](Round5.md#m4-枪托装配审阅修复2026-12-30)。

[第六轮 QBZ191、溺亡修女、符文双手剑、高地长弓和单手战斧](Round6.md) 记录传说枪身与手势边界、F 盘独立取用方法和侧图恢复来源。

[第七轮沙鹰、夜鹰、725、双持手枪和皮手套](Round7.md) 记录传说枪身、手势、手套及 AKM 保留范围。

版本 `20261228-2254`，工程根取 `FPSGAME.uproject` 所在目录。索引在 [SourceAssets/ProductionMasters_20261228](../../../SourceAssets/ProductionMasters_20261228/)。制作人从对应 `Editions/*.json` 选动作、枪型或服装部位。它列出本次已独立重建的工作源，完整范围和保留项见[整合回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261228-2254/)。

## 制作标准

- 每个部位、骨架、枪型、弹匣和动作保留一个明确的制作入口。原路径中仍被脚本和 UE 重导使用的资料继续工作。D 盘的历史制作族与 F 盘现役 MW19 系列分开登记。修改旧动作不会自动更新现役枪械。
- `Textures/<前两位>/<SHA-256>.<格式>` 按原始字节共享，场景中的贴图名、色彩空间和材质插槽分别保留。共享贴图视为只读。单独修改时另存新贴图再绑定。不要把单份外链版工程复制到不同深度后直接使用，移动时采用下面的工作副本或独立内嵌版。
- `Recipes/<工程相对路径>.rebuild` 记录原始图像块、容器偏移和完整数据流指纹。只对应当前索引指向的具体版本，不能套用到修改过的场景。重新编辑应在新工作目录保存，登记新版本。不要用同名文件覆盖共享原图。
- 索引中的 `original` 是 Y 盘存档文件 SHA-256，`sha256` 是当前可编辑工程 SHA-256，`original_stream` 是解压前后用于比较内容的原始 Blender 数据流 SHA-256。`held` 记录未切换项。新版的独立重建无需接入 Y 盘。
- 只对已回读的普通单链接制作源做一对一更新。联接、硬链接、原 FBX、既有导入记录、运行时路径和 F 盘现役制作源不参与替换。历史发布回执保留当时版本。只有斜握把随制作源交付的 `delivery_manifest.json` 同步更新为现行字节数和散列。

## 人工判定的边界

| 制作族 | 默认制作入口 | 兼容与分支 |
|---|---|---|
| 斜握把 | `CantedGripMigration20260911/{akm,m4}/<握把>/*_Family_Editable.blend`，五族各九段。动作从同目录 `A_*.blend` 编辑 | 保留单段可见性、起止帧、采样率、Manny 和 AssaultRifle。VREGripExtensions、ExtMagContact、VerticalGripFront 仍需要部分单段。现役模型另见 [KAG45M R2](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/CantedGrip_20261220/Model_R2/) |
| AKM / A762 | `RifleMagazineGrip20260922/IndexClearanceV4` 直接按枪型、弹匣与握把选 30 段。终版拇指沿用 `AKMA762GripTwist20260925` 的第四版标定 | V1、V2、V3 不是重建 V4 终版动作的启动步骤。药水手势仍取 V3 姿势，A762 空仓托持和右手拉机柄、SVD 有各自消费路径。现役 [AKM MW19 R1](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKM_MW19_20261218/R1/) 独立 |
| 现代战术服装 | `ModernTacticalSet20261113` 中 Jason 和 Kaitlin 分开。R4 上衣和服装组合、CarrierR5、PatrolShirtR2、CoyoteGlovesR2、FieldTrousersR2、RidgeBootsR2、HelmetV2 和 ExfilReferenceR4 各保留自己的模型 | R1 的 `plan.json` 和 `Inputs` 仍供应原生袖子和骨架，R1 禁止发布的草稿不作为终版。R3 纹理、烘焙、颈部数据和 `Integration/Delivery` 仍有下游。切勿沿临时宿主 Content 联接做清理 |
| LMG201 | `LMG20120260927` 内 ArmSprint06、Skin07 的动作按名字直接选用。BeltFeed08、GripJunction44、RearGripRestore58 等按部位选用 | ReferenceRepair38 仍取 FitFinish37 局部，早期机匣被否决不等于整份工程无用。FireAudio01、供弹和 idle 导出受保护。现役 [MW19 R5](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201_MW19_GMod_20261222/R5/) 独立 |
| PKM | `PKMLowpoly20260922` 分握把、普通换弹、空仓换弹、拉机柄、冲刺和肘部。Charge34 的空仓动作不替代普通换弹 | GripLayer56、ArmHinge55、左右手阶段、UserRecording 和 Belt08 仍有跨枪依赖。现役 [MW19 R2 与后续换弹](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PKM_MW19_GMod_20261220/) 保持独立，R4 制作仍以本分支回执为准 |

## 从空目录重建

在工程根的 PowerShell 执行。使用 Python 3.11+ 和 Blender 5.1。每次选全新的 Work 子目录。示例仅生成制作文件，不启动 Unreal、不导入游戏。

```powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation'
$blender = 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'
$batch = 'Work/GripAuthoring_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$edition = 'RifleMagazineGrip20260922'
python -B "$tool/checkout.py" $edition "$batch/Input" --group IndexClearanceV4
$index = "$batch/Input/SourceAssets/ProductionMasters_20261228/Editions/$edition.json"
& $blender -b --factory-startup --disable-autoexec -t 1 --python-exit-code 1 --python "$tool/build_sources.py" -- --index $index --out "$batch/Build"
& $blender -b --factory-startup --disable-autoexec -t 1 --python-exit-code 1 --python "$tool/build_thumb.py" -- --index $index --out "$batch/Thumb" --editable
```

换到其他制作族时改 `$edition` 为表中目录名，去掉分组选项和最后一行。斜握把在 `build_sources.py` 的参数末尾加 `--families` 重建五个动作族。指定 `--open-only` 只装载。带 `step` 的条目导出动画 FBX，带 `garment` 的条目导出原生服装 FBX。其余制作场景使用以下独立重建入口。版本索引的检查范围仅覆盖已登记条目。

## 单份内嵌工程与历史恢复

需要在新目录继续制作时优先使用 `checkout.py`。历史数据流还原会同时恢复旧版本中原有的绝对路径。例如 LMG201 的 GripJunction44 曾指向 E 盘缺失的 ModelV01 法线，整合版使用与 UE 重导 MD5 相同的内嵌原图，Video26 的九张贴图另按实际内容定位。PKM 的木纹、两脚架和供弹贴图也从共享库读取。PKM Charge34 导出从第 0 帧开始，不能沿用工程停放的后止点帧作为欧拉角展开起点。骨架导出时只在独立进程内隐藏无关网格，不改场景保存状态。

Y 盘本批次的 `SharedLibrary/Shared.zip` 另存整合入口、工具、共享贴图和配方。它与每个工程目录内的整合前备份用途不同。更新本地工作源时，整套服务器备份应同时包含现行 `.blend`、索引和公共骨架依赖。

`rebuild.py` 只读取本地工作源、原始贴图和配方，直接计算完整 Blender 数据流的 SHA-256。指定 `--output` 可产生内嵌原贴图的未压缩工程。Blender 的相对骨架库仍需要同目录结构。可先用 `checkout.py` 复制共享依赖，在另一个目录中按相同层级放置重建文件。读取 Zstandard 时默认使用本机 Codex runtime 中的 `libzstd.dll`，也可通过 `FPS_ZSTD_DLL` 指定受信任的绝对路径。

```powershell
$recipe = 'SourceAssets/ProductionMasters_20261228/Recipes/CantedGripMigration20260911/akm/angled/A_AKM_angled_aim.blend.rebuild'
python -B "$tool/rebuild.py" $recipe
$archive = 'Y:/备份/FPSGAME_Consolidation_20261228-2254/CantedGripMigration20260911'
python -B "$tool/recover_one.py" $archive 'akm/angled/A_AKM_angled_aim.blend' "$batch/Recovered"
```

原文件逐字节恢复用 `recover_one.py`。每次仅将一个文件读取到新的工作目录。先核对索引、备份清单与解压后的 SHA-256，再人工处理需要回退的单项。恢复旧制作源时，配套交付清单也应与之同版。Y 盘每项的 `SourceAssets.zip` 从项目目录名开始，`manifest.json` 另记空目录、硬链接别名和原联接目标。禁止对活动项目直接整包覆盖。
