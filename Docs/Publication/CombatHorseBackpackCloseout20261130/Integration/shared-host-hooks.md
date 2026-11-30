# 共享宿主最小化合入与并行分支对照（`CombatHorseBackpackCloseout-20261130`）

为严格遵守 `WORKFLOW.md` 第 7 / 8 节与 `player-body-config-publication.md`（不夹带未合入的并行会话代码、不改写共享工作树与本地 `.git/index`），本次在基于 `origin/main` 的独立临时索引中构建纯净提交，按两类处理跨功能共享文件：

---

## 1. 已手术重放本会话独立差分的共享文件（仅合入本批 hunk / 叶字段，剥离并行改动）

1. **`Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp`**：仅基于 `origin/main` 合入背包骨骼/刚体跟随组件的运行时性能加固（`SetReceivesDecals(false)`、`bAffectDynamicIndirectLighting=false`、`bAffectDistanceFieldLighting=false`、`SetComponentTickEnabled(false)`）；剥离并行 `OffhandShield` 与 `FPSPlayerBodyWeaponAssembly` 拆分。
2. **`Source/FPSGAME/Characters/FPSPlayerBodyConsumable.cpp`**：仅合入 `DualWhirlwind` 第三人称隐藏单持 1P 旋风剑气环的分支（`if (Kukri->IsDual())`）；剥离并行 `UShieldImpactFXSubsystem` / `ShieldPose` 气浪分支。
3. **`Source/FPSGAME/Characters/FPSPlayerBodyKukri.cpp`**：仅合入双持三段突进受阻同步（`S.bUppercutLungeBlocked = K.bUppercut ? K.bUppercutLungeBlocked : (DualThrust ? K.bDualThrustLungeBlocked : false)`）；剥离并行 `UMeleeGuardComponent` 分支。
4. **`Source/FPSGAME/Characters/FPSBodyKukriMotion.h`**：仅合入双持与混搭三段路由（`HatchetPairAttack3HK/KH`）、双持上挑作者时钟（`Kukri.FullBody.Dual.Uppercut`）及 `IsDualComboClip` / `IsDualRecoverClip` 判定；剥离并行 `TorchStrikeLeft`、`OffhandKukriEquip` 与 `Melee.FullBody.Guard` 分支。
5. **`Content/ColdSteelData/player_body.json`**：通过 `Tools/PlayerBody/config_transaction.py` 按本会话 4 份写入回执记录的精确 `owned_paths` 重放战锤 `V21`（12 角色）、双持 `R9`（32 角色）及全 7 款背包 `PhysicsContactFitR5`（`112` 路由 + `48` 刚体 + 动态参数），保留 `origin/main` 全部既有键且不夹带并行动作修改。
6. **`Config/DefaultGame.ini`**：仅追加 `+DirectoriesToAlwaysCook=(Path="/Game/Characters/JasonPlayer20261003/WarhammerSevarog20261016/ComboBaselineV21/Animations")`（`KaitlinPlayer20261023`、`TacticalHatchet20261101` 与 `BackpackFit20261024` 父目录已在 `origin/main` 登记）。
7. **`Docs/Production/README.md`**：仅基于 `origin/main` 增补本会话 4 条新功能索引（`DualOneHanded3PRepair20261129`、`HorseJumpR54_20261128`、`HorseBuckOffR53_20261128`、`WarhammerThirdPersonCombo20261128`）并更新既有 `BackpackFit20261024` 条目。

---

## 2. 未整文件直推的共享宿主接点（本机已完整生效并编链验证，待并行 `FPSPlayerBody` 重构合入主线后衔接）

以下 4 份文件在本机工作树中包含大规模未合入的并行模块（`OffhandShieldComponent.h`、`WarhammerGuardMotion.h`、`WarhammerUppercutMotion.h`、`StaffPrimaryAttackMotion.h`、`FPSBodyShieldPose.inl`、`FPSBodyTorchPose.inl`、`FPSPlayerBodyWeaponAssembly.cpp` 拆件等），故保留在本机工作树而不整文件推送，本会话接点记录如下：

| 共享宿主文件 | 本会话接点摘要 |
|---|---|
| `Source/FPSGAME/Characters/FPSPlayerBodyActions.cpp` | 双手锤第三人称 `Slash1..3` 连击缓冲切入与 `0.97 s` 接触帧命中回弹 `Slash1..3Recover` 采样时钟。 |
| `Source/FPSGAME/Characters/FPSPlayerBodyMotion.cpp` | 还原世界双手锤挂载到原生 `SKM_Jason_body` / `Kaitlin` 绑定基准，与 `ComboBaselineV21` 握柄接触对齐。 |
| `Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.cpp` | ① 双手锤 `V21` 连段过渡与站立步态归属；② 双持 `IsDualComboClip` / `IsDualRecoverClip` 移除慢跑下肢覆写并启用 `0.13 s` 连段平滑混合；③ 斧刀混搭 `HK/KH` 副手互补评估器 `SwordAlt` 混合。 |
| `Source/FPSGAME/Characters/FPSPlayerBodyWeaponAssembly.cpp` | 装备弯刀/手斧时常驻预载 `KukriRhythm::RiftMaterial` 至 `WorldKukriRiftMaterial`（`FPSBodyKukriRifts.cpp` 已同步内置异步预载 + `LoadObject` 兜底，独立运行无缺失）。 |

注：本机 `FPSGAMEEditor Win64 Development` 已基于完整合并后的本地工作树零错误编链（`UnrealEditor-FPSGAME.dll` @ `2026-11-30 09:33:15`），并通过全部接触/生命周期/容量与真实 UDP 弱网联机门禁（`45/45 PASS`）。
