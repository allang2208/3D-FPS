# 丘陵村庄加载流送优化、酒馆傍晚 F6 治理、三驾马车错峰与玩家搭乘系统收尾归档（`HillsStreamingTavernWagonsCloseout20261206`）

本批公开 2026-12-05–12-06 完成的「丘陵村庄与酒馆 GPU/VRAM 性能优化（`TavernGpuVramPerfOpt20261205`）」「运行时远距资源驻留释放（`RuntimeResidencyOpt20261206`）」「酒馆傍晚 F6 性能治理、近距切低模修复与三车停靠/8 条 60 fps 上下车动作（`TavernEveningAndWagons20261206`）」「三驾马车 ~18:00 错峰校准、7 件零穿模 Nanite 车尾搭乘座舱与玩家 `[E]` 移动乘车联机加固（`WagonScheduleAndRiding20261206-Rev2`）」，同步交付离线制作/修复工具链、沉淀 3 份项目 SKILL 规范及退役清理摘要。

> **构建与资产验收状态**：`FPSGAMEEditor Win64 Development` 终编通过（`BUILD_EXIT=0`、`STALE=0/8`、`DLL_MARKERS=4/4`，产物 `Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-06 22:15:58`，`70,528,512 B`）；7 件重导马车静态网格全量启用 Nanite（`NANITE=7/7`，保留精确 `KBoxElem` 简单碰撞，全部绑定常驻母材与 `MI_IM_OreHeap_CrushedIron` 核验 `used_with_nanite=True`，`+0.00 MB` VRAM）；P1 修复 102 基础材质 Nanite/ISM + 87 网格 DDC 预热 + 2 个 Sanctuary Niagara 重编（`ABANDONED_MISSING_NANITE=0`）；P2 无损抽离 `L_ForestLumberMill`（`235/270 m`）与 `L_ForestWitchHut`（`340/375 m`）距离流送子关卡（`LEFTOVER_ACTORS=0`）；8 条 60 fps 上下马车骨骼动作全部入库（`ANIM_CLIPS=8/8`）；遵循后台开发规则未启动交互式 UE/PIE（`runtime_tested=false`，待用户进游戏与双人联机复测）。

---

## 1. 公开交付范围（仅源码、文本配置、Python 制作/修复工具、SKILL 与发布文档，零二进制资产）

1. **三驾货运马车错峰/停靠/60 fps 上下车与玩家 `[E]` 移动乘车联机系统（22 个源文件）**
   - `Source/FPSGAME/WorldGeneration/{WagonTransferMotion.h,FPSWorkerHeadAppearance.h,FPSWorkerHeadAppearance.cpp}`
   - `Source/FPSGAME/WorldGeneration/{LumberMillSupplyRoute.h,LumberMillTimberWagon.h,LumberMillTimberWagon.cpp,QuarrySupplyRoute.h,QuarryStoneWagon.h,QuarryStoneWagon.cpp,IronMineOreWagon.h,IronMineOreWagon.cpp}`
   - `Source/FPSGAME/WorldGeneration/{LumberjackAnimInstance.h,LumberjackAnimInstance.cpp,QuarryWorkerAnimInstance.h,QuarryWorkerAnimInstance.cpp}`
   - `Source/FPSGAME/NPC/{WitchHutResearcher.h,WitchHutResearcher.cpp,WitchHutResearcherAnimInstance.h,WitchHutResearcherAnimInstance.cpp}`
   - `Source/FPSGAME/Movement/{FPSFurnitureRestComponent.h,FPSFurnitureRestComponent.cpp,FPSFurnitureRestCamera.cpp}`
   - `Source/FPSGAME/FPSGAMECharacterProfile.cpp`（基于 `origin/main` 精确重放乘车期间 `OnRep_ReplicatedMovement()` 免回拉守卫）
   - **审后联机加固**：`MountComponent` 本地解算 0 字节途中位置带宽、`OnRep_ReplicatedMovement()` 乘车早退免回拉、`Pawn->GetMesh()` + `BodyMesh` `AddTickPrerequisiteComponent(RestComp)` 消除 1 帧滞后、`ServerInteractMovingSeat(TargetMount, PreferredSlot)` RPC（`420 cm` 2D RTT 容差 + 骑马/翻滚/滑铲互斥）、客机下车先 `TeleportPhysics` 到 `State.Exit` 再恢复碰撞、`BedWalkDeck` 装木收紧 `X=[-140..+52]` 并跳过 `IsResting`、三车 155 m 视觉卸载加入 `HasSeatedPlayerOnActor` 乘客保护、铁矿车恢复 `bAlwaysRelevant=true`（停靠 `0.5 Hz` / 行进 `12 Hz`）。
