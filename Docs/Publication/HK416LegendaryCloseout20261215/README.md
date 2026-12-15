# HK416 双传说枪身系统（寂静猎手 × 液压重锤 V5）全链路实装、联机加固、SKILL 沉淀与退役归档（`HK416LegendaryCloseout20261215`）

本批公开在 `origin/main`（`b68ca8de5`）基础上完成 HK416 两款传说枪身系统全链路交付、全景收尾 6 组 P0 联机/性能加固、3 处领域 SKILL 沉淀与 93 份 / 911.50 MiB SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，基于 `origin/main` 独立隔离索引发布，零夹带并行会话未发布改动）：

1. **HK416 传说枪身系统「寂静猎手消音一体化系统」（`HK416SilentHunter_20261214` V7）**
   - **V7 方案 A 纯叠加脉冲光带与 DLC 清漆**：移除 4 组实心灯条，全部 10 处 CNC 黑槽换装 3 层无厚度纯叠加光带载片（`600` tris，全模型 `16,328` tris、`degen=0`），`M_HK416_SilentHunter_Emissive`（`BLEND_Additive` + `MSM_Unlit` `202 PS / 2 samplers`）驱动贯通扫波 + 开火冲波 + 1P ADS `44%` 防晃眼 + 状态光效联动（隐身 `0.0` / 无充能或冷却深琥珀余烬 `0.24` / 就绪炽烈橙金脉冲 `1.65`）；配 6 套 `MSM_CLEAR_COAT` DLC 清漆与 1P/3P 拟态晶体折射隐身材质 `M_HK416_SilentHunter_Cloak`（支持 `SkeletalMesh/MorphTargets/Clothing`）。
   - **护木侧挂锁定与传说后托 V3 去衔接块同轴直连**：锁定隐藏 `muzzle`/`tactical`/`tactical_secondary` 三槽；专用后托 `SM_HK416_SH_LegendaryTacticalStock` 剥离前端 25 件冗余转接/快锁块并同轴直连机匣尾环（`110.5k → 38.7k → 13.3k → 4.4k` 4 级 Non-Nanite LOD、`0` 碰撞、创建期直禁 HWRT/DF/GI）。
   - **基础数值与专属 G 键主动技「猎手」×「现身」**：`有效射程 -25%`、`射速 -15%`、`伤害 +35%`、`后坐力 -25%`、`稳定性 +15%` + 一体消音（枪口前移 `+14.526 cm`、`0.12×` 枪口焰、AI 降噪）；击杀敌方储存 `1` 次充能（上限 `3` 次），按 `G`（共享固定 G 槽，消耗品式右上角 `0..3` 单数字 + 65% 单层黑遮罩倒计时 + `1254×1254` Cold Steel 拉丝银图标）主动进入 `10 s` 1P/3P 光学隐身（移速 `+20%`、AI `IsStealthedActor` 脱战）并立即开启 `5 s` CD（隐身期间不可重入）；任意攻击/施法先破隐再算伤并授予 `5 s` 可刷新「现身」（攻/魔攻 `+50%`、暴伤 `+25%`）。
