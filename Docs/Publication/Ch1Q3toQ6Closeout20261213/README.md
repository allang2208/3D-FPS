# 主线第一章任务三至任务六闭环、溪流石块 PCG、珀金斯 38 骨手模与 3P 拉弓修复及联机权威收尾发布（`Ch1Q3toQ6Closeout20261213`）

本批公开接续 `TownEnergyAndCh1Closeout20261213`（`a7c143982`）完成的主线第一章后半程全部四段主线任务（任务三至任务六）、溪流可采石块 PCG、骑马持弓珀金斯 38 骨手模嫁接与玩家 3P 拉弓手臂修复、任务自动接取与对话绿/红语义富文本、联机客机跟随主机主线权威同步加固、3 处领域 SKILL 沉淀及 91 份 / 70.35 MB SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，基于 `origin/main` 独立隔离工作树发布，零夹带并行会话未发布改动）：

1. **溪流露天石块 PCG 与主线第一章任务三「采集石材」**
   - 将既有 4 套石块（`SM_LS_Rock_00A..03A_Stone`）接入丘陵河流主体 PCG（`DA_RiverLakeRocks_01`，`prepare_stream_stones_r1.py` / `bake_stream_stones_r1.py`），沿东溪岸线稀疏分布，复用魔晶矿脉绿色 `CustomDepth` 轮廓、同款交互提示与轻量化单 ISM `ForcedLodModel=2` 破碎粒子（`ProductionBreakEffect`），按体量产出 1–2 块石块。
   - 更新 `items.json` 中 `stone` 背包占格 `2×2`、最大堆叠 `10`；同步更新仓库压力测试夹具 `ColdSteelWarehouseAudit.cpp` 与网络探针 `ArtisanVillageNetworkProbe.cpp`。
   - **主线任务三「采集石材」**：与铁匠·福克斯对话赠予十字镐 → 溪流边采集 20 块石块回福克斯验货 → 回教堂找修女开启村庄建设修复围墙（消耗 20 块石块）；同步解耦福克斯「修炼技能」支线（`BlacksmithApprenticeship.cpp`、`BlacksmithLessonText.h`），不再赠十字镐或要求前置采铁矿。
2. **主线第一章任务四「恢复马厩」、珀金斯 38 骨手模嫁接与 3P 拉弓手肘修复**
   - **旷野解救与马匹教程**：修女大地图标出东原旷野大致搜寻范围 → 生成骑马持高地长弓的**马厩管理员·珀金斯**（`AVillageStablemasterMounted`）、3 匹受惊游荡马（`AStableRidingHorse::ConfigureWildernessQuestHorse`）及 1 巫婆 + 1 巨手；珀金斯发射低伤害非致命牵制箭，击败怪物后强制进入对话并由服务端开启限时无敌保护与清毒（`UFPSCombatHealthComponent::SetDialogueInvulnerable`，对话结束及保底超时双解除）；答谢赠马后进入 4 步交互式马匹教程（背包马匹属性与出战、`[X]` 召唤与长按 `[E]` 上马、疾驰体力条与受惊逃跑 60 s 保护说明、下马回村）→ 回教堂零代价修复东门马厩 → 去马厩拜访归位的珀金斯完成任务四。
   - **R8 38 骨高精手模 + 零穿模握弓 + 3P 玩家拉弓修复**：Blender 5.1 嫁接 Kaitlin 38 骨手模至 `SK_Stablemaster_Body_R8`（62 骨、与 `SK_Stablemaster_FaceR6` 同骨架、`max_nonroot_axis_error_deg <= 0.004°`），通过 `BVHTree` 联合求解零穿模握弓刚体契约（`PerkinsBowFingerPoses.h`、`fitted_left_grip.json`），战时与战后平静对话共用同一 `LeftHand -> BowRoot` 变换；同步在 `FPSBodyRifleArmSolver.inl` / `FPSBodyBowPose.inl` 新增 `ApplyBowArmRefinement` 修复 Jason/Kaitlin 第三人称拉弓手肘外翻与前臂扭转。
3. **主线第一章任务五「收复伐木场」、任务六「探寻矿洞」、自动接取与对话绿/红语义高亮**
   - **任务五「收复伐木场」**：先与修女了解失联营地 → 村庄建设消耗 20 木材 + 20 石块重建酒馆 → 衔接移植原「附近消息」伐木场任务（删除旧选项卡）→ 清剿伐木场回修女复命并展开「外围据点」了解野外营地升级。
   - **任务自动接取闭环（Q1→Q6）与语义富文本**：主线任务完成即自动接取下一主线，各任务第一步统一为「与对应 NPC 对话了解情况」；在 `ColdSteelNpcDialogueTheme.{h,cpp}` 与 `ColdSteelNpcDialogueSpeech.cpp` 注册翡翠绿 `NpcAlly`（`#66E094`）与绯红 `EnemyName`（`#F66C6C`）样式，按完整明文预分词定界实现逐字打字机零闪跳着色，并防「巫婆小屋」与引号书名误染。
   - **任务六「探寻矿洞」与零剧透/隐藏对话**：`EVillageRebuildStage` 扩展至 Part 6（v6 无损迁移 v1–v5）；追踪栏、任务日志、横幅与大地图严守零剧透（不提及安娜/帕维尔/结晶构造体）；击败白崖深窟 R12 首领后回修女汇报「魔晶形成自主意识」收官，若完成「折断晶牙匕首」/「遗失的魔法书」事件则顺接（或在后续再次通关矿洞回城后首次与修女对话时自动触发）骑士安娜与魔法师帕维尔的隐藏悼念对话。
