# 前十二轮版本退役清单 · 2026-12-31

> A-01 至 A-06 已在[第十三轮](../../Tools/AssetHygiene/SourceConsolidation/Round13.md)完成。B-01 握弹匣首版、V2、V3 已在[第十四轮](../../Tools/AssetHygiene/SourceConsolidation/Round14.md)迁移并清退。下表保留初次盘点证据，不重复执行已完成项。其余项目处理前仍需按现状重新判定。

**只读盘点，资产清退量为零。** 按[新工作流](../../skills/fpsgame-storage-cleanup/references/version-retirement.md)筛选了 30 组具体对象。6 组可以优先复核，11 组须先迁移，8 组尚需判版，5 组重点保护。未列出的对象维持现状。没有任何一行取得直接删除资格。

[按优先级](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/retirement-priority.csv) · [按占用排序](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/retirement-by-size.csv) · [777 项逐文件清单](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/retirement-files.csv) · [逐轮逐集合覆盖](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/coverage.csv)

## 先做什么

1. **先试点 201 旧包和近战图标备份。** 两组共 280 件，合计约 333.69 MiB。先查历史发布、回滚用途及真实消费者。前者有明确撤回记录，后者在正式目录有一一对应的 PNG 和包，但新旧内容不相同，须核对现用图标生成链。不能按位置或文件名去重。
2. **下一步做握弹匣版本迁移。** 首版、V2、V3 共 90 份，约 7.13 GiB，属同一上游链。先迁移 V4 仍读取的姿势、抓握、弹匣和索引参数，保留实际仍需的独立输入。重建必须覆盖 AKM 与 A762，复核 V4 后续拇指、空仓和复用标定。完成前不动这 90 份。
3. **执行另起批次。** 逐项目在改写前完整备份到 Y 并重开回读。执行迁移、隔离重建、另存新母版并回读、正式索引取回复核、人工逐项清退。所有收益以实际分配量扣除新增实体和凭据后报告。历史回执仅用于追溯。

## A · 优先复核

6 组共 312 件，当前合计 **887.79 MiB**。优先依据为明确撤回、专用改前快照或已被后续制作接续的试摆输出。仍须判定是否有现役读写者和独有修正。

| 编号 | 轮次 | 对象与证据 | 盘 | 件数 | 占用 MiB | 执行前要确认的事 |
|---|---:|---|---|---:|---:|---|
| A-01 | 7 | [沙鹰 ViewStudy R1–R3](../../Tools/DE50XMotion_R5_20261216/library.py) | F | 3 | 333.16 | 只选三份试摆场景。R4 被动作库读取，不能连带退役；另需核查 V9 绑定缓存的生成及恢复入口。 |
| A-02 | 1 | [201 已撤回的金属弹链换弹包](../../SourceAssets/PKMLowpoly20260922/ArmHinge55/exclude_retired.py) | D | 20 | 201.90 | 撤回时保留的 20 个旧包，原相对位置在当前正式库均不存在。先验证 Magazine24 和 MW19 R5 的现役覆盖及旧版本恢复入口。 |
| A-03 | 2 | [近战配件灰底图标导入前备份](../../SourceAssets/MeleeAttachmentIconsGray20260927/import_icons.py) | D | 260 | 131.79 | 130 组 PNG 和 UE 包新旧内容不同；正式对应路径齐全，先核实现役图标生成和重导来源，旧图及旧包一起归档。 |
| A-04 | 8 | [学徒法杖石英透明修复前两份备份](../../Tools/AssetHygiene/SourceConsolidation/Round8.md) | F | 2 | 103.78 | 仅 Before 内两份，现役 BarkRebuildV21、PrimaryWholeArmV28 及后续石英修订另有入口。先确认历史对照与恢复需求。 |
| A-05 | 4 | [战锤快速近战 V8 前备份](../../SourceAssets/WarhammerQuickReference20261107/Backup/manifest.json) | D | 26 | 94.76 | 历史清单 25 个成员及清单文件。留住当前挥击、摄像机和左腕修正，核实仍有无回退读者。 |
| A-06 | 5 | [M4 明确拒绝的首版弹鼓动作](../../SourceAssets/M4DrumGrip20260910/README.md) | D | 1 | 22.39 | 首版被明确拒绝。将历史预览、旧测试与 Revision2 对比用途分开；保留后续弹鼓和复用动作。 |

