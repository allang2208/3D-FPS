# A762 V2.0/双传说枪身、AKM 魔晶护盾/火长矛 R23 与全自动枪械开火卡顿根治收尾发布归档（`LegendaryWeaponsStutterCloseout20261213`）

本批公开 2026-12-09 至 2026-12-13 期间完成的 A762 V2.0 全枪与弹匣重构、A762 两款传说级枪身改造、AKM 两款传说级枪身升级与更名、全枪身切换零残留修复、全自动枪械开火卡顿全链路根治以及全对话收尾联机/性能/资产审计成果（仅限本轮范围，已剥离本地工作区中其他并行会话的未推送改动）：

1. **A762（`ue_a762`）V2.0 精雕重构、40 个配件减面补全 LOD 与消音音效 V2（`A762V2_20261209`）**
   - `Tools/A762V2_20261209/` 与 `SourceAssets/A762V2_20261209/README.md`：重构 `SK_A762_Manny`（总面 `293,972 → 73,238`，材质槽 `25 → 9`，4 级 LOD，剥离 8K 遗留引用省 `~96 MB` 显存），40 个 StaticMesh 配件总面 `2,030,638 → 675,014`（`-66.8%`）补齐 3–4 级 Non-Nanite LOD 并修复 3 张 `T_A762_R06_*_N` 法线组误标；同步 `modular_outfits.json`（`[20,21]→[7,8]`）、`DefaultGame.ini` 常驻 Cook 与纤薄折叠机瞄（`Z=11.104 cm` 零误差准线）；消音开火母带工具 `author_a762_suppressed_audio.py` / `import_a762_suppressed_ue.py` 公开脚本（用户提供录音原件与衍生母带按许可边界仅留本机）。
2. **A762 全系弹匣 V2.0 精雕与 2K PBR 升级（`A762MagsV2_20261209`）**
   - `Tools/A762MagsV2_20261209/` 与 `SourceAssets/A762MagsV2_20261209/README.md`：升级 40 发瓦楞余弹窗扩容匣（`6,525` 面 / 2 槽 / 4 LOD）、60 发冲压钢大弹鼓（`13,912` 面 / 2 槽 / 4 LOD）与工作台 30 发组装弹匣（`2,392` 面 / 1 槽 / 3 LOD），接入 16 张 2K 流式 PBR 与 `M_WeaponSurface` 雨水兼容。
3. **A762 传说枪身 #1「电磁加速导轨枪机系统（`a762_em_rail_system`）」V2.3（`A762EMRail_20261209`）**
   - `Tools/A762EMRail_20261209/` 与 `Source/FPSGAME/Weapons/A762EMRail.{h,cpp}`：全无外露线缆航空级 CNC 叠甲、2×2 斜纹碳纤骨架护木、独立裸铜线圈槽、20° CNC 喇叭口弹匣井、无透光缝握把/流线枪托尾座与全枪暗钛材质统一；新增 `FGunsmithStats::FirearmArmorPenetration`（`+20%` 护甲穿透）、`+45%` 初速、`+30%` 射程、`-15%` 后坐力；新增 `UFPSLightningComponent::TriggerWeaponProcLightning` 与 `A762EMRail::HandleBulletHit` 服务端权威暴击 10%（50% 伤）/击杀 100%（100% 伤）零蓝耗零冷却闪电触发；接入 1P/3P 枪管电弧与青蓝电磁光束。
