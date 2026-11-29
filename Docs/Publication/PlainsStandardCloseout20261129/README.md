# 草原标准主题 `Plains-R6-Standard-v1.0`、野花防闪、东溪木桥骑马修复与收尾归档（`PlainsStandardCloseout20261129`）

本批公开 2026-11-28 至 2026-11-29 围绕正式地图 `L_ForestPathVillage` 东扩高草原（`Plains-R1..R6`、`1024×2048 m`）、东溪木桥骑马防抖修复、全部野花 TSR 防闪/防模糊根治与标准主题 `Plains-R6-Standard-v1.0` 冻结的独立 C++ 代码、全套离线制作脚本、四主题元数据、沉淀 SKILL 与清理摘要。

> **验收状态**：草原/野花/水池/交界/过桥草坪/骑马过桥均已由用户在单机 PIE 实机验收通过并冻结为标准主题；`FPSGAMEEditor Win64 Development` 增量编译零错零警告通过；双端联机实机 PIE 尚未运行（已注明于交付与联机审计中）。

---

## 1. 公开交付范围

1. **东扩草原、草甸水池与流送近草运行时模块**
   - `Source/FPSGAME/WorldGeneration/ForestVillagePlains.cpp`、`ForestVillageRiverLake.cpp`、`ForestVillageRegion.cpp`、`ForestVillageRegionPCG.cpp`、`ForestVillageRegion.h`、`ForestVillageGrassCover.{h,cpp}`：
     - 5-UV 非 Nanite 轻瓦片密闭地形（`-3.5 cm` 切平面重叠裙边）、域扭曲五端同步森林-旷野交界与过桥草坪漏斗 `bridgePull`。
     - `16 m` 客户端本地非复制瞬态近草单元 `AForestPlainsGrassCell`（`PC->IsLocalController()` 驱动、`NM_DedicatedServer` 跳过、`InFlight ≤ 4`、`WpoCap=1400 cm`）。
     - 3 处可涉水草甸清池（`SampleRiverLake()` 链式转发 `SamplePlainsPond()`，共享水深网格与本地相机水声）。
   - `Source/FPSGAME/WorldGeneration/HillsNavigationSystem.cpp`、`TemperateHillsStreamingFog.cpp`、`ForestVillageMistComponent.cpp`、`RiverPilotFXSubsystem.{h,cpp}`、`RiverNativeOptics.cpp`、`ForestVillage.cpp`、`TemperateHillsWorld.h`：
     - 动态 `GetWorldBounds()` 联动世界空气墙、服务端专用动态导航体积（`Y ≤ 1728 m`）、雾/薄雾范围、涉水涟漪与水下光学。
   - `Source/FPSGAME/WorldGeneration/TemperateForestAuthoringLibrary.{h,cpp}`：
     - 无头 C++ 资产库新增 `ConvertMegaplantSkeletalToStaticMesh`、`PumpNaniteStreamingAndCapture` 与 `BuildFoliageStaticMeshLODs`。
2. **东溪木桥骑马防错位/防抖动修复**
   - `Source/FPSGAME/Movement/StableHorseGroundMesh.cpp`、`StableHorseGroundTravel.cpp`：新增 `5 cm` 马蹄宽度球扫回退与平面 45° 倒角尖刺拒收，配合 636 面水密抛物面光滑碰撞壳消除木桥骑马抖动与急停。
3. **TSR 野花防闪与全局纹理流送池配置**
   - `Config/DefaultEngine.ini`：`PoolSizeVRAMPercentage=45`、`r.TSR.ThinGeometryDetection=1`、`r.TSR.ShadingRejection.Flickering.Period=2`。
   - `Source/FPSGAME/WorldGeneration/TemperateHillsStreaming.cpp`：`r.TSR.RejectionAntiAliasingQuality=2`。
4. **标准主题元数据与全套离线制作脚本**
   - `SourceAssets/HillsForestPathThemes/{PlainsLandscape,RiverLakeLandscape,RoadLandscape}/` 文本元数据与配方（`theme.id`、`theme.json`、`grass-slots.json`、`theme-standard-recipe.json`、`reference-meshes.txt`），同步修正 `RiverLakeLandscape` 桥区裁剪后点数为 `10,094`，四主题校验全部通过。
   - `Tools/WorldGeneration/ForestVillage/` 下全部 Plains R1–R6、EastBridge R1、统一 R48 道路与标准主题冻结脚本及 4 份共享 `.ush`（`plains_meadow.ush`、`plains_meadow_blend.ush`、`river_shore.ush`、`forest_road_mix.ush`）。
5. **沉淀 SKILL 与清理收尾**
   - `skills/ue5-landscape-authoring/references/plains-grassland-and-anti-shimmer-standard.md` 及两处 `SKILL.md`（更新四主题注册与草原/防闪规范入口）。
   - `cleanup-summary.json`：记录归档至 `trash/PlainsStandardCloseout-20261129/` 的 `264` 份一次性截帧、诊断脚本与运行日志（`152.55 MB`，SHA-256 读回校验零错）以及 `Content` 中已清理的 `46` 份无引用野花 `_N/_ORT` 孤儿贴图（`179.02 MB`）。
   - `Integration/shared-host-hooks.md`：记录本批对并行共享宿主文件（`ColdSteelWorldMapData.cpp`、`FPSGAME.Build.cs`）的挂接要点，避免夹带未合入的并行模块。

---

## 2. 本机资产与恢复边界（不随公开源码推送）

- 正式 `.uasset` / `.umap` 与第三方 Quixel/Megaplants 源资产遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 `F:/FPSGAMEData/Content`（`PlainsLandscape` 共 `313` 份资产、`1,081.70 MB`）。
- 不可变冻结快照与全量 SHA-256 清单位于本机 `F:/FPSGAMEData/ArtProduction/HillsForestPath/StandardThemes/PlainsLandscape-v1.0/content-sha256-manifest.json`。
- 完整逐文件清理清单位于 `F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1/cleanup-manifest-20261129.json`，改前资产备份位于 `F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1/Before/Content`；NAS 版本待归档。