## B · 先迁移依赖

11 组共 203 件，当前占用 **11.98 GiB**。表内“筛选上限”只计算所列文件。重复体型数据按同卷独立文件的相同 SHA-256 分组，每组预留一份；其他行暂列旧文件全量。合计 11.11 GiB 是未扣新增母版、补丁、公共库、索引和消费者迁移成本的上限。实际保留分支越多，可释放量越低。

| 编号 | 轮次 | 对象与证据 | 盘 | 件数 | 占用 MiB | 筛选上限 MiB | 需要迁移或保护的依赖 |
|---|---:|---|---|---:|---:|---:|---|
| B-01 | 1 | [AKM、A762 握弹匣首版、V2、V3](../../SourceAssets/RifleMagazineGrip20260922/IndexClearanceV4/build_index_animations.py) | D | 90 | 7300.08 | 7300.08 | 先把抓握、食指标定、样本、动作来源迁至当前母版；保留 V4 和第九、十一轮的跨枪消费者。V4 作者脚本仍读取 V3。 |
| B-02 | 7 | [沙鹰标准动作 R7–R11](../../Tools/AssetHygiene/SourceConsolidation/Round7.md) | F | 5 | 1484.55 | 1484.55 | R11 在 R12 制作脚本中被读取。保留 R12、R13、传说枪身及单持双持差异，核实跨枪 V9 输入。 |
| B-03 | 9 | [AKM 回握 Baked](../../SourceAssets/AKMGripReturn20260911/preserve_polish.py) | D | 7 | 725.35 | 725.35 | Final 的 preserve_polish.py 仍读取 Baked，先改接作者脚本。保留第九轮 primary 标记的棱镜弹鼓换弹及所有 A762 供体。 |
| B-04 | 6 | [符文双手剑检视 V80、V81](../../SourceAssets/RuneSword20260913/InspectReverseV85/README.md) | D | 4 | 580.27 | 580.27 | 先核清 V82 采样链，再评估两个旧阶段。V85 拼接仍读取 V82，V23 装备动作按用户选择单独保留。 |
| B-05 | 2 | [蓝法袍重复身体及贴合数据](../../SourceAssets/ProductionMasters_20261228/Editions/BlueMageRobe20261018.json) | D | 62 | 1030.15 | 515.07 | 核对转向修订、腿部贴合、前臂衣袖等配套脚本，迁移同内容输入，保留体型与衣摆差异。 |
| B-06 | 2 | [游侠皮裤重复体型数据](../../SourceAssets/ProductionMasters_20261228/Editions/RangerLeatherPants20261021.json) | D | 10 | 755.09 | 377.54 | 按体型、长短靴、版型核对读写者与路径，先迁移索引并保留可独立修改的分支。 |
| B-07 | 5 | [M4 快速近战 K 版](../../SourceAssets/M4QuickMeleeRefine20260919N) | D | 6 | 215.16 | 215.16 | N 版脚本仍取 K 版参考。迁移标定与各握把来源后再处理，不能整批清掉六种握法。 |
| B-08 | 1 | [战术上衣 R2、R3](../../SourceAssets/ModernTacticalSet20261113/CombatShirtR4/README.md) | D | 14 | 106.89 | 106.89 | R4 明确复用 R3 土棕 PBR 和身体骨架，先抽取材质与绑定，再分男女复核。 |
| B-09 | 4 | [手脑 CombatR2](../../Tools/HandBrain/R3/author.py) | D | 1 | 44.76 | 44.76 | R3 作者会打开 R2 工程，先提取模型和动作输入，保留 R3 及触手、死亡、受击独立分支。 |
| B-10 | 10 | [宝箱蛇 V12、V15、V17](../../Tools/Monsters/ChestSerpentMimic/reveal_v18.py) | F | 3 | 26.24 | 26.24 | V12 供咬击，V15 供伪装及 V17，V18 直接打开 V17。提取独有网格、形态与动作再改接。 |
| B-11 | 12 | [魔法书 GripPhotoV2](../../SourceAssets/SpellbookEvildeer20261009/GripPhotoV3/author_grip.py) | D | 1 | 1.25 | 1.25 | V3 直接读取 V2/grip.json。只评估旧场景，先将抓握数据迁入现役入口，保留原始授权和新版包边。 |

