# 白崖深窟矿洞事件、怪物数值词条与 R8 营地神像收尾发布（`MineCampEventsMonstersCloseout20261213`）

本批公开本次连续开发完成的白崖深窟矿洞新随机事件与场景制作脚本、紫渊漩涡传送门、地牢刷怪与铁栅门统一音效、全游怪物词条标签（僵尸/魔晶/构造/大体积）与艾尔登法环 150% 固定经验升级体系、R8 入口营地可交互工作台/篝火与 6 座女神像重平衡及 4 项联机/专服 P0 收尾加固、3 处领域 SKILL 沉淀与 114 份 / 66.99 MB SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，基于 `origin/main` 独立发布，零夹带并行会话未发布改动）：

1. **R8 入口营地交互升级、紫渊返程入口传送门与 6 座女神像重平衡**
   - 入口返程传送门（`ASceneTestPortal`）升级无石框紫渊漩涡特效（`SetUsePurpleVortexVisual(true)`，Non-Nanite 纯 VFX、关闭阴影/光追/距离场、专服跳过视觉），补齐 `NM_DedicatedServer` `EnableInput` 隔离与 `LastInteractFrame` 同帧 RPC 防双触发。
   - 营地工作台与篝火经瞬态 `AVoxelBuildWorld::SetTransientDungeonMode(true)` 与 `AMineCavernCampStation` 直接复用主城原生交互面板，零污染玩家建造存档；动态随机神像池 `AMineCavernCampShrineActor` 采用单原子复制结构 `FMineCampShrineIdentity` 杜绝 Late-Join 半更新错款，接入 NPC 同款绿轮廓高亮与 `3.4 m` 石座/雕像双焦点重定向。
   - 6 座女神像在 `Content/ColdSteelData/shrines.json` 与 `status_effects.json` 同步定案：狄安娜（物攻 `+5%` / 移速 `+2%`）、维纳斯（回血 `+2/s` + 新增固定回蓝 `mpRegenFlat +2/s`）、芙罗拉（耐力恢复 `+25%` + 新增常驻不耗次随机事件判定 `+5%` `PersistentEventCheckBonusPct`）、缪斯（魔攻 `+5%` / 魔法冷却 `-10%`）、大母神（常驻最大生命上限 `maxHpPercent +15%` / 双防 `+5%`）、无名守望者（双防 `+10%`）。
   - 修复大母神 `+15%` 最大生命值在 `ColdSteelProfileRuntime::PersistState` 与 `ColdSteelPlayerProfileAdmission::AdoptGuestUpload` 中被原始上限截断导致存盘/制造/客机每 2 秒掉血回弹的 P0 漏洞；补齐远端客机领赐福后 HUD 图标即时刷新（`ColdSteelNetworkInventory`）与专有 `<神像名> · <赐福名>` Toast（`ColdSteelInventoryRequests`）。
2. **全游怪物词条标签（`MonsterTraits`）与艾尔登法环 150% 固定经验曲线（`PlayerExperienceFormula`）**
   - 新增 `Source/FPSGAME/Combat/PlayerExperienceFormula.h`，升级门槛采用艾尔登法环每级经验 `× 150%`；所有怪物击杀经验改为固定值不随等级衰减，灵魂获得数锚定经验 `1/2`，同步覆盖近战、枪械与 7 类法术击杀结算。
   - 新增 `Source/FPSGAME/Monsters/MonsterTraits.{h,cpp}` 落地四大词条硬规则：僵尸类为圣光唯一有效目标（`HolyLightTargets.cpp` / `FPSHolyLightComponent.cpp`）；魔晶类免疫流血/中毒且死亡 25% 掉落 1 魔晶锭（`magicCrystalIngot`）；构造类免疫流血/中毒/眩晕（`CombatStatusFormula.cpp` / `CombatBleedingPresentation.cpp`）；大体积类韧性翻倍；`Content/ColdSteelData/monster-toughness.json` 补齐缺失物种韧性配置。
3. **地牢刷怪与铁栅门统一音效及矿洞事件/场景制作管线**
   - 新增 `Source/FPSGAME/Dungeons/DungeonSpawnAudio.{h,cpp}` 统一地牢主题房与伏击事件刷怪音效（主客全端同步、专用服跳过）；`MineCavernPortcullisGate` / `DungeonRoomGate` 接入城镇同款铁栅门开关音效。
   - 发布本批 27 份 Blender / UE5 制作、导入与验证脚本：危梁悬索绞盘（`ShoringWinch`）、M4 断桥/告示牌/修复桥段/深渊视觉重塑、共鸣的石钟乳（`ResonantStalactite`，按 `M_BlueCrystalSpider_Crystal` ClearCoat 光学规范保留 3 级 LOD 非 Nanite）、奇怪的洞穴蘑菇（`StrangeCaveMushroom` + `cavern_glowing_purple_mushroom` 史诗原料）、紫渊漩涡传送门（`PurpleVortexPortal`）、断脉总汇玄关壳体绕序与双壁穿模修复（`fix_rconv_shell_winding_ue5.py`）、R8 营地布局与神像迁位脚本（`update_r8_camp_map_and_capture.py`）及改造件蓝图生成工具。
