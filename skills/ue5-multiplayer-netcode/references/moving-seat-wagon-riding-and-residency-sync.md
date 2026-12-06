# 移动载具交互乘座、客机防回拉与联机流送/技能掩码同步规范

沉淀自 `ProactiveIdleStreaming20261206`、`HillsLoadingOpt20261206`、`TavernEveningAndWagons20261206` 与 `WagonScheduleAndRiding20261206`（含审后 4 项联机加固）。适用于可交互坐上行进马车/载具的 `UFPSFurnitureRestComponent` 扩展、远端技能预载同步与 P2 子关卡晚入守卫。

## 1. 移动座椅（行进马车后排）双端零抖动铁律

1. **挂载本地坐标系 + 零逐帧位置带宽**：将 `FFurnitureRestState::MountComponent`（须为复制载具构造器 `CreateDefaultSubobject` 稳定命名默认子对象，如 `RearPassengerSeatBox`，自带 `IsSupportedForNetworking()`）、`bMovingSeat` 以及挂载本地 `Root` / Phase-1 `Approach` 一次性写入复制态；途中主客机与旁观端完全由 `LiveSeatRoot() = State.Root * MountComponent->GetComponentTransform()` 本地解算，**途中 0 字节额外位置同步**。
2. **必须绕过乘车期 `OnRep_ReplicatedMovement()` 防橡皮筋抖动**：角色保持 `bReplicateMovement=true`，服务端每帧下发的世界坐标快照带 50–150 ms RTT 延迟。`AFPSGAMECharacter::OnRep_ReplicatedMovement()` 在 `Rest && Rest->IsMovingSeat()` 时必须刷新 `LastNetMovementAt` 并提前 `return`，禁止 `Super::OnRep_ReplicatedMovement()` 将 `AutonomousProxy` 或 `SimulatedProxy` 拉回后方。
3. **骨骼网格与身体网格同步绑定 Tick 先决依赖**：仅在 `UFPSFurnitureRestComponent` 上 `AddTickPrerequisiteActor(Wagon)` 仍会让 `Pawn->GetMesh()` 与 `Body->GetBodyMesh()` 滞后 1 帧（`470 cm/s` 下错位 `6–8 cm`）。须在 `SyncMountTickPrerequisite()`（`ApplyState()` 与 `TickComponent()` 幂等维护、`EndPlay()`/下车解绑）为 `Pawn->GetMesh()` 与 `Body->GetBodyMesh()` 同时注册 `AddTickPrerequisiteComponent(RestComp)`，且三辆载具与本组件同处 `TG_PrePhysics`。
4. **行进载具上车 RPC 严禁走无参服务端重扫射线**：客机对移动载具按 `[E]` 时，50–150 ms 后载具已前移 `20–70 cm`，服务端重做 `ResolveFocus()` 极易扫空窄座椅盒。应改走 `ServerInteractMovingSeat(UPrimitiveComponent* TargetMount, int32 PreferredSlot)`：服务端校验 `Wagon.PlayerSeat` Tag、载具直立度（`Dot ≥ 0.85`）、`420 cm` 2D RTT 距离容差、权威座位去重与 `!IsRiding && !IsDodging && !IsSliding` 互斥；旁观客机（`SimulatedProxy`）由 `UFPSPlayerBodyComponent` 检测到 `FurnitureClip` 非空自动按需绑定 `EFPSBodyClipGroup::Rest`。
5. **客机下车先吸附落点再恢复碰撞**：Phase 4 退出期在服务端冻结起跳世界位 `State.Approach` 与实测安全落点 `State.Exit`（不依赖 `MountComponent`）；客机 `ApplyState()` 结束乘车时必须先将 Pawn `TeleportPhysics` 到 `State.Exit`，再恢复胶囊碰撞与 `MOVE_Walking`。
6. **装货碰撞与远距视觉回收守卫**：
   - 货仓装货（如伐木车 `16:00` `UpdateWalkDeckForLoadState`）须将 `BedWalkDeck` 严格限制在货仓区间内，且抬升循环必须跳过 `UFPSFurnitureRestComponent::IsResting(Char)`，禁止把后排乘客顶上货物；
   - 载具 155 m 远距视觉卸载（`UpdateVisualResidency`）必须将 `UFPSFurnitureRestComponent::HasSeatedPlayerOnActor(World, this)` 纳入 `bForceKeep`。

## 2. 货运马车与营地工人的相关性分层

- **货运马车**保持 `bAlwaysRelevant = true` + 停靠 `0.5 Hz` / 行进 `12 Hz` 节流 + `155 m` 客户端视觉卸载（确保远端客机 M 键世界地图实时追踪全部三车且远距队友搭乘不断流）；
- **营地工人**保持 `bAlwaysRelevant = false` + `180 m` 网络剔除半径（严格大于 `145/155 m` 视觉驻留阈值），并在 `EndPlay()` 解绑异步句柄与 Tick 先决依赖。

## 3. 远端已学技能 8 字节同步与 P2 营地子关卡晚入

- `AColdSteelPlayerState` 复制 8 字节 `uint64 LearnedSkillMask`（覆盖 45 项技能树），客机学习或洗点后由 `ColdSteelPlayerProfileSync` 触发刷新，使远端队友仅预载实际已学技能、消除未学技能突发加载；
- 拆出的外围营地子关卡（`L_ForestLumberMill` / `L_ForestWitchHut`）在 `ForestOutpostEntry` 中检查 `ClientHasInitializedLevel` 与传送/卸载灯效刷新，并在任务子系统加子关卡未加载禁刷怪守卫。

## 4. 参考实现

- `Source/FPSGAME/Movement/FPSFurnitureRestComponent.{h,cpp}` / `Source/FPSGAME/FPSGAMECharacterProfile.cpp`
- `Source/FPSGAME/WorldGeneration/{LumberMillTimberWagon,QuarryStoneWagon,IronMineOreWagon}.{h,cpp}`
- `Source/FPSGAME/Multiplayer/ColdSteelPlayerState.{h,cpp}` / `Source/FPSGAME/WorldGeneration/ForestOutpostEntry.cpp`