2. **HK416 传说枪身系统「液压重锤重工系统」（`HK416HeavyHydraulic_20261214` V5）**
   - **V5 航空级 CNC 长枪管建模与 4K Cycles OptiX 真烘焙 PBR**：3D 斜坡收口航空前罩配双室坦克制退器、整体延长 `+85 mm` 长枪管与护木（`160` 孔 16 边彩虹烧蓝钛管护套 + 12 槽热红内管芯〔修复 DX UV 令外露螺纹恒冷〕+ 前准星前移 `+90 mm`）、平齐一体式机匣-护木夹环衔接件（`0.8 mm` CNC V 槽 + 微珠喷砂 7075-T6 半金属材质 + `Back_Rail_low` 亮度融合）、双联往复镀铬液压活塞杆（WPO `-1.15/-1.95 cm` 严守前后轭环限位）与熔金动能光束网格 `SM_HK416_HeavyHydraulic_Beam`（`604` tris Additive）。
   - **开放枪口槽延长契约与洁净 `BareSkinV9` 裸臂**：锁定隐藏双战术槽并**保留开放 `muzzle` 槽**，通过 `HK416HeavyHydraulic::{BarrelExtensionCM=8.5, MuzzleForwardOffsetCM=10.73}` 自动前移外挂消音器/制退器与裸管枪口焰/光束发射点，并同步拷贝活体 `SK_HK416_Manny` 洁净 `BareSkinV9` 裸臂（槽 `[9,10,11]`）重建 4 级 LOD（Jason + Kaitlin `modular_outfits.json` 同步）。
   - **基础数值、被动「液压稳压」与专属 G 键「重穿模式」**：`物理伤害 +30%`、`护甲穿透 +15%`、`换弹速度 +15%`；每连射 `5` 发叠 `1` 层「液压稳压」（上限 `6` 层，每层后坐力 `-5%` / 护甲穿透 `+5%`，停火 `5 s` 逐层衰减）；按 `G` 发动 `15 s`「重穿模式」（结束后 `15 s` CD）：冻结稳压衰减、射速硬锁 `300 RPM`、伤害 `+500%`（`6.0×`），每发化为加粗熔金穿甲热弹（穿透 `5` 目标、每发造成武器伤害 `50%` 的固定韧性伤害、命中已破韧目标暴击伤害 `+50%`、近战打击音效 `S_MeleeHit_Quick` 本机 2D + 远端 3D Multicast）。
