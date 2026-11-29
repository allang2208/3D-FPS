# 外围据点流送子关卡、马车与营地门联机同步规范

本页沉淀自 `QuarryOutpost20261129`（白崖采石场与林道伐木场联机/性能联合加固），适用于所有距离流送外围据点（采石场、伐木场、研究站等）及其营地交互门、往返马车与作息工人。

## 1. 距离流送子关卡中的复制 Actor 与状态重载

1. **禁止把复制门/交互体生成到距离流送子关卡内**：主客机各自按距离（如 `350 m` 载入 / `390 m` 卸载）独立流送子关卡（`L_ForestQuarry` 等）。若服务器通过 `Params.OverrideLevel = StreamingLevel` 生成 `AColdSteelDoubleDoor`，客机与房主异步卸载/重载时会引发 NetGUID 映射失配或客机门体消失。应统一以 `OverrideLevel = nullptr`、`Owner = nullptr` 生成在 `PersistentLevel`。
2. **子关卡卸载后重入必须失效重涂双态**：任何维护 `CompoundActor` 弱引用的子系统（`QuarryQuestSubsystem`、`LumberMillQuestSubsystem`）在检测到 `!CompoundActor.IsValid()` 时，必须同步清零 `bAppliedCompoundState` 与 `bCompoundNavInvoker`，确保玩家离开再返回重流送新实例时立即重刷 `Ruin / Restored` 显隐与碰撞，杜绝破败/修复模型重叠。
3. **客机端提前异步预载营地资产**：修复完成后，客户端 `Tick()` 不能只做 `if (NM_Client) return;`，需以 `1.0 s` 节流解析 `Hills` 并触发与服务端相同的 `RequestOpsAssets()` 异步预载，消除客机首次驶近营地或马车进入相关距离时的同步加载掉帧。

## 2. 消除停泊期网络风暴与噪点复制

1. **幂等 Setter 必须先判等再 `ForceNetUpdate()`**：若服务器每帧在停泊分支调用 `Wagon->SetDriverWorker(nullptr)`，而 `SetDriverWorker` 无条件执行 `ForceNetUpdate()`，会把空闲马车推高至 **`60–144 Hz`** 持续全服广播。所有可被状态机重复写入的 Setter 必须先 `if (Field == InValue) return;`。
2. **停泊静止期禁止改写 `ServerWorldTime`**：`SetAuthoritativeState` 仅在阶段/载货/距离发生实质变化或处于行驶态时更新 `NetState.ServerWorldTime`；停泊态将 `NetUpdateFrequency` 压至 `0.5 Hz`（行驶态 `10–12 Hz`），工人静止/坐姿/乘车压至 `1 Hz`（自由步行 `10 Hz`）并对 `MoveSpeed`（`1 cm/s`）与 `ImpactPoint`（`2 cm`）做死区滤波。

## 3. 随车 NPC 同包下车竞态与重置清理

1. **下车同包乱序兜底**：随车 NPC 覆写 `OnRep_ReplicatedMovement()` 在 `MountedWagon.IsValid()` 时忽略服务器快照以防驾车抖动；但下车当帧若 `ReplicatedMovement` 先于 `MountedWagon = nullptr` 解包，会被静默丢弃。需记录 `bWasMountedOnClient`，在 `OnRep_WorkState()` 检测到由挂载变为非挂载时立即以 `GetReplicatedMovement()` 同步位置。
2. **F6 重置清缓存**：跨世界代次（`Generation`）变化或 `DespawnCampOperations()` 销毁营地时，必须同步清空对话组件本地确认缓存（`ConfirmedOutpostRanks`）与应急抢运状态（`PendingRescueDay = -1`）。

## 4. 参考实现

- `Source/FPSGAME/WorldGeneration/QuarryQuestSubsystem.{h,cpp}` / `LumberMillQuestSubsystem.{h,cpp}`
- `Source/FPSGAME/WorldGeneration/QuarryOperationsSubsystem.{h,cpp}` / `LumberMillOperationsSubsystem.{h,cpp}`
- `Source/FPSGAME/WorldGeneration/QuarryStoneWagon.{h,cpp}` / `LumberMillTimberWagon.{h,cpp}`
- `Source/FPSGAME/WorldGeneration/QuarryWorkerActor.{h,cpp}` / `LumberMillWorkerActor.{h,cpp}`
- `Source/FPSGAME/NPC/ChapelDialogueComponent.cpp`