## C · 先判版

8 组共 246 件。目录命名、版本序列或新旧包名只能提供线索。确认制作职责及后续独有修订之前，不纳入清退安排。

| 编号 | 轮次 | 对象与证据 | 盘 | 件数 | 占用 MiB | 待查项 |
|---|---:|---|---|---:|---:|---|
| C-01 | 1 | [PKM 导入前备份](../../SourceAssets/PKMLowpoly20260922) | D | 89 | 365.00 | 区分当时的骨架、弹箱、握把和修订，匹配正式包及后续修正；只转存历史快照。 |
| C-02 | 4 | [锻钢战锤重砸 V1–V3](../../Source/FPSGAME/Characters/FPSPreloadAssetRegistry.gen.h) | D | 3 | 222.86 | 当前预加载指向 HeavySlamV4。需核对旧蓄力与释放源是否仍为 V4 或其他锤头生产输入。 |
| C-03 | 6 | [单手战斧月牙刃工厂表面修订前备份](../../SourceAssets/OneHandAxe20261101/BladeVariants20261102/CrescentReferenceR4_20261104) | D | 24 | 56.72 | 涉及版本修正、图标、脚本与 UE 包，按当前真实刃型逐件核查。 |
| C-04 | 10 | [深渊鸣母 Strikes V2、V3](../../Tools/Monsters/AbyssalChoirMatriarch) | F | 2 | 47.38 | 动作脚本按版本拼接文件名，需区分左右挥击和历史输出，保留双侧 V4、翼击、音波和落地。 |
| C-05 | 8 | [合阙跳砸 V01、V02](../../SourceAssets/ProductionMasters_20261228/Editions/SlagFurnaceHeQueCollection_20261231.json) | D | 2 | 32.56 | 与 CombatV03 跳砸比较骨骼、冲击帧和动作脚本。其他招式不视作同一版本。 |
| C-06 | 9 | [铁鲟·赤脊装轨前快照](../../Tools/AssetHygiene/SourceConsolidation/Round9.md) | F | 2 | 7.82 | 保留当前导轨、火长矛和命中特效修正，检查旧 FBX 是否仍用于重导。 |
| C-07 | 5 | [M16 冲刺修订前快照](../../SourceAssets/M16SprintDoorWrist20261002) | D | 23 | 7.50 | 按动作与握把核对当前冲刺、开门修正和重导入口，只评估历史快照。 |
| C-08 | 3 | [背包、穿戴及庭院历史快照](../../Tools/AssetHygiene/SourceConsolidation/Round3.md) | D | 101 | 6.29 | 独立核对 Hand27、人物适配和领主修正。不动共享对象、活动贴图、配方及有新改动的道路与树篱文件。 |

## P · 重点保护

下列 16 件是容易误判的例子，保护范围还包括全部未被替代的版本、共用输入和用户指定留置项。

| 编号 | 轮次 | 对象与证据 | 盘 | 件数 | 占用 MiB | 保留原因 |
|---|---:|---|---|---:|---:|---|
| P-01 | 12 | [蚀日 Signal 标准与长匣](../../Tools/AssetHygiene/SourceConsolidation/Round12.md) | F | 2 | 248.24 | 标准、长匣是独立用途，保留。Pit Viper 的单持、左右、混搭与 HK416 各握法同理。 |
| P-02 | 11 | [A762 托持及拉栓四份 Working、Draft](../../Tools/AssetHygiene/SourceConsolidation/Round11.md) | D | 4 | 173.33 | 作者仍读取 Working，诊断脚本读取 Draft。先拆解制作和对比用途，保护 5+5 分支、AKM 复用及 SVD 标定，不处理四条旧外链。 |
| P-03 | 9 | [AKM 棱镜弹鼓回握登记主入口](../../SourceAssets/ProductionMasters_20261228/Editions/AKMCoreCollection_20261231.json) | D | 1 | 103.09 | 当前索引 primary 明确登记。须先决定其与 Final 的职责，保留原件。 |
| P-04 | 3 | [丘陵与树篱已有后续修改](../../Tools/WorldGeneration/ForestVillage/landscape_themes.json) | D | 8 | 17.52 | 散列与批次登记不同，先保护现状，不按 R31 等旧标识退役或回滚。 |
| P-05 | 12 | [元素炼金魔法书 V23 认可翻转](../../SourceAssets/SpellbookEvildeer20261009/Focus/PalmUpOpeningV24/README.md) | D | 1 | 1.42 | V24 复用 V23 的 0–0.90 秒，且登记为预览。未确认 V24 单独替代全部用途前，保留 V23。 |

