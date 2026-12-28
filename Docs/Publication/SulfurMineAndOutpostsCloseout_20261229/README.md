# 硫磺矿场双态 V6.1 · 全野外营地五档休眠 · 蒸汽工坊 NPC/四轨升级 · 铁矿场修复与装备浮窗套装卡片收尾发布（`SulfurMineAndOutpostsCloseout_20261229`）

- **发布批次**：`SulfurMineAndOutpostsCloseout_20261229`（2026-12-29）
- **基线提交**：`origin/main` (`d66bc0a75`)
- **发布范围**：本段对话全部 6 条交付线（铁矿场碰撞/凿工/路灯修复、全野外营地五档距离休眠优化、蒸汽工坊 2 工坊师傅 + 1 工坊主及晚间随铁矿马车赴酒馆班次、工坊 4 轨升级与 23 种弹药下拉/铅硫钨三矿接入、装备浮窗套装组件圆角卡片、硫磺矿场 V1–V6.1 双态损毁/修复与 `2×1` 平放哑光硫磺饼）+ 全景收尾自检与 8 项 P0 联机/专服/高炉/Nanite/RT-DF 加固。

## 1. 本次核心交付清单（6 条主交付 + 8 项 P0 收尾加固）

1. **赤岭铁矿场碰撞、矿工采矿匹配与路灯实体修复**：
   - 修复铁矿场模型空气墙与体积错位（[`install_iron_mine_r2.py`](../../../Tools/WorldGeneration/ForestVillage/install_iron_mine_r2.py) / [`fix_iron_mine_collisions_and_bench_20261222.py`](../../../Tools/WorldGeneration/ForestVillage/fix_iron_mine_collisions_and_bench_20261222.py)），对齐铁矿凿工与实心矿脉工作点；
   - 修复铁矿场路灯无实体灯笼却自发光问题（[`fix_iron_mine_lamps_20261223.py`](../../../Tools/WorldGeneration/ForestVillage/fix_iron_mine_lamps_20261223.py)），复用认证 `SM_Stable_YardLampPost` + `SM_Props_Lantern_02A` + 链环并校准出光点与 `IES_LanternCage`。
2. **全野外营地五档距离休眠与马车轻量化调度**：
   - 新增头文件 [`OutpostLifecycle.h`](../../../Source/FPSGAME/WorldGeneration/OutpostLifecycle.h) 并在采石场、伐木场、铁矿场、狩猎小屋、女巫小屋、渔屋、天文台、蒸汽工坊统一接入 `Near / Mid / Far / Hidden / TownHibernate` 五档距离生命周期与 `DORM_DormantAll` 网络休眠，城内零实体开销、仅保留纯时钟数据演算与马车入城交货。
3. **赤岭蒸汽工坊 3 位 NPC（2 工坊师傅 + 1 工坊主）与酒馆通勤闭环**：
   - 新增 `SteamWorkshopOperationsSubsystem.{h,cpp}`、`SteamWorkshopWorkerActor.{h,cpp}`、`SteamWorkshopWorkerAnimInstance.{h,cpp}`，采用强壮体型 + 捏脸换头 + 工装，经 [`polish_steam_workshop_motions.py`](../../../Tools/SteamWorkshop/polish_steam_workshop_motions.py) 与 [`import_and_audit_workshop_staff.py`](../../../Tools/SteamWorkshop/import_and_audit_workshop_staff.py) 接入 3 段工作台思考/杂物间检修轮播动作；工坊主傍晚沿泥路提前步行赴铁矿场乘车进酒馆入座待命，天亮随车返岗。
4. **蒸汽工坊 4 轨升级系统 × 23 种火器弹药冷钢下拉 UI × 铅/硫/钨三矿接入**：
   - 接入自动生产 23 种子弹（冷钢下拉选择消耗仓库原料）、自动生产枪械双核心组件、整体提产与第 4 升级轨（[`build_steamworkshop_outpost_art.py`](../../../Tools/OutpostUpgrades/build_steamworkshop_outpost_art.py) / [`import_steamworkshop_and_ores_ue5.py`](../../../Tools/OutpostUpgrades/import_steamworkshop_and_ores_ue5.py)）；
   - [`ProductionHarvestAssets.cpp`](../../../Source/FPSGAME/Production/ProductionHarvestAssets.cpp) 与 [`items.json`](../../../Content/ColdSteelData/items.json) 接入 `leadOre / sulfurOre / tungstenOre` 模型与分矿种材质实例。
