# 程序化建筑墙根台基与室内净空防穿透规范（VillageWallRootDressing）

2026-11-30 酒馆餐厅地面石块突起根因沉淀：程序化外墙基座（`UVillageWallRootDressing`）曾因酒馆朝向偏角写成 `+90°` 而非真实 `-90°`，且缺少室内空间几何守卫，导致外墙台基横切穿过室内地板。后续任何程序化墙根/台基/地坪装饰必须遵守以下三条硬约束。

## 1. 变换真源与朝向约定

- **禁止手猜建筑本地朝向偏角**：优先直接读取场景中已生成建筑 Actor 的 `GetActorTransform()`；使用 `SiteFrame(X, Y, YawDeg)` 回退时，必须与流式/装配代码（如 `HillsTavernSite`、`TemperateVillageSite`）共用同一符号约定，并用离线脚本交叉核验每条墙线的世界坐标与真实墙壳重合。
- **门洞与敞开柱廊显式留口**：每段 `FWallRun` 的 `Gaps` 区间须覆盖门框两侧净宽与敞开柱廊入口，禁止台基、碎石或草丛横跨门槛。

## 2. 永久室内净空守卫（`FInteriorKeepout2D`）

- 程序化外墙装饰生成前，必须为村庄/据点内**全部建筑**（`VillageWallRootDressing` 覆盖全部 11 栋）注册朝向一致的室内净空框 `FInteriorKeepout2D`（含门廊安全裕量）。
- 每一个台基段（`BayPoses`）、转角石（`CornerPoses`）及墙根碎石/杂草实例（`PlaceDetail`）在入队前必须通过 `OverlapsAnyInterior(WorldXY, PadCm)` 检查；命中即拒收并计入 `GuardRejectedBays / GuardRejectedCorners` 日志告警，不得落入室内。
- 贴花（`M_DefenseGroundWear`）与所有墙根 ISM 保持 `NoCollision`、`SetCastShadow` 按石/草分流、并设明确 `SetCullDistances`（杂草 `3200–4800 cm`，石块 `3800–5600 cm`）；`NM_DedicatedServer` 全程跳过。

## 3. 离线零穿模审计门禁

- 每次调整建筑占位、朝向或墙根基座后，必须运行 `Tools/WorldGeneration/VillageWallRoots/audit_wall_roots_interior_clearance.py`，要求全建筑检查 **`violations = 0`**；必要时辅以 `capture_wall_roots_fix_qa_20261130.py` 无头 D3D12 实拍确认室内地板与门廊无突起。
