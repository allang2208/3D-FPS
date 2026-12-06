# 外围矿洞封口纯黑凹凸岩壁、Nanite 准入与 M 键大地图道路重烘规范

沉淀自 `IronMineClosure20261206` 与 `IronMineR10_AditBlackMistRock_20261206`，适用于所有丘陵外围据点（铁矿场、采石场、洞口封堵壁、Landscape 道路同步及 UE 5.8 无头命令小工具）。

## 1. 洞口封堵壁：拒绝平整 Unlit 暗板，采用纯黑立体凹凸零反光岩壁

- **避坑**：旧版 `MSM_UNLIT` 微蓝常量（如 `(0.001, 0.001, 0.002)`）在夜间自动曝光放大 `30×–50×` 后会暴露为整块平整藏青蓝剪影。
- **标准做法**：
  1. **3D 立体岩面几何**：在 Blender 中将封堵板建为 `40×40` 多层锐利碎岩硬边起伏面，**深度区间严格置于阻挡碰撞之后且位于后山地形抬升坡之前**（例如碰撞挡面 `X=+0.42 m`、岩壁 `X∈[0.45..0.73] m`、后山坡起升 `X≥+0.75 m`），杜绝山坡穿模与玩家穿墙。
  2. **UE 5.8 Substrate 零反光纯黑 PBR**：使用 `BLEND_OPAQUE + MSM_DEFAULT_LIT + used_with_nanite = True`，强制 **`Specular = 0.0`、`Metallic = 0.0`、`Roughness = 1.0`、`Emissive = 0`**（菲涅尔反射 `F0 = 0.000`，掠射角与近距法杖光均零反光），中性纯黑基底 `0.0008..0.0085`（比两侧棕石墙暗约 `15×`，近光下仍呈纯黑并清晰显露立体凹凸）。
  3. **HLSL BC5 法线解包与 UDN 三向混合**：在自定义 HLSL 中采样 BC5 法线贴图**必须**调用 `UnpackNormalMap(Texture2DSample(Nrm, NrmSampler, uv))`（禁止手写 `* 2.0 - 1.0`，BC5 Z 通道为 0 会算错），并以 UDN/Whiteout 方式叠加到 `VertexNormalWS`（`wnX = float3(n.x, n.y + px.x, n.z + px.y)`），100% 保留 3D 雕塑岩面折角同时叠加双尺度细节法线与缝隙 AO（复用常驻贴图 `+0.00 MB` 显存）。

## 2. M 键大地图黄色路网/场坪同步（`MapRoadPaint`）

- 仅修改 `L_ForestPathForest` Landscape 权重图而未重烘 `MapRoadPaint` 时，3D 地面已变黄但 M 键大地图仍显示整片绿草。
- **标准闭环**：修改据点/道路地形后，须先刷盘 Landscape GPU 权重图并验证关键采样点 `C=1.000`，再在 `/Game/GameMaps/L_ForestPathVillage` 上执行 `AForestVillageRegion::BakeMapRoads(TER_DIR)` 并保存 `L_ForestPathVillage.umap`。

## 3. 外围据点 Nanite 批处理与 UE 5.8 无头脚本要点

- **Nanite 准入边界**：所有纯 Opaque 无 WPO 的大型静态建筑/岩壁/铁轨/矿堆/洞口封堵壁全部开启 `Nanite=True`（并同步将关联材质设为 `used_with_nanite=True`）；严格排除 WPO 位移地裙、动态移动载具/手提货箱与 HISM 动态可采集矿石。
- **UE 5.8 `-run=pythonscript` 无头陷阱**：
  1. Commandlet 模式下 `u.get_editor_subsystem(u.StaticMeshEditorSubsystem)` 可能返回 `None`，统一写法为 `u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)`。
  2. 离屏 `-RenderOffscreen` 的 `SceneCapture2D` 不会向 Nanite 流送页反馈池写回请求，易导致离屏截图中 Nanite 网格停留在极粗 Root Cluster；离线 `SceneCapture2D` 验收时需设 `r.Nanite 0` 以显示真实 LOD0 几何（实机 PIE 与常规视口正常启用 Nanite）。

## 4. 参考脚本

- `Tools/WorldGeneration/ForestVillage/build_iron_mine_adit_recess_r8.py`
- `Tools/WorldGeneration/ForestVillage/fix_iron_mine_adit_mist_and_rock_r10.py`
- `Tools/WorldGeneration/ForestVillage/apply_iron_mine_closure_20261206.py`
