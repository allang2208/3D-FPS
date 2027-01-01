# 魔眼菌丝树精 · 恢复 V10 与后续方案

## V10 恢复基线

后续仅调整原版二阶段动画和腰藤跟随。当前使用[动作与跟随修订](rootseer-v10-motion-20261230.md)，下文保留此前的恢复和研究记录。

恢复到本轮修改前的两件式结构。沿用保存的 `/Game/Monsters/RootseerLord/Meshes/SK_RootseerLord`、`SM_RootseerLord_AnchoredRoots` 及 `/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RootWood`。工程 Content 对应 F:/FPSGAMEData/Content。七段原动作、原生预加载、受击和眩晕状态、转向、死亡以及网络字段均回到原有路径。保留独立的寻路修订与 12 月 30 日数值调整。观者砸地保持 GroundWaveV5。

- [V10 发布清单](../Publication/HedgeMazeHiddenPassageAndRootseerCloseout20261216/README.md) · [导入回执](F:/FPSGAMEData/ArtProduction/RootseerLord/V10_WaistSyncAndSkill5Briars/v10_ue5_import_receipt.json) · [原根系母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/RootseerLord_V10_WaistSyncAndSkill5Briars_CM.blend) · [原制作脚本](../../Tools/Monsters/RootseerLord/step16b_import_v10_all_ue5.py)
- [本体](../../Source/FPSGAME/Monsters/RootseerLordMonster.cpp) 与 [动画实现](../../Source/FPSGAME/Monsters/RootseerLordAnimInstance.cpp)、[动画声明](../../Source/FPSGAME/Monsters/RootseerLordAnimInstance.h) 的文件内容与 V10 发布提交 `4d87ee417` 一致。[技能五及扎根](../../Source/FPSGAME/Monsters/RootseerRootEntangle.cpp) 保留改动前已有的物攻倍率计算。以上四份文件与 12 月 29 日对象记录的 SHA-256 一致。
- [角色声明](../../Source/FPSGAME/Monsters/RootseerLordMonster.h) 沿用 12 月 29 日编译版本及之后已登记的三项平衡调整，激光倍率 0.24、孢子倍率 0.20、二阶段快速回血每秒 1.5%。[恢复清单](F:/FPSGAMEData/ArtProduction/RootseerLord/RestoreV10_20261230/restore.json) · [原编译指纹](F:/FPSGAMEData/ArtProduction/RootseerLord/RestoreV10_20261230/pre_change_fingerprints.json)

## 当前状态

V11 至 V13 的九个停用包和作者层已经从活动目录移至同盘 trash。保留 [V10 正式制作索引](../../SourceAssets/ProductionMasters_20261228/ArcanaEditions/MO-ROOTSEER-LORD-R01.json)、[恢复时的构建回执](F:/FPSGAMEData/ArtProduction/RootseerLord/RestoreV10_20261230/build_restore.json)和[本轮清单](../Production/Closeout-PI-20270101-1556/README.md)。不得从历史材料覆盖现用动作和技能。
