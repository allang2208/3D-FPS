# M4/HK416 换弹精修与 3P 手臂手套修复 · M16 双传说枪身（晨曦裁决 × 星陨仪轨）及星陨核心弹药全链路收尾发布（`M16LegendaryAndReloadCloseout_20261216`）

本批公开在 `origin/main`（`c2c746dd0`）基础上完成 M4A1/HK416 换弹与 CoD 级拍击枪震屏震、3P 双手持枪待机与全套手套修复、M16A2 双传说枪身系统（「晨曦裁决 · 圣契枪身系统」&「星陨仪轨 · 精密星图枪身系统」）、专属「星陨核心」弹药全链路实装、收尾联机/性能/LOD 加固、4 处领域 SKILL 沉淀与 **5,494 份 / 2,266.35 MiB** SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，基于 `origin/main` 独立隔离工作区发布，零夹带并行会话未发布改动）：

1. **M4A1 / HK416 弹匣 6-DOF 配准、V9/V10 CoD 级极速鞭拍/枪震屏震与 3P 待机及手套修复（`M4HK416ReloadFix_20261214` / `ThirdPersonIdleAndGlovesFix_20261214`）**
   - **保原手势 6-DOF 空隙配准 + 240 Hz 零跳变回待机**：100% 保留已认可原版抓握手势，通过 `ShellFrame` 6-DOF 配准与 M4 `+1.3 cm` 前移彻底消除换弹未抓到弹匣问题；空仓拍击前移至 `f116 (1.9333 s)`、压缩至 `3.2 f (53.3 ms)` 极速鞭拍（`478 cm/s` @240Hz），延长拍后阻尼枪震至 `0.52 s` 并以 `converge_tail_to_idle` 使全 30 条轨道末帧对各握把族待机误差 `<= 0.0004°`。
   - **CoD 级直连主链枪震/屏震（`M4HK416BoltSlapPresentation.h`）**：直连 `FirstPersonCamera`（旁路 `Exp(-18*Dt)` 缓动 + FOV 冲击）与 `AKMViewmodel` 刚体 `GripPivot`，停用竞争旧 `AdditiveOffset` 消除 `40–70%` 相消；同步手术替换 `SK_HK416_SilentHunter_Manny` 坍塌手臂槽为活体 `BareSkinV9` 并重烘 8 份 `DA_*` 前臂扭转增量。
   - **3P 双手持枪待机清隙与 1P/3P 持枪手套消失根治**：补齐 `SK_Super90_V7`/`SK_M249_V7` 枪托触点与 `Super90` 准星上轴、3P 连续 `RifleReloadSolverAlpha` 衔接、修复 `A762EMRail`/`AKMRedRidge`/`M4FrostArcane`/`HK416SilentHunter` 1P 换身误藏手臂槽及 `modular_outfits.json` `SK_SVCH_Replacement` / Kaitlin 配置。
2. **M16A2 传说枪身 #1「晨曦裁决 · 圣契枪身系统」（`M16DawnVerdict_20261214`）**
   - **Pass-5 精雕 CAD + 活体 `RefSkeleton` 修复 + 单下导轨去环**：暖象牙白陶瓷与香槟古金镶边 + 24 切面金色晶石核心 + `BVHTree` 法线锁根治提把 1P 漏空；活体克隆 `SK_M16_Manny` `RefSkeleton` 根治 1P 五指拉爆入镜（冷启回读 `bone_diffs=0/108`、4 LODs）；M16 改为单下导轨战术位（`M16BottomRailMount`），5 款去环前握把升级为 3 级 Non-Nanite LOD（`100%/48%/20%`）。
   - **被动、长按全自动三连发与权威联机「圣律共鸣」/ 3.5 m「圣辉净化波」**：有效射程 `+25%`、后坐力 `-20%`、稳定性 `+20%`、物理伤害 `+15%`，长按左键全自动三连发；完整三连发命中叠 1 层「圣律」（上限 5 层，每层 5 s 独立单层递减，每层暴伤 `+5%` / 组间间隔 `-10%`）；满 5 层下一轮完整三连发命中零耗蓝引爆水平悬浮 `3.5 m` 圣辉净化波（`75 + 1.15×MATK + 4.20×INT + 2.10×WIS`，随武器强化 `+8%/级` + `15%` 魔穿，伤害 `25%` 治疗范围内全部存活友方，10 s CD，就绪散热孔耀眼金光 / 冷却暗淡）。
