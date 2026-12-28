# 子章节一：Blender CAD 几何放样、CNC 硬边与离线 BVH AO 烘焙

本参考页定义「CAD 贴面珠宝浮雕工艺」（V5）在 Blender 5.1 侧的几何拓扑、CNC 斜切截面、离线遮蔽烘焙与 4x 审片标准；UE 5.8 导入与代码接入见 [ue5-import-shader-and-wiring.md](ue5-import-shader-and-wiring.md)。

---

## 1. 曲面共形投射与清隙门禁

1. **共形坐标系**：复用 `BladeSurfaceField`（`Tools/Weapons/MeleeUniversalRunesV4_20261208/contour_frames_v4.py`），在目标刀身高度 `z` 上按中心曲率偏移 `u -> u + cx(z)` 与平滑面法线 `nrm_s` 向 `+Y / -Y` 双面等距投射 `surface_pos(u, z, side) + h * nrm_s`。
2. **高度分级规则**：
   - **基准底盆（Enamel Bed）**：标准平滑晶刃取 `bed_h = 0.042 cm`，边缘微翘至 `bed_h + 0.008 cm`；若底模存在高耸晶脊（如 `crystal_strata_blade`），**必须实测抬高 `bed_h`（实测 `0.115 cm`）并同步抬高上方新月/星徽高度**，彻底杜绝三角片脊顶穿出釉面。
   - **外裙边埋入（Skirt Sealing）**：底盆外轮廓外圈顶点下插 `-0.035 cm`（`skirt_min_cm = -0.035`），保证任何斜视角下浮雕底座均咬入底模，零悬空黑缝。
   - **外圈咬合过渡槽（Mortise Shadow Bevel）**：紧贴底盆外缘构造柔和下沉护城斜坡（归入 `IndigoEnamel` 材质槽，通过顶点色 `B = 1.0` 区分原厂白晶底色区与暗靛釉面区）。
   - **清隙审计指标**：可见面相对底模最近三角面垂直清隙 `visible_clearance_min_cm >= 0.01 cm`（实际凹盆中心与筋线达 `0.04–0.40 cm`）。
3. **多刃型曲线与镂空避让**：
   - 弯曲刃型（如 `CrescentRecurve`）：随 `cx(z)` 沿刀脊弯弧排布外框与筋线，禁止直线僵直跨越刃缘。
   - 镂空刃型（如 `Swift`）：先提取全部镂空中心坐标与半轴 `(z_hole, rx, rz)`，浮雕分段排布在实心桥段与底徽区，导出前验证全部顶点对孔洞边界 `hole_intrusion_verts == 0`。

---

## 2. 纯解析 CAD 拓扑设计守则

严禁使用高分辨率像素高度图直接位移或 `Decimate` 减面；所有珠宝构件直接由解析曲线/截面在 `bmesh` 中放样：

1. **双圆精确交集新月（Tapered Crescent）**：
   - 外弧圆 `(R_u, R_z)` 与偏心内消减圆必须严格满足 `r_in + shift_dist > r_out` 的几何偏移约束，两端边界收敛于零宽度尖锐封口，再向正反两侧等角扫描。
   - 若刀身中部存在高脊或主星徽，主新月设为 **270° 怀抱开口（Cradle Crescent）** 托住主星，开口端顺滑收尖。
2. **翼弧消隐压盖与锚定（Anti-StubRule）**：
   - 所有三次 Bezier 副翼与肩刺起止点必须锚定在主外环内侧或上下主筋交点，根部半径缩至 `<= 0.75×` 基准环半径并以 `0.02 -> 0.18 cm` 高度斜坡渐隐消融，确保上层加厚新月环从前方自然压盖过去，消除直角钝头。
3. **八芒星斜接爪镶与多面宝石核**：
   - 使用精确角度交替内外半径构筑八芒星爪镶底座与陡立斜壁，内壁紧包 `64` 面（多阶平直锐面）晶石核，使 `1.6x–2.6x` 晶心发光与深邃斜边形成硬朗珠宝对比。

---

## 3. CNC 截面与纵向 `EdgeSplit` 硬边拆线

- **截面模板**：
  - **单筋线（11 节点陡壁斜切截面）**：底裙收口 → 陡立外侧壁（`55–68°`）→ 窄倒角肩唇 → 高光顶脊 → 对称回落。
  - **主外框 / 主新月（13 节点双阶造型截面）**：外唇一级折棱 + 内侧做旧凹槽 + 主体高光厚脊，形成 4x 微距下的双阶珠宝层级感。
