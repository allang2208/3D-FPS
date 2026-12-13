# 晶体侵蚀矿工首领精修、矿洞蘑菇随机池（牛肝菌+双孢菇）、M4 小路封堵与纯魔晶脉/碎裂卡顿优化收尾发布（`CavernMushroomCrystalAndMinerCloseout20261213`）

本批公开 2026-12-09 至 2026-12-13 完成的四大核心交付、6 项 P0 联机/音频/掉落收尾加固、3 处领域 SKILL 沉淀与 156 份 / 173.83 MB SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，仅包含本段工作范围，完全隔离并行会话未发布改动）：

1. **首领「晶体侵蚀的矿工（`ACrystalCorruptedMiner`）」全链路精修与收尾加固**
   - **吟唱扩散光环 V3（方案 C+A+D）**：边缘柔化淡出 + 50% 半透 + 断弧破碎（方案 C）+ 喉部双层声波与 32 枚单 Draw Call ISM 晶尘粒片（方案 A）+ 0.35 s 施法前摇收缩预警环（方案 D）；客户端相机取位改为优先 `IsLocalController()`，专用服零开销。
   - **狂暴挥击手腕与收尾腿脚重心精修**：修复原始 HY-Motion `v02` 反向腕滚转（十字镐刃全程朝外）与收尾右脚腾空问题，双足稳落 `Z=0 cm` 并与 `Idle` 第 0 帧无缝融合。
   - **安全帽被动 & 攻击间隔防太空步**：接入 `USecurityHatComponent` 首枪爆头免伤弹帽被动（保持破损无头灯、0 动态灯）；`CrystalMinerStoppingRange` 与 `MinerZombie` / `MonsterBTNodes`（`IsMinerAttackCooldownReady()` 30 cm 冷却防微移 + 0.16 s 视觉防太空步 + 145 cm 坡道 Z 对齐）彻底根治近身原地太空步；收尾补齐 `NurseZombie` 通用攻击音排除、`HolyLightTargets::IsZombie` 圣光亡灵判定与 `MonsterToughnessProfiles` / `monster-toughness.json`（`400/600/800`）。
2. **牛肝菌（`bolete_mushroom`，`1×2`）+ 双孢菇（`white_button_mushroom`，`1×1`）与矿洞水房 50/50 随机池**
   - Fab Quixel `Bolete Mushrooms`（8 变体）与 `White Button Mushroom`（6 变体）经 Blender 5.1 二次开发（4 级 LOD、Non-Nanite、`-5.2 cm` 埋地裙边、5 点足迹接地，3 种子实测 `95` 簇 `46 牛肝菌 / 49 双孢菇`、`maxGap=0.00 cm`、`minBurial=1.90 cm`）；单簇固定产出 `1`，采集静音上方提示栏（左栏获取流照常提示）。
   - 收尾修复 3 项联机/玩法 P0：① `ColdSteelPickupConsumable::BuildConsumable` 接入丢弃 3D 蘑菇网格（修地面掉白块）；② `RebuildFloorSnapIfNeeded()` 补 `ApplyHarvestedState()` 并跳过晚进已采簇网格（防联机已采复活）；③ `PlayHarvestCue()` 改接实存 `/Game/FreeGameSoundsVol1/SFX/Gather_Strip_Bark/Gather_Strip_Bark_01`（静态缓存 + 水房预载 + `DefaultGame.ini` 常驻 Cook）。
3. **「诡异的桥（`M4`）」东侧小路石头与碎石封堵**
   - `Tools/WorldGeneration/QuarryCavern/seal_m4_east_bypass_rockslide.py` 复用 8 款既有 Nanite 岩块/碎石（+0 MB 显存），在东侧悬崖小路堆叠 29 块实体巨石 + 18 组坡脚碎石，152 条玩家胶囊物理扫掠 0 条可通过，并迁移 `E_FlankB` 锚点至安全空地。