4. **全景收尾审计、客机跟随主机主线同步加固、SKILL 沉淀与 SHA-256 退役清理**
   - **联机与性能 P0 加固**：确立客机中途加入完全以主机复制的 `ATemperateHillsWorld::VillageRebuildQuest` 为唯一权威（不读/不改客机单机 `bHeardNunWorldIntro`、不误弹 Q1 伏击而弹单条「已同步主机主线进度」提示并自动切换追踪栏、修复未就绪客机 ShadowModel 误落回房主档案、补齐 `bGuidanceBeaconDirty` 客机光柱延迟补刷与溪流石块 2 s 刷新、全队幂等赠工具/赠马与无马晚进客机教程保护）；根治 `AVillageStablemasterMounted::SpawnTransientFlyingArrow` 60 Hz 定时器泄漏与逐发 `LoadObject`、箭伤回调改 `TWeakObjectPtr`，补齐 URO / `OnlyTickPoseWhenRendered` / 专用服停骨架 Tick / 剔除距离。
   - **3 处领域 SKILL 沉淀**：`skills/ue5-multiplayer-netcode/references/tutorial-ds-isolation-and-slide-netcode.md`（§5）、`skills/ue5-fps-arms-animation/references/bow-hand-string-contact.md`、`skills/ue5-ui-umg-slate/references/resident-dialogue-and-shop-previews.md`。
   - **退役清理**：`cleanup-summary.json` 记录本轮同盘移入 `trash/Ch1Q3toQ6Closeout20261213/` 共 **91 份 / 70.35 MB**（D 盘 42 份 / 11.19 MB，F 盘 49 份 / 59.16 MB，`sha256_mismatches=0`，清理 4 个空目录）。

---

## 本机二进制资产、编译校验与恢复边界（不随公开源码推送）

- **正式 UE 5.8 资产（F 盘 `Content`，`DefaultGame.ini` 100% Cook 覆盖，`-NullRHI` 全量实测合规）**：
  - `/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Meshes/SK_Stablemaster_Body_R8`（SkeletalMesh，62 骨含 38 手指，Non-Nanite，75,292 顶，2 材质槽，共享皮肤贴图全 `NeverStream=False`）
  - `/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_00A..03A_Stone`（Non-Nanite 多 LOD + 绿色 CustomDepth + `ForcedLodModel=2` 破碎）与更新后的 `DA_RiverLakeRocks_01`
- **保留的可编辑母版与回执**：
  - `D:/FPS3D/FPSGAME/SourceAssets/HillsVillageStable/StablemasterHandsR8/{StablemasterHandsR8.blend,SK_Stablemaster_Body_R8.fbx,fitted_left_grip.json,hand_rig_metrics.json,ue_import_receipt.json}`
  - `F:/FPSGAMEData/ArtProduction/HillsForestPath/StreamStones-R1/{Before/*,published.json,stream-stones-r1-audit.json}`
  - `F:/FPSGAMEData/ArtProduction/StorageLayout/Ch1Q3toQ6Closeout20261213/{cleanup-manifest.json,Receipts/{perkins_and_player_bow_after_metrics.json,nullrhi_session_assets_audit.json}}`
- **编链校验**：本机完整宿主 `FPSGAMEEditor Win64 Development` 零错误编译链接写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-13 22:54:11`，`76.89 MB`，`BUILD_EXIT=0`，`OUR_STALE=0`）；`runtime_tested=false`，未启交互式 UE/PIE；NAS 版本待备份。

---

## 与 `origin/main`（`8c8045b21`）并行基座边界说明

为严格保证公开 `origin/main` 零夹带并行会话未发布改动，本提交在独立隔离工作树中仅提交本轮 100% 纯属本阶段的新建/自有/纯差分文件与精确合入片段；以下共享宿主壳体挂点（与 `TownEnergyAndCh1Closeout20261213` 相同，因上游并行基座如 NPC 统一对话拆分、多任务世界基座、白崖矿脉与流式地牢宿主改造尚在本机工作区待发布）保留在本机已编译宿主并登记精确 SHA-256 于 `Integration/host-integration-manifest.json`，待对应并行基座合入 `origin/main` 后零冲突合流：
- `ChapelDialogueComponent.{h,cpp}`、`ChapelDialogueSmithTraining.cpp`、`ResidentConversation.cpp`
- `TemperateHillsWorld.{h,cpp}`、`TemperateVillagePlans.cpp`、`TemperateHillsProduction.cpp`、`TemperateHillsTerrain.cpp`、`HillsTavernSite.cpp`、`LumberMillQuestSubsystem.cpp`
- `MineCavernProgressionSubsystem.cpp`、`ProductionHarvestSubsystem.{h,cpp}`、`FPSPlayerBodyAnimInstance.cpp`
- `ColdSteelHUDWidget.h`、`ColdSteelInventoryRules.cpp`、`ColdSteelNpcDialogue{,.Actions,.Catalog,.Quests,.Types}.*`、`ColdSteelProfileLoading.cpp`、`ColdSteelShopModel.cpp`、`ColdSteelTutorialBanner.cpp`、`ColdSteelVillageTree.cpp`、`ColdSteelWorldInteraction.cpp`、`ColdSteelWorldMapData.{h,cpp}`、`SColdSteelWorldMap.cpp`
