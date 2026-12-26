# 传说枪身机械瞄具 CNC 重构 × QBZ-191 过热 V2 × AKM 火长矛 V2 骑枪冲锋 × MW19 1P 刺刀 × 3A 特效升级收尾发布记录（2026-12-26）

本批为 2026-12-25 至 2026-12-26 **5 条传说枪身改造与 3A 武器特效专项交付、收尾全景审计 7 项 P0 联机/专服/渲染/音频加固、`status_effects.json` 结构修复、同盘 SHA-256 可逆归档与 SKILL 知识沉淀** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 基于 `origin/main`（`fd72f14bc`）通过独立隔离索引精准发布，不夹带任何并行会话未提交内容，也不提交任何 UE `.uasset`、Blender/FBX 模型、贴图、音频、数值缓存 `.npz` 或审片媒体。

## 1. 本批 5 大核心交付与收尾加固

1. **全 14 款传说枪身机械瞄具全景审计 × 10 款缺陷枪身 4-LOD CNC 高精重构与 UGR-2 双保合并（`/Game/Weapons/LegendaryIronSights_20261225/`）**：
   - 新增 `Source/FPSGAME/Weapons/LegendaryIronSightAssets.h` 集中定义共轴 ADS 实测坐标与挂件映射，联动 `M4FoldingSights.cpp`、`M4GunsmithVisual.cpp`、`AKMRedRidge.cpp`、`A762WeaponAssets.h`、`FPSBodyGunAim.cpp`、`FPSGAMECharacterProfile.cpp`、`FPSGAMECharacter.cpp`（本地拆分 `FPSGAMECharacterFiring.cpp` / `FPSGAMECharacterViewmodel.cpp`）、`ColdSteelIconResources.cpp`、`ColdSteelPickupWeapon.cpp`、`ColdSteelWeaponIcons.cpp` 及 `FPSPlayerBodyEquipment.cpp`（补齐专服 `-NullRHI` `M16 晨曦` 装镜隐槽 `MI_LegIron_M16Dawn` 兜底）；
   - 重建 7 主题 14 套 Non-Nanite 4-LOD CNC 机械瞄具 + 32 张 2K 丝滑阳极氧化 Cycles PBR 贴图（`NeverStream=False`），并对与 UGR-2 共享的 4 份枪身（`SK_AKM_BlackFalcon_FactoryIrons`、`SK_M16_DawnVerdict_Manny`、`SM_AKM_RedRidge_{Exterior,OpticClear}`）完成双保合流（完整保留 72–76 MorphTarget 与 `[4,5]`/`[8,9]` 活体臂槽）。
2. **QBZ-191「碳纤维螺旋过热系统」V2（方案 A：《熔旋过热 × G 键急冷泄压循环》）（`/Game/Weapons/QBZ191/Obsidian20261216/Heat/`）**：
   - 重构 `QBZ191HeatComponent.{h,cpp}`，实现四段热态（常规 → 50–89 炽红旋热与焦熔蚀甲 `AddScorchArmorShred` → 90–100 临熔熔渣飞溅 + 6 发超限熔芯弹 `+20%` 全躯干暴击 → 2.2 s 强制排汽锁定）与主动 `G` 键「热旋急冷泄压」（5.5 m 锥形热浪 + 150% `DetonateAllBurns` 引爆灼烧 + 随身备弹直补 40%/75% 弹匣 + 4 s `130%` 射速半热「急冷淬火」）；
   - 联动 `CombatStatusFormula.{h,cpp}`、`ColdSteelSkillTypes.h`、`ColdSteelSkillModel.cpp`、`ColdSteelPlayerState.h`、`ColdSteelGenericLaunch.cpp`、`FPSCombatHealthComponent.cpp`、`FPSPlayerBodyGunEffects.cpp`、`VillageSmartTurret.cpp`、`WeaponChainAudit.inl`、全套冷钢 UI（固定 `G` 槽、底中热量条、状态栏 `qbz191Quench` / `qbz191HeatLock` / `qbz191ScorchShred`）及 `gunsmith.json` / `status_effects.json`。
