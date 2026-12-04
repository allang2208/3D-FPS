# ObservatoryCloseout20261204 收尾发布说明（2026-12-04）

## 1. 发布范围（仅源码、可复现 Python 制作/导入脚本与技能/流程文档，零二进制资产）

- **天气系统、UDW 随机漂移双端修复与天文台据点升级规则（`ObservatoryOutpostWeather_20261203` + `ObservatoryOutpostNetPerfAudit20261204`）**：
  - `Source/FPSGAME/FPSUDSBridgeComponent.cpp`：移除 `HasAuthority()` 限制，在主机与 `NM_Client` 双端统一强制关闭 UDW `Begin Play Weather is Random` 与 `Random Weather Variation`（按枚举名解析 `Disabled`，防止 200–300 s 客机天气本地漂移）。
  - `Source/FPSGAME/FPSWeatherManager.h/.cpp`：补齐 `ApplyWeatherSeed`、`HasStormOnDay`、平滑雨天分布（~24% 湿润率）、跳时/开局分段云层前导对齐与暴风雨后自然转阴过渡。
  - `Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h`：新增第 4 据点山顶天文台 4 条升级轨（`ObservatorySouls` 0..5、`ObservatoryForecast` 0..3、`ObservatoryArcana` 0..3、`ObservatoryChime` 0..2），含每日灵魂暴击/暴风雨共鸣与秘境补给清单计算。
- **山顶天文台建筑 R6 打磨、机关与三楼封锁门（`MountainObservatoryR6Polish_20261204`）**：
  - `Source/FPSGAME/Building/ColdSteelDoor.h/.cpp`：新增权威复制 `bQuestLocked` / `SetQuestLocked()` / `IsQuestLocked()` 与 `ObservatoryQuest.LabDoor3F` 开局自动封锁，配合门槛平面推门方向优化。
  - `Source/FPSGAME/WorldGeneration/MountainObservatoryMechanism.h/.cpp` 与 `MountainObservatoryBell.h/.cpp`：望远镜/旋转穹顶与山顶钟楼交互实现。
  - `Tools/WorldGeneration/MountainObservatory/` 保留 **18 份** 干净、零密钥、可重复运行的 Blender/Meshy/UE5 无头制作与导入脚本（含 R6 弧墙内切圆碰撞、549 册魔法商店 HISM 古籍、3F 石栏杆、开放式塔窗、8 扇二楼可开关玻璃窗 `AColdSteelWindow`、科学家 Robe A 与 2 名科研助理全链条）。
- **天文台科学家与 2 名模块化 Groom 科研助理（`ObservatoryAssistants20261203` + `ObservatoryOutpostNetPerfAudit20261204`）**：
  - `Source/FPSGAME/NPC/MountainObservatoryAssistant.h/.cpp`：男 B（3F）+ 女 C（2F）模块化头模 + 7 路零插件依赖 HairStrands Groom + 60fps 科研动作循环；`bAlwaysRelevant=false`、`NetCullDistance=160 m`、分级剔除（`Body=100 m / Head=45 m / Groom=35 m`）与 `NM_DedicatedServer` 零网格/零 Groom 加载及关 Tick。
  - `Source/FPSGAME/NPC/MountainObservatoryScientist.h/.cpp` 与 `ObservatoryScientistAnimInstance.h/.cpp`：科学家 Robe A 装配、60fps 科研动作状态机与专服 `BodyMesh` 清理关 Tick。
- **四大外围营地中途自动接入契约（`ObservatoryQuestPrompt20261204` + `OutpostQuestAutoAccept20261204`）**：
  - `Source/FPSGAME/Tasks/{ScientistRescue,LumberMill,Quarry,MageRescue}QuestTypes.h`：统一互不重叠的探索触发半径（天文台 `40 m / Z≥58 m`、伐木场 `48 m`、采石场 `55 m`、女巫小屋 `42 m`）及天文台 4 怪全清 `AreAllMonstersCleared()` 契约。
- **技能与工作流规则沉淀（SKILL）**：
  - `skills/ue5-weather-workflow/references/storm-rain-integration.md`（UDW `Random Weather Variation` 主客双端禁用与事件栏非村庄图 2 s 节流）
  - `skills/ue5-pcg-building/references/scene-development-standard.md`（多边形弧墙内切圆碰撞与转角互锁、高空门前扇面碰撞+石栏杆、零共面家具与 HISM 古籍复用、弧墙可开合玻璃窗）
  - `skills/_shared/ue5-character-face-groom-workflow/SKILL.md`（外围/室内 Groom NPC `NetCullDistance=160 m`、分层视距与专服零加载规范）
  - `skills/ue5-performance-packaging/references/fpsgame-performance-development.md`（据点子系统 1 Hz 扫描节流、交互层世界缓存与 140 m 动画网络门禁）
  - `TASK-WORKFLOW.md`（外围营地中途自动接入联机防抢 HUD 规则、带 `+20 m` 滞回的 `TickLocalProximityFocus` 与定时奖励专服防空烧 + 迟到客机幂等补领）

