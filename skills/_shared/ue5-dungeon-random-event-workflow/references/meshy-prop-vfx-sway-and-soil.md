# AI/Meshy 事件模型精修、零 CPU 幽光、悬挂摆动物理与自然泥土覆盖参考

本参考沉淀自树篱迷宫特殊金色事件 **「诡异的幽光枯树 (`eerieGlowDeadTree`)」** 与 **「幽灵蔷薇 (`ghostRose`)」** 的全流程实作（2026-12-18/19，均按全局默认规则完成开发与构建、`runtime_tested=false`），适用于后续所有接入 AI/Meshy 扫描件或需要局部自发光、悬挂物理件、根部泥土融合的地牢随机事件。

---

## 1. AI/Meshy GLB 悬空碎片体检与手术式清理

1. **严禁大阈值清壳**：对挂链、荆棘、细枝、叶片类模型使用大顶点阈值（如 `purge_micro_shells(16)`）会误删正常链环与花叶。初版清理仅移除 **`≤ 3` 顶点** 的退化碎三角。
2. **面连通壳 + 双阈值邻近图精修**：
   - 将网格按面连通拆壳后，在世界尺度下用 `KDTree` 构建邻近并查集，对结构致密但 AI 易断连的细长挂链圆柱区使用较宽松合并半径（`1.5 cm`），其余树干/花枝区使用紧半径（`4 mm`）；
   - 未与主干连通的残壳按位置分流：贴地根屑/落石（`minZ < 3 cm`）保留；悬空断环、飘浮布条与零散残片整壳剔除。
3. **退化细绳重建**：AI 生成的细挂绳常碎成悬浮点片，清理碎片后直接沿上枝底面至铃顶构造闭合 8 边管状麻绳，并复用原模型绳体区域的 UV 坐标（零新增贴图）。
4. **规范化落地**：统一以正面/交互面朝向 UE **`+X`**、底座严格贴地 **`Z = 0`**、贴图派生 2K DirectX 法线（`_N.png` 供 UE）与 OpenGL 法线（`_N_GL.png` 供 Blender 母版），粗糙度下限按材质特性钳位（枯木 `≥ 0.30` 防塑料反光）。

---

## 2. 零 CPU 顶点色局部幽光与共享 WPO 浮游光粒

### 2.1 顶点色遮罩烘焙（消除 UV 缝条纹与渗光）
- **凹腔 / 树洞内壁遮罩（`eerieGlowDeadTree` 模式）**：
  - 先复制网格执行 `remove_doubles` 焊接 UV 缝顶点，在焊接副本上用 5 方向射线检测洞壁包围度（后壁 + 两侧壁命中 `≥ 4`）叠加半球 AO 与纵深加权，再做多轮拉普拉斯平滑，最后通过 `KDTree` 映射回原网格顶点色 `R`（杜绝 UV 缝条纹与外树皮渗光）。
- **局部花朵 / 亮色器官遮罩（`ghostRose` 模式）**：
  - 按顶点 UV 采样 BaseColor，通过亮度区间 + 冷色调门限筛选目标花瓣并排除根土；再按连通花簇聚类，从花心到花缘写入 `1.0 → 0.62` 渐变。
- **FBX 导出硬要求**：导出必须指定 **`colors_type="LINEAR"`**（严禁默认 sRGB，否则会扭曲遮罩曲线与材质契约字节）。

### 2.2 UE 材质与共享光粒接入
- **主体自发光**：`pow(VertexColor.R, GlowPow) * GlowColor * GlowIntensity * GlowEnabled * 双正弦慢速呼吸`（零 CPU Tick，预留 `GlowEnabled` 标量供后续剧情开关灯）。
  - **UE 5.8 Python 避坑**：`UMaterialExpressionPower` 的指数输入引脚名为 **`"Exp"`**（填 `"Exponent"` 会连线失败）。
- **共享浮游光粒（`+0` 新材质/贴图）**：
  - 直接复用 `/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Materials/M_HM_EGT_WispMote`（Unlit Additive，顶点色 `G=相位 / B=振幅` 驱动 WPO 漂浮闪烁）；
  - 光粒网格保持 **Non-Nanite、无碰撞、不投阴影、外扩正负包围盒防视锥剔除**，组件加 `Warehouse.SkipOutline` 标签；光粒与无阴影辅助点光一律包裹 `!IsRunningDedicatedServer()` 懒创建（专用服零分配）。

---

## 3. 悬挂件客户端摆动物理（`UDungeonHangingSwayComponent`）与离线 3 级 LOD