4. **A762 传说枪身 #2「魔力紫水晶能量系统（`a762_amethyst_energy_system`）」V4.4、标准装备栏图标同步与全枪身切换零残留修复（`A762Amethyst_20261209`）**
   - `Tools/A762Amethyst_20261209/` 与 `Source/FPSGAME/Weapons/A762Amethyst{,Component}.{h,cpp}`：5 个定制硬表面槽 + 4 槽原厂保留 + 2 槽裸手（严格 2 UV，4 LOD Non-Nanite，清理 21 个 V3 孤儿资产瘦身 `12.93 MB`）；实现 0 层 `-1% MaxMP/s` 扣蓝、击杀叠加至多 20 层 `600s`（切枪保层、死亡/到期/拆改清空）、5/10/15/20 层里程碑增益、写实碎晶枪口焰/上机匣 5 孔过载冷紫雾/弹匣井导能环换弹传导与联机 3P 过载同步；
   - 修复 A762 标准 `800×320` 装备栏图标与改枪实时同步（`GunsmithSystem::Apply`、`ColdSteelWeaponIcons`、`ColdSteelWeaponIconCatalogCommandlet`、`ColdSteelInventoryWidget`、`ColdSteelItemTooltip`）；
   - 根治枪身切换残留：`A762EMRail::Apply` 与 `AKMBlackFalcon::SetFactorySightPose` 换骨骼前按 `MaterialSlotName` 清理武器 `OverrideMaterials` 并仅保留 1P 手臂覆盖与各 LOD 隐藏段，`AKMBodyExterior::Apply` 全量清扫重复外壳，`M4DrumVisual`/`FPSPlayerBodyEquipment` 过滤 `WeaponTransientFX`，`M4GunsmithPreview` 同步骨骼后重置全 LOD 隐藏段。
5. **AKM 传说枪身「魔晶护盾系统（`black_falcon_chassis` R6/R6.2）」全链路交付与更名**
   - `SourceAssets/AKM/BlackFalconR6/` 与 `Source/FPSGAME/Weapons/AKMGunShieldComponent.{h,cpp}`：正式更名为「魔晶护盾系统」（保留 `id="black_falcon_chassis"` 存档兼容）；五排刻面宝石晶簇 + 3 层内部折射着色器；1P 全屏曲面科幻护目罩（`SM_AKM_GunShield_1P`）+ 3P 八角弧盾（`SM_AKM_GunShield_Arc`），ADS 自动展开/收起、服务端权威正面 180° 拦截、`MaxHP = floor(50 + 精神 × 6)`、4.5 s 脱战 `+8%/s` 缓充、碎盾 4.4 m 魔晶震爆与 6 s 锁定、持续受击/临破联机同步猩红告警（`DangerRedByte`）；`ColdSteelStaminaHUD.cpp` / `ColdSteelResourceMeter.{h,cpp}` / `ColdSteelVitalsSlate.h` 落地体力条同款下方枪盾能量条（含残影拖尾与红警联动）；修复 `FPSWeaponFXComponent::PrewarmShotFX` 悬空 `ReleaseTracer` 崩溃。
6. **AKM 传说枪身「火长矛枪身系统（`iron_sturgeon_red_ridge` R23）」更名、全长 CNC 导轨/枪口精修、去挂片专用后托与 4 级 LOD 升级**
   - `SourceAssets/AKM/IronSturgeonR23_SeamPolish/` 与 `Source/FPSGAME/Weapons/AKMRedRidge.{h,cpp}` / `SkeletonStockVisual.cpp`：正式更名为「火长矛枪身系统」（保留 `id="iron_sturgeon_red_ridge"` 存档兼容）；修复双 UV 塌缩并精修全长 MIL-STD-1913 CNC 导轨与八角枪口套筒；保留原版平直 `R15` 尾桥，专建 5 份去方形转接片专用后托（`SM_AKM_RR_*Stock`，零影响原厂 AKM 与魔晶护盾系统，用户确认 5 款原厂共享后托留待后续批次再做）；全量 7 份 R23 静态网格补齐 4 级 Non-Nanite LOD（`ScreenSize [1.0, 0.35, 0.14, 0.05]`，`build_r23_lods.py` 同步固化入 `import_r23_all.py`）。
