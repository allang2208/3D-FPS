# 共享宿主与并行模块集成说明（`QuarryOutpost20261129`）

本机工作区中，下列共享宿主文件同时包含并行会话（`WitchHutOutpost20261129`、`VillageDoorsR1`、`HillsVillageWarehouse`）尚未合入 `origin/main` 的依赖或扩展。按 `WORKFLOW.md` §7–§8，本批仅向 `origin/main` 直推零外部未合入依赖的独立模块、工具链、配置补丁、文档与沉淀 SKILL，并在本文件精确记录全部共享宿主挂点，供主线合入后无缝对接：

## 1. 采石场与伐木场运营/任务子系统
- `Source/FPSGAME/WorldGeneration/QuarryQuestSubsystem.{h,cpp}`
  - 营地工坊/工棚双开门（`SyncCampDoors`）已改在 `PersistentLevel` 生成（`OverrideLevel = nullptr, Owner = nullptr`），杜绝主客机 350 m 异步流送 `L_ForestQuarry` 引起的 NetGUID 失配；
  - `ResolveWorldActors()` 合并 `TagCompound` 与 `TagCavernEntrance` 为单轮扫描，并加 `1.0 s` 节流与 `IsAnyPlayerNearQuarry(42000.0f)` 门控。
- `Source/FPSGAME/WorldGeneration/LumberMillQuestSubsystem.{h,cpp}`
  - 补齐 `CompoundActor` 卸载重入时清零 `bAppliedCompoundState / bCompoundNavInvoker`，并以首轮扫 + `1.0 s` 节流 + `IsAnyPlayerNearMill(45000.0f)` 替代原 `4 Hz` 全图 `TActorIterator<AActor>`。
- `Source/FPSGAME/WorldGeneration/QuarryOperationsSubsystem.{h,cpp}` & `LumberMillOperationsSubsystem.{h,cpp}`
  - 采石场运石马车 `16:00` 提前发车；双子系统客户端补齐 `1.0 s` 节流 `Hills` 解析与 `RequestOpsAssets()` 异步预载；`DespawnCampOperations()` 清零 `PendingRescueDay = -1`；
  - 19:00 夜袭截止增加 `bFinishingInVillage`（回村进度 `≥ 80%`）免没收保护；
  - 采石场夜间工棚静坐（`RestingInShelter` + `bSeatedFromRealBuilding` 单次对齐 + 多人/玩家 `240 cm` 自动关门防夹）及双营地酒馆静坐（`SittingInTavern`）走零射线快路径。

## 2. 外围据点纯魂升级系统（方案 A + 修女守备风格卡片）
- `Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h`、`VillageOutpostPersistence.cpp`
  - 统一 `uint64 OutpostUpgradeRanks` 4-bit/轨纯魂升级公式（伐木场/采石场各 4 轨：规模、精炼副产、车队速度与应急抢运、工匠效率，全 37 项副产物 ID 已校验 100% 命中 `Content/ColdSteelData/items.json`）。
- `Source/FPSGAME/UI/SOutpostUpgradePanel.{h,cpp}`、`Source/FPSGAME/NPC/ChapelDialogueComponent.{h,cpp}`
  - 对齐城防升级卡片样式的冷钢外围据点升级抽屉；F6 重置时按 `Generation` 变化自动清零 `ConfirmedOutpostRanks`。

## 3. 满仓副产品优先防吞与大地图动态产量
- `Source/FPSGAME/UI/ColdSteelWarehouseModel.cpp`
  - 新增 `RemainingMainCapacityInSnapshot()`；伐木场/采石场每日交货改为**先塞高价值升级副产品**（不足整组按 1 件拆分填满，仅真溢出部分弹 `Warning` 横幅），再按剩余容量装入木材/石头并把超容部分安全送入 `PendingLumberWood` / `PendingQuarryStone`。
- `Source/FPSGAME/UI/SColdSteelWorldMap.cpp`
  - 新增 `LumberDailyWoodQuota()` / `QuarryDailyStoneQuota()`，替换全部 6 处写死 `+50 木材/石头` 为实际升级阶动态产量。

## 4. 地标快捷传送控制台命令
- `Source/FPSGAME/WorldGeneration/TemperateHillsQuarryTravel.{h,cpp}`、`TemperateHillsVisitQuarry.inl`、`Source/FPSGAME/Multiplayer/ColdSteelPlayerState.h`、`ColdSteelPlayerProfileAdmission.cpp`
  - 新增 `fps.Hills.VisitLumberMill`（别名 `tp.lumber`）、`tp.quarry`（`fps.Hills.VisitQuarry` 别名）、`fps.Hills.VisitWitchHut`（别名 `tp.witch`），含客机 `ServerRequestVisit*` 权威传送、下马安全检查与三点偏移防卡墙落地探测。
