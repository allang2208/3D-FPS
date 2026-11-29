# 草原/旷野标准主题、野花防闪与多生态扩图规范

本规范沉淀自 FPSGAME 东扩高草原标准主题 **`Plains-R6-Standard-v1.0`**（`PlainsLandscape` / 草原景观，2026-11-29 用户 PIE 实机验收并冻结）及东溪木桥骑马修复，适用于后续新地图复用草原生态、构建跨生态过渡、排查 UE 5.8 植被 TSR 闪动/模糊以及阔叶树二次开发。

## 1. 四主题标准架构与 0–1,080 m 连续草海

- **四主题独立注册**：`Tools/WorldGeneration/ForestVillage/landscape_themes.json` 统一登记 `HillsLandscape`（丘陵景观）、`RoadLandscape`（道路景观）、`RiverLakeLandscape`（河流湖泊景观）与 `PlainsLandscape`（平原景观 / 草原景观）。任意跨主题裁剪（如架桥、扩路、扩池）完成后，必须同步更新受影响主题的 `theme.json` 点数并执行 `landscape_themes.verify()` 确认四主题全绿。
- **双尺度低开销草海**：
  - **0–88 m 近景流送高草与野花（`PCG_PlainsGrassNear`）**：客户端本地非复制瞬态 Actor（`AForestPlainsGrassCell`，`bReplicates=false`、`RF_Transient`、`NoCollision`），按 `16 m` 瓦片、`42×46` 抖动晶格（`1,932` 位点/格）和 `InFlight ≤ 4` 节流流送；复用已常驻的 4-LOD 森林高草网格拔高至 `74–180 cm`（`+0 MB` 额外显存），仅由 `PC->IsLocalController()` 相机驱动，`NM_DedicatedServer` 严格跳过。
  - **48–1,080 m 远景草穹丘（`SM_PlainsFarGrassPatch` + `M_PlainsFarGrassCard`）**：静态烘焙 HISM 覆盖远端草海，硬约束 **`CastShadow=False`、`WPO=0`、`VisibleInRayTracing=False`、`AffectDistanceField=False`、`AffectDynamicIndirect=False`、`ReceivesDecals=False`**，仅 3 采样器，保障远景满铺且几乎不增阴影/光追/Lumen 成本。

## 2. 有机生态交界与无硬缝地形瓦片

- **五端同步域扭曲交界**：森林—旷野过渡绝不用直线边界。使用低频多谐波域扭曲 `yEdge` 叠加桥口自然草坪漏斗 `bridgePull`（让玩家刚过东溪木桥即见连续草海），并在 C++ `AForestVillageRegion::PlainsOpenWeight`、地表混合 HLSL（`plains_meadow_blend.ush`）、远景草材质（`plains_meadow.ush`）与准备/导入脚本五处保持公式 1:1 一致。
- **非 Nanite 轻瓦片密闭接缝**：对于 `~8K` 三角面的 5-UV 轻地形地块（`SM_PlainsGround_*`），关闭 Nanite（消除 Nanite 开放边界 1 px 漏蓝缝），并在瓦片边缘沿真实地表切平面外延 `-3.5 cm` 下倾重叠裙边，实现 `0 cm` 缝隙、无硬折痕；地表主材质严格禁用 `bEnableTessellation=True`。
- **道路连续性**：跨入旷野的道路直接沿用森林 R48 扫描道路混合函数与 `RoadLandscape` PCG 贴地延伸，不另造第二套割裂路面。

## 3. 野花前景防闪动/防模糊根治标准（UE 5.8 + TSR）

前景细碎野花在 TSR 下出现高频闪动与运动拖影模糊，必须五管齐下同时闭环（缺一都会复发）：