5. **装备浮窗套装组件圆角卡片优化**：
   - 更新 [`ColdSteelItemTooltipData.h`](../../../Source/FPSGAME/UI/ColdSteelItemTooltipData.h)、[`ColdSteelItemTooltip.cpp`](../../../Source/FPSGAME/UI/ColdSteelItemTooltip.cpp)、[`ColdSteelItemTooltipLayout.cpp`](../../../Source/FPSGAME/UI/ColdSteelItemTooltipLayout.cpp)、[`ColdSteelItemTooltipSummary.cpp`](../../../Source/FPSGAME/UI/ColdSteelItemTooltipSummary.cpp) 与 [`ColdSteelPinnedEquipmentRefresh.cpp`](../../../Source/FPSGAME/UI/ColdSteelPinnedEquipmentRefresh.cpp)：套装标题下新增细分隔线与全组件圆角矩形卡片（按套装名缓存静态目录、兼容 5 护甲槽/马具/`priestess_guard`），已装备绿色点亮、缺失件默认中性色。
6. **硫磺矿场（`SulfurMine-R1 V6.0 → V6.1`）双态损毁/修复 × 2×1 平置哑光硫磺饼 × 采集与冶炼配方闭环**：
   - 天文台南麓 Site A `(-30700, +22700, -220) cm` 三级台地矿场（`SM_SM_WorkGround_Terrain` 6-Step POM 非平坦地形 + 等高线无缝生态过渡 PCG + 翡翠酸池 + 5 根冷凝管 + 熔炼炉 + 碎矿棚 + 2 层零闪动员工宿舍 + 5 扇 2F 联机窗 `AColdSteelWindow` + 4 盏认证路灯 + 1:1 完整默认损毁态 `SulfurMine.Ruin` 61 件 / `SulfurMine.Restored` 119 件，开关 `fps.SulfurMine.PreviewRestored 0/1` 默认 `0` 损毁态待接后续修复任务）；
   - 同步全局原位升级 `SM_HL_CampfireRing` & `_Wild`（16,042 / 12,340 面手工 3-LOD），所有据点自动复用；
   - 接入 15 处二级可采硫磺矿脉（[`ProductionOreRocks.cpp`](../../../Source/FPSGAME/Production/ProductionOreRocks.cpp) / [`ProductionTreeHealth.cpp`](../../../Source/FPSGAME/Production/ProductionTreeHealth.cpp) 与二级铜矿同级）、高炉冶炼 [`smelting-recipes.json`](../../../Content/ColdSteelData/smelting-recipes.json)（`smelt_sulfur`）、全 23 种弹药改用精炼 `sulfurCake`（[`ammo-crafting-recipes.json`](../../../Content/ColdSteelData/ammo-crafting-recipes.json)）、`2×1` 水平双圆盘平置哑光冷柠檬硫黄 `SM_SulfurCake`（2-LOD `2,812 / 1,264` 面、`27.1×14.0×4.5 cm`）与 `768×384` 图标及 `ColdSteelInventoryRules.cpp` 旧档自动迁移、一楼餐桌旁凳/椅/篝火长凳接入入座回 SAN（[`village_furniture_rest.json`](../../../Content/ColdSteelData/village_furniture_rest.json)，均锁 `SulfurMine.Restored` 门控）、1:1 零空气墙双楼梯与可攀爬双态围栏（`Traversal.GuardrailDrop`）。
7. **全景收尾自检 8 项 P0 加固**：
   - [`FluidPresentationSubsystem.{h,cpp}`](../../../Source/FPSGAME/WorldGeneration/FluidPresentationSubsystem.cpp) + [`CastingRack.cpp`](../../../Source/FPSGAME/WorldGeneration/CastingRack.cpp)：补齐 `sulfurCake` 异步预加载、高炉物理成品架多态网格分道渲染与架上 ISM 关 RT/DF/Decals；
   - [`ColdSteelPickupMaterial.cpp`](../../../Source/FPSGAME/UI/ColdSteelPickupMaterial.cpp)：专服跳过 `PickupMaterial` 纯视觉材质加载与静态网格绑定；
   - `ForestVillageGrassCover.cpp`：专服同步隐藏并禁 Tick `SulfurMine.Shared` 纯视觉层（地形壳/酸池面/无碰撞 PCG），保留实心与矿点碰撞；
   - `IronMineOreWagon.cpp` / `LumberMillTimberWagon.cpp` / `QuarryStoneWagon.cpp`：修复马蹄声 45 m 裁切误用 `GetFirstPlayerController()`，改为遍历 `IsLocalController()` + `IsRunningDedicatedServer()`；
   - [`apply_sulfur_mine_v6_closeout_opt.py`](../../../Tools/WorldGeneration/SulfurMine/apply_sulfur_mine_v6_closeout_opt.py)：重导 `Icons/sulfurCake.uasset`（`768×384`）、将 `SM_SM_CondenserPipeRig_{Restored,Ruined}`（27.2k / 21.3k）升级为 **Nanite ON**、全部 11 项 Nanite 回退面压至 **`0.25`**（`464,247 → 116,055`，净省 **`348,192` 面 / `-75.0%`**）、69 件小件道具标 `SulfurMine.SmallProp` 并关 `RT / DF / GI`。

