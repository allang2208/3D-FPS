# 第六轮制作源母版与恢复

批次 `Consolidation-20261230-0958`。本轮从五组可编辑工程中抽取内容相同的内嵌图像。场景仍在各自原路径，材质槽、骨架、动作时钟、不同版本的修订分别保留。D、F 两个制作源根各有独立的 ProductionMasters_20261228 库。

| 集合与索引 | 工程数 | 图像引用 | 制作源减少 GiB | 取用边界 |
|---|---:|---:|---:|---|
| [QBZ191](../../../SourceAssets/ProductionMasters_20261228/Editions/QBZ191Collection_20261230.json) | 22 | 499 | 2.309 | 旧模型、机匣、磨损、折叠机构、弹匣座、握把及快速近战 O 版分开，旧工程不直接发布到当前枪身。最新传说枪身和手势另见下文。 |
| [溺亡修女](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/DrownedNunCollection_20261230.json) | 2 | 110 | 1.248 | [R16 交接](../../../SourceAssets/DrownedNun/Final_R16.md) 保留 R5 精绑衣装、R10 完整角色的十项主要动作，以及 R11 重导、R12 物理与水体、圣盏和后续战斗修正。两份工程各外链 55 份相同图像。R16 文档中的全内嵌描述对应改前版本。 |
| [符文双手剑](../../../SourceAssets/ProductionMasters_20261228/Editions/RuneSwordCollection_20261230.json) | 47 | 461 | 1.502 | 标准和长握柄、腕锁 V4、冲刺下砍 V5、检视 V85/R6b 与[认可的格挡 V24](../../../Docs/Weapons/runesword-guard-v24-20261122.md) 分开。旧导入宿主的 Content 联接只登记目标。 |
| [高地长弓与瞄具](../../../SourceAssets/ProductionMasters_20261228/Editions/HighlandBowCollection_20261230.json) | 12 | 187 | 1.373 | 依据 [弓改造表](../../../Content/ColdSteelData/bow-gunsmith.json)，观峰镜固定镜体使用 V12，活动倍率环保留 V11。远峰、穿云、山鸣与光束弓弦独立。 |
| [单手战斧和鬼镰](../../../SourceAssets/ProductionMasters_20261228/Editions/HatchetCollection_20261230.json) | 47 | 462 | 1.179 | 保留原厂 GLB、通用斧刃和图标、R9 接口、R10 镰刃、[鬼镰 R11 接头](../../../SourceAssets/OneHandAxe20261101/GhostScythe20261104/MeshyBladeJointR11/README.md)、R12 血雾、钩月原厂修订与共享斧头。旧候选不覆盖认可版本。 |

## QBZ191 的现行版本

- 2026-12-29 黑曜石枪口修订的 [接缝记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/QBZ191OverheatV3_20261229/step0_muzzle_fix_blender_receipt.json) 记录了 2.36 mm 机械搭接。过热效果以 [23:40 的 UE 回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/QBZ191OverheatV3_20261229/step2_ue5_overheat_v3_receipt.json) 和之后的正式组件为准。该回执中 15 项模型锁核对无差异。黑曜石与银锋均未从九月工程回填。
- 2026-12-30 01:14 的 [MW19 定稿清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json) 共 126 条，QBZ191 占六条，覆盖标准、扩容和弹鼓的普通与空仓换弹。检视退出与左手回握继续用 [ResonanceGripR2.inl](../../../Source/FPSGAME/Weapons/ResonanceGripR2.inl) 的独立修正。
- [独立手势输入](../../../SourceAssets/ProductionMasters_20261228/Shared/QBZ191Revision_20261230/) 收录四份源轨道、骨骼和握持解、六份定稿对照与枪口修订输入。将这个目录复制到新的 Work 子目录，从副本运行 `python -B author_qbz_tracks.py`，只生成六条 QBZ191 轨道。本次使用定稿的握持参数重建，与 Accepted 中的文件逐字节一致。重做手掌求解或在 UE 发布属于另外的流程。
- 整合期间另有过热组件源码改动。末次核对时，旧版 SlagBurst、ThermalVortex 的两个网格和两个材质已不在正式目录。当前组件未使用它们，新版回执列明的 12 个资源均在。本轮没有动正式包或回填旧件。原始备份位于 QBZRevision/Originals.zip，另见[末次观察和旧件散列](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261230-0958/QBZ-progress-final.json)。ConcurrentSnapshot 只记录本机并行编辑中的源码快照。

## 补齐的引用

- 长弓的 Source/Longbow_Original.blend 原本缺少 Image_0.jpg 至 Image_2.jpg。按 source_geometry.json 的来源散列和图像顺序，从原始 GLB 中直接取出三个 JPEG 数据块，无重编码。原场景未改，另在副本中核实三张图均为 2048 × 2048。
- 战斧 ModulesV1/TacticalHatchet_IconAuthoring.blend 的六处外链指向两份已不存在的 Export 图片。核实内嵌法线和底色与原厂 Textures 中的原图 SHA-256 一致，现以库中同一份原图读取。

## 日常编辑与恢复

从 FPSGAME 工程根执行。使用新的工作目录。QBZ191、RuneSword、HighlandBow、Hatchet 四个集合使用 D 盘默认源根。溺亡修女从 F 盘实盘读取。整套取用无需指定分支。

```powershell
$tools = 'Tools/AssetHygiene/SourceConsolidation'
python -B "$tools/checkout.py" QBZ191Collection_20261230 Work/QBZ-New
python -B "$tools/checkout.py" DrownedNunCollection_20261230 Work/Nun-New --source-root F:/FPSGAMEData/ArtProduction/SourceAssets
python -B "$tools/restore_collection.py" DrownedNunCollection_20261230 --root Work/Nun-New/SourceAssets --out Work/Nun-Packed
```

- checkout 取出本轮转换的场景、恢复配方和依赖，保留相对路径。需要配套源资料和原始兄弟工程时，解出完整 Master.zip。共用图片不要原位改写。需要单独改图时，在工作副本内另存并重新绑定。
- restore_collection 按场景配方恢复改前的内嵌数据流，其中包括历史原路径。要逐字节恢复原始压缩文件时，从 [Y 盘](Y:/备份/FPSGAME_Consolidation-20261230_0958/) 对应组的 Originals.zip 按 manifest.json 记录取回，核对 SHA-256 后单项处理。不要整包覆盖现有工程。QBZRevision、QBZMotionInputs、各族 Inputs、Linked、NunPatterns 和 RigInputs 另存制作工具、前置素材与回退资料。过往的导入脚本只用于追溯。
- [完成回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261230-0958/completed.json) 记录每组原件和独立母版散列。本轮 130 份场景已完成隔离打开、图像与引用核对，以及改前完整解压数据流重建。落盘后从本机索引另取回 563 个文件。未导入正式 UE 包或进行游戏、画面与联机验收。