4. **3 处领域 SKILL 沉淀与 SHA-256 退役清理**
   - 沉淀 3 处可复用工程规范：[联机规则第 38 条](../../skills/ue5-multiplayer-netcode/SKILL.md) + [权威结算与客机档案同步 §6](../../skills/ue5-multiplayer-netcode/references/dungeon-event-authority-and-profile-sync.md)、[地牢随机事件管线 §10](../../skills/ue5-world-interaction/references/dungeon-random-event-pipeline.md)、[怪物词条标签与固定经验曲线规范](../../skills/ue5-monster-workflow/references/monster-traits-and-fixed-xp-curve.md)（入口 `skills/ue5-monster-workflow/SKILL.md`）。
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/MineCampEventsMonstersCloseout20261213/` 共 **114 份 / 66.99 MB**（D 盘 50 份 / 11.86 MB，F 盘 64 份 / 55.14 MB，`sha256_mismatches=0`，清理 14 个空目录），全量清单位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/MineCampEventsMonstersCloseout20261213/cleanup-manifest.json`，8 份核心实测回执保留于同目录 `Receipts/`。

---

## 本机二进制资产与恢复边界（不随公开源码推送）

- 正式 UE 5.8 包保留于 F 盘 `Content`（`DefaultGame.ini` 100% Cook 覆盖）：
  - `/Game/GameMaps/Design/L_QuarryCavern_Subject`（改前恢复备份位于 `F:/FPSGAMEData/ArtProduction/QuarryCavern/R8_CampGrotto/BackupBeforeCampUpgrade20261213/L_QuarryCavern_Subject.umap`）
  - `/Game/Dungeons/PurpleVortexPortal20261213/*`
  - `/Game/Dungeons/UniversalEvents/MineEvents/{Meshes,Materials,Textures}/*`（`ShoringWinch` / `ResonantStalactite*` / `StrangeCaveMushroom` / `CavernGlowingPurpleMushroom`）
  - `/Game/Audio/DungeonSpawn20261213/*`
  - `/Game/ColdSteelData/Icons/cavern_glowing_purple_mushroom`
- 全部可编辑源件（GLB/FBX/纹理/音频母带/概念原图/导入回执）完整保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/{WorldGeneration/QuarryCavern/{UniversalEvents/{ShoringWinch,ResonantStalactite,StrangeCaveMushroom},PurpleVortexPortal/20261213},Audio/DungeonMonsterSpawn/20261213}/`。
- 本机 `FPSGAMEEditor Win64 Development` 已全量编入 `UnrealEditor-FPSGAME.dll`（`2026-12-13 21:22:38`，`BUILD_EXIT=0`，`STALE=0`），`runtime_tested=false`，NAS 版本待备份。

## 共享宿主延迟挂点（保留在本机工作区，未夹带未公开并行分支）

为保证公开 `origin/main` 零缺失头文件、零并行会话未发布改动污染，以下依赖其他并行会话尚未推送分支（`MimicCaller` / `AbyssalChoirMatriarch` / `MimicSpriteBoss` / `ChestSerpentElite` / `EquipmentPlans` / `DesignFolio` / `MonsterAIContract` / `MonsterPreloadRegistry` / `ProactiveStreamingSubsystem` / `HedgeMaze` / `Ch1Q4`）的共享大宿主文件留在 `D:/FPS3D/FPSGAME` 本机工作区，待对应并行分支公开后随同合入：
- `Source/FPSGAME/Dungeons/{DungeonRandomEventNode,MineCavernDungeonGenerator,MineCavernProgressionSubsystem,MineCavernRewardChest}.{h,cpp}` 与 `Source/FPSGAME/UI/ColdSteelWorldInteraction.cpp`、`Source/FPSGAME/FPSGAMEPlayerController.cpp`
- `Source/FPSGAME/Monsters/{MonsterCombatComponent,MonsterCoreStats,MonsterToughnessProfiles,MonsterParryReaction}.cpp` 与 22 只矿洞怪物数值/词条挂点（`MonsterTraits.cpp` 公开树已移除 3 个未公开 Boss 头文件引用并保留全部公开树物种）
- `Source/FPSGAME/Items/ModificationPlans.{h,cpp}`（依赖尚未公开的 `EquipmentPlans` / `DesignFolio` 体系）
