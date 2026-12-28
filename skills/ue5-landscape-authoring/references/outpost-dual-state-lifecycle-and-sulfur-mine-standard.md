# 野外据点五档距离休眠、双态损毁/修复、零空气墙楼梯与九点接地规范

沉淀自 `SulfurMineAndOutpostsCloseout_20261229`（涵盖铁矿场修正、全营地五档休眠、蒸汽工坊员工与酒馆通勤、工坊四轨升级及硫磺矿场 V1–V6.1 双态与 `2×1` 硫磺饼）。适用于丘陵地图所有新建或翻新的多台地野外据点、营地工作人员与马车调度。

## 1. 全营地五档距离休眠与马车通勤契约（`OutpostLifecycle.h`）

- **权威距离驱动五档分流**：营地运营子系统在服务端遍历 `GetPlayerControllerIterator()` 计算最近玩家到营地锚点与货运马车的距离，驱动 `Near`（近距全渲染与全帧动作）→ `Mid`（中距开启 URO 与降频逻辑）→ `Far`（远距极致简化）→ `Hidden`（超距隐藏模型并置 `DORM_DormantAll` 停止网络刷脏）→ `TownHibernate`（玩家在城内/极远时彻底暂停实体工作，纯按世界时钟推进数据与马车入城交付，马车仅在靠近玩家或抵村卸货区时具现）。
- **跨据点通勤 NPC 时钟对齐**：如蒸汽工坊主傍晚步行赴铁矿场乘车回酒馆、天亮随车返岗，出发提前量须按真实泥路里程与步速反算并复用目标马车发车时刻常量，禁止双端写死两套时刻；酒馆入座锚点与返程上车切态前必须清空旧座椅/旧载具状态。
- **多人马蹄与环境音效距离裁切**：马车 `TryPlayHoofSound()` 等 45 m 空间裁切严禁读 `GetFirstPlayerController()`（联机客机误用主机视角），必须遍历 `GetPlayerControllerIterator()` 仅对 `PC->IsLocalController()` 测距，并同时守卫 `GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()`。

## 2. 零空气墙楼梯与 Chaos 旋转碰撞体红线

- **严禁对含旋转 `KBoxElem` 的静态网格施以非均匀缩放**：楼梯/坡道若带俯仰角（`Pitch`）简单盒碰撞，一旦组件 `RelativeScale3D` 非均匀（`max(s) - min(s) > 0.02`），Chaos 物理会剪切碰撞盒形成隐形空气墙，迫使玩家上楼梯时误触发攀爬动作。不同坡度/跨度楼梯（如东梯 `+27.98°`、西梯 `+34.02°`）必须分别按真实 1:1 比例建模导出并严格以 `scale = (1, 1, 1)` 摆场。
- **双态实测胶囊体通行门禁**：收尾无头冷审计须对所有室外主楼梯、室内楼梯、扶手防跌落、门洞与高架桥执行真实 `capsule_trace_single` 扫掠（覆盖默认损毁态与切换修复态），并全局扫描 `nonuniform_rotated_colliders == []`。
- **围栏高差衔接与攀爬接入**：高低差地形围栏在跃阶处补立柱并在末端加封闭收尾柱；Restored 与 Ruin 双态围栏板/柱统一挂 `Traversal.GuardrailDrop` 接入统一攀爬系统。

## 3. 九点旋转接地、等高线无缝生态过渡与 FBX 导入尺度防线

- **九点旋转底廓接地（`seat_9pt`）**：坡地建筑、矿石堆、木桶托盘、废墟残骸等放置时，须按完整旋转变换采样底面 9 点（中心 + 四角 + 四边中点，内缩至 `84%` 半宽）相对真实高度图视觉面 `vis_gz` 的最低要求标高再压入 `sink_cm`，确保零悬空角（冷检门禁 `smc_hover_gt3cm == 0`、`hism_hover_gt4cm == 0`）。
- **等高线锁定生态过渡带（去直线边界）**：独立地形壳（如 `SM_SM_WorkGround_Terrain`）与外围 `MI_ForestReference` 衔接时，通过 `workground_vis_offset_cm.f32` 采样裙边浮出等高线，在 `±2.6 m` 带内混播草丛、蕨类、泥砾毯与苔石，彻底消解直线切痕。
- **UE 5.8 Interchange 与 Legacy `FbxFactory` 100× 缩放陷阱**：导入 Blender 5.1 `FBX_SCALE_ALL` 静态网格并调用 `import_lod` 时，禁止在 `AssetImportTask` 强行赋值 `task.factory = u.FbxFactory()`（会导致 LOD0 缩小 100 倍而 LOD1/2 正常）；交由 UE 5.8 Interchange 统一处理并在保存前断言包围盒实际厘米尺寸。

## 4. 据点双态默认损毁、专服视觉隔离与 Nanite 回退面门禁

- **默认损毁态与座椅/窗口门控**：待开发修复任务的新据点默认落盘为损毁态（`SulfurMine.Ruin` 可见有碰撞，`SulfurMine.Restored` 与 2F 交互窗 `AColdSteelWindow` 隐藏无碰撞；保留地形、自然水体/低雾、主楼梯与可采矿脉为 `SulfurMine.Shared`）；`village_furniture_rest.json` 中的据点座椅必须绑定 `"fitted_component_tags": ["<Outpost>.Restored"]`，防止损毁态翻倒的长凳仍可交互入座。
- **专服 `Shared` 纯视觉层剥离**：`Refresh<Outpost>State()` 在 `NM_DedicatedServer || IsRunningDedicatedServer()` 下除关闭灯光/粒子外，同步隐藏并禁 Tick `*.Shared` 无碰撞地形壳、水面网格与无碰撞 PCG HISM，完整保留实心结构与矿点碰撞；掉落物 `AColdSteelPickup::BuildProductionMaterial` 专服跳过 `PickupMaterial` 材质加载与视觉网格绑定。
- **Nanite `0.25` 回退面与小件 RT/DF/GI 裁剪**：对 >20k 静态不透明大件（熔炼炉、冷凝管道、双层床、矿堆/矿脉）统一单次写入 `nanite_settings`（`fallback_percent_triangles = 0.25`，保留紧凑凸包或 `KBoxElem` 碰撞，可降低约 75% 光追/Lumen 回退面）；室内/庭院小件打 `*.SmallProp` 并关闭 `VisibleInRayTracing / AffectDistanceFieldLighting / AffectDynamicIndirectLighting`。
- **冶炼新产物全链路同步**：新增高炉精炼产物（如 `2×1` 平放哑光 `sulfurCake`）须同步检查 5 处：`items.json` 与 `ColdSteelInventoryRules.cpp` 占格迁移、`smelting-recipes.json` / `ammo-crafting-recipes.json` 配方、`Icons/<id>.uasset` 贴图重导、`FluidPresentationSubsystem.cpp` 异步预载列表及 `CastingRack.cpp` 成品架多态网格分道渲染。
