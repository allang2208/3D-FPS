# 台账 C-06 与 C-07 的制作和恢复入口

批次 `Retirement-20261231-1902`。处置范围只包括铁鲟装轨前的两个导出和 M16A2 冲刺修订前的 23 个包。以[唯一制作源台账](../../../Docs/Production/outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)及各分项的完成回执为准。前一批 B-03、B-07 和此前完成项沿用原证据。

## 从空目录重建

在工程根使用项目的 Python 3.11、NumPy、Blender 5.1.2 与既有重建工具。第二个参数为尚不存在的 Work 子目录名。只在副本生成，不导入、重写或保存现用 UE 包。

```powershell
python -B Tools/AssetHygiene/SourceConsolidation/Round16/export_current.py C-06 RailRebuild
python -B Tools/AssetHygiene/SourceConsolidation/Round16/export_current.py C-07 SprintRebuild
```

每项的 Products 保留制作阶段输出，PublishedLayer/Output 保留后续认可修正的独立输出。不把早期阶段的成品直接重导入现役包。更新选定母版后须同步登记新版输入散列与恢复凭据。

## C-06　火长矛装轨

游戏沿用铁鲟·赤脊的身份。现有 R6 和 R19 外壳包名分别对应外露机瞄和避镜状态，不能用包名推断其修订年代。R25 枪身、转子、动能与螺旋火焰分支仍各自保留。

1. [装轨清单](../../Weapons/AKMFireLanceR25_20261223/production_rail.json) 从可编辑的 V4 母版取网格、材质和原有贴图。两种初始外壳当次生成，旧 `Backup_PreTacticalRail` 不再参与，已有导轨的 FBX 也不作为装轨输入。
2. [装轨脚本](../../Weapons/AKMFireLanceR25_20261223/add_firelance_v4_tactical_rail.py) 重新生成五槽前导轨。倒角后的 728 个三角面可能顺序不同，后续简化会按面序打破平局。两份面序表只记录三角形的顶点编号。重建时要求有向三角形集合相同，再按原序导出。用新装轨结果和认可机瞄生成 V5 的两套四级 LOD。比对顶点、拓扑、材质槽、UV、颜色及法线和切线。方向向量允许 0.000002 内的浮点差。
3. 12 月 29 日封口版本还包含扳机护圈和四个挂点。以当前发布几何和真实挂点保留该修正，独立输出封口网格和挂点。机瞄制作脚本只使用火长矛部分，不覆盖同文件内的 M16 晨曦裁决。

## C-07　M16A2 冲刺

1. [冲刺清单](../../../SourceAssets/M16SprintDoorWrist20261002/Sprint/production_sprint.json) 取 6 套 M4 左臂供体和 6 套 M16 动作源。保留 M16 右臂、机匣和机械轨道。基础、弹鼓、斜握、垂直、侧倾、棱镜分别生成进入、循环和退出，共 18 条。对照 120 Hz 的 FBX 全通道和 5 个握把配置中的 15 对映射。门、手腕和其他武器的原输入仍独立。
2. 10 月 2 日的安装回执只代表当时的 18 个动画包与 5 个握把配置。原回执不改写。安装脚本原来按固定目录写首次快照，后续运行按独立批次留在 F 盘。不要将早期导入脚本当作现役全枪发布入口。
3. 现役 MW19 按原厂 OT、晨曦裁决 DV、星陨仪轨 AO 的六种握法区分普通和战术冲刺。保留 PRX-7H 后续烘焙，避免用旧棱镜轨道覆盖。输出的五份配置片段只描述冲刺，不能用作完整握把配置的替换文件。
4. 对比表明，直接用后来保存的动画重新调用 BakeClip 会在 15 项上产生不同的数据，共 7,043 个关键帧。已发布的五个配置文件和历史发布散列相符，以其 380 条骨骼轨道、5,813 个关键帧为准。重建入口使用已提取的认可曲线，另用 UE 临时对象核对。历史安装器仅用于相应时期的制作，不能用于还原现役握把配置。

## 转存和回退

| 范围 | F 盘独立转存目录 | 证据 |
|---|---|---|
| C-06 | [AKM 铁鲟装轨](F:/FPSGAMEData/RetiredSources/待转存NAS/武器/自动步枪/C-06_AKM铁鲟装轨/Retirement-20261231-1902/) | [分项完成记录](F:/FPSGAMEData/ArtProduction/StorageLayout/Retirement-20261231-1902/C-06/completed.json) |
| C-07 | [M16A2 冲刺](F:/FPSGAMEData/RetiredSources/待转存NAS/武器/自动步枪/C-07_M16A2冲刺/Retirement-20261231-1902/) | [分项完成记录](F:/FPSGAMEData/ArtProduction/StorageLayout/Retirement-20261231-1902/C-07/completed.json) |

用户手动转存每个完整目录。Originals、Inputs、Master 分别保存原件、后续查明的共享输入、现行独立母版及工具。恢复时使用同目录的 verified 和 manifest，核对整包和每一项。FData 对应 F 盘 FPSGAMEData，其他工作路径相对 FPSGAME 根。附加流按原件清单的 stream 单独恢复。先解至新的隔离目录，核对分支后再按项使用，不能整包覆盖正式目录。备份区不参与正常重建。
