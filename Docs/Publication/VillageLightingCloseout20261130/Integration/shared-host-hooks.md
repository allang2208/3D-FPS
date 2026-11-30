# 共享宿主与并行模块集成说明（`VillageLightingCloseout20261130`）

本机工作区中，下列共享宿主或跨模块文件同时依赖尚未合入 `origin/main` 的并行会话（`WitchHutOutpost20261129`、`LumberMillQuest`、`QuarryQuest`、`HillsVillageMagicShop`、`HillsVillageWarehouse`、`VillageDoorsR1`、`FPSPlayerBodyWeaponAssembly`）。按 `WORKFLOW.md` §7–§8 与 `parallel-repo-publish.md`，本批仅向 `origin/main` 推送零未合入依赖的独立灯光模块、3 份精确摘块后的共享 C++ 文件、可复用工具、文档与沉淀 SKILL，并在此精确记录待并行宿主合入后对接的挂接点（本机工作区均已完整合入并编译通过）：

## 1. 全图远景光、HISM 伪体积光锥、静态店灯衰减升级与昼夜后处理
- `Source/FPSGAME/WorldGeneration/VillageDistantGlow.{h,cpp}`（本机依赖并行未入库的 `WitchHutSupplyFootpath.h`、`VillageWarehouseActor.h` 及 `IsLumberMillRepaired / IsQuarryRepaired / IsWitchHutOccupied / GetMageRescueQuestState / IsMagicShopRepaired`）：
  - `VolumetricConeISM` 由 `ISM` 升级为 `UHierarchicalInstancedStaticMeshComponent`（`120–160 m` 分簇剔除），移除村庄 `CachedSite.Near` 半径墙覆盖全图路灯/壁灯/据点灯柱。
  - `CollectDaytimeInteriorLights()` / `UpdateDaytimeInteriorLights()`：将 `L_AbandonedVillage` 静态店灯（原 `k=2.4, R=1450 cm`）实时升级为 `k=6.5 / R=1050 cm / MaxDraw=2600 cm`（冷天光 Bounce `k=5.5 / R=1150 cm`），支持 `fps.Hills.NaturalLightFalloff 0/1` 实时热切换与晴午 `0.72× / 0.62× / 1.00×` 室内外自适应。
  - `UpdateExteriorClockLights()`：外围据点户外灯柱/大门/步道灯接入白天自动休眠（同步熄灯芯 MID 与火苗广告牌）、黄昏错峰点亮与雨天湿滑反光（`0.12→0.26` / `0.20→0.32`）。
  - `NightFilmicPostProcess`（`Priority=10 < ABuildingDaylight=100`）：按 `PureNight` 连续插值 `fps.Hills.DayFilmicRolloff` 与 `fps.Hills.NightFilmicRolloff`。
  - `ComputeShopStateMask()` 新增位 10–14（含 `bWitchDefeated`），消除远端客户端击败女巫后的笼子封印光罩状态不同步。

## 2. 建筑墙根台基与 11 栋室内净空永久守卫
- `Source/FPSGAME/WorldGeneration/VillageWallRootDressing.{h,cpp}`（本机依赖并行未入库的 `IsMagicShopRepaired / GetStreamedGunshop / GetStreamedMagicShop / GetStreamedBakery`）：
  - 修正酒馆 `-90°` 朝向偏角根治餐厅地面石块突起，新增全 11 栋建筑 `FInteriorKeepout2D` 净空守卫（`GuardRejectedBays / GuardRejectedCorners`）与 `fps.Hills.VillageWallRoots` 开关；`HillsBlacksmith.cpp`、`HillsTavernSite.cpp`、`ForestVillage.cpp`、`TemperateVillagePlans.cpp` 在建筑修复 `OnRep_*` 时调用 `RefreshVillageWallRoots()`。

## 3. 多人 3P 队友法杖防动态阴影风暴与外围据点状态刷新挂点
- `Source/FPSGAME/Characters/FPSPlayerBodyWeaponAssembly.cpp`（并行新增文件）：在 `UStaffIlluminationProfile::ApplyToPointLight(WorldStaffLight, 0.f)` 后设置 `WorldStaffLight->SetCastShadows(Character.IsValid() && Character->IsLocallyControlled())`。
- `Source/FPSGAME/WorldGeneration/{LumberMillQuestSubsystem,QuarryQuestSubsystem,WitchHutOutpostSubsystem,MageRescueQuestSubsystem}.cpp` 与 `TemperateHillsWorld.h / ForestVillage.cpp / TemperateVillagePlans.cpp`：
  - 各据点状态切换与流式加载钩子调用 `UVillageInteriorLighting::ApplyOutpostCompoundLighting(...)` 与 `Hills->NotifyOutpostLightingChanged()`；
  - `UWitchHutOutpostSubsystem::ApplyDualStateVisuals` 在 `NM_DedicatedServer` 保留碰撞但禁灯光与 Niagara FX 激活；
  - `ATemperateHillsWorld::OnRep_MageRescueQuest()` 补齐 `NotifyOutpostLightingChanged()`；
  - `UQuarryQuestSubsystem::Tick()` 放宽 `(CompoundActor.IsValid() || CavernEntranceActor.IsValid())` 避免矿洞先于主营地流式加载时滞后校准。