4. **随机地牢仅保留魔晶矿脉 + 全矿脉单脉绿色轮廓/十字镐提示卡 + 魔晶碎裂卡顿 6 处根因优化**
   - `AMineCavernOreCluster` 与 `MineCavernDungeonGenerator` 移除地牢内全部铜/银/金矿脉，仅保留 `M18/M20/M22/M24/M26/T1/T5` 魔晶脉（3 种子 `167 魔晶 / 0 非魔晶`，野外 `ForestHarvestOre` 不受影响）。
   - `UResidentHighlightSubsystem` 新增单组件 `SetFocus(Player, Target, OnlyComponent)` 与单 HISM 实例透明 CustomDepth 代理 `SetFocusStaticMeshProxy`，配合 `ColdSteelWorldInteraction::TraceFocusedOreVein`、`UProductionToolComponent::IsPickaxeEquipped()` 与 `ColdSteelHUDInteractHint` 为全局全部矿脉接入单脉绿色轮廓，未装备十字镐弹出只读冷钢提示卡「`需要装备十字镐才能采集`」。
   - `AProductionBreakEffect::StartCrystalShatter` 移除 10 个 Chaos CCD 刚体 + 10 个高面 ClearCoat SMC + 动态点光源 + 冗余 Cascade + 6 处同步 `TryLoad`，改为 **1 个 `ForcedLodModel=2` 轻量 `UInstancedStaticMeshComponent`**（碎裂 6 块 / 敲击 3 块，单次落地射线解析弹跳，严格 `.ResolveObject()`）；魔晶脉关 DF/RT/Nav + 增量可见性；`ColdSteelProductionTools` 跳过临时矿脉非致命全档案深拷贝并将碎裂 `RefreshDrops()` 延后 `0.15 s` 出帧；`BurstCrystal` 并发上限收紧至 2。
5. **SKILL 沉淀与 SHA-256 退役清理**
   - 沉淀 3 处领域 SKILL：`skills/ue5-world-interaction/references/ore-vein-rock-variants.md`、`skills/_shared/ue5-monster-workflow/references/monster-ai.md`、`skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md`。
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/CavernMushroomCrystalAndMinerCloseout20261213/`（D 盘 `18` 份，F 盘 `138` 份，共 **156 份 / 173.83 MB**，`sha256_mismatches=0`，清理 `13` 个空目录）。

---

## 本机二进制资产与恢复边界（不随公开源码推送）

- 正式 UE 5.8 包保留于 F 盘 `Content`（`DefaultGame.ini` 常驻 Cook 覆盖）：
  - `/Game/Monsters/MineZombies/CrystalCorruptedMiner/`（`SK_CrystalCorruptedMiner` 4 LOD、`A_CrystalMiner_{Chant,CrystalBurst,FrenziedCharge,WallMineLoop}`、`M_CrystalChantWave`、`M_CrystalChantMote`）
  - `/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/`（8 网格 + 2 MI + 6×2K 贴图）
  - `/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms/`（6 网格 + 1 MI + 3×2K 贴图）
  - `/Game/FreeGameSoundsVol1/SFX/Gather_Strip_Bark/`（常驻 Cook 采集音效）
- 背包图标保留于本机 `Content/ColdSteelData/Icons/Forageables/{bolete_mushroom.png,white_button_mushroom.png}`（受 `.gitignore` `/Content/ColdSteelData/Icons/*` 商业纹理再分发边界保护，可由本机 Blender 母版与 `postprocess_*_icon.py` 1:1 复现）。
- **与 `origin/main` 集成边界**：
  - `origin/main` 尚未合入并行会话的 `ColdSteelHUDInteractHint.cpp` 拆分，故本批推送将矿脉绿色轮廓与「`需要装备十字镐才能采集`」只读提示直接合入 `origin/main` 的 `Source/FPSGAME/UI/ColdSteelHUDWidget.cpp::UpdateInteractHint()`；
  - `origin/main` 的 `MineCavernDungeonGenerator.cpp` 尚未合入并行会话的 M12–M26 水房扩展管线与 `MonsterPreloadRegistry.cpp`，故本批推送精确同步魔晶矿过滤（`RoomHasHarvestableCrystals` + `Z <= 300 cm` HISM 去重 + 魔晶碎裂资源预载），而扩展水房 `RoomWaterSpecs` 蘑菇自动布设与 `MonsterPreloadRegistry` 保留于本机已编译工作树待对应并行模块合入时联动发布。
- 可编辑源资产（Blender `.blend` 母版、FBX、选定 Colab `v02.{npz,bvh}` + `provenance.json`、Fab 原包与导入回执）完整保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/`。
- 逐文件 SHA-256 退役清理清单位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/CavernMushroomCrystalAndMinerCloseout20261213/cleanup-manifest.json`；本机 `FPSGAMEEditor Win64 Development` 编译结果 `BUILD_EXIT=0`、`STALE=0`（`2026-12-13 10:58:11`），`runtime_tested=false`，NAS 版本待备份。
