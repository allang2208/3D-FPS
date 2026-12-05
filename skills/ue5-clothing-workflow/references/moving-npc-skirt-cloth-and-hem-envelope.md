# 移动长裙 NPC 零穿模三层防线（方案 A 布料 + `TG_LastDemotable` 下摆包络 + URO/RT 边界）

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

> 沉淀自服装店女店员 `AVillageTailorClerk`（韩素妍 R4.2 移动裙腿零穿模改造与联机/GPU 性能审计）。

---

## 1. 三层联合防线（根治移动中大腿/膝盖/小腿穿裙）

### 层 1：Blender 同侧筛分方案 A 碰撞体与 Chaos Cloth 参数
1. **严格同侧筛分腿部顶点构建碰撞体**：生成腿部胶囊时按左/右骨骼与同侧 `X` 符号筛分顶点，覆盖骨盆、后臀、沿 Y 前后双椭圆大腿、跨膝桥接、3 段覆膝小腿与足跟趾（典型配置 `19` 胶囊 + `4` 球体、`9` 个 `body_setups`），落盘 JSON 由 `FPSMageRobeAuthoring.cpp` 数据驱动烘焙。
2. **硬性入库门禁**：
   - Frame-0 净空门禁：`min_free_eff_margin >= +0.20 cm`（彻底杜绝首帧穿撞弹飞）。
   - 代理顶点法线全朝外：`inward_proxy == 0`（防止原生 Backstop 反向顶飞布料）。
3. **下摆跟随权重与纯内层收紧**：
   - 强化下摆双侧腿部跟随（约 `56% thigh + 22% calf + 22% pelvis`）减少摆动滞后。
   - 仅收紧被裙摆常年遮挡的大腿/上臀内层顶点，**100% 保持裙下外露小腿轮廓不变**（避免细腿畸变）。
   - 方案 A 布料基线：`MaxDistance=16.0 cm`、`ramp=14 cm`、`power=0.55`、`CollisionThickness=0.95`、`AnimDriveStiffness=0.14 / Damping=0.24`、`BackstopRadius=9.0`、`SubdivisionCount=4 / IterationCount=8 / bUseCCD=true`。

### 层 2：内层裤袜连续下摆包络着色器（`hem_conform.hlsl` + `hem_visibility.hlsl`）
- 对裙内裤袜/内衬材质（如 `M_TC_DarkTights`）接入既有 `Tools/BlueMageRobe/hem_conform.hlsl`（64 点实时裙面内收 WPO，裙下小腿位移为 0）与 `hem_visibility.hlsl`（`BLEND_MASKED`，仅遮蔽裙内 `≥5.6 cm` 深层覆盖区，保留连续不透明小腿与 `5.6 cm` 裙口内延，避免俯视角或走动掀裙露空洞）。

### 层 3：C++ LOD0 锁定 + `TG_LastDemotable` 同帧包络刷新
- **布料绑定在 LOD0**：启用布料时必须调用 `Body->SetForcedLOD(1)` 锁定 LOD0 且置 `AlwaysTickPoseAndRefreshBones`；远离退出布料时**先平滑将 `ClothBlendWeight` 归零**，再 `SuspendClothingSimulation()` 并恢复 `Body->SetForcedLOD(0)` 释放 LOD1–LOD3。
- **同帧后置 Tick（`FTailorClerkHemTickFunction`）**：在 `TG_LastDemotable` 注册独立 TickFunction，添加 `Body->PrimaryComponentTick`、`Body->ClothTickFunction` 与 `Body->ClothEndTickFunction` 三项前置依赖，确保在 Chaos Cloth 写回顶点后的同一帧采样 `FFPSRobeHemEnvelope` 并按参数索引写入 MID；`NM_DedicatedServer` 全程跳过零分配。

---

## 2. 必须避开的 2 个运行时性能陷阱（与 `UVillageResidentDetail` 协同）

1. **必须给高面骨骼 NPC 添加 `"VillageResident.NoRayTracing"` Actor Tag**：
   - 仅在构造函数写 `Body->bVisibleInRayTracing = false` **无效**！`UVillageResidentDetail::Refresh()` 在玩家进入 `18 m` 内会自动把不含该标签的居民重新打开 `SetVisibleInRayTracing(true)`，导致 200k+ 顶动态蒙皮网格每帧重建硬件光追 BLAS。
2. **室内布料启停半径必须严格低于 `UVillageResidentDetail` 的 `1400 cm` URO 阈值**：
   - 若布料启停设为 `1800 / 2200 cm`，在 `1400–2200 cm` 区间内 `UVillageResidentDetail::ReducePoseWork(true)` 会强开 `bEnableUpdateRateOptimizations` 与 `OnlyTickPoseWhenRendered`，与 Chaos Cloth 争夺骨骼刷新造成抖动，并在店外街道白白锁定 LOD0。
   - **正确配比**：室内商铺 NPC 将布料滞回半径收紧至 **`1150 / 1350 cm`**（完整覆盖 `8–9 m` 室内与门廊），在 `1400 cm` 前干净挂起布料并释放 LOD0，与 `UVillageResidentDetail` 远距 URO 无缝接力零冲突。
