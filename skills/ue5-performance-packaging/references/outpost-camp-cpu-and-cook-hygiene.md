# 外围据点营地 CPU 热路径裁剪与 Cook 打包核对规范

本页沉淀自 `QuarryOutpost20261129`（白崖采石场与林道伐木场联合性能治理），适用于所有包含巡航马车、多工位作息 NPC 及距离流送子关卡的外围生产据点。

## 1. 停泊载具零姿态开销与动态附件视锥裁剪

1. **静止停泊跳过全套姿态解算**：马车落地停靠且进入 `Parked*` 状态后，立置 `bParkedPoseSettled = true`（仅当 `Phase`、`bLoaded` 或位置改变时复位），直接跳过每帧 4 轮旋转、前轴转向、马匹贴坡与路径采样。
2. **动态缰绳与手持工具双闸门裁剪**：
   - `GetNetMode() == NM_DedicatedServer` 直接返回（专服无需驱动纯视觉缰绳/工具局部姿态）；
   - 非专用服按 `WasRecentlyRendered(0.35f ~ 0.50f)` 门控，远离或视锥外时跳过骨骼 Socket 查询、手部矩阵解算与 `SetWorldTransform`；仅在显隐状态真正变化时写 `SetVisibility`（缓存 `bReinsVisible` 避免每帧标脏渲染状态）。

## 2. 夜间静坐零射线快路径与距离门控 Actor 扫描

1. **作息静坐快路径**：工人在夜间进入 `RestingInShelter` 或 `SittingInTavern` 后，不得再每帧调用 `ComputeShelterAccessPoints` / `ComputeTavernAccessPoints`（内含建筑组件数组遍历与 1–5 次 `SampleGroundZ` 物理射线）或每帧无条件 `SetActorLocationAndRotation`。
   - 仅在切入进出状态时计算一次路径；
   - 若生成时子关卡尚未流送，记 `bSeatedFromRealBuilding = false`，待玩家靠近且流送建筑就绪后再单次对齐真实家具座标并置 `true`；
   - 共享门自动关闭前须同时检查玩家与所有处于 `WalkingTo* / WalkingOutOf*` 状态的同营工人净距（`240 cm`），避免先后进门互相夹门反复开关。
2. **禁止空转全图 `TActorIterator<AActor>`**：外围据点子系统查找流送院落或洞口 Actor 时，一律绑定 `1.0 s` 冷却 + 玩家近距门控（`IsAnyPlayerNear*(42000 ~ 45000 cm)`，略大于 `350–390 m` 流送边界），玩家在主村或其他区域时全图遍历成本为 `0`。

## 3. 新增外围据点打包核对清单

每落地一个通过代码 `LoadObject` / `FSoftObjectPath` 异步或运行时加载的外围据点，必须在 `Config/DefaultGame.ini` 同步核验并补齐：
- `[/Script/UnrealEd.ProjectPackagingSettings]` 下 `+DirectoriesToAlwaysCook=(Path="/Game/ForestPathStudy/VillageRegion/<Outpost>")`；
- UFS 纯图片/图标目录（如 `ColdSteelUI/OutpostUpgrades`）纳入 `+DirectoriesToAlwaysStageAsUFS`。

## 4. 参考实现

- `Config/DefaultGame.ini`
- `Source/FPSGAME/WorldGeneration/QuarryOperationsSubsystem.{h,cpp}` / `LumberMillOperationsSubsystem.{h,cpp}`
- `Source/FPSGAME/WorldGeneration/QuarryQuestSubsystem.{h,cpp}` / `LumberMillQuestSubsystem.{h,cpp}`
- `Source/FPSGAME/WorldGeneration/QuarryStoneWagon.{h,cpp}` / `LumberMillTimberWagon.{h,cpp}`
- `Source/FPSGAME/WorldGeneration/QuarryWorkerActor.{h,cpp}` / `LumberMillWorkerActor.{h,cpp}`