## 2. 清理归档、内容依赖与并行隔离（不入公开 Git）

- **已归档冗余/一次性/检测截图/废案/自动备份文件**：**462 个文件（`676.15 MB`）** 已同盘迁移至 `trash/ObservatoryCloseout20261204/`，逐文件 SHA-256 读回校验零误差（`sha256_mismatches=0`）；完整逐文件恢复清单保存在隔离目录外 `F:/FPSGAMEData/ArtProduction/MountainObservatory/Closeout20261204/cleanup-manifest.json`，仓库摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `D:/FPS3D/FPSGAME/trash/ObservatoryCloseout20261204/`：61 文件（`7.44 MB`），含 `Work/{ObservatoryWeather20261203,ObservatoryAssistants20261203,ObservatoryQuestPrompt20261204,OutpostQuestAutoAccept20261204}` 一次性构建/导入/渲染日志、24 份退役科学家旧路线/一次性 D3D12 探针与拼图脚本及 `__pycache__`。
  - `F:/FPSGAMEData/trash/ObservatoryCloseout20261204/`：401 文件（`668.71 MB`），含 `ArtReviews/MountainObservatory` 全 27 组检测截图/对比图/验收报告、`R1-20261201/install_*.log`、`SourceAssets` 内 3 份 `.blend1` 自动备份、未选中的服装 Option 2 / V1–V2 概念旧稿及已退役的科学家旧雕脸/毛发/Bard 身中间路线（`MeshyAssembly`、`FaceSculpt`、`Outfit`、`Scientist_Hair_R1..R6.blend*` 等）。
  - 含 4 处目录联接的 `F:/FPSGAMEData/ArtProduction/MountainObservatory/ScientistHost` 遵循 `WORKFLOW.md §4.1` 保留未动；`R1-20261201/Before/` 关卡回滚包、`published.json` 与全部现用可编辑母版（`MountainObservatory_R1.blend`、`RobeAAssembly`、`Assistants/Assembly`、`Meshy*`、`V3` 概念与 `18` 份生产脚本）完好保留。
- **本地二进制资产依赖（不入公开仓库）**：
  - `/Game/ForestPathStudy/VillageRegion/MountainObservatory/{Arch,Materials,Props,Audio,Scientist,Assistants}/`（`F:/FPSGAMEData/Content/ForestPathStudy/VillageRegion/MountainObservatory/`）
  - `/Game/GameMaps/L_ForestPathVillage`（含 R6 建筑、549 册 HISM 古籍与 8 扇二楼交互玻璃窗）
  - 5 张天文台据点升级图标（`F:/FPSGAMEData/Content/ColdSteelData/`）
- **与本地并行未推送会话的严格隔离**：
  - 本次发布通过基于 `origin/main` 的独立临时工作树精确重放自包含源码、脚本与文档；依赖其他尚未推送至 `origin/main` 的村庄据点运营/仓库/对话重构头文件的胶水集成文件（`TemperateHillsWorld.*`、`TemperateVillagePlans.cpp`、`VillageOutpostPersistence.cpp`、`HillsNightPersistence.cpp`、`*QuestSubsystem.*`、`SOutpostUpgradePanel.*`、`ColdSteelHUDWidget.h`、`ColdSteelHUDTimeline.cpp`、`ColdSteelWorldMapData.cpp`、`ColdSteelWorldInteraction.cpp`、`ColdSteelWarehouseModel.cpp`、`ChapelDialogueComponent.*`、`ColdSteelNpcDialogue*.cpp`、`ColdSteelVillageTree.cpp`、`ColdSteelPlayerState.h`、`ColdSteelPlayerProfileAdmission.cpp`、`ResidentConversation.cpp`、`VillageResidentStatus.cpp`）完整保留在本机宿主工作区且已全部编链入最新本地 DLL，避免夹带未验收并行会话或破坏 `origin/main` 编译完整性。

## 3. 构建与测试状态

- **终版编链核验（本机完整宿主）**：`FPSGAMEEditor Win64 Development` 编链零错（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-04 14:42:56`，`65,418,240 B`，`STALE=0/15`，`DLL_STR_HITS=4/4`，`OBJ_SYM_HITS=5/5`）。
- **运行验收**：`runtime_tested=false`（遵循后台开发规则未主动启动交互式 UE/PIE；交由用户后续实机测试单机与联机表现）。
