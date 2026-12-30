# 第四轮制作源母版与恢复

版本 `Consolidation-20261229-1939`。五个功能各有一份索引，目录名和场景入口沿用原工程。编辑分支保留不同几何、布置、动作和贴图绑定。复用同一图像时按内容散列指向 [Textures](../../../SourceAssets/ProductionMasters_20261228/Textures/)，每个场景各自保存色彩空间、材质槽和使用方式。

| 功能与标准索引 | 修改工程 | 已抽出的图像引用 | 保留的差异与后续修订 |
|---|---:|---:|---|
| [地牢车间和工作台](../../../SourceAssets/ProductionMasters_20261228/Editions/BenchCollection_20261229.json) | 25 | 3,872 | 房间用 DungeonWorkbenchKit 的装配场景，建造件用 WorkbenchBuildable，枪械台以 [批准版 V2](../../../SourceAssets/GunWorkbenchApproved20261006/README.md) 主场景为准。BenchPolish、旧桌面、台灯、小件和打包用组件继续保留。两份供应商源工程不改。 |
| [战锤、锤座和工具图](../../../SourceAssets/ProductionMasters_20261228/Editions/HammerCollection_20261229.json) | 85 | 621 | 钢制和符文战锤各有 ModulesV1，保留互斥锤头、StormDrive、AncientSeal、锥形座、握点与挥击时序。保留 [符文战锤修订](../../../SourceAssets/RuneboundWarhammer20261022/README.md)、第三人称和跃击 V3。QuickReference 下的 Backup 原样保留，失效的嵌套骨架引用不作为制作入口。 |
| [寒晶双手剑](../../../SourceAssets/ProductionMasters_20261228/Editions/FrostCollection_20261229.json) | 15 | 206 | 三款握把、三种剑首配重、三款护手及图标分别选用。表面修订后仍需保留 [银白符文升级](../../../SourceAssets/FrostSwordRuneGlow20260919/README.md) 的配方和运行时设置。 |
| [巫婆](../../../SourceAssets/ProductionMasters_20261228/Editions/WitchCollection_20261229.json) | 57 | 79 | [CleanRobe V06](../../../SourceAssets/WitchMeshy20260919/CLEAN-ROBE-V06.md) 保留面貌、UV 和袍体，后续 [重建与接入](../../../SourceAssets/WitchRebuilt20260921/README.md)、起身、恢复腿部、尸体贴地、手杖与音频继续独立。布料模拟代理不动。 |
| [手脑怪物](../../../SourceAssets/ProductionMasters_20261228/Editions/HandBrainCollection_20261229.json) | 14 | 207 | 保留原图、V01/V02、材质、雕塑、CombatR2/R3、死亡、嚎叫与 SigilR10，和玩家手部 V10 无关。 |

## 取用

在正式工程根使用下列命令，输出目录须全新。把 `Bench` 换成 `Hammer`、`Frost`、`Witch` 或 `HandBrain` 可取对应集合。

```powershell
$tools = 'Tools/AssetHygiene/SourceConsolidation'
$edition = 'BenchCollection_20261229'
python -B "$tools/checkout.py" $edition "Work/BenchCollection-New"
```

- 取整套时不传 `--group`。从副本的 SourceAssets 下按索引的 `sources` 选场景。新文件夹保留相对层级，包含本轮外链场景、对应恢复配方、共用图片与依赖。原有未修改的兄弟工程见 `companions`。批准版整套桌面等还需要未改场景时，直接解出下方整包。
- 新增修订时，在副本中为要修改的图像另存新文件并重新绑定。共享散列路径下的文件只读，不要在原路径覆盖图片，也不要将场景单独移到不同层级。已有安装、发布脚本和回执仍记录原来的生产路径，禁止从工作副本直接发布。
- 工作副本沿用之前核对的 M4Infima 骨架集合。AssaultRifle 在独立取用时使用已整理的 Shared 版本，Manny 和 6 张关联贴图按登记路径取用。原 M4Infima 源库及 Blender 内置的 geometry_nodes_essentials 不改。新母版场景的本地引用用相对路径，宿主软件仍需配套资源。

## 还原内嵌工程

```powershell
python -B "$tools/restore_collection.py" $edition --root "Work/BenchCollection-New/SourceAssets" --out "Work/BenchCollection-Packed"
```

[还原工具](restore_collection.py) 分块读入 Zstandard 帧，把图片、原路径、指针和图像记录按配方放回原位置。省略 `--out` 时仅校验还原流。还原版保留历史外链记录，包括当时的绝对路径。可移植编辑请用前述工作副本。若母版已被另存，历史配方会拒绝不匹配的数据。

## 备份与实测范围

- [Y 盘原件与新母版](Y:/备份/FPSGAME_Consolidation_20261229_1939/) 中，每族的 `Originals.zip` 是改前的完整制作目录，`manifest.json` 按原盘和目录列出位置与散列。`BenchInputs`、`HammerInputs`、`FrostInputs`、`WitchInputs` 及 `SharedInputs` 包含另行归档的接入修正和共用输入。需要完全相同的原始压缩文件时，从原件包按清单提取到新目录。
- 每族的 `Master.zip` 收录整套新母版、未修改的兄弟场景、制作资料及配套修正。主目录为 SourceAssets，战锤的 F 盘外置跃击资料另在 ArtProduction/SourceAssets 下。生成后逐项回读，另对 Y 盘整包回读 SHA-256。各包散列、条目数与恢复索引见 [completed.json](Y:/备份/FPSGAME_Consolidation_20261229_1939/completed.json)。
- [F 盘回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261229-1939/) 按族保存 `open.json`、`repacked.json`、`publish-plan.json`、`closed.json`。196 份修改工程已隔离打开，核对贴图可解码、场景动作、库和缺失引用。还原后的未压缩 Blender 数据流与原始工程解压后的完整数据相同。落盘后又从本地索引取出工作副本核对。其余 28 份原件不改。没有重导 UE 包或执行画面及玩法验收。