3. **AKM「火长矛枪身系统」V2（方向 4：《骑士动能骑枪 × 喷气冲锋》）（`/Game/Weapons/AKMIronSturgeon/KineticV2/`）**：
   - 新增 `AKMFireLanceKineticComponent.{h,cpp}` 并升级 `AKMFireLanceRotorComponent.{h,cpp}`、`FPSMeleeMoveRequest.h`、`FPSMeleeMovementNetwork.cpp`、`FPSCharacterMovementComponent.cpp`、`StableRidingHorse.{h,cpp}`、`ColdSteelSkillCombat.cpp`、`ColdSteelSkillModel.cpp`、`ColdSteelGenericLaunch.cpp`、全套冷钢 UI（固定 `G` 槽、底中动能飞轮速率条、状态栏 `akmFireLanceCrit` / `akmFireLanceDragon`）及 `Config/DefaultGame.ini`（新增 `+DirectoriesToAlwaysCook=(Path="/Game/Weapons/AKMIronSturgeon/KineticV2")`）；
   - 2.2× 物理底盘 + 常驻 `+8%` 移速/零疾跑后摇/滑铲与骑马射击许可 + 0~4 档速度熔炉飞轮（4 档零腰射散布、必暴、穿 5 人、4 m 背后贯通熔焰）+ `G` 键步战/空中预测 9.5 m 喷气突进与骑乘 2.5 s「火龙冲锋」。
4. **AKM 火长矛 1P MW19 刺刀突刺 101 骨 60 Hz 动画（D 命中 / A 空挥无缝分支）**：
   - 经 `convert_firelance_bayonet_tracks.py` + `import_firelance_bayonet_ue.py` 将 GMA `2528829149` `v_akilo47.mdl` 的 `melee_hit_01_bayonet`（D）与 `melee_miss_01_bayonet`（A）以纯 1:1 上下臂与连续解卷绕前臂扭转（`≤2.2°/f`）导入为 `A_AKM_MW19_firelance_{hit,miss}`，前 15 帧 `f0..f14` 全 101 骨对齐至 `0.00008° / 0.000 cm`；
   - 同步接入 `AKMMW19Assets.h`、`AKMMW19Camera.inl`（Roles 13/14）、`FPSGAMECharacter.h` 与 `FPSGAMECharacter.cpp`（覆盖 G 键喷气突进与 V 键火长矛近战双入口）。
5. **AKM 火长矛 V2 3A 级特效重构升级 & 收尾 7 项 P0 联机/渲染/音频加固 + `status_effects.json` 修复**：
   - `/Game/Weapons/AKMIronSturgeon/KineticV2/` 扩至 19 份资产（1 张 1K BC7 遮罩 `T_AKM_FireLance_MachMask`〔`958 KB`、`NeverStream=False`〕+ 4 件 Non-Nanite 零碰撞网格 `960–2,096 tris` + 9 套 SM6/TSR/HWRT 零报错材质〔原生采样零 Custom `Texture2DSample`、`PS=184–294`〕+ 5 套 `UNiagaraSystem`〔`NiagaraSimCache` 实测 `28–89` 粒、`≤120` 封顶〕+ `Unitless k=7.0` 瞬闪/轮廓补光）；
   - 收尾修复 7 项 P0：① `AKMFireLanceRotorComponent.cpp` 补 `WeaponTransientFX` 标签与 `bUseAttachParentBound=false` 杜绝听房主 3P 静态锥体幽灵截获；② `AKMFireLanceKineticComponent.cpp` 补 `SimulatedProxy` 权威阶位托底、客机预测 `PulseSerial` 防旧 `OnRep` 覆盖与拒单完整回滚、骑马「火龙冲锋」隔离 1P 刺刀动作/镜头与实时 `IsSeatedOnMount()` 下马追踪；③ `FPSBallisticsComponent.cpp` 补实弹路径火长矛 3/4 档与 QBZ-191 超限 6 发躯干暴击音效；④ `ColdSteelSkillModel.cpp` 补 `ABoundCongregate` 触手分支火长矛 1~4 档物伤倍率；
   - 推送前审计补修 `Content/ColdSteelData/status_effects.json`：`akmFireLanceCrit` 与 `akmFireLanceDragon` 移入 `"effects"` 数组并补齐 `kind/group` 标准字段（修复原置顶层键导致 `StatusEffectsComponent` 读不到名称/说明的问题）。

## 2. 验证状态

