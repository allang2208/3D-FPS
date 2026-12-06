# 新手教程全链路升级（`NewPlayerTutorial20261204`）、`CAPS / [P]` 角色状态栏 V2（`CharacterStatusPanelV2_20261206`）与即时冲刺滑铲收尾归档（`TutorialStatusSlideCloseout20261206`）

本批公开 2026-12-06 完成的三项纯 C++ 与冷钢 UI/玩法工程交付、全链路联机/性能/Nanite 审计加固、沉淀 SKILL 规范及退役清理摘要：
1. **新手引导 12 阶段全链路升级与精修（`NewPlayerTutorial20261204`）**：空身零技能开局、10 类武器精通装备自动习得、拯救前铁匠头顶与阶段 12 教堂入口金色光柱（复用已常驻 Cook 的 `/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar`）、默认宽幅无底板顶部提示栏统一指引（最高 `1480 px` 延展、`LeftFree ≥ 780 px` 开抽屉顶栏停靠与 12 Hz 节流）、一/二波零经验矿工数值校准（`39 HP` 精准 3 拳 / `140 HP` 重击或冲刺攻击一击必杀、关闭安全帽首击格挡、城门主路 `<6 m` 防贴脸换点、未完成双招自动再刷循环）、阶段 6 滚轮来回切回大剑与 0.6 s 缓冲、教程期玩家 `≥15%` 锁血防阵亡与清波/升级回满血体、通过招式演练升级 `Lv.2` 强制铁匠对话（客户端/服务端 `InReach` 双端放行并自动收起遮挡面板）、修女对话完成/退出即刻撤空气墙/光柱并恢复 `AFPSWeatherManager` 世界时间流动、三层客机禁入（`PreLogin` / `OnPostLogin` / `MenuHostRoom`）、专用服 `NM_DedicatedServer` 空档案防误启守卫、终态 `Completed (255)` `Tick` 零开销快路径及 F6「新玩家测试」零落盘沙盒。
2. **`CAPS / [P]` 角色状态栏冷钢微雕双栏与三段式详情浮窗（`CharacterStatusPanelV2_20261206`）**：统一 `88×76 px` 自由属性点/LV 双徽章、2×2 微雕核心资源格（含新增 `Experience` 四角金星与 `HUDGold/HUDGoldDim` 经验条）+ 常驻 `饱腹 / 水分 / SAN` 三列薄条、560 px 响应式双栏矩阵、6 类当前武器动态真实字段（枪械/近战/采集工具/弓/法杖/徒手，清零死行与错位 0 值）、384 px 三段式真实构成与实战收益浮窗（自动 `Danger` 预警 + 教程顶栏 `TargetTop+132 px` 净空避让）、加点教程三层同步 sRGB 金色呼吸高亮（Hero 徽章 + 基础属性卡外框与胶囊 + 6 属性行与 `+` 钮，末点同帧清零）、右侧竖栏 `背包 [I]` 脉冲，以及三项性能加固（`InspectEquippedArmorSet` 套装总数常量缓存去 10 Hz 全目录 JSON 解析、`RefreshStatus` 隐藏页签跳过刷新、`UpdateStatusTooltipPlacement` 位置/内容版本缓存去每帧 `ForceLayoutPrepass`）。
3. **即时冲刺滑铲取消奔跑时长门槛与联机零拉回加固（`MovementDualWieldTuning_20261202` 2026-12-06 续调）**：移除持续奔跑 1.5 s 门槛（`SlideRequiredSprintDuration = 0.0f`，地面进入 `bIsSprinting` 即刻可滑铲），`SprintPressed()` 即时 `RefreshMovementState()` 覆盖同帧 `Shift+C/Ctrl`，`StartSlide()` 清空 `SprintPressedAt` 防极速滑铲跳误触闪避，并在 `StartSlide()`/`StopSlide()` 首帧原子写回 `bWantsToSlide`/`bWantsToSprint` 根除 `NM_Client` 首包 `FLAG_Custom_2` 1 帧拉回。

> **构建、模型/Nanite 与验证状态**：`FPSGAMEEditor Win64 Development` 终编零错通过（`BUILD_EXIT=0`、`STALE=0/8`、`PDB_HITS=4/4`，落盘 `Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-06 19:56:13`，`70,439,936 B`，保留终编日志 `Saved/BuildEditor/audit-mp-perf-fixes-20261206.log`）；本批为 **100% 纯 C++ 与文档交付，零新建/导入 3D 模型或 `.uasset`**（仅复用既有半透明 VFX `/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar`，按规范关闭 Nanite / `NoCollision` / `CastShadow=false`）；遵循后台开发规则未启动交互式 UE/PIE（`runtime_tested=false`，待用户进游戏与联机 PIE 复验）。