3. **M16A2 传说枪身 #2「星陨仪轨 · 精密星图枪身系统」& 专属「星陨核心」弹药（`M16AstralOrrery_20261215`）**
   - **V4 无补偿器方形光导枪管 + 三轴陀螺环防剔除 + 3-LOD 升级**：共享 `SK_M16_Manny_Skeleton` 与纯净 `BareSkinV9` 裸臂（4 级 LOD），6 件旋转核心/三环/流光弧改设 `bUseAttachParentBound=false` + `SetBoundsScale(14.0f)` 彻底根治 UE 5.8 视锥剔除消失，4 件高模旋转环升级 3 级 Non-Nanite LOD（3P `-82%` 面数）。
   - **「星图五联齐射」×「星陨超载电浆炮」× V3 掌拍换核 × 重低音/3A 体积电浆爆炸**：修复死键 `physical_attack_mult → physical_damage_mult: 1.15`；轻点 5 弹正方形四角+中心齐射（`0–50 m` 零扩散，`>50 m` 解析渐进散布）；长按 `1.5 s` 零耗 5.56mm 发射电浆炮（`(220 + 2.80×MATK + 7.50×INT + 3.50×WIS) × (1 + 0.08×强化等级)` + `15%` 魔穿 + 直击要害必暴），配备 4 发射器 Niagara + 暗核火山烟 3.8 m 蓝等离子爆炸、16 轨 48 kHz 军工重低音及 V3 掌心正中（`0.0016 mm` / BVH 0 重叠）`100 ms` 掌拍替换动作 + CoD 直连抖动（`M16AstralCoreSwapPresentation.h`）。
   - **专属「星陨核心（`astral_orrery_core`）」弹药全链路 & P0 联机加固**：占背包 `1×1`、最大堆叠 `100`、严格不进弹药带，枪械工作台「特殊核心弹药」配方 `craft_astral_orrery_core`（魔法粉尘 `×10` + 魔晶锭 `×1`），地面掉落模型 `SM_M16Astral_CoreAmmo`（3-LOD `11,616/5,228/2,090` tris、球形碰撞、`+0 MB` 显存复用材质）；全场景严格每发消耗背包 1 颗核心（不吃 `HasInfiniteReserveAmmo()` 豁免），0 核心静默锁止仅播锁扣音与 HUD 计数（不弹提示栏）；服务端扣客机核心同步递增 `++Next.CampfireInventoryRevision` + `NotifyWarehouseUpgradeCommitted()` 根治 2 s `TickUpload` 刷弹漏洞，补齐 `ServerFireAstralPlasma` NaN 消毒与晚进 3P 环重建。
4. **领域 SKILL 沉淀与 SHA-256 退役清理**
   - **SKILL 沉淀（4 处）**：新增 [m16-legendary-chassis-and-core-ammo.md](../../../skills/ue5-weapon-workflow/references/m16-legendary-chassis-and-core-ammo.md)（登记于 `skills/ue5-weapon-workflow/SKILL.md`）、新增 [reload-palm-slap-and-coreswap-shake.md](../../../skills/ue5-fps-arms-animation/references/reload-palm-slap-and-coreswap-shake.md)（登记于 `skills/ue5-fps-arms-animation/SKILL.md`）、`skills/ue5-multiplayer-netcode/SKILL.md` 新增第 42 条、`skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md` 同步补录。
   - **退役清理**：[cleanup-summary.json](cleanup-summary.json) 记录同盘移入 `trash/M16LegendaryAndReloadCloseout_20261216/` 共 **5494 份 / 2266.35 MiB**（D 盘 2641 份 / 663.95 MiB，F 盘 2853 份 / 1602.40 MiB，`sha256_mismatches=0`，清除 181 个空目录），完整逐文件 SHA-256 清单持久化于 `F:/FPSGAMEData/ArtProduction/StorageLayout/M16LegendaryAndReloadCloseout_20261216/cleanup-manifest.json`。

---

## 本机二进制资产、编译校验与恢复边界（不随公开源码推送）

