# 第三人称双持/战锤近战与铁匠三连击、战马甩落/跨栏跳跃及全 7 款背包物理与 112 路由贴合收口（`CombatHorseBackpackCloseout-20261130`）

本批公开 2026-11-28 至 2026-11-30 完成的五大角色/坐骑/装备升级与联机性能加固成果：单手双持第三人称连击/上挑重构与真实剑气对齐（`DualOneHanded3PRepair20261129`）、双手锤第三人称动捕基线 `V21` 与村庄铁匠防卫三连击共享（`WarhammerThirdPersonCombo20261128`）、战马生命归零甩落一气呵成（`HorseBuckOffR53`）、战马零扭转弓背跨栏跳跃与动静分流落地（`HorseJumpR54`）、全 7 款背包第三人称物理动力学与 `112` 路由贴背/背带重制及联机光追休眠优化（`BackpackFit20261024 / PhysicsContactFitR5`），以及已沉淀 `SKILL` 与归档清理摘要。

---

## 1. 公开交付范围

1. **单手武器双持第三人称攻击/上挑重构、真实剑气对齐与副手网络采样补齐（`DualOneHanded3PRepair20261129`）**
   - 制作脚本：`SourceAssets/DualOneHanded3PRepair20261129/{author_dual_3p_repair.py, save_dual_3p_assets.py}`。
   - 运行时与联机性能：`Source/FPSGAME/Characters/{FPSBodyKukriRifts.cpp, FPSBodyKukriMotion.h, FPSBodySwordPose.inl, FPSPlayerBodyAnimInstance.cpp, FPSPlayerBodyKukri.cpp, FPSPlayerBodyNetwork.cpp, FPSPlayerBodyConsumable.cpp, FPSPlayerBodyWeaponAssembly.cpp}`、`Weapons/Kukri/{KukriRift.cpp, KukriSkillRift.cpp, OffhandKukriUppercut.cpp}`。
   - 补齐 `DualAttack`/`DualAttack2` 副手左刀及 `FalconRelease`/`FalconDualRelease` 回拉二段 `62.5 Hz` 高密网络快照窗，拦截已消散剑气每帧无效 `MID` 提交并对离屏/`>45 m` 远端角色裁剪 `DynamicMesh` 更新。
2. **玩家第三人称双手锤 `V21` 动捕修整与铁匠防卫三连击共享（`WarhammerThirdPersonCombo20261128`）**
   - 制作与发布脚本：`SourceAssets/WarhammerThirdPersonCombo20261128/{prepare_pre_mod_baseline.py, author_combo_v21.py, save_combo_v21.py, publish_v21.py, run_commandlet.ps1}`。
   - 玩家与铁匠源码：`Source/FPSGAME/Characters/{FPSBodyWarhammerMotion.h, FPSPlayerBodyActions.cpp, FPSPlayerBodyMotion.cpp}`、`Source/FPSGAME/NPC/{SmithHammerTiming.h, ArtisanDefenseComponent.h, ArtisanDefenseComponent.cpp, ArtisanDefensePresentation.cpp, SmithHammerAnimInstance.cpp}`。
3. **战马生命归零甩落（`HorseBuckOffR53`）与零扭转弓背跨栏跳跃（`HorseJumpR54`）**
   - 制作与安装脚本：`Tools/WorldGeneration/VillageStable/Horses/{author_horse_rear_r53.py, install_horse_rear_r53.py, author_horse_jump_r54.py, install_horse_jump_r54.py}`。
   - 骑乘与受击源码：`Source/FPSGAME/Movement/{StableHorseTraits.h, StableRidingHorse.h, StableRidingHorse.cpp, StableHorseRetreat.cpp, StableHorseGroundTravel.cpp, StableHorseAnimInstance.cpp, HorseRiderComponent.h, HorseRiderComponent.cpp, HorseRiderPose.cpp, PlayerKnockdownComponent.h, PlayerKnockdownComponent.cpp}`。