## 2. 编译、冷重载复检与 D3D12 实拍状态

- **V3.5 编链**：`Build-Editor.ps1` 票据 `0639340716559255514-561f30888c704842b6326fa6a06557d8` **`ExitCode=0`**（`OnCompletion` 复用同轮 26 步实际链接批次 `0639340711441118474-62bdccce855d4eb0a9806538976ade41`，`UnrealEditor-FPSGAME.dll` `2026-12-29 00:22:53` / `98,407,424 B`，`OUR_STALE_COUNT=0`）。
- **独立冷重载审计（`-NullRHI`）**：`audit_sulfur_mine_closeout.py`（`0639340724678410837-1d195b24add14dd69e8273d4e8c2aa2a`）全绿 **`PASS=true, issues=[]`**（`ruin_visible_default=61`, `restored_visible_default=0`, `smc_hover_gt3cm=0`, `hism_hover_gt4cm=0`, `nonuniform_rotated_colliders=[]`, 双态 8 项胶囊体探针全过, `small_prop_rt_df_disabled_count=69`, `shadow_casting_point_lights=0`, `always_cook_ok=true`）。
- **新开 Nanite D3D12 实拍**：`verify_condenser_nanite_d3d12.py`（`0639340729075713610-6e88ec2881fc49268abfb670b9436f3c`）确认 `SM_SM_CondenserPipeRig_{Restored,Ruined}` 启用 Nanite 后零 WorldGrid 棋盘格。
- **`runtime_tested=false`**（未启动交互式 UE 编辑器/PIE）。

## 3. 三盘 `trash` 可逆归档与 SKILL 经验沉淀

- **可逆归档（100% SHA-256 回读校验，`skipped=0`）**：详见 [retired-summary.json](retired-summary.json)，逐文件散列清单存于隔离区外 `F:/FPSGAMEData/ArtProduction/SulfurMine/SulfurMineAndOutpostsCloseout_20261229/retired.json`。共归档 **`397` 份 / `1,396.58 MiB`**（清理 `21` 空目录）：F 盘同盘隔离 `248` 份 `1,092.30 MiB`、D 盘同盘隔离 `25` 份 `0.95 MiB`、C 盘对话 `scratch/` 与临时审片产物迁入 D 盘 **`124` 份并净释放 C 盘 `303.33 MiB`**。活跃制作区仅保留终版可编辑 `.blend`/FBX、`TexturesV4`、`TerrainBuild` 重建输入、终版回执与 24 份可重建脚本。
- **沉淀 SKILL（4 处）**：
  - 新增 [`outpost-dual-state-lifecycle-and-sulfur-mine-standard.md`](../../../skills/ue5-landscape-authoring/references/outpost-dual-state-lifecycle-and-sulfur-mine-standard.md) 并接入 [`skills/ue5-landscape-authoring/SKILL.md`](../../../skills/ue5-landscape-authoring/SKILL.md)；
  - 增补联机/专服/高炉/Nanite `0.25` 回退门禁至 [`closeout-audit-checklist.md`](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)；
  - 增补套装组件圆角卡片与 23 弹药冷钢下拉规范至 [`equipment-set-progress.md`](../../../skills/ue5-ui-umg-slate/references/equipment-set-progress.md)。
- **仓库发布边界**：`origin/main` 兼容的独立源码、数据表、配置、全部 24 份终版生产脚本及 4 处 SKILL 直接通过隔离临时索引发布至 `origin/main`；依赖本机未合入前序蒸汽工坊/野外据点拆分的宿主消费者改动（含 `SteamWorkshopOperationsSubsystem/Worker`、`ForestVillageRegion/GrassCover`、五档休眠各据点子系统/马车/工人/NPC、`SOutpostUpgradePanel`、`ColdSteelWarehouseModel`）完整导出为作用域补丁 [Integration/sulfurmine-outposts-host.patch](Integration/sulfurmine-outposts-host.patch) 并登记于 [Integration/order.json](Integration/order.json)。
