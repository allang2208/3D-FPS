# 白崖深窟「模仿声音的求救者」、矿洞怪物 AI 防卡死治理与联机地牢同局汇合/共享经验收尾发布（`MimicCallerAIAndCoopDungeonCloseout20261213`）

本批公开本次连续开发完成的三项核心成果、3 处领域 SKILL 沉淀与 116 份 / 58.74 MB SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，基于 `origin/main` 独立稀疏工作区发布，零夹带并行会话未发布改动）：

1. **联机地牢同局延迟汇合（双地牢流式共存）与全地牢跨房间共享经验/灵魂（`DungeonSharedExpAndCoopEntry_20261213`）**
   - **全地牢跨房间共享经验与灵魂**：在 `UColdSteelStatusModel` 新增 `AwardSharedDungeonKill`（按角色独立 `RewardedVictims` 与 `DungeonLayout::RecordKill` 去重，排除新手教程怪与召唤物，同步发放与击杀者同口径的击杀经验、灵魂、升级与坐骑经验，不增加击杀者武器/法术熟练度、击杀计数或击杀触发类回复）；在 `AColdSteelPlayerState` 新增 `NotifySharedDungeonReward`（0.25 s 合并防抖强制推送 `ShadowModel` 镜像，支持客机 HUD `+经验` 提示与死亡复活期间入账）；在 `ColdSteelSkills::AwardKillByOwner` 统一权威分发（覆盖枪械/近战/弓/DoT/全部 12 系法术），仅向身处同一地牢的在线队友共享，留在丘陵/主神空间等非地牢区域或地牢外的玩家严格获得 0 经验与 0 灵魂。
   - **单人先入与后续队友汇入同一活动地牢**：调整 `ColdSteelTeamTravel` 使进入地牢恒走单人通道（`Individual = ReturnToHub || EnterDungeon`），A 先入建立共享 `ADungeonRoomState::Instance`，B 留在原地不受打扰，B 后续再入自动汇入同一活动地牢实例；断线在 `ColdSteelNetWorldSubsystem::OnLogout` 清零 `bInDungeonRoom` 保证空实例及时释放。
   - **主神空间 ↔ 废弃设施 & 温带丘陵 ↔ 白崖深窟双地牢流式共存**：扩展 `UDungeonRoomSubsystem` 同时托管 `DayNight_Lighting ↔ L_Dungeon_Randomized` 与 `L_ForestPathVillage ↔ L_QuarryCavern_Subject`（未入洞客机零流式内存与渲染开销）；适配 `MineCavernDungeonGenerator`（`DungeonOffset` 平移目录/营地/R8 女神像复活点、全动态生成物 `OverrideLevel = CavernLevel` 防卸载残留、隔离未入洞听服房主加载遮罩）、`MineCavernProgressionSubsystem`、`FPSGAMEGameMode`、`FPSCombatHealthComponent`、`ColdSteelSharedInventorySubsystem`、`ColdSteelWorldNetwork`（建筑快照跳过瞬态地牢 `AVoxelBuildWorld`）、`DungeonSpawnAudio`、`ColdSteelHUDWidget`、`FPSGAMEPlayerController`、`ColdSteelDungeonMap`、`ColdSteelWorldMapData`、`ColdSteelMapMarkerSharing`、`TemperateHillsStreaming`、`WildlifeSubsystem` 与 `HillsNightRaidSubsystem`。
2. **新怪默认防卡死 AI 契约 `IMonsterAIContract` 与「模仿声音的求救者（`mimicCaller`）」模块与生产/QA 工具链**
   - 公开纯 C++ 统一接口 `Source/FPSGAME/Monsters/MonsterAIContract.h`，使后续新增怪物自动继承四层防卡死寻路、物理通道 Context Steering、统一打断与脱战回血。
   - 公开 `mimicCaller` 无外部未发布依赖的宿主/资产/玩家组件模块（`MimicCallerAssets.h`、`MimicCallerHosts.{h,cpp}`、`MimicCallerPlayerComponent.{h,cpp}`）、宿主配置 `Content/ColdSteelData/mimic_caller_hosts.json` 以及全套 16 份 Blender/UE5 生产、导入与可复用无头 QA 脚本（`Tools/WorldGeneration/QuarryCavern/MimicCaller/*` 与 `Tools/Monsters/MimicSprite/disguise_*.{py,ps1}`）。