- **静态规则与资产校验**：
  - `python Tools/UI/validate_modification_copy_standard.py`：**`violations=0`**（19 目录 933 改造项 + 18 附魔卷轴全通）；
  - `Content/ColdSteelData/status_effects.json` 结构校验通过（`214` 项全量位于 `"effects"` 数组）；
  - UE 5.8 `-NullRHI` 冷启资产/Nanite/LOD 审计与 D3D12 离屏实拍 + `NiagaraSimCache` 全通（永久审计回执存于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMFireLanceKineticV2_20261225/closeout_asset_audit_20261226.json`）。
- **C++ 编链状态**：
  - 本批全部源码均已成功合入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-26 10:42:40`，`96,218,112 B`，`OUR_STALE_COUNT=0`；末次收尾复编时并发会话无关文件 `Dungeons/AuthoredDungeonGenerator.cpp(1124)` 暂阻断重链，本批未触碰并行文件）。
- **未验证范围**：`runtime_tested=false`（未启动交互式 UE Editor、PIE、实机联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [传说枪身机械瞄具精造、QBZ-191 过热 V2、AKM 火长矛 V2 骑枪冲锋与 UE 5.8 3A 武器特效工程契约](../../../skills/ue5-weapon-workflow/references/legendary-irons-overheat-firelance-v2-aaa-vfx.md)
- 更新 `skills/ue5-weapon-workflow/SKILL.md`
- 更新 `skills/ue5-gmod-workflow/SKILL.md`
- 更新 `skills/ue5-fluid-vfx-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`

## 4. 同盘可逆清退归档（`LegendaryWeaponsV2Closeout_20261226`）

- 保留全部终稿 UE 正式资产、F 盘终稿可编辑 `.blend`/4-LOD FBX/2K PBR/AAAVFX 源、改前 SHA-256 回滚包（`Backup_BeforeFix` / `Backup_BeforeV2` / `Backup_BeforeAAAVFX_20261226`）、最终图标、5 份现役刺刀轨道重建输入及 16 份可复现生产/导入脚本（`Tools/Weapons/{LegendaryIronSightAudit_20261225,QBZ191OverheatV2_20261225,AKMFireLanceKineticV2_20261225}/`）。
- 其余 **303 份 / `167.20 MiB`（`175,322,557 B`）** 一次性 QA/拍图/拼板/候选预览脚本、被 AAA VFX 取代的早期 V2 锥体 FBX/Shader/旧脚本、`Work/` 日志与原始抓帧、`ArtReviews/` 全部检测截图与 GIF 已逐文件验证移动前后 SHA-256 100% 一致后同盘移入 `trash/`（**同盘归档不释放磁盘空间，`space_released_bytes=0`**，`sha256_mismatches=0`，`skipped_count=0`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/LegendaryWeaponsV2Closeout_20261226/`：`267` 文件（`105.69 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/LegendaryWeaponsV2Closeout_20261226/`：`36` 文件（`61.51 MiB`）
  - 仓库摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（`trash/` 外）：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMFireLanceKineticV2_20261225/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Weapons/LegendaryIronSights_20261225/`、UGR-2 双保合并 4 件枪身、`/Game/Weapons/QBZ191/Obsidian20261216/Heat/`、`/Game/Weapons/AKMIronSturgeon/KineticV2/` 共 19 份资产、`/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_firelance_{hit,miss}`）、技能图标 PNG（`Content/ColdSteelData/Skills/{qbz191_thermal_vent,akm_firelance_charge}.png`）、5 份本地刺刀轨道重建输入（`Work/AKMFireLanceKineticV2_20261225/{akm_skel_probe.json,firelance_hit.npz,firelance_miss.npz,firelance_camera_curves.json,import_bayonet_receipt.json}`）及 F 盘生产源/备份均仅留存本机 D/F 盘（NAS 待备份），不提交公开 Git 仓库。
- 本机宿主拆分文件 `Source/FPSGAME/FPSGAMECharacter{ActionPose,Camera,Firing,Initialization,Input,Viewmodel,WeaponState}.cpp` 的全部有效改动已精准合入 `origin/main` 对应的未拆分真源 `Source/FPSGAME/FPSGAMECharacter.cpp`；尚未合入 `origin/main` 的本机宿主专属文件（`WeaponOwnershipPreloadSubsystem.cpp`、`ColdSteelPlayerHitSettlement.cpp` 及 `FPSGunplayAnimInstance.cpp` 的 `OutgoingClip` 交叉淡出块）严格隔离不越界推送，已逐项登记于 [Integration/order.json](Integration/order.json)。