2. **酒馆傍晚 F6 性能治理、门口防切低模、运行时远距驻留释放与配置（32 个文件）**
   - `Config/{DefaultEngine.ini,DefaultGame.ini,DefaultScalability.ini}`（前两项基于 `origin/main` 精确重放：`Nanite.StreamingPoolSize=640`、`HairStrands.Raytracing=0` / MSAA 2×、`SkyLight.TimeSlice=1`、`VSM MaxPhysicalPages=4096`、`NumAlwaysResidentLODs=0`、GC 30 s + `ForceGCAfterLevelStreamedOut`、移除废弃 `FixedTerrain` Cook 并补充 `WitchHut` 子关卡 Cook）
   - `Source/FPSGAME/Building/{ColdSteelWindow.cpp,AlchemyManualComponent.cpp,VoxelBuildIcons.h,VoxelBuildIcons.cpp}`、`Source/FPSGAME/UI/ColdSteelAlchemyBookPreview.cpp`
   - `Source/FPSGAME/WorldGeneration/{SmithSignMotion.cpp,SmithYardLamp.h,SmithYardLamp.cpp,VillageExteriorDetail.cpp,VillageHotOil.cpp,VillageShopTorches.cpp}`
   - `Source/FPSGAME/Monsters/{MonsterCorpseRagdollComponent.cpp,M14SoftBodyDeath.cpp}`
   - `Source/FPSGAME/Movement/{StableHorseGroundMesh.cpp,StableMarketShowcaseSubsystem.h,StableMarketShowcaseSubsystem.cpp,StableRidingHorse.cpp}`
   - `Source/FPSGAME/NPC/{ChapelNun.h,ChapelNun.cpp,MountainObservatoryScientist.h,MountainObservatoryScientist.cpp,VillageArtisanMerchant.h,VillageArtisanMerchant.cpp,VillageBlacksmithResident.cpp,VillageCarpenterResident.cpp,VillageHerbalist.cpp,VillageResidentDetail.cpp,VillageTailorClerk.cpp}`
   - `Source/FPSGAME/Rendering/FPSFXAssetPreparation.h`
3. **可复用离线制作、Nanite 化、P1/P2 修复与马车工具链（16 个脚本，零一次性截图脚本）**
   - `Tools/WorldGeneration/ForestVillage/{apply_outposts_nanite_20261205.py,apply_village_buildings_nanite_20261205.py,apply_vram_p0p2_opt_20261205.py,author_wagon_transfer_anims.py,build_lumber_wagon_r52.py,build_quarry_wagon.py,fix_hills_materials_ddc_p1_20261206.py,import_wagon_passenger_polish_20261206.py,split_outpost_sublevels_p2_20261206.py,verify_p1p2_maps_and_mats_20261206.py}`
   - `Tools/WorldGeneration/VillageTavern/PerfOpt20261205/{apply_tavern_nanite_pass2.py,apply_tavern_perf_assets.py,fix_leather_pants_lods.py}`
   - `Tools/WorldGeneration/AbandonedVillage/{draw_plan.py,layout_geometry.py}`、`Tools/WorldGeneration/VillageTailorShop/install_tailor_shop.py`
4. **沉淀 SKILL 与发布文档（9 个文件）**
   - `skills/ue5-performance-packaging/{SKILL.md,references/hills-streaming-residency-and-tavern-perf.md}`
   - `skills/ue5-multiplayer-netcode/{SKILL.md,references/moving-seat-wagon-riding-and-residency-sync.md,references/outpost-streaming-wagon-and-door-sync.md}`
   - `skills/ue5-landscape-authoring/{SKILL.md,references/outpost-wagon-schedule-bay-and-nanite-standard.md}`
   - `Docs/Production/README.md`（基于 `origin/main` 精确重放登记本轮 6 条制作条目并清理已归档预览图/日志引用）
   - `Docs/Publication/HillsStreamingTavernWagonsCloseout20261206/{README.md,cleanup-summary.json}`

---

## 2. 冗余与一次性文件清理摘要（详见同目录 [`cleanup-summary.json`](cleanup-summary.json)）

- **总计归档**：**`221` 个文件 / `372,659,788 B`（`355.40 MiB`）**，逐文件 SHA-256 读回校验 `sha256_all_verified=True`：
  - **F 盘归档**（`F:/FPSGAMEData/trash/HillsStreamingTavernWagonsCloseout20261206/`，`29` 文件 / `39.96 MiB`）：`ArtReviews/HillsForestPath/WagonPassengerPolish20261206/`（5 张马车 Blender 审图）、`ArtReviews/HillsVillageTailorShop/{FrontagePlanA20261206,Relocate20261206}/`（16 张裁缝铺改址/门面 D3D12 审图 + 2 份 meta）及 6 份过程无头 UE 运行日志（`nanite_reimport.log`、`ue_outposts_nanite.log`、`ue_village_nanite.log`、`ue_batch_b.log`、`ue_nanite_r2.log`、`ue_pants_lod.log`）。
  - **D 盘归档**（`D:/FPS3D/FPSGAME/trash/HillsStreamingTavernWagonsCloseout20261206/`，`192` 文件 / `315.44 MiB`）：`Work/HillsLoadingOpt20261206/`（3 份 P1/P2 日志）、20 份已被终编替代的 `Saved/BuildEditor/` 中间构建日志/JSON、2 份一次性裁缝铺截图脚本（`capture_tailor_frontage_qa.py` / `capture_tailor_relocate_qa.py`）、`Tools/WorldGeneration/ForestVillage/__pycache__/` 字节码缓存，以及本会话 `scratch/` 全部 140 份一次性诊断脚本、JSON 探针与 F6 utrace CSV 导出。