---

## 1. 公开交付范围（仅源码、SKILL 与发布文档，零二进制资产与日志）

1. **新手引导独立 C++ 模块与玩法契约（7 个新文件）**
   - `Docs/Tasks/new-player-tutorial-20261204.md`
   - `Source/FPSGAME/Tasks/NewPlayerTutorialTypes.h`
   - `Source/FPSGAME/WorldGeneration/{NewPlayerTutorialSubsystem.h,NewPlayerTutorialSubsystem.cpp,NewPlayerTutorialCombatAndStats.cpp,NewPlayerTutorialPotions.cpp,NewPlayerTutorialViews.cpp}`
2. **角色状态栏 V2 独立与纯增量 C++ 模块（12 个文件）**
   - 新增：`Source/FPSGAME/UI/{ColdSteelCharacterSheetRefresh.cpp,ColdSteelStatusTooltipSpec.h,ColdSteelStatusTooltipData.cpp,ColdSteelStatusTooltip.cpp}`
   - 纯增量：`Source/FPSGAME/UI/{ColdSteelVitalsSlate.h,ColdSteelDetailRow.h,ColdSteelDetailRow.cpp,ColdSteelCharacterSheet.cpp,ColdSteelHUDReadouts.cpp,ColdSteelPanelNavigation.cpp,ColdSteelStaminaHUD.cpp,ColdSteelExpHUD.cpp}`（共 8 个纯本批增量文件）
3. **新手引导权威/时钟/联机/战斗纯增量挂点（8 个文件）**
   - `Source/FPSGAME/FPSGAMEGameMode.cpp`（`PreLogin` 三层禁客第一道门禁）
   - `Source/FPSGAME/Multiplayer/ColdSteelNetWorldSubsystem.cpp`（`OnPostLogin` 兜底禁客退房）
   - `Source/FPSGAME/FPSWeatherManager.cpp`（教程期世界时钟/天气冻结与退出瞬时恢复 `NetworkPublishLeft=0`）
   - `Source/FPSGAME/Monsters/FPSCombatHealthComponent.cpp`（基于 `origin/main` 精确重放：仅合入教程期玩家 `≥15%` 锁血保底）
   - `Source/FPSGAME/UI/ColdSteelProfileRewards.cpp`（教程矿工 `TagMinerZombie` 零经验/零击杀魂守卫）
   - `Source/FPSGAME/Weapons/{RuneSwordActions.cpp,RuneSwordDashAttack.cpp}`（重击与冲刺攻击完成上报）
   - `Source/FPSGAME/NPC/ChapelDialogueFirstAid.cpp`（清怪与拾取前急救锁定门禁）
4. **文档、规范与沉淀 SKILL（8 个文件）**
   - `Docs/Production/README.md`（基于 `origin/main` 精确重放登记 `CharacterStatusPanelV2_20261206` 与 `NewPlayerTutorial20261204` 条目，移除已归档旧预览图死链）
   - `Docs/UI/ui-cold-steel-design-system.md`（基于 `origin/main` 精确重放补齐 `2026-12-06 CAPS / [P]` 状态栏 V2 条款）
   - `skills/ue5-ui-umg-slate/{SKILL.md,references/status-panel-v2-and-tutorial-gold-sync.md}`：沉淀统一宽幅顶部提示栏（`1480 px` / `LeftFree ≥ 780 px` / 12 Hz）、状态栏 V2 视觉/双栏/浮窗顶栏避让、三层同相 sRGB 金色呼吸高亮与三项高频性能缓存红线。
   - `skills/ue5-multiplayer-netcode/{SKILL.md,references/tutorial-ds-isolation-and-slide-netcode.md}`（第 30 条）：沉淀 `NM_DedicatedServer` 空档案防误启教程守卫、三层禁客与远程强制对话双端 `InReach` 对称豁免，以及即时冲刺滑铲 `FLAG_Custom_2` 原子同步与 `SprintPressedAt` 防误触闪避规范。
   - `Docs/Publication/TutorialStatusSlideCloseout20261206/{README.md,cleanup-summary.json}`

---

## 2. 冗余与一次性文件清理摘要（详见同目录 [`cleanup-summary.json`](cleanup-summary.json)）