7. **全自动枪械开火卡顿全链路根治、收尾审计 P0 联机/性能加固、SKILL 沉淀与 SHA-256 退役清理**
   - 覆盖 AKM / A762 / M4A1 / HK416 / QBZ-191 / ASH-12 / M16A2 自动 / LMG201 / PKM / M249 / G18 单双持 / Saiga-12K：`FPSWeaponFXComponent::PrewarmShotFX` 预热扩池与零连射期 Niagara/StaticMesh/MID/光源分配，`FPSWeaponTracers` 曳光灯脏检查与消除连射期每帧 CVar 字符串解析，`FPSPlayerBodyGunEffects` 远端 4 声道轮转池（零每发 `NewObject<UAudioComponent>`），1P `FireVoices` 3→6 声道，`FPSWeaponEmission` 弹壳碰撞子步上限 `64→4`，`FPSGAMECharacter` / `FPSBallisticsComponent` / `PistolDualWieldCombat` 单发 `Snapshot` 去重并根除双持 G18 逐发全图 `TActorIterator` 扫描，`FPSMeleeLightningComponent` + `FPSLightningArc` 收敛 7 Hz 反复生灭点光源为单一持久 `BladeLight`，`FPSImpactFXSubsystem` 10 个弹着点 ISMC 关闭 HWRT/Lumen；
   - 收尾审计修复全部 P0：`UA762AmethystComponent` 增加 SimulatedProxy 单例防护与公开 `HandleOwnerDeath()` 接入 `FPSCombatHealthComponent::ApplyPlayerDeath()`（0 ms 清层且死亡不重刷 Profile）+ 双重专用服铁墙；`UAKMGunShieldComponent` 增加 `bReceivedInitialState` 防 Late-Join 幽灵特效、`ServerSetADSState` / `TickAuthority` 服务端动作态强校验、MID 标量脏缓存、3P 弧盾 `CullDistance=5000 cm` 及空闲动态降频 Tick；
   - 沉淀 4 份领域 SKILL 文档：`skills/ue5-weapon-workflow/references/legendary-receiver-swap-and-fullauto-stutter.md`、`skills/ue5-weapon-workflow/SKILL.md`、`skills/ue5-multiplayer-netcode/SKILL.md`（新增规则 #36）、`skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`；
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/LegendaryWeaponsStutterCloseout20261213/` 的 **264 份文件（`412.97 MB`，`sha256_mismatches=0`）**。

> **构建与验证状态（本机完整宿主）**：最新 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-13 17:45:05`，`BUILD_EXIT=0`，`STALE=0/5`）；`-NullRHI` 独立重载审计验证 R23 全部 7 份静态网格 4 LOD 生效（`R23_LOD4_Receipt.json` & `closeout_asset_audit_v2.json`）、A762 V2/Mags/EM-Rail/Amethyst 与 AKM R6.2/R23 全部 D3D12 实拍验收通过；交互式 UE/PIE 为 `runtime_tested=false`，待实机复验。

---

## 本机二进制资产、许可隔离与恢复边界（不随公开 Git 推送）

- **用户提供音频原件与衍生母带（严格许可隔离，仅存本机，不入公开 Git）**：
  - `D:/FPS3D/FPSGAME/SourceAssets/A762SuppressedAudio20261209/`（用户提供的 30 发连发音频及 4 条衍生单发 WAV 母带，导入目标 `/Game/Weapons/RifleSuppressedAudio20261015/A762/S_A762_Suppressed_01..04`，旧包备份于 `F:/FPSGAMEData/ArtProduction/A762SuppressedAudio20261209/`）。公开 Git 仅收录母带处理与 UE 导入脚本（`Tools/A762V2_20261209/{author_a762_suppressed_audio,import_a762_suppressed_ue}.py`）。
- **正式 UE 5.8 二进制资产（保留于本机 F 盘 `Content`，由 `Config/DefaultGame.ini` 覆盖常驻 Cook）**：
  - `/Game/Weapons/A762/V2_20261209/`（V2 主枪/弹匣贴图与材质、`/EMRail/`、`/Amethyst/`）与原位更新的 `/Game/Weapons/A762/Integrated20260920/SK_A762_Manny`、`/Game/Weapons/A762/Accessories05/`、`/Game/Building/GunAssemblyCatalog20260928/a762/SM_GA_a762_magazine`
  - `/Game/Weapons/AKMBlackFalcon/`（`R3/SM_AKM_BlackFalcon_Exterior` 4 LOD + `R6/Surface/*` + `R6/GunShield/SM_AKM_GunShield_{1P,Arc}` & `M_AKM_GunShield_Arc`）
  - `/Game/Weapons/AKMIronSturgeon/`（`R6/SM_AKM_RedRidge_Exterior`、`R19/SM_AKM_RedRidge_OpticClear` 及 `R23/Stocks/SM_AKM_RR_*Stock` 全 7 份 4 LOD 网格）
  - 改枪台与装备栏图标 PNG 保留本机 `Content/ColdSteelData/{Icons,AttachmentIcons20260913}/`，可由本批脚本与 `-run=ColdSteelWeaponIconCatalog -Definition=ue_a762 -WithBodyVariants` 一键重生成。