- **完好保留**：全部 10 批 `F:/FPSGAMEData/ArtProduction/` 下的 `receipt.json` 与改前 `Before/` SHA-256 回滚备份、全部可编辑 FBX 制作源（`SourceAssets/WorldGeneration/HillsForestPath/{LumberMill-R49,QuarryCamp-R1}/TransportFBX/`）及全部 16 份可复用制作/修复脚本均保留在位。

---

## 3. 本机内容依赖与并行未推送会话隔离说明

- **本机二进制内容依赖（按 `Docs/AssetSetup.md` 不入公开 Git 源码仓）**：
  - 7 件已启用 Nanite 的货运马车网格：`/Game/ForestPathStudy/VillageRegion/{LumberMill,Quarry}/Transport/SM_{LM_TimberWagon_*,LM_HorseHarness,QRY_StoneWagon_*}`；
  - 8 条 60 fps 专用上下车动作：`/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_{Board,Alight}Wagon_{L,R}` 与 `/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_Wagon{Board,Alight}_{L,R}`；
  - P1 修复后的 102 份基础材质、2 份 Niagara 资产与 P2 拆分后的 `L_ForestPathVillage.umap`、`L_ForestLumberMill.umap`、`L_ForestWitchHut.umap`，以及 `TavernGpuVramPerfOpt20261205` 转换的 Nanite 建筑/LOD 服装/限幅贴图；NAS 待备份。
- **与并行未推送会话隔离（严格遵守 `WORKFLOW.md §8`）**：
  - 本次发布基于最新 `origin/main` 使用独立临时 `GIT_INDEX_FILE` 构建并采用普通非强制推送（`HEAD:main` 语义），完全不改动本地 `HEAD`、`.git/index` 或其他并行会话工作区文件。
  - 下列已在本机完成编译验证（编入 `UnrealEditor-FPSGAME.dll` `2026-12-06 22:15:58`）、但与本机其他未推送前置架构/并行会话（如 `HillsUnifiedEntry`、`VillageHouseDoors`、`TailoringQuality`、`FPSGAMECharacter` 25 文件拆分、`NewPlayerTutorial`、`HatHairAutoAdapt`、`WoodenBuckler`、`MineCavernThreeRoute`、`SupportBeamBrute`/`DemolisherMiner`/`HammerMiner` 等）共享头文件或交织修改的文件均完整保留在本地工作区，**不在本批公开提交中夹带未验收并行改动或断链引用**：
    - 进图核心闸门/空闲预加载/P2 子关卡联动：`Source/FPSGAME/UI/{ProactiveStreamingSubsystem.*,TransitLoadingSubsystem.cpp,ColdSteelStatusModel.*,ColdSteelExpeditionController.cpp,ColdSteelWorldMapData.cpp,SColdSteelWorldMap.cpp,ColdSteelVillageTree.cpp,SOutpostUpgradePanel.cpp,ColdSteelNpcDialogueCatalog.cpp}`、`Source/FPSGAME/WorldGeneration/{HillsBackgroundStreaming.*,HillsTavernSite.*,HillsWindmill.*,HillsTailorWorkshop.*,VillageMechanicalWorkshop.*,VillageWallRootDressing.cpp,VillageWarehouseActor.*,VillageDistantGlow.cpp,ForestVillage.cpp,ForestVillageEntry.cpp,ForestVillageLocalEntry.cpp,ForestVillageGrassCover.cpp,ForestVillageRegion.h,ForestOutpostEntry.cpp,ForestStaticTreeHarvest.cpp,TemperateHillsStreaming*.cpp,TemperateHillsQuarryTravel.cpp,TemperateHillsWorld.h,TemperateVillagePlans.cpp,LumberMillOperationsSubsystem.*,LumberMillQuestSubsystem.cpp,LumberMillWorkerActor.*,QuarryOperationsSubsystem.*,QuarryQuestSubsystem.cpp,QuarryWorkerActor.*,WitchHutOutpostSubsystem.*,MageRescueQuestSubsystem.cpp,ObservatoryScientistQuestSubsystem.cpp,HillsNightAssets.cpp,HillsNightRaidSubsystem.*}`、`Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.*`、`Source/FPSGAME/Monsters/{MonsterPreloadRegistry.*,NurseZombie.cpp,MinerZombie.*,LanternMiner*,WitchProjectile.*,SupportBeamBrute.*,Demolisher*}`、`Source/FPSGAME/Characters/{FPSBodyClipGroups.h,FPSPlayerBodyComponent.*,FPSPlayerBodyAppearance.cpp,FPSBodyAssetPreloader.cpp,FPSBodySpawnResources.cpp}`、`Source/FPSGAME/Skills/*`、`Source/FPSGAME/Multiplayer/{ColdSteelPlayerState.*,ColdSteelPlayerProfileSync.cpp}`、`Source/FPSGAME/{FPSGAMECharacter*,FPSGAMEPlayerController.*,SceneTestPortal.*}` 与 `Plugins/FPSDeformationResidency/`。
