# 共享宿主手术切片与并行分支对照（`ShieldCombatCloseout20261201`）

为严格遵守 `WORKFLOW.md` 第 7 / 8 节（不夹带并行未收口会话代码、不覆盖本机共享工作树与本地 `.git/index`），本次在基于最新 `origin/main` 的独立临时索引中构建纯净提交，对存在并行会话修改的共享宿主文件分为两类处理：

---

## 1. 已手术重放本会话独立差分的共享宿主文件（基于 `origin/main` 纯净合入，零夹带并行代码、零回退远端提交）

1. **`.gitignore`**：仅追加盾牌 / 弯刀格挡 / M24 脚架 / 连斩 R2 四个制作源目录的多兆离线关键帧转储屏蔽规则（`/SourceAssets/Weapons/Shields/WoodenBuckler/Clips/`、`/SourceAssets/KukriGuard20261127/Clips/`、`/SourceAssets/ChainSlash20261107/ReferenceR2/{Standard,LongGrip}.json`）；不引入未收口并行插件或旧批次规则。
2. **`Config/DefaultGame.ini`**：仅追加 `+DirectoriesToAlwaysCook=(Path="/Game/Weapons/Shields/WoodenBuckler20261128")`；剥离并行天文台/酒馆/采石场等条目。
3. **`Content/ColdSteelData/{items.json, skills.json, skill-tree.json, status_effects.json}`**：基于 `origin/main` 结构合并，仅新增 `ue_wooden_buckler`、`shield` 分支、`shieldMastery`/`shieldSlam`/`shieldCharge`、16 节点盾牌专精树与 6 条盾牌状态效果；剥离并行 `knight_plate` 等条目，完整保留 `origin/main` 全量魔法专精、天罚神雷与光盾圣耀数据。
4. **`Source/FPSGAME/FPSGAMECharacter.cpp`**：不发布并行未合入的 11 份 `FPSGAMECharacter*.cpp` 拆件，直接将本批核心挂点（`OffhandShieldComponent.h` / `MeleeGuardComponent.h`、`HasOffhandShield()`、`IsOffhandShieldPresented()`、`ComputeLaserAimDirection()`、`GetCachedMechanicalSound()`、通用 `MeleeGuardComponent->ReleaseGuard()` 及早期 6 项构造/状态修改）手术合入 `origin/main` 单体 `FPSGAMECharacter.cpp`。
5. **`Source/FPSGAME/Characters/{FPSPlayerBodyComponent.h, FPSPlayerBodyAnimInstance.h, FPSBodyKukriMotion.h, FPSPlayerBodyKukri.cpp}`**：仅合入远端盾牌特效槽位字段（`LastRemoteShieldFxMode` / `bRemoteShieldChargePrepSent` / `RemoteShieldChargeWakeSlot`）、`bShieldEquipment` 与通用格挡/破防判定；剥离并行头盔隐藏头模、手枪瞄准框架与火把字段，完整保留捏脸注释。
6. **`Source/FPSGAME/Combat/{ColdSteelFormulaBonuses.cpp, CombatStatusFormula.cpp}`、`Monsters/FPSCombatHealthComponent.cpp`、`Movement/{FPSCharacterMovementComponent.cpp, FPSPlayerDodge.cpp, FPSMeleeMoveRequest.h, FPSMeleeMovementNetwork.cpp}`**：仅合入 `ActiveShield()`、6 条盾牌状态效果（含 `AbsorbShieldSlamAegis`）、通用格挡移速倍率与冲撞护胸格挡/弹反广播；剥离并行 `knight_plate`、战马马具减伤与跃击/影袭差分，零回退 `holyAegis`/`thunderJudgment`。
7. **`Source/FPSGAME/Multiplayer/{ColdSteelPlayerState.h, ColdSteelPlayerProfileAdmission.cpp, ColdSteelPlayerProfileSync.cpp, ColdSteelGenericMelee.cpp, ColdSteelKukriAuthority.cpp, ColdSteelUppercutAuthority.cpp, ColdSteelWhirlwindAuthority.cpp}`**：仅合入盾牌猛击/冲撞权威字段、去重 `#include "../Skills/ShieldSlamTypes.h"`、冷却存档准入与通用格挡/破防互斥守卫；剥离并行仓库扩容/采石伐木/炼金/女巫小屋/影袭差分。
8. **`Source/FPSGAME/Skills/{ColdSteelSkillModel.cpp, FPSQuickCombatComponent.h}`、`UI/{ColdSteelInventoryRules.cpp, ColdSteelInventoryTypes.h, ColdSteelItemTooltipData.cpp, ColdSteelItemTooltipSummary.cpp, ColdSteelProfileItems.cpp, ColdSteelProfileLoading.cpp, ColdSteelProfilePawn.cpp, ColdSteelQuickBarModel.cpp, ColdSteelQuickSlot.cpp, ColdSteelSkillPage.{h,cpp}, ColdSteelSkillPageLayout.cpp, ColdSteelStatusModel.h, ColdSteelWeaponIconCatalogCommandlet.cpp, StatusEffectIconPainter.cpp}`**：仅合入盾牌精通/猛击/冲撞与 `ReconcileSpecs` 兼容迁移、`weapon_shield` 分类、`ue_wooden_buckler` 自动装备/外观刷新与 6 枚状态图标；完整保留 `origin/main` 天罚神雷、元素箭与圣光专精。
9. **`Source/FPSGAME/Weapons/{Kukri/{KukriWeaponComponent.h, OffhandKukriComponent.cpp, OffhandKukriStrike.cpp}, Staff/{StaffArmsMeshComponent.cpp, StaffOffhandMeleeComponent.cpp, StaffOffhandMeleeQuickCombat.cpp, StaffOffhandQuickMotion.h, StaffWeaponComponent.cpp}, Unarmed/FPSUnarmedIdleComponent.cpp, WoodenTorchComponent.cpp}`**：仅合入副手快速近战平滑过渡、副手盾牌避让净空与左手占用判定。
10. **`Docs/Production/README.md`**：仅基于 `origin/main` 顶部追加本对话 13 条制作索引条目并链接本收尾归档，零改动并行会话索引行。