- **正式 UE 5.8 资产（F 盘 `Content`，`DefaultGame.ini` 100% AlwaysCook 覆盖）**：
  - `/Game/Weapons/M16A2/DawnVerdict_20261214/`（`SK_M16_DawnVerdict_Manny` 4 LOD / `bone_diffs=0`、5 套 SM6、9 张贴图、7 件 VFX 网格 + 7 材质 + 2 贴图、5 条 48kHz WAV + 衰减）与 `/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_*`（5 款去环 3-LOD 前握把）
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/`（UE 5.8 `-NullRHI` 冷读全检 **65/65 资产 `PROBLEMS=[]`**：`SK_M16_AstralOrrery_Manny` 4 LOD、4 件 3-LOD 旋转环/核心 + 2 件流光弧 + 3-LOD `SM_M16Astral_CoreAmmo`、8 套枪身 SM6、6 张 4K PBR、8 件 VFX 网格 + 11 套 VFX 材质 + 3 张 2K 贴图 + `NS_M16Astral_PlasmaExplosion`、16 条 48kHz WAV + 衰减/并发、`A_M16_Astral_CoreSwap`）
  - `/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny`（活体 `BareSkinV9` 换臂 4 LOD）及 32 份 M4A1/HK416 240 Hz 换弹序列 + 8 份重烘 `DA_*`
  - UI 图标 PNG（D 盘 `Content/ColdSteelData/`，按 `.gitignore` 留本机）：`Icons/astral_orrery_core.png`、`Icons/ue_m16a2_m16a2_{dawn_verdict,astral_orrery}_system.png`、`AttachmentIcons20260913/{,FramedFirearms/}ue_m16a2_receiver_m16a2_{dawn_verdict,astral_orrery}_system.png`
- **保留的本机可编辑制作源（F 盘）**：
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4HK416ReloadFix_20261214/`（`AuthoredTracks240Hz_V9/`、`author_summary_v9.json`、`solved_mag_grips_v5.json`）及 `ArtProduction/M4HK416ReloadFix_20261214/publish_receipt.json`
  - `F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/` 与 `SourceAssets/Weapons/M16DawnVerdict_20261214/`（`.blend`、FBX、PBR、V2 概念定稿、VFX/音频母带与回执）
  - `F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/` 与 `SourceAssets/Weapons/M16AstralOrrery_20261215/`（4 份 `.blend`、FBX、PBR、V4 概念定稿、VFX/16 轨音频母带与全部 10 份回执）
- **编链校验与运行状态**：
  - `FPSGAMEEditor Win64 Development` 零错编链写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-16 00:07:41`，`BUILD_EXIT=0`，`STALE=0`）。
  - `runtime_tested=false`，未启动交互式 UE/PIE；NAS 备份待纳入常规备份批次。

---

## 与 `origin/main`（`c2c746dd0`）并行基座边界说明

为严格保证公开 `origin/main` 零夹带并行会话未发布改动（如 `FPSGAMECharacter` 多文件拆分、`ArtisanRefit` 改枪重构、`ASH12Eclipse/RoseLine`、`RootseerLord`、护甲套装与移速调整等），本提交在独立隔离工作区中仅提交 100% 纯属本阶段的新建文件、纯本轮修改文件及精确手术合入 `origin/main` 的共享文件片段；下列依赖本机未发布并行宿主结构的壳体挂点已登记精确 SHA-256 于 [Integration/host-integration-manifest.json](Integration/host-integration-manifest.json)，待对应并行基座合入 `origin/main` 后零冲突合流：
- `FPSGAMECharacter.cpp`、`FPSGAMECharacter{Camera,Viewmodel,Input,Firing,ActionPose,ReloadInput,WeaponState,Profile}.cpp`
- `Characters/FPSBodyRifleArmSolver.inl`、`Characters/FPSPlayerBody{AnimInstance,Equipment,Actions}.cpp`、`Characters/FPSModularOutfitComponent.cpp`
- `Multiplayer/ColdSteelPlayerHit{Settlement,Validation}.cpp`
- `Weapons/GunsmithSystem.cpp`、`Weapons/WeaponOwnershipPreloadSubsystem.cpp`
- `UI/ColdSteelCrosshair.cpp`、`UI/ColdSteelProfilePawn.cpp`、`UI/M4Gunsmith{Layout,SelectedDetails}.cpp`、`UI/ArtisanRefit{Bench,Projection}.cpp`