1. **TSR 时域窗口**：`DefaultEngine.ini` 保持 `r.TSR.ThinGeometryDetection=1` 且 **`r.TSR.ShadingRejection.Flickering.Period=2`**（拉高至 `8` 会导致摇摆花朵产生多帧重影拖糊）；`TemperateHillsStreaming.cpp` 设 `r.TSR.RejectionAntiAliasingQuality=2`。
2. **纯标准节点顶点风摆（速度缓冲对齐）**：主材质 `M_PlainsTallGrass` 禁用 Custom HLSL 计算 WPO（避免 UE 5.8 前一帧 `PrevWorldPosition` 速度向量失步），全部改用标准 `WorldPosition(WPT_EXCLUDE_ALL_SHADER_OFFSETS)` + `Time` 节点，压低为缓幅微风（`0.70–0.95 cm @ 0.52 rad/s`），在 `5.5–12 m` 渐隐至 `0`，组件层加硬 `WpoCap=1400 cm`。
3. **世界朝上哑光法线 + 2 采样器**：花草主材质设为 `TangentSpaceNormal=False`、固定世界法线 `(0,0,1)`、哑光 `Specular=0.16 / Roughness=0.88`、`OpacityMaskClipValue=0.30`、接入 `PerInstanceFadeAmount` 与 `WeatherWetness`；解绑未使用的 `_N`/`_ORT` 参数将采样器压至 `2`，消除高光噪点闪动。
4. **Alpha Coverage 贴图与无头 3 级 LOD**：全部野花 `_BO` 贴图按 `1024 px` `TC_BC7` + `do_scale_mips_for_alpha_coverage=True`（阈值 `0.34`）+ `TMGS_SIMPLE_AVERAGE` 导入；在无头 `-nullrhi` commandlet（无 `UStaticMeshEditorSubsystem`）中通过 C++ `UTemperateForestAuthoringLibrary::BuildFoliageStaticMeshLODs` 生成 3 级 LOD（`ScreenSize 1.0 / 0.32 / 0.13`）并施加 `(12,12,8) cm` WPO 包围盒扩展。
5. **收尾清理解绑贴图**：解绑 `_N`/`_ORT` 后，扫描确认 `0` 引用即清理孤儿贴图资产，避免白占磁盘与 `FPSGAME.Build.cs` 内容哈希扫描体积。

## 4. UE 5.8 Megaplants 二次开发与离线 D3D12 捕获

- **阔叶树与开花灌木二次开发**：UE 5.8 Megaplants 骨骼树资产通过 `UTemperateForestAuthoringLibrary::ConvertMegaplantSkeletalToStaticMesh` 转为 Nanite 静态网格，按需叠加冠幅扩宽、外枝垂坠（垂柳）与仅树干胶囊碰撞；4K/8K 贴图统一压帽 `≤1024/512` 且 `never_stream=False`。林缘开花灌木缺失花序时可在 Blender 5.1 锚定双槽 3-LOD 伞房花序。
- **最小依赖闭包发布**：通过 `AssetRegistry` 递归提取最小必需 `Megaplant_Library` 包清单（如 `r6-megaplant-deps.json`）定向发布并纳入 `FPSGAME.Build.cs` 联机内容哈希，避免整库灌入未用资产。
- **D3D12 无头截帧流式泵**：离线 D3D12 截帧必须传 `-AllowCommandletRendering`，并在捕获前调用 `UTemperateForestAuthoringLibrary::PumpNaniteStreamingAndCapture`（14 帧）驱动 `Nanite::GStreamingManager` 跨过 Root Page 0，避免误把低精度流送底页当成模型缺陷。

## 5. 木桥骑马防抖与多生态联机契约

- **木桥骑马无抖动**：木桥渲染模型使用复杂木板倒角时，必须配独立的低面水密抛物面光滑碰撞壳（`SM_RiverBridge_Collision`）；同时在 `StableHorseGroundMesh.cpp` 与 `StableHorseGroundTravel.cpp` 补上 **`5 cm` 马蹄宽度球扫回退**与平面微倒角尖刺拒收，防止零宽射线击中板缝或 45° 倒角引发跨端错位/急停。
- **动态世界边界与水池同源**：扩图后的 `AForestVillageRegion::GetWorldBounds()` 必须同步驱动世界空气墙、服务端专用动态导航体积（`HillsNavigationSystem`，`bAllowClientSideNavigation=false`）、体积雾/薄雾范围与 M 键地图边界；旷野草甸水池通过 `SampleRiverLake()` 链式转发 `SamplePlainsPond()`，两端共享水深网格，自动复用涉水涟漪、水花、水下光学与本地相机水声。
- **全局纹理流送池**：多生态（森林 + 村庄 + 旷野）同图常驻时，[DefaultEngine.ini](../../../Config/DefaultEngine.ini) 的 `PoolSizeVRAMPercentage` 保持 `45`（与 Complete 预载策略一致），避免 Quick/PIE 频繁报流送池超限。
- **复现与冻结入口**：标准配方、15 槽草花规范与资产 SHA-256 清单位于 `SourceAssets/HillsForestPathThemes/PlainsLandscape/` 及 `Tools/WorldGeneration/ForestVillage/export_plains_standard_theme.py`。