- 第 3 轮道路家族有 8 个历史散列与现盘不同。涉及 `harvest-trees.f32`、`planting.bin`、`theme.json`，ForestVillage 的主题 JSON 和脚本，以及树篱暗道的三个工具。属于后续变化待定，不能据此判断损坏，更不能按旧索引覆盖。共享对象按真实实体计算，不把分支路径数当成可释放空间。
- [第 9 轮](../../Tools/AssetHygiene/SourceConsolidation/Round9.md)留置的三份 AKM 枪托预览、[第 11 轮](../../Tools/AssetHygiene/SourceConsolidation/Round11.md)的三份旧配件与四条失效外链维持原状。不得退役 AKM、A762、SVD 共用标定或以“新版本”名义改写已核对的动作输入。
- [第 12 轮](../../Tools/AssetHygiene/SourceConsolidation/Round12.md)近期升级和原始授权继续保护。Viper 的单持、左右、混搭与检视、蚀日 Oden、HK416 封补及六份换弹定稿、魔法书包边各有独立用途。V23 掌心翻转有明确认可记录，[V24](../../SourceAssets/SpellbookEvildeer20261009/Focus/PalmUpOpeningV24/README.md)仍沿用其开头动作。
- 沙鹰有一个额外风险。[R4 制作代码](../../Tools/DE50XViewStudy_R4_20261216/v9.py)有生成绑定数据的逻辑。[AKM](../../Tools/AKM_MW19_GMod_20261218/motion.py)和 [ASH12](../../Tools/ASH12_Oden_GMod_20261218/motion.py)的旧制作脚本可见 `Work/DE50XViewStudy_R4_20261216/bind.npz` 引用，盘点时该路径未找到。需确认当前脚本是否仍走此路径、是否有登记的替代入口或可复现配方。不能把 Work 当成常驻公共库。

## 范围与限制

- [登记清单](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/registry.csv) 覆盖 58 份 Editions 和 3 份 Family 目录，共 27,394 行，按卷和文件身份去重为 23,313 个对象，含 1,892 份入册场景。26,654 行散列吻合，732 行在配套、留置等角色下未登记散列，另有上述 8 行不同。行数包含同物多角色，不能直接累加占用。`primary` 是线索，仍须核对定稿记录、当前发布和后续修改。
- [历史目录线索](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/history-all-files.csv) 从 177 个相关源根登记了 1,017 个文件；[较大文件视图](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/historical-folders.csv) 单列至少 1 KiB 的成员。此扫描按路径名与后缀发现线索，包含误报；与登记清单和候选存在交集，不能另加到预估收益。
- [脚本和元数据命中](F:/FPSGAMEData/ArtProduction/StorageLayout/VersionRetirementReview-20261231-1633/readers.csv) 扫过两盘制作源、工程 Tools、Source、Config 和 ColdSteelData 中的指定文本类型，读取 88,610 个文件，跳过大于 8 MiB 的 3,847 个文本文件、联接、缓存和归档工具目录。6,642 条字面路径或文件名线索含写入、审阅、元数据和同名误命中。抽查了重点脚本的动态生成路径，未证明所有动态拼接、UE 软引用和实际文件读取。无命中不代表无使用者。
- 本次未执行 Y 盘新备份、历史回读、依赖改写、Blender 重建、UE 导入或测试。以往各轮场景独立取用和恢复原始数据流的结果仍有效，但尚不能替代断开历史源后的完整生产重建。旧宿主重复包专项单独评估，不在本表中加算。