4. **全 7 款背包第三人称物理动力学、`112` 路由贴背重制与联机/光追休眠优化（`BackpackFit20261024 / PhysicsContactFitR5`）**
   - 贴背与动态参数工具：`Tools/BackpackFit/{prepare.py, surfaces.py, fit_geometry.py, fit_sling.py, author_contact.py, publish_motion_profiles.py, run.ps1}`（`fit_registry.json` 保留于本机源账本）。
   - 运行时与渲染剔除：`Source/FPSGAME/Characters/{FPSBackpackMotionComponent.h, FPSBackpackMotionComponent.cpp, FPSBackpackHangingMotion.h, FPSBackpackHangingMotion.cpp, FPSPlayerBodyEquipment.cpp, FPSPlayerBodyCamera.cpp}`。
   - 共享配置与常驻打包：手术同步 `Content/ColdSteelData/player_body.json`（仅合入本会话拥有的战锤 `V21`、双持 `R9`、全 7 款背包 `PhysicsContactFitR5` 路由与物理参数）及 `Config/DefaultGame.ini` 常驻 `DirectoriesToAlwaysCook`。
5. **沉淀 SKILL 与清理归档**
   - 沉淀 SKILL：[backpack-equipment.md](../../../skills/ue5-item-asset-workflow/references/backpack-equipment.md)（及 `_shared` 快照）、[third-person-dual-melee-and-rifts.md](../../../skills/ue5-fps-arms-animation/references/third-person-dual-melee-and-rifts.md)、[mounted-view-and-resident-gaze.md](../../../skills/ue5-cpp-gameplay/references/mounted-view-and-resident-gaze.md)。
   - 清理归档：`1,110` 份一次性审查 GIF/PNG、淘汰 `V19/V20` 与双持中间版 `R1..R3` 资产、隔离 DDC、临时探针与过程日志（共 **`970.52 MB`**，SHA-256 逐文件读回校验 `0` 错误）已移入同盘 `trash/CombatHorseBackpackCloseout-20261130/`，详见 [cleanup-summary.json](cleanup-summary.json)。
   - 共享宿主最小化合入与并行重构接点记录：[Integration/shared-host-hooks.md](Integration/shared-host-hooks.md)。

---

## 2. 本地二进制与恢复边界（不入 Git）

按 `.gitignore` 与 `WORKFLOW.md` 第 5 节，以下正式 `.uasset` 二进制与恢复快照保留于本机及 `F:/FPSGAMEData/`（待 NAS 备份）：

- 双持第三人称正式动画包（`32` 包）：`Content/Weapons/TacticalHatchet20261101/DualOneHanded3PRepair20261129/{Jason,Kaitlin}/`
- 双手锤 `V21` 正式动画包（`12` 包）：`Content/Characters/JasonPlayer20261003/WarhammerSevarog20261016/ComboBaselineV21/Animations/`、`Content/Characters/KaitlinPlayer20261023/WarhammerComboV21/Animations/`
- 战马重制动画包（`2` 包）及改前备份：`Content/WorldGeneration/TemperateHills/VillageStable/Horses/Animations/{A_Warhorse_Rear, A_Warhorse_HurdleJump}.uasset`、`F:/FPSGAMEData/ArtProduction/HillsVillageStable/{HorseBuckOffR53-20261128, HorseJumpR54-20261128}/Before/`
- 全 7 款背包 `PhysicsContactFitR5` 正式包（`160` 包：`112` 个 `SK_*` + `48` 个 `SM_*_Contact`）及改前备份：`Content/Characters/BackpackFit20261024/PhysicsContactFitR5/`、`SourceAssets/BackpackFit20261024/PhysicsContactFitR5/Before/`
- 逐文件 SHA-256 清理清单：`F:/FPSGAMEData/ArtProduction/StorageLayout/CombatHorseBackpackCloseout-20261130/cleanup-manifest.json`

---

## 3. 编译与门禁核验状态

- **编辑器构建**：`FPSGAMEEditor Win64 Development` 零错误编链（`BUILD_EXIT=0`，`Binaries/Win64/UnrealEditor-FPSGAME.dll` @ `2026-11-30 09:33:15`，`62,460,416 B`，改动单元 `STALE_COUNT=0`）。
- **自动化与真实 UDP 弱网门禁**：战马贴地 `HorseGroundContactReview` `20,736` 组 `0` 违例；双持离线骨骼与净空门禁 `32/32 VIOLATIONS=0`；背包接触与重力 `112/112 PASS`、斜挎支撑 `SLING_SUPPORT True`、生命周期 `30/30 PASS`、容量合成 `PASS`、真实 UDP 弱网（`60 ms` 延迟 + `3%` 丢包，主机+客机+断线重连+迟入第三观察者）**`45/45 PASS`**（`seam_cm ≤ 0.00041 cm`）。交互式 PIE 留待用户实机体验。