- **纵向硬边拆线（`EdgeSplit`）**：
  - **只沿纵长方向的特征环（肩棱、中心刀脊、双阶凹槽转折线）将对应 `edge.smooth = False` 标锐**；沿长度扫描的横向环保持 `smooth = True`。
  - 导出前执行 `bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if not e.smooth])`（等价于 `EDGE_SPLIT(use_edge_angle=False, use_edge_sharp=True)`）。
  - **效果保证**：曲线纵向如镜面连贯流淌、无多边形折痕；横跨截面的每一道斜切棱边锋利 crisp，入 UE5 后零法线糊边。

---

## 4. 3 材质槽收敛与 24 射线 `BVHTree` AO 烘焙

1. **三材质槽严格收敛**（无多余槽位、零外部贴图包袱）：
   - Slot `0`：`M_AstralRelief_Platinum`（铂银/做旧暗银金属，高光棱脊与凹槽对比）
   - Slot `1`：`M_AstralRelief_IndigoEnamel`（深靛青珐琅底盆 + `MortiseFlag=1` 外围石刃咬合斜坡）
   - Slot `2`：`M_AstralRelief_StarGem`（紫蓝渐层切面星晶核心）
2. **24 射线离线半球 `BVHTree` AO 烘焙与 `"Color"` 顶点色编码**：
   - 合并「底模静态网格 + 浮雕三角化网格」构造联合 `BVHTree`（在底层底模表面上加微小法线偏移发射 24 条余弦权重半球射线，求交距离权重累加为顶点 `AO ∈ [0.12, 1.00]`）。
   - 将属性写入 `mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")`（设 `active_color` 与 `render_color_index` 指向 `"Color"`）：

| 材质槽 | `Color.R` | `Color.G` | `Color.B` | `Color.A` |
| --- | --- | --- | --- | --- |
| `0 · M_AstralRelief_Platinum` | `clamp(AO * Patina, 0, 1)` | `AO` | `0.0` | `1.0` |
| `1 · M_AstralRelief_IndigoEnamel` | `AO` | `AO` | `MortiseFlag`（`0` 釉盆 / `1` 外石槽） | `1.0` |
| `2 · M_AstralRelief_StarGem` | `Gem.R` | `Gem.G` | `Gem.B` | `clamp(Emit / 2.6, 0, 1)` |

3. **FBX 导出硬参数**：`use_selection=True`、`apply_unit_scale=True`、`colors_type="SRGB"`、`mesh_smooth_type="FACE"`、`use_mesh_modifiers=False`（已提前 `EDGE_SPLIT`）、三角面控制自适应密度（参考 `~16k–30k` 三角面）。

---

## 5. Cycles OPTIX 审片门禁（同口径 VertexColor 预览）

- Blender 预览着色器必须直接通过 `ShaderNodeAttribute("Color")` 驱动与 UE 5.8 完全一致的色阶、粗糙度、金属度与自发光曲线（**禁止偷偷依赖仅 Cycles 有效的 `ShaderNodeAmbientOcclusion`**），确保「Blender 里长什么样，UE 里就长什么样」。
- 必出审片图：`Hero 全景`（全刀身检查无破洞/无悬空）、`4x 斜拍微距`（检查 CNC 双阶棱线、凹陷 AO、翼根咬合及零基底穿刺），通过后方可批量入库 UE 5.8。

---

## 6. 枪械曲面嵌金倒角、同轴紧固件与零失真程序化减面补充（DE50 V3-Pro R9 实证）

当本工艺扩展至传说枪械机匣精雕（如沙漠之鹰「金色子弹」）时，除遵循上文共形与硬边规范外，另须遵守以下三条：

1. **弯曲机匣镶边强制 `BVHTree` 实心嵌金倒角**：海狸尾、扳机护圈、防尘盖与弹匣井口等曲面金边严禁使用手工折线圆管（易悬空/错位），必须对实机下机匣网格做 `BVHTree` 实时射线采样生成 `45°` CNC 嵌金倒角条（内嵌基体 `≥ 1.8 mm`、外露 `+0.26~0.30 mm`、端头平滑收埋入壁），导出前断言 `max_float_gap_mm == 0.0`。
2. **三阶沉孔钟表紧固件按实测壁厚双侧齐平**：全机匣销钉/螺钉/释键按原厂凸台 `0.00 mm` 同轴定位并经 `BVHTree` 实测左右壁厚齐平落位，消除跨枪微距下的重影与浮钉。
3. **零失真程序化 CAD 减面（`-61.9%` 实测）**：剔除严格埋入内部的不可见面，对大弧面机匣用 `dissolve_limit(1.2°) + DECIMATE(0.58) + WeightedNormal` 替代裸减面（零三角硬折面）；预倒角车削紧固件禁叠全局二次 `BEVEL`，按件径自适应段数；3D 巴黎钉纹区下用低密解析弧面底座承托，保留 100% 3D 侧光锐度同时压低面数至原厂持平区间。