1. **拆件与枢轴规范**：将铁链、铜铃、挂灯等需自然摆动的部位从 Nanite 宿主拆为独立 StaticMesh，导出前把局部原点 `(0,0,0)` 对齐至**悬挂支点**；在 `ADungeonRandomEventNode` 仅客户端创建子组件，保持 **Non-Nanite、无碰撞、`SetCastShadow(false)`**（防止每帧微摆触发 VSM 阴影页失效）并共用主体材质。
2. **复用通用物理组件**：挂接 `Source/FPSGAME/Dungeons/DungeonHangingSway.{h,cpp}`：
   - 阻尼单摆 + 轻度扭转，自动读取 `UFluidPresentationSubsystem::WindWithGustAt` 与 `AFPSWeatherManager` 雨强/暴雨态（天气驱动倾角封顶在 `~38% MaxTilt` 以免暴雨失真，暴雨附加轻度雨滴微颤）；
   - 自动检测邻近玩家/怪物胶囊擦碰，按穿透深度与相对速度注入推力自然回摆，并提供 `AddImpulseAtLocation` 供后续弹药/冲击波接入；
   - 专用服禁用 Tick，玩家距超过 `30 m` 自动休眠零开销。
3. **UE 5.8 离线 3 级 LOD 避坑**：
   - UE 5.8 Python 中 `StaticMeshEditorSubsystem.set_lods()`（含旧 `EditorScriptingMeshReductionOptions` 与新 `StaticMeshReductionOptions`）在无头或桥接环境下可能返回 **`-1`** 且保留单 LOD；
   - 稳妥方案：在 Blender 中用 Collapse Decimate 离线生成 `LOD1 (50%)` 与 `LOD2 (25%)` FBX，再用 `StaticMeshEditorSubsystem.import_lod(sm, lod_index, fbx_path)` 逐级导入，并读回校验 `get_lod_count(sm) == 3`。

---

## 4. 事件底部自然不规则泥土覆盖（零显存 & 联机一致碰撞）

1. **零新增贴图材质复用**：树篱迷宫事件底部泥土直接复用项目已认可苗圃泥土材质 `/Game/Dungeons/HedgeMaze/PlanA24/Materials/M_HM_A24_Nursery`（世界空间湿泥/壤土/腐殖层混合，`+0 MB VRAM`）。
2. **高度图与轮廓造型标准**：
   - 先按 `2 cm` 栅格化事件模型根部高度与原土盘轮廓，保存 16-bit 高度图（`.png` + `.npy`）至 `SourceAssets` 留作重建输入；
   - 以根顶膨胀模糊叠加缓坡底丘 + FBM 细粒/土块/拖痕成形；**土堆峰值高度宜控制在 `12–15 cm`**（实测 `26 cm` 过高显突兀），外缘基于各向根展半径叠加多频随机凸瓣与 2–4 处溢土舌，最外沿下沉 **`-6 mm`** 切入地面防露底缝；
   - 顶点色以 **`LINEAR`** 写入苗圃材质契约（`R=隆起土层 / G=边缘苔痕 / B=沟槽 AO`）。
3. **碰撞与网络一致性**：土丘网格为 Non-Nanite（3 级 LOD），设 `CTF_USE_COMPLEX_AS_SIMPLE` 复杂三角面可行走碰撞，并在 **全部网络端（含 `NM_DedicatedServer`）一致挂载**，保证服务端与客机脚底高度与移动判定严格一致（不可将带行走碰撞的土丘标为纯客户端创建）。

---

## 5. UE 5.8 导入与无头 D3D12 实拍关键避坑

1. **编辑器在线时不强杀进程**：若检测到 `UnrealEditor.exe` 正在运行，经 `Tools/AssetPipeline/mcp_call_codex.ps1 -PythonScript` 原位覆盖重导（严禁先 `delete_asset` 破坏活引用）；通过 Python 修改 `sm.body_setup` 新增解析盒碰撞后，须调用 **`sm.post_edit_change()`** 再读回核验碰撞体数量。
2. **无头 D3D12 拍摄 Nanite 全精度模型**：在 `-AllowCommandletRendering -RenderOffscreen` 下 Nanite 流送池可能无法载入细节簇，且 UE 5.8 Python `MeshNaniteSettings` 无 `minimum_residency_in_kb` 字段。可在只读抓拍脚本中**仅内存内临时**将目标 Nanite 网格设为 `fallback_target = PERCENT_TRIANGLES`、`fallback_percent_triangles = 1.0` 并执行 `r.Nanite 0` 进行全精度渲染——**严禁保存资产（不调用 `save_asset`）**。
