# 大规模 Nanite 覆盖、Meshy 高模碰撞收敛与真 Nanite 无头实拍规范

> 适用范围：地牢/矿洞/关卡批量 Nanite 化、Meshy 100k 高模道具物理碰撞与材质双面收敛、以及 UE 5.8 无头 D3D12 真 Nanite 视觉自检（参考实践：`QuarryCavernEventsCloseout20261205`，工具位于 `Tools/WorldGeneration/QuarryCavern/UniversalEvents/`）。

## 1. 关卡与道具全量 Nanite 覆盖规则

- **不透明重面网格默认开启 Nanite**：凡 `>= 5,000` 面的 `BLEND_OPAQUE` / `BLEND_MASKED` 静态网格（含大型岩壳、洞穴地形、高模道具）均应启用 Nanite（`enabled = True`、`explicit_tangents = True`、`generate_fallback = ENABLED`）；仅 `BLEND_ADDITIVE` / `BLEND_TRANSLUCENT` 光柱或透明片保持非 Nanite。
- **可行走地形与洞穴墙体保持无损回退**：洞穴地面、斜坡与岩壁启用 Nanite 时须设 `fallback_target = PERCENT_TRIANGLES`、`fallback_percent_triangles = 1.0`，保证 Chaos Complex Collision 与 Lumen 卡面 100% 保留精确行走面，不发生玩家下陷或浮空。
- **必须同时审计「组件/运行时覆盖材质」的 `bUsedWithNanite`（防打包棋盘格陷阱）**：
  - 仅检查 `StaticMesh::get_material(i)` 会漏掉关卡 Actor 的 `OverrideMaterials` 及生成器运行时 `SetMaterial()` 覆盖材质（如 `MineCavernDungeonGenerator` 的 `M_CAV_M_TunnelFloor/Iron/Rock/Wood` 与营地 `M_Tavern*`）。
  - 凡被任意 Nanite 网格引用（含动态覆盖）的 `OPAQUE`/`MASKED` 主材质，必须显式写入并保存 `used_with_nanite = True` 且同步 `recompile_material`，否则真 Nanite 渲染或打包运行会直接回退 `WorldGridMaterial` 棋盘格。
  - 可复用脚本：`Tools/WorldGeneration/QuarryCavern/UniversalEvents/optimize_mine_events_and_cavern_nanite.py` 与 `fix_cavern_level_nanite_materials.py`。

## 2. Meshy 100k 高模道具碰撞与单面材质收敛

- **禁止在 65k–200k 高模道具上保留 `CTF_USE_COMPLEX_AS_SIMPLE`**：
  - 单个 195k 面复杂碰撞网格会让 Chaos 物理内存与每帧扫掠成本暴涨；实际交互系统 `ColdSteelWorldInteraction` 的准星聚焦射线走 `ECC_Visibility` 且 `bTraceComplex = false`，使用紧致简单凸包即可兼顾阻挡与交互命中。
  - 统一通过 `StaticMeshEditorSubsystem`（**关键避坑**：UE 5.8 `-NullRHI` / `-ExecutePythonScript` 下 `u.get_editor_subsystem(u.StaticMeshEditorSubsystem)` 常返回 `None`，若同时设 `auto_generate_collision = False` 会静默产出 `0` 凸包导致玩家穿模且 `[E]` 准星 `bTraceComplex = false` 失灵！必须写 **`sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)`**）执行 `remove_collisions` → `set_convex_decomposition_collisions(sm, 4, 16, 50000)`，再设 `collision_trace_flag = CTF_USE_DEFAULT`、`double_sided_geometry = False`，**保存前强制回读 `len(body_setup.agg_geom.convex_elems) >= 1`**；重建 Nanite 切线同步调用 `u.PlazaInstanceTools.build_nanite_data(sm)` 以确保 `explicit_tangents = True` 真正落盘。
- **水密高模关闭冗余双面材质**：经 Blender BVH-360 验证背面为 `0` 的水密网格，应将主材质 `two_sided = False`，避免 Nanite/光栅化额外开销并需在真 Nanite D3D12 实拍下复核薄结构（如鸟笼细条）无背面漏洞。
- **贴图流式红线**：事件/道具 PBR 贴图上限 2K（`max_texture_size <= 2048`），`never_stream = False`，严禁锁常驻触发显存红条。

## 3. UE 5.8 无头 D3D12 真 Nanite 流式实拍铁律

- **踩坑根因**：在 `-ExecutePythonScript` 下直接调用 1–2 次 `SceneCapture2D::capture_scene()` 不会推进 `GFrameCounterRenderThread`，导致 Nanite GPU 页反馈队列永不回传——截图只会渲染极粗糙的 1 页 Nanite 根簇（人物/雕像呈低面折纸状），且后台异步着色器未编译完会产生假棋盘格。
- **标准正确写法**：
  1. 以 **`UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=<qa.py> -AllowCommandletRendering -d3d12 -unattended -nop4 -nosplash -nosound -NoLiveCoding -NoAssetRegistryCacheWrite`** 启动；
  2. 保持 `r.Nanite 1` 与 `EngineShowFlagsSetting("NaniteMeshes", True)`（实测真 Nanite 光栅化，而非用 `r.Nanite 0` 掩盖材质或流式缺陷）；
  3. 每次导出截图前调用 `UApartmentExteriorAuthoringTools::RenderCommandletCamera(cap, 28..32)`（源码 `Source/FPSGAME/Development/ApartmentExteriorAuthoringTools.cpp`），其内部同步 `FAssetCompilingManager::FinishAllCompilation()`、`GShaderCompilingManager->FinishAllCompilation()` 并真实推进 28–32 帧渲染线程帧号，确保 Nanite 全精度页与 SM6 着色器 100% 就绪；
  4. 参考模板：`Tools/WorldGeneration/QuarryCavern/UniversalEvents/verify_nanite_perf_d3d12.py`。
