# 丘陵道路无接缝凹凸、半埋碎石杂草与全境封锁式村庄接地规范

**第一条　落盘与引用。** 先从[制作目录与功能索引](../../../Docs/Production/README.md)定位 `RoadVerge-R58` / `VillageDivisionUpgrade-R1` / `VillageAB-R1`，按[工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)落盘；游戏资产用 `/Game/...`，脚本相对工程根与源根寻址。

## 1. 道路路面连续凹凸与去直切线（RoadVerge-R58 方案 A+B）

- **根治三角形防平铺直切分割线**：
  1. 图集内每块材质的 `Height(B)` 通道先做零均值归一化到 `0.50`（消除不同瓦片基线偏移导致的 0.35 阶跃黑线）。
  2. 防平铺 3 角点内的局部 POM 深度必须用连续权重淡出 `localPom = pomDepth * smoothstep(0.0, 0.28, w)`，严禁使用 `if (w > 0.04)` 类硬阈值。
  3. 弯道双车辙 3-tap 锚点晶格必须叠加低频域扭曲（domain warp）后再做高度互锁混合，彻底消除道路表面直线分割。
- **方案 A+B 双层凹凸基线**：方案 B 在宏观高度图雕刻双轨轮辙（`-6..-8.5 cm`）与微隆路拱（`+3.5..+4.8 cm`）；方案 A 在 `forest_road_mix.ush` 叠加近距 4 步 POM（路面 `2.6 cm`、车辙 `2.4 cm`，`420–2000 cm` 平滑淡出）及压实车辙水膜反光。修改范围须严格排除铁矿场专用路床材质与工程规则。

## 2. 半埋碎石集群与丘陵色彩校准杂草（VergeR58）

- **半埋防悬空**：路侧与墙脚碎石预先在 Blender 中聚簇合并，落位时沿地形法线对齐并下沉 `-3.5..-6.0 cm`（配合贴地泥裙渐变），避免斜坡出现悬空碎石。
- **Nanite 与 LOD 分流**：
  - `>2,000` 面不透明碎石簇（如 `SM_RoadGravelCluster_01/03/05`）统一开 `Nanite + RELATIVE_ERROR 2.5`。
  - `<1,200` 面小型苔石路缘石与全部 `BLEND_MASKED` 路缘/路心杂草（`M_RoadVergeRosetteStatic` 零 WPO 莲座草 + `M_RoadVergeWeedScan`）保持 **Non-Nanite + 3-LOD**，并按丘陵线性光对比度标准降饱和校准，消除亮黄孤草感。

## 3. 全境封锁式村庄空间叙事与硬净空守卫（VillageDivisionDressing）

- **确定性硬净空守卫 `FHardKeepoutGuard`**：全部新增实体掩体与微叙事摆件必须经确定性 2D 保护框校验（高能水晶 `R=5.5 m`、酒馆三马车广场、东西主街 `4.2 m` 马车通道、高墙加宽城垛、旧教堂庭院、全部 9 栋流送建筑、仓库/工坊/马厩/车行道与全部村内道路），交付门槛为 `guard_rejected=0`。
- **零新增显存 3A 共享母材库**：外景翻新与新建模块化道具（`SM_VDV2_*` 与原地重制旧模）共享 `M_VDV2_AAA_Surface` 2K PBR 库，接入 `MPC_FPS_Weather` 雨湿降糙与底部 20 cm 沾泥渐变；多道具混装容器（如露天工具物资箱 `SM_VDV2_OutdoorSupplyCrateStack`）在 UE 5.8 中经 `GeometryScript` 按 **`1.00×` 实尺**复用已认可项目模型拼装，禁止刻意缩小模型破坏比例。
- **跨街高空层次**：跨街挂旗采用自承重双石墩橡木旗杆（`SM_VDV2_OverheadPennant_8m`，跨距 `7.6 m`、绳高 `4.42 m`、旗尖最低 `≥3.42 m` 免碰马车），不依赖城墙是否已修复；两根立柱走 `StraddleHalfSpanCm` 双端净空校验并带实体碰撞盒。
- **全村路灯单组件 3A Nanite 化**：将历史多组件 `Movable` 拼装路灯合并为单件 `Rigid` Nanite 网格（`SM_VDV2_RoadLampPost`，每灯组件数 `5→1`），关闭 `VisibleInRayTracing` 与 `AffectDistanceFieldLighting`，严格保留原灯笼接口坐标 `(+78, ±6.5, 268.5)` 与 `SM_Props_Lantern_02A` 契约。

## 4. UE 5.8 `DeferredDecal` 叙事贴花、墙脚碎石与天气 MPC 约束（含 2026-12-22 蒸汽工坊 R3/R4 沉淀）

- `DecalBlendMode` 在 UE 5.8 Python 为受保护属性，新建贴花母材设置 `MaterialDomain=MD_DEFERRED_DECAL` + `BlendMode=BLEND_TRANSLUCENT` 后保持默认 `DBM_TRANSLUCENT` 即可（无需强设属性）。
- **同会话 SM6 同步编译红线**：UE 5.8 Python 新建 `MD_DEFERRED_DECAL` 母材**必须使用纯原生材质节点（禁用 Custom HLSL 节点）**，先设置 `material_domain` 再设置 `blend_mode`，且在保存 MI 或运行同会话 `SceneCapture2D` 截帧前显式调用 `MaterialEditingLibrary.get_statistics(mat)` 与 `flush_all_shader_compilation()`，否则离线截帧会将未编译完成的贴花渲染成实心黑框。
- 贴花投影坐标方向：地面向下投影（`Rotator(pitch=-90, yaw=Yaw, roll=0)`）使用 `float2(UV.y, 1.0 - UV.x)` 对齐车辙前进轴；墙面水平投影（`Rotator(pitch=0, yaw=Yaw, roll=0)`）使用 `float2(UV.y, UV.x)` 保证雨渍自上而下自然垂流，同时接入项目权威天气参数集合 **`/Game/Weather/Materials/MPC_FPS_Weather`**（标量 `WeatherWetness`，严禁误写为 `/Game/WorldGeneration/TemperateHills/MPC_FPS_Weather`）并设为纯客户端无碰撞（专服显式隐藏）。
- **墙脚碎石/杂草逐实例地形 Z 追踪与 `Rotator` 关键字强制**：在斜坡或非平整据点放置墙脚碎石/杂草 `HISM` 时，必须在加载大世界地图期间对每处实例坐标向 `Landscape_0` 做垂直 `line_trace_single` 采样真实地表高程并避让实体摆件保护框（切换加载流送子图前先预采完坐标数组，避免跨图 World 句柄失效 `Cannot nativize 'World'`）；实例化旋转一律使用 `unreal.Rotator(pitch=..., yaw=..., roll=...)` 关键字参数，严禁 `Rotator(0, yaw, 0)` 位置写法把偏航写进 Pitch 造成碎石垂直翘起浮空。