---

## 2. 留存本机工作树待并行拆件合入后衔接的共享宿主接点

以下文件在本机工作树中依赖尚未合入 `origin/main` 的并行模块拆分（`FPSPlayerBodyWeaponAssembly.cpp`、`FPSBodyTorchPose.inl`、`FPSGAMECharacter*.cpp` 拆件、`QuickCombatPresentation.cpp`、`ColdSteelPlayerHitSettlement.cpp`、`ColdSteelShadowStepAuthority.cpp`），遵循 `WORKFLOW.md §7` 与 `CombatHorseBackpackCloseout20261130` 惯例，不整文件推送，本会话接点摘要如下（本机均已全量合并并通过 `FPSGAMEEditor` 零错编链）：

| 共享宿主文件 | 本会话接点摘要 |
|---|---|
| `Source/FPSGAME/Characters/FPSPlayerBodyActions.cpp` | 引入 `OffhandShieldComponent.h`；无主手装备且未持生产工具时同步 `State.OffhandInstance = ActiveShield()`，并采样 `ShieldPose` / `ShieldPoseProgress`。 |
| `Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.cpp` | 引入 `FPSBodyShieldPose.inl` 与 `BlendShieldArm(Out, Pose)`、左臂姿态过渡缓存字段、`bShieldBashAction` 3P 全身原生盾击分支及 `ShieldChargeGait` 冲撞腿部步态加速混合。 |
| `Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp` & 本地拆件 `FPSPlayerBodyWeaponAssembly.cpp` | 装配世界第三人称 `OffhandShield` 静态网格挂件（`Tag("OffhandShield")`）、高索引（`>=32`）LMG201 帆布箱供弹材质段过滤。 |
| `Source/FPSGAME/Characters/FPSPlayerBodyMotion.cpp` | 跳过 `PoseFamily == "OffhandShield"` 的 1P 相机手腕覆写，避免覆盖身体原生持盾静态挂件；副手持盾时抑制主手法杖/手枪左支持手覆写。 |
| 本地拆件 `Source/FPSGAME/FPSGAMECharacter{ActionAvailability,ActionPose,AssetsAudio,Camera,Input,ReloadInput,RuntimePrivate,Viewmodel,WeaponState}.cpp` | 核心符号已重放至 `origin/main` 单体 `FPSGAMECharacter.cpp`；剩余依赖并行 `M249` / `OffhandKukri` 拆件上下文的接点包括：脚架拉栓稳枪参数清零（`M24BipodBoltStabilizeAlpha` / `BipodStabilizeMode`）、架枪换弹续镜守卫（`KeepsMountDuringReload()`）、盾击/盾牌猛击/冲撞相机与 FOV 驱动、以及盾牌猛击/冲撞移动锁定。 |
| 本地拆件 `Source/FPSGAME/Skills/QuickCombatPresentation.cpp` | `ConfigureForShieldBash()`、`GetShieldBashRecoilOffset()`、`GetShieldBashRecoilRotation()` 与 R12 极速直肘盾击相机/FOV 曲线。 |
| 本地拆件 `Source/FPSGAME/Multiplayer/ColdSteelPlayerHitSettlement.cpp` | 服务器结算 `ShieldBash` 命中怪物时调用 `UMeleeGuardComponent::BroadcastShieldCombatEvent(ShieldBashHit, ..., /*bOwnerAlreadyPredicted=*/true)` 同步远端音效。 |
| 本地拆件 `Source/FPSGAME/Multiplayer/ColdSteelShadowStepAuthority.cpp` | 权威释放前增加 `(Guard && Guard->IsGuarding()) || (Broken && Broken->IsActive())` 互斥守卫。 |
| `Source/FPSGAME/UI/ColdSteelProfileReadCommandlet.cpp` | 新增 `-Slot=` 命令行参数与 `MigrateAuthoredGridFootprints` 幂等自检。 |