- **总计归档**：**`11` 个文件 / `1,525,072 B`（`1.45 MiB`）**，逐文件 SHA-256 读回校验 `ALL_VERIFIED=True`：
  - **F 盘归档**（`F:/FPSGAMEData/trash/TutorialStatusSlideCloseout20261206/ArtReviews/ColdSteelUI/StatusPanelAudit20261206/`）：2 张施工前设计对比预览图（`status_panel_before_vs_after.png`、`status_tooltip_redesign_preview.png`，`1,488,895 B`），空目录已移除；
  - **D 盘归档**（`D:/FPS3D/FPSGAME/trash/TutorialStatusSlideCloseout20261206/`）：5 份已被终编日志替代的中间过程编译日志（`BuildEditor/*.log`，`9,886 B`；终编核验日志 `Saved/BuildEditor/audit-mp-perf-fixes-20261206.log` 保留在位）及 4 份一次性脚本/HTML 预览原件（`scratch/{render_status_audit_previews.py,split_status_files.py,status_panel_before_vs_after.html,status_tooltip_redesign_preview.html}`，`26,291 B`）。

---

## 3. 与并行未推送会话隔离说明

- 本次提交严格遵守 `WORKFLOW.md §8`，基于最新 `origin/main` 使用独立临时 `GIT_INDEX_FILE` 构建提交并采用非强制推送，完全不改动本地 `HEAD`、`.git/index` 或其他并行会话的工作区文件。
- 下列既包含本批挂点/即时冲刺滑铲改动、又与本地工作区中其他并行未推送会话（如 `HillsLoadingOpt20261206`、`ProactiveIdleStreaming20261206`、`RuntimeResidencyOpt20261206`、`MovementDualWieldTuning_20261202`、`TailoringWorkbench_R2_20261204`、坐骑/法术轮盘等）深度交织的共享源码文件，均完整保留在本地工作区（且已合入本机终编 `UnrealEditor-FPSGAME.dll`），**不在本批公开提交中夹带未验收并行改动**：
  - `Source/FPSGAME/FPSGAMECharacter.h`、`Source/FPSGAME/FPSGAMECharacterInput.cpp`、`Source/FPSGAME/Movement/FPSPlayerDodge.cpp`（即时冲刺滑铲与未学闪避门禁）
  - `Source/FPSGAME/UI/{ColdSteelHUDWidget.h,ColdSteelHUDWidget.cpp,ColdSteelHUDConstruction.cpp,ColdSteelProgressNotification.h,ColdSteelProgressNotification.cpp,ColdSteelInventoryTheme.cpp,ColdSteelInventoryPresentation.cpp,ColdSteelInventoryWidget.cpp,ColdSteelInventoryPopup.cpp,ColdSteelQuickSlot.h,ColdSteelQuickSlot.cpp,ColdSteelAreaPickup.cpp,ColdSteelQuickBarModel.cpp,ColdSteelWarehouseHUD.cpp,ColdSteelStatusModel.h,ColdSteelProfileRuntime.cpp,ColdSteelProfileItems.cpp,ColdSteelNpcDialogue.cpp,ColdSteelNpcDialogueActions.cpp,ColdSteelSkillTreeDetail.cpp,ColdSteelWorldInteraction.cpp,TransitStartupMenu.cpp,DevelopmentPanelTools.cpp}`
  - `Source/FPSGAME/Skills/{ColdSteelSkillTree.h,ColdSteelSkillTree.cpp,ColdSteelSkillTreeModel.cpp,ColdSteelSkillModel.cpp}`
  - `Source/FPSGAME/WorldGeneration/{TemperateHillsWorld.h,TemperateHillsWorld.cpp,ForestVillageLocalEntry.cpp}`
  - `Source/FPSGAME/NPC/{ChapelDialogueComponent.h,ChapelDialogueComponent.cpp,ArtisanDefenseComponent.cpp}`、`Source/FPSGAME/Characters/VillageArtisanVitalsComponent.cpp`、`Source/FPSGAME/Production/ProductionToolEquipment.cpp`、`Source/FPSGAME/Tasks/TaskTrackingSubsystem.cpp`、`Source/FPSGAME/Building/VoxelBuildWorldSave.cpp`
- 同步修复的并发编译阻塞 1 行（`ColdSteelEquipmentIcon.cpp` `.Get()`）属于并行任务范围，亦未夹带入本提交。