3. **3 处领域 SKILL 沉淀与 SHA-256 退役清理**
   - 沉淀 3 处可复用工程规范：[联机规则第 39 条](../../skills/ue5-multiplayer-netcode/SKILL.md) + [权威结算与客机档案同步 §7](../../skills/ue5-multiplayer-netcode/references/dungeon-event-authority-and-profile-sync.md)、[怪物默认 AI 契约与防卡死规范](../../skills/ue5-monster-workflow/references/monster-ai-contract-and-anti-stuck.md)（入口 `skills/ue5-monster-workflow/SKILL.md`）、[地牢随机事件管线 §11](../../skills/ue5-world-interaction/references/dungeon-random-event-pipeline.md)。
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/MimicCallerAIAndCoopDungeonCloseout20261213/` 共 **116 份 / 58.74 MB**（D 盘 90 份 / 20.35 MB，F 盘 26 份 / 38.40 MB，`sha256_mismatches=0`，清理 9 个空目录），全量清单位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/MimicCallerAIAndCoopDungeonCloseout20261213/cleanup-manifest.json`，无头 QA 报告保留于同目录 `Receipts/verify_mimic_caller_report.json`，废弃本地 `edge_tts` 原型脚本 `generate_mimic_caller_voices_local.py` 已迁入 `trash`。

---

## 本机二进制资产、编译状态与恢复边界（不随公开源码推送）

- 正式 UE 5.8 资产保留于 F 盘 `Content`（`DefaultGame.ini` 100% Cook 覆盖）：`/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/{Meshes,Materials,Animations,Audio}/*`（37 包）与 `/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_{DisguiseAwaken,BurnRetreat}`（2 包）；全部可编辑制作源、48 kHz/24-bit 音频母带与 8 份 JSON 导入回执保留于 `F:/FPSGAMEData/ArtProduction/{SourceAssets/WorldGeneration/QuarryCavern/MimicCaller,MimicCaller/V1_20261211}/`。
- 本机编译状态：本次 26 份改动 `.cpp` 全部 0 编译错误产出最新 `.obj`（`OUR_OBJ_STALE=0/26`）；最终 `UnrealEditor-FPSGAME.dll` 链接暂因并行会话正在修改的无关文件 `Weapons/M4EnergyAcceleratorComponent.cpp` 与 `Weapons/FullAutoTrigger.cpp` 存在未完结编译错误而中止（未越界改动并行文件）；`runtime_tested=false`，未启交互式 UE/PIE；NAS 版本待实机复测后备份。

## 共享宿主延迟挂点（保留在本机工作区，未夹带未公开并行分支）

为保证公开 `origin/main` 零缺失头文件、零并行会话未发布改动污染，以下依赖尚未推送并行分支（`MimicSpriteBoss`、`AbyssalChoirMatriarch`、`ChestSerpentElite`、`Ch1Q5/Q6`）的宿主挂点留在 `D:/FPS3D/FPSGAME` 本机工作区，待对应并行分支公开后随同合入：
- `Source/FPSGAME/Dungeons/MimicCallerEncounter.{h,cpp}`、`DungeonRandomEventNode.cpp` 与 `MineCavernDungeonGenerator.cpp` 中的 `mimicCaller` 挂点（依赖 `MimicSpriteBoss.h`）
- `MineDungeonAIHardening_20261213` 涉及 22 怪与共享 AI 宿主文件的改造（含 `AbyssalChoirMatriarch`、`MimicSpriteBoss`、`ChestSerpentElite` 与未公开并行改动）
- `Source/FPSGAME/WorldGeneration/TemperateHillsWorld.cpp` 中流式白崖深窟 R12 通关直写活体主线进度的 25 行桥接（依赖尚未推送的 `Ch1Q6` `RecordMineCavernClearAuthority`）
