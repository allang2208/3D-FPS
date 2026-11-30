# 丘陵全场景昼夜柔光、自然距离衰减、墙根防穿透与光源标准收尾归档（`VillageLightingCloseout20261130`）

本批公开 2026-11-29 至 2026-11-30 完成的丘陵村庄、四大外围据点（伐木场 / 采石场与矿洞入口 / 女巫小屋双态与 153 m 林间步道）、东桥与全图路灯、酒馆墙根石块防穿透修复，以及全场景近亮远暗自然距离衰减与联机/专用服加固的独立源码、可复用离线制作与验收脚本、正式沉淀 SKILL 与退役清理摘要。

> **验收状态**：村庄夜景柔化、白天全链路同步、外围据点统一覆盖、酒馆墙根修复与全场景自然距离衰减均已由无头 UE 5.8 D3D12 实拍验收并获用户在单机 PIE 复检认可；最终联机/专用服/自建篝火 6 项加固补丁已完成 `FPSGAMEEditor Win64 Development` 增量编译并落盘 `UnrealEditor-FPSGAME.dll`（`2026-11-30 09:11:34`，`62,409,216 B`，`BUILD_EXIT=0`，`STALE=False`）；多人实机 PIE 待用户后续复验（`runtime_tested = false`）。

---

## 1. 公开交付范围

1. **全场景自然距离衰减、昼夜柔光闭环与 GPU 填充优化**
   - `Source/FPSGAME/WorldGeneration/VillageInteriorLighting.{h,cpp}`、`VillageRoadLamp.{h,cpp}`、`SmithYardLamp.{h,cpp}`、`HillsTavernInterior.cpp`、`HillsBlacksmith.cpp`（精确合并炉火自然衰减块）、`TemperateHillsChapel.cpp`：
     - 统一无奇点陡衰减（`k = 6.5–8.0`）+ 紧缩有效半径与剔除距离，消除 `1/d²` 对灯杆/壁炉石边 `18×–32×` 近距白死，同时削减单灯 GPU 像素填充面积 `36%–70.2%`、LightGrid 3D 体素重叠 `49%–83.8%`；提供 `fps.Hills.NaturalLightFalloff 0/1` 运行时热切换。
     - 接入 UDS 大气曝光基线（`FPSUDSHillsAtmosphere.cpp` 覆盖含 `DayNight_Lighting`）、`ABuildingDaylight` 深室内白天 `+0.42..+0.98 EV` 重平衡、3 套零阴影 IES、户外灯白天休眠与黄昏错峰点亮、雨天湿滑反光、专用服零开销短路及 `13.3 Hz` 活火/翡翠保色摇曳。
   - `Source/FPSGAME/Building/BronzeTorch.{h,cpp}`、`BuildingDaylight.cpp`、`ColdSteelCampfire.cpp`、`Source/FPSGAME/FPSUDSHillsAtmosphere.cpp`：
     - 同步玩家自建篝火至 `k=8.0 / R=8.8 m / MaxDraw=42 m` 与 `13.3 Hz` 活火摇曳。
   - `Source/FPSGAME/Weapons/Staff/StaffIlluminationProfile.{h,cpp}`、`StaffIllumination.cpp`、`Weapons/WoodenTorchComponent.cpp`（精确合并火把衰减与晴午收敛块）、`Characters/FPSPlayerBodyMotionApply.cpp`（精确合并法杖实时同步与晴午收敛块）：
     - 玩家 1P/3P 手持法杖 G 键与木火把接入自然衰减、晴朗露天白天柔和收敛、按 `UWorld*` 隔离 Multi-PIE 天气缓存及实时 CVar 同步。
2. **建筑墙根防穿透工具与共享宿主挂接说明**
   - `Tools/WorldGeneration/VillageWallRoots/` 完整离线台基制作、导入、零穿透审计（`audit_wall_roots_interior_clearance.py`）与修复验收脚本。
   - `Integration/shared-host-hooks.md`：精确记录依赖未合入并行模块的共享宿主文件（`VillageDistantGlow.{h,cpp}`、`VillageWallRootDressing.{h,cpp}`、`FPSPlayerBodyWeaponAssembly.cpp` 及外围据点子系统/宿主挂点），确保 `origin/main` 零缺头、零断链。
3. **沉淀 SKILL 与仓库入口**
   - 新增正式光源标准技能 `skills/ue5-lighting-workflow/SKILL.md`、`skills/_shared/ue5-lighting-workflow/SKILL.md`、`skills/_shared/ue5-lighting-workflow/references/lighting-code-map-and-cvars.md`（本机工作区外层自动发现入口同步落盘于 `D:/FPS3D/.agents/skills/ue5-lighting-workflow/SKILL.md`）。
   - `skills/ue5-pcg-building/references/wall-root-keepout-guard.md` 与 `skills/ue5-pcg-building/SKILL.md`、`AGENTS.md` 更新路由入口。
4. **可复用离线制作与验收工具 + 清理摘要**
   - 保留并发布 16 份可复用制作/着色器/QA 审计脚本（`Tools/WorldGeneration/{ForestVillage,VillageWallRoots,AbandonedVillage}/`）。
   - `cleanup-summary.json`：记录归档至 `trash/VillageLightingCloseout-20261130/` 的 `165` 份一次性截帧、日志与被替代中间脚本（`157.92 MB`，全量 SHA-256 读回校验一致）。

---

## 2. 并行共享宿主文件挂接说明（未越权夹带其他未发布模块）

以下属于并行未发布模块或在 `origin/main` 尚未入库的文件，本批**严格只保留本机工作区改动并记录挂接点，不越权整文件夹带**：
- `Source/FPSGAME/Characters/FPSPlayerBodyWeaponAssembly.cpp`（未在 `origin/main`）：在 `UStaffIlluminationProfile::ApplyToPointLight(WorldStaffLight, 0.f)` 后设置 `WorldStaffLight->SetCastShadows(Character.IsValid() && Character->IsLocallyControlled())`。
- `Source/FPSGAME/WorldGeneration/{LumberMillQuestSubsystem,QuarryQuestSubsystem,WitchHutOutpostSubsystem,MageRescueQuestSubsystem,VillageWarehouseActor}.cpp`（均未在 `origin/main`）：各自状态切换钩子调用 `UVillageInteriorLighting::ApplyOutpostCompoundLighting(...)` 与 `Hills->NotifyOutpostLightingChanged()`；`UWitchHutOutpostSubsystem::ApplyDualStateVisuals` 在 `NM_DedicatedServer` 保留碰撞并禁用灯光与粒子激活。
- `Source/FPSGAME/WorldGeneration/{TemperateHillsWorld.h,ForestVillage.cpp,TemperateVillagePlans.cpp}`：已对 `origin/main` 基线精确合并本次灯光与墙根挂接行（`VillageDistantGlow` / `VillageWallRoots` / `NotifyOutpostLightingChanged` / `RefreshVillageWallRoots` / `OnRep_MageRescueQuest` 刷新），不夹带其他未发布并行玩法。

---

## 3. 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 二进制资产（3 套 IES 配光贴图、`SM_VillageLightCone`、`M_VillageFakeVolumetricCone`、`M_VillageDistantBeacon`、`M_VillageWarmWindow`、`SM_VillagePlinthBay`、`SM_VillagePlinthCorner` 与重调光照后的 `L_AbandonedVillage`）遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 `F:/FPSGAMEData/Content`。
- 完整逐文件退役清单位于本机 `F:/FPSGAMEData/ArtProduction/VillageLightingCloseout20261130/cleanup-manifest.json`；NAS 版本待归档。