- **保留的可编辑源件、改前备份与验收回执（位于本机 F 盘 `ArtProduction`）**：
  - `F:/FPSGAMEData/ArtProduction/{A762V2_20261209,A762MagsV2_20261209,A762EMRail_20261209,A762Amethyst_20261209,A762SuppressedAudio20261209}/`
  - `F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R6_Release/`（含 `Before/` 备份与 `import_receipt.json`）
  - `F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R23_RailSeamPolish/`（含 `Before/` 备份、`R23_UE_ImportReceipt.json`、`R23_LOD4_Receipt.json`、`closeout_asset_audit_v2.json`）
- **退役清理记录（`trash/` 本身不入公开 Git）**：
  - D 盘隔离目录：`D:/FPS3D/FPSGAME/trash/LegendaryWeaponsStutterCloseout20261213/`（`39` 文件 / `2.04 MB`，废弃 `SourceAssets/AKM/FireLanceR22/`、一次性 QA/审计脚本、`__pycache__` 及单轮日志）
  - F 盘隔离目录：`F:/FPSGAMEData/trash/LegendaryWeaponsStutterCloseout20261213/`（`225` 文件 / `410.93 MB`，废弃 `R22_FireLance` 模型/贴图、6 组对话审片板、已替代的 V3 紫水晶烘焙中间体、`.blend1` 及旧版枪盾草稿）
  - 隔离外逐文件 SHA-256 恢复清单：`F:/FPSGAMEData/ArtProduction/StorageLayout/LegendaryWeaponsStutterCloseout20261213/cleanup-manifest.json`（摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)）

---

## 与 `origin/main` 并行拆分边界说明

本提交基于隔离临时索引直接构建于 `origin/main` 之上，严禁夹带本地工作区中尚未入库的并行会话结构（如 `FPSGAMECharacter{Firing,ActionPose,AssetsAudio,Initialization}.cpp` 拆分、`WeaponOwnershipPreloadSubsystem` 子系统、工匠改件/马具/裁缝/火把/仓库升级等）。以下 3 处依赖未入库并行基座的微钩子已在本机完整宿主生效并编入 `UnrealEditor-FPSGAME.dll`，本公开提交按 `origin/main` 结构保持 100% 自洽，待对应基座批次推送时自然合入：

1. **`FPSGAMECharacter.cpp` 单体映射**：本地工作区已将角色构造、开火、音频与换弹机械音拆分为独立 `.cpp`，而 `origin/main` 仍为单体 `FPSGAMECharacter.cpp`。本提交已将 4 处本轮改动（构造期 `UA762AmethystComponent`/`UAKMGunShieldComponent` 与 6 声道 `FireVoices`、开火期 `WeaponTracerStyle`/`NotifyShot`/`Snapshot` 去重/`Ballistics->Launch`/`OnShotAtMuzzle`、换弹 `EmitMechanicalCue` 的紫水晶弹匣卸装传导通知）精准落入 `origin/main` 的 `FPSGAMECharacter.cpp` 对应函数。
2. **`WeaponOwnershipPreloadSubsystem.cpp` 预载登记**：该按拥有预载子系统属于未推送的并行优化批次，`origin/main` 尚未入库。本机已补齐 A762 紫水晶/电磁导轨、AKM 火长矛 R23 专用后托与魔晶护盾 `SM_AKM_GunShield_1P`/`Arc` 的预载路径，同时 `ColdSteelIconResources.cpp` 与 `Config/DefaultGame.ini` 已在本次公开提交中完整覆盖，待预载子系统批次合入 `origin/main` 时同步保留这些路径。
3. **`Content/ColdSteelData/items.json` 中的图纸显示名更名**：本机 `items.json` 中对「火长矛枪身系统 / 魔晶护盾系统」的更名位于尚未推送的并行工匠改件图纸条目中；`origin/main` 的 `items.json` 尚未收录这些图纸条目，故本提交仅更新 `gunsmith.json` 与 `GunsmithSystem.cpp`，避免夹带未入库图纸体系。
