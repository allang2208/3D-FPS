# 第十轮制作源收束 · 2026-12-31

2027-01-01 补录。下表保留第十轮原始口径。C-04 与 B-10 退役后，共用索引内现有 14 份场景，深渊鸣母与宝箱蛇各 7 份。宝箱蛇当前按[独立制作入口](ArcanaRetirement/MO-RETIRE-B10-R01/README.md)取用，不依赖 V12、V15、V17 历史场景。

[制作索引](../../../Docs/Production/README.md) · [F 盘逐项汇总](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1504/completed.json) · [Y 盘原件、配套与独立母版](Y:/备份/FPSGAME_Consolidation-20261231_1504/)

本批次 `Consolidation-20261231-1504` 限定在 [61 份候选工程清单](Round10/scope.json) 内。重复内嵌图像按完整字节的 SHA-256 在同盘共享，保留原有工程路径和可编辑数据。未归并整份场景、导出贴图、角色适配数据、动作版本、图标和配置。A762、AKM 及其复用动作不在范围内。

| 物品或资产 | 实盘 | 切换 / 原有场景 | 抽离的贴图引用 | 复用已有 / 新增 | 制作源净减 GiB |
|---|---|---:|---:|---:|---:|
| [地牢第二批场景](../../../SourceAssets/ProductionMasters_20261228/Editions/FacilityAnnexCollection_20261231.json) | D | 17 / 20 | 473 | 50 / 1 | 1.318 |
| [腰带、弹挂与图标](../../../SourceAssets/ProductionMasters_20261228/Editions/CombatBeltsCollection_20261231.json) | D | 14 / 14 | 336 | 0 / 89 | 0.953 |
| [深渊鸣母、宝箱蛇](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/ChoirAndChestSerpentCollection_20261231.json) | F | 19 / 20 | 47 | 0 / 6 | 0.572 |
| [边境复合弓与配件](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/FrontierCompoundBowCollection_20261231.json) | F | 11 / 11 | 62 | 0 / 13 | 0.532 |

17 个制作目录共 1,922 个文件、3 个附加数据流，另有 3,187 份配套输入（按组计数）。65 份 Blender 工程中，61 份按清单切换，4 份保持原状。183 次隔离打开均完成对比。918 处重复贴图引用使用 159 张同盘原图。旧场景分配 5,890,715,648 字节，替代场景、首次新增的共享图、配方和索引共分配 2,267,742,208 字节，制作源净减 3,622,973,440 字节。工作盘净额另扣本轮工具、说明和回执，不计临时检查目录。

## 取用与保留

- **地牢**　土方 2、数据档案室 3、解剖剧场 2、烟气站 2、货运仓库 2、墙体破损 2、路线修复 3、最终奖励区 1。保留早期布局和 V2 细化分支的独立几何、物件原点与图像角色。28 处未识别为支持格式的内嵌图像继续内嵌。`Archive_RailsAndWallBays_V2.blend`、`PalletJack_Reused.blend`、`FacilityProps_Polished.blend` 备份后原位保留。未动 `DungeonRailCart20260923/Sources`。墙体 `Sources/FabOriginal` 的联接指向 F 盘的 `Environment/DungeonWallDamage20260923/FabOriginal`，实际内容按实盘另存于配套包。
- **腰带**　战术弹匣、破阵近战、皮革箭袋、星律导能分别保留 Jason 与 Kaitlin 版本，另有独立装配及图标相机。保留原生体型、腰部接触、装备挂点、空载与穿戴版本。D 盘 `TacticalMagazineBelt20261024/Delivery` 指向 F 盘 `Equipment/TacticalMagazineBelt20261024/Delivery`。另保留 F 盘正式库 `BeltAtelier20261216/Carry20261226` 跨回 D 盘的路径。联接目标的物理来源见 [腰带输入清单](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1504/Belts/inputs-manifest.json)。
- **深渊鸣母与宝箱蛇**　鸣母 9 份，保留左右挥击、翼击、落地、音波、风暴等独立动作及未修改的 `Choir_Shard.blend`。宝箱蛇 10 份，保留原始骨架、各版咬击、伪装和 V18。口腔、寄生根、鳞片、箱体等共 23 个既有文件按各版来源随取，91 处绝对引用改为 `//` 相对引用，各自保留同名异版。两只怪物的 208 条动作数据记录逐份对照。未处理钟尾棘蟒。
- **边境复合弓**　保留原厂和 R2 接触、极光与日蚀、各自安装修订、瞄具、稳定器、箭台及通用部件。D 盘逻辑入口 `SourceAssets/FrontierCompoundBow20261122` 仍指向 F 盘的 `Weapons/FrontierCompoundBow20261122`。取用所需的 13 张共享图像与索引均在 F 盘。

## 取出与恢复

在正式工程根使用全新的工作目录。按集合整体取出，再按索引中的 `groups` 和 `primary` 选择分支。只读共享图像需要修改时，请在工作副本中另存图像并重新指定引用。

```powershell
$tools = 'Tools/AssetHygiene/SourceConsolidation'
$external = 'F:/FPSGAMEData/ArtProduction/SourceAssets'
python -B "$tools/checkout.py" FacilityAnnexCollection_20261231 Work/Facility-R10
python -B "$tools/checkout.py" CombatBeltsCollection_20261231 Work/Belts-R10
python -B "$tools/checkout.py" ChoirAndChestSerpentCollection_20261231 Work/Lords-R10 --source-root $external
python -B "$tools/checkout.py" FrontierCompoundBowCollection_20261231 Work/Bow-R10 --source-root $external
python -B "$tools/restore_collection.py" ChoirAndChestSerpentCollection_20261231 --root Work/Lords-R10/SourceAssets --out Work/Lords-R10-Packed
```

1. Y 盘批次目录按 `Dungeon`、`Belts`、`Lords`、`Bow` 分开。每组的 `Originals.zip` 存放完整原始制作目录，`Inputs.zip` 存放外部输入、配套脚本及相关正式基线，`Master.zip` 包含已按可编辑副本层级组织的母版、共享输入、恢复配方、工具和核对记录。每个包附独立 manifest 与 verified 回执。恢复某个项目可按原始目录的相对路径提取。先解到新位置，对照文件身份、散列、附加数据流和联接目标，不覆盖后来修订的文件。
2. 最后一条命令重建原始解压数据流，也会还原旧绝对路径。需要原始压缩文件字节时从 `Originals.zip` 取出。异机编辑优先使用可编辑版。正式 `Content` 和上游输入只做保护快照，不能把归档直接覆盖到当前项目。
3. 在空目录独立取出可编辑版、仅凭母版和登记输入重建原始数据流、原路径切换后再取出正式版本。每次使用 Blender 5.1 后台禁用脚本自动执行，核对网格规模、UV 层、材质节点、图像解码、场景时钟、对象变换、骨骼静止矩阵、动作槽及关键帧与手柄。旧绝对路径在完成原始流散列核对后，仅在重建对照副本中按登记重定位。
4. F 盘各组 `Checks` 保存逐场景对比，`quarantine.json` 对应已退役的旧件，`retired.json` 与 `scratch-released.json` 分别记录人工清退和本轮临时文件。没有启动 UE、导入资产或进行实机验收。[本轮工具](Round10/) 含固定历史范围，不用于重跑历史切换。
