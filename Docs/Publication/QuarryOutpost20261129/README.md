# 白崖采石场营地、外围据点升级、地标传送与双营地联机/性能联合加固交付（`QuarryOutpost20261129`）

本批公开 2026-11-27 至 2026-11-29 围绕 `L_ForestPathVillage` / `L_ForestQuarry` 完成的白崖采石场营地建设（`QuarryPerimeter-R3`、`QuarryCamp-R1..R6`）、外围据点升级体系、地标传送控制台命令，以及**白崖采石场 + 林道伐木场**联机健壮性、结算容错、打包与运行时性能联合优化的独立代码、全套制作脚本、沉淀 SKILL 与清理摘要。

> **暂搁说明**：白崖深窟地牢（`QuarryCavern`）本轮未获用户认可，已登记至 [待办事项](../../Backlog.md) 交由后续独立会话重做，本批不将其作为已完成功能推送。

---

## 1. 公开交付范围

1. **白崖采石场独立运行时核心模块**
   - `Source/FPSGAME/Tasks/QuarryQuestTypes.h`、`Source/FPSGAME/WorldGeneration/QuarrySupplyRoute.h`：采石场 7 怪清除/修复任务状态位包、本地坐标转换与 `16:00` 提前发车补给路线真源。
   - `Source/FPSGAME/WorldGeneration/QuarryStoneWagon.{h,cpp}`：可乘载运石马车、停泊零计算（`bParkedPoseSettled`）、`SetDriverWorker` 幂等防 `60–144 Hz` 网络风暴、停泊期禁写脏 `ServerWorldTime`（空闲 `0.5 Hz` / 行驶 `10 Hz`）、客机首包直落 + 前馈外推、动态缰绳专服跳过与 `WasRecentlyRendered(0.5f)` 视锥裁剪。
   - `Source/FPSGAME/WorldGeneration/QuarryWorkerActor.{h,cpp}`、`QuarryWorkerAnimInstance.{h,cpp}`：3 名角色差异化采石工人、`bWasMountedOnClient` 下车同包乱序位置回补、浮点死区滤波（`1 cm/s` / `2 cm`）、静止 `1 Hz` 降频与动态工具 `WasRecentlyRendered(0.35f)` 裁剪。
2. **伐木场同类联机/性能同步修复（直入 `origin/main` 既有模块）**
   - `Source/FPSGAME/WorldGeneration/LumberMillTimberWagon.{h,cpp}`：同步修复 `SetDriverWorker` 停泊期每帧 `ForceNetUpdate()` 与 `ServerWorldTime` 写脏，空闲压至 `0.5 Hz`，动态缰绳接入专服跳过、`bReinsVisible` 缓存与 `WasRecentlyRendered(0.5f)` 裁剪。
   - `Source/FPSGAME/WorldGeneration/LumberMillWorkerActor.{h,cpp}`：同步补齐 `ReplicatedWorkTempo`、`bWasMountedOnClient` 下车同包回补、浮点死区滤波、`1 Hz` 静止降频与动态工具视锥裁剪。
3. **打包常驻目录配置**
   - `Config/DefaultGame.ini`：补齐 `DirectoriesToAlwaysCook`（`/Game/ForestPathStudy/VillageRegion/LumberMill` 与 `/Game/ForestPathStudy/VillageRegion/Quarry`）及 `DirectoriesToAlwaysStageAsUFS`（`ColdSteelUI/OutpostUpgrades`）。
4. **采石场与外围据点 UI 全套离线制作工具链（13 份脚本）**
   - `Tools/WorldGeneration/ForestVillage/` 下全部 12 份采石场采集/地形接坪/建筑建模/营地装配/运石马车/工人动作与捕获脚本 + `Tools/UI/publish_outpost_upgrade_assets.py`。
5. **共享宿主集成说明（严守 `WORKFLOW.md` §7–§8，不夹带并行未合入模块）**
   - `QuarryQuestSubsystem`、`QuarryOperationsSubsystem`、`LumberMillQuestSubsystem`、`LumberMillOperationsSubsystem`、`VillageOutpostUpgrades`、`VillageOutpostPersistence`、`SOutpostUpgradePanel`、`ColdSteelWarehouseModel`、`SColdSteelWorldMap`、`ChapelDialogueComponent`、`TemperateHillsQuarryTravel` 因共享宿主文件同时含并行会话未合入 `origin/main` 的功能（`WitchHutOutpost20261129`、`VillageDoorsR1` 等），其完整改动与挂点记录于 [Integration/shared-host-hooks.md](Integration/shared-host-hooks.md)。
6. **沉淀 SKILL（3 项高复用规范）**
   - [外围据点流送、马车与营地门联机同步规范](../../../skills/ue5-multiplayer-netcode/references/outpost-streaming-wagon-and-door-sync.md)（接入 `ue5-multiplayer-netcode`）
   - [外围据点营地 CPU 热路径裁剪与 Cook 打包核对规范](../../../skills/ue5-performance-packaging/references/outpost-camp-cpu-and-cook-hygiene.md)（接入 `ue5-performance-packaging`）
   - [外围据点纯魂升级位包与每日补给满仓防吞结算规范](../../../skills/ue5-save-load-replication/references/outpost-daily-delivery-and-upgrade-settlement.md)（接入 `ue5-save-load-replication`）

---

## 2. 本地资产依赖、构建与清理核验

- **本地 UE 二进制资产（不随公开 Git 再分发）**：
  - 白崖采石场建筑/地形/运输/动作正式资产位于 `/Game/ForestPathStudy/VillageRegion/Quarry/`（`19/19` 核心 `.uasset` 核验齐备），发布与回滚原件留存于 `F:/FPSGAMEData/ArtProduction/HillsForestPath/{QuarryCamp-R1,QuarryPerimeter-R3}/`。
  - 外围据点升级 UI 15 张正式图/图标位于 `Content/ColdSteelUI/OutpostUpgrades/`，SHA-256 回执位于 `F:/FPSGAMEData/ArtProduction/ColdSteelUI/OutpostUpgrades20261128/publish-receipt.json`。
- **构建与产物新鲜度**：
  - 本机完整工作区已于 `2026-11-29 12:43:41` 零错误完成 `FPSGAMEEditor Win64 Development` 编译与链接（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `61,296,128 bytes`，19/19 改动源文件 `STALE_COUNT=0`，日志 `Saved/BuildEditor/quarry-lumber-mp-perf-20261129.log`）。
- **冗余/审查/废案归档**：
  - 本次对话产生的 **252 份** 一次性脚本、过程审查截图、废弃地牢审查图与中间日志（共 **`216.60 MB`**）已按 `WORKFLOW.md §4` 全部移入 `trash/QuarryOutpostCloseout-20261129/`（含 SHA-256 前后读回校验，`errors=0`），摘要见 [cleanup-summary.json](cleanup-summary.json)，逐文件完整清单留存于 `F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryOutpostCloseout-20261129/cleanup-manifest.json`。
- **实机验证状态**：`runtime_tested=false`（遵循默认后台开发规则，未启动交互式 UE/PIE 试玩；待用户单机与 Host+Client 联机实测，待 Y 盘 NAS 备份）。