3. **全景收尾 6 组 P0 加固、领域 SKILL 沉淀与 SHA-256 退役清理**
   - **6 组联机/专服/性能 P0 加固**：
     1. `ColdSteelGenericLaunch.cpp` & `ColdSteelPlayerHitValidation.cpp`：为重穿模式补齐 `Launch.Trajectory` + `+5` `MaxTargets` 与穿透活体 LOS 白名单（根治客机 5 目标穿透被误判 `los blocked`）。
     2. `HK416HeavyHydraulicComponent.{h,cpp}`：补 `bLocalPredictedCuePlayed` 防确认 `OnRep` 双播、`bReceivedInitialState` 防晚进幽灵音效、GC 持有 `Cached3DAttenuation`（`2800 cm`）解决复用近战音 `attenuation=null` 全图爆响、手持改判 `!ActiveProductionTool() ? ActiveFirearm() : nullptr`、补 `TickComponent` 死亡守卫与瞬闪点光 `MaxDrawDistance=4500 / Fade=800`。
     3. `HK416SilentHunterPulseComponent.{h,cpp}`：补 `bReceivedInitialState`（晚进静默应用 3P 隐身不播幽灵音画）、`NotifyStatusTilesIfChanged` 守卫 `IsLocallyControlled()`、GC 持有 `Cached3DAttenuation`（`2400 cm`）覆盖 `S_M27_Cloak*`。
     4. `M4MuzzleVisual.cpp`：移除 HK416 同款枪口早退，确保多口径消音器在原厂 ↔ 液压重锤长枪管间切换必重算 `0 / +8.5 cm` 挂点。
     5. `HK416Attachments.cpp` & `SkeletonStockVisual.cpp`：创建期直设 `bVisibleInRayTracing=false`、`bAffectDistanceFieldLighting=false`、`bAffectDynamicIndirectLighting=false`。
     6. `gunsmith.json`：文案同步 `120 孔 → 160 孔`。
   - **领域 SKILL 沉淀**：
     - 新增 `skills/ue5-weapon-workflow/references/hk416-legendary-chassis-stealth-and-hydraulic.md` 并在 `skills/ue5-weapon-workflow/SKILL.md` 登记入口；
     - 在 `skills/ue5-multiplayer-netcode/SKILL.md` 新增第 40 条多目标穿透 `Trajectory` 校验与主动 G 槽枪身组件双端同步铁律；
     - 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`。
   - **退役与临时文件归档**：`cleanup-summary.json` 记录同盘移入 `trash/HK416LegendaryCloseout20261215/` 共 **93 份 / 911.50 MiB**（D 盘 1 份 / 0.01 MiB，F 盘 92 份 / 911.49 MiB，`sha256_mismatches=0`，移除 7 个空目录），完整 SHA-256 恢复清单留存于 `F:/FPSGAMEData/ArtProduction/StorageLayout/HK416LegendaryCloseout20261215/cleanup-manifest.json`。

---

## 本机二进制资产、编译校验与恢复边界（不随公开源码推送）

- **正式 UE 5.8 资产（F 盘 `Content`，`DefaultGame.ini` 100% Cook 覆盖，UE 5.8 `-NullRHI` 全量实测 4/4 模型、11/11 流送贴图、18/18 SM6 材质合规）**：
  - `/Game/Weapons/HK416/SilentHunter_20261214/`（`SK_HK416_SilentHunter_Manny` 4 LOD、`SM_HK416_SH_LegendaryTacticalStock` 4 LOD `110.5k→4.4k`、`DA_HK416_SilentHunter_LODSettings`、8 套 SM6 含 Cloak、4 张流送贴图）
  - `/Game/Weapons/HK416/HeavyHydraulic_20261214/`（`SK_HK416_HeavyHydraulic_Manny` 4 LOD、`SM_HK416_HeavyHydraulic_Beam` 1 LOD `604` tris Additive、`DA_HK416_HeavyHydraulic_LODSettings`、10 套 SM6、7 张 4K/2K 流送贴图）
  - 图标资产（D 盘 `Content/ColdSteelData/`，按 `.gitignore` 不入公开源码库）：`Skills/{silent_hunter_stealth_cold_steel,hk416_heavy_pierce_cold_steel}.png`、`AttachmentIcons20260913/{,FramedFirearms/}ue_hk416_receiver_hk416_{silent_hunter,heavy_hydraulic}_system.png`、`Icons/ue_hk416_hk416_{silent_hunter,heavy_hydraulic}_system.png`
- **保留的可编辑源与参考图（F 盘本机）**：
  - `F:/FPSGAMEData/ArtProduction/HK416SilentHunter_20261214/`（`HK416_SilentHunter_V7_Editable.blend`、`HK416_SH_LegendaryTacticalStock_Editable.blend`、FBX、纹理、回执）
  - `F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/`（`HK416_HeavyHydraulic_V1_Editable.blend`、`Reference/ConceptF_ValkyrieHeavyIndustry.jpg`、FBX、4K/2K 纹理、回执）
- **编链校验与运行状态**：
  - `FPSGAMEEditor Win64 Development` 零错零警告编链写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-15 09:41:14`，`BUILD_EXIT=0`，`STALE_COUNT=0`）。
  - `runtime_tested=false`，未启动交互式 UE/PIE；NAS 版本待纳入备份。

---

## 与 `origin/main`（`b68ca8de5`）并行基座边界说明

为严格保证公开 `origin/main` 零夹带并行会话未发布改动（如 `FPSGAMECharacter` 多文件拆分、`ArtisanRefit` 改枪重构、`M16DawnVerdict`、`LanternHusk`、`HedgeMaze`、`M4HK416ReloadFix` 等），本提交在独立隔离索引中仅提交 100% 纯属本阶段的新建文件、纯本轮修改文件及精确手术合入 `origin/main` 的共享文件片段；下列依赖本机未发布并行宿主结构的壳体挂点已登记精确 SHA-256 于 `Integration/host-integration-manifest.json`，待对应并行基座合入 `origin/main` 后零冲突合流：
- `FPSGAMECharacter.cpp`、`FPSGAMECharacter{Input,Firing,Profile}.cpp`
- `ColdSteelPlayerHitValidation.cpp`、`ColdSteelPlayerHitSettlement.cpp`、`ColdSteelPlayerSpellCast.cpp`
- `FPSCombatHealthComponent.cpp`、`FPSPlayerBody{Actions,Component,Equipment}.cpp`
- `GunsmithSystem.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`
- `ColdSteelQuickSlot.cpp`、`M4GunsmithLayout.cpp`、`M4GunsmithSelectedDetails.cpp`、`ArtisanRefitBench.cpp`
