# 三路互通正交矩形地牢、常青树篱覆叶墙与门拱内置升降门禁规范

**第一条（FPSGAME）　文件位置与引用路径。** 从 [制作目录与功能索引](../../../Docs/Production/README.md) 与 [存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界) 确认所属功能的制作源与正式包目录；游戏内只引用 `/Game/...` 包名，制作脚本从工程根或已登记源根解析相对路径。

本规范沉淀自树篱迷宫（`L_HedgeMaze_Subject` / `AHedgeMazeDungeonGenerator` / `AMineCavernPortcullisGate`）V6–V18 实战经验，适用于所有**矩形规则房间 + 高墙/植物覆面 + 门禁刷怪 + HISM 批量拼装**的程序化地牢。

---

## 1. 三路互通矩形地牢拓扑与走廊红线

- **固定模数网格**：统一 `320 cm` 正交格子，最小过渡房 `≥ 4×4`（`12.8×12.8 m`），主题房 `7×6`–`8×8`，Boss 战庭 `13×12`（`41.6×38.4 m`）以容纳巨型中央地标（如 9.6 m 主神空间喷泉）并保留四周战术走位环道。
- **三路分流 + 跨路互通**：`Entry Camp → Warmup (T1) → Hub_Split (8×8)` 分流为左/中/右三路（每路 `2–3 过渡房 → ThemeA → 2–3 过渡房 → ThemeB → 1–2 过渡房`），路间插入 `3–5` 条正交跨路短连廊，最终汇入 `Hub_Conv → Boss Arena → Treasure Vault`。
- **强制走廊间隔（零房贴房、零超长走廊）**：任意两间房间之间必须插入走廊，硬约束 `MinCorridorCells ≥ 3`（`≥ 9.6 m`），直线走廊上限 `MaxStraightCorridorCells = 4`（`12.8 m`），按路线均衡末端 `X` 偏移防某路拖出超长直道。
- **静态入口与程序化枢纽对接**：将衔接锚点 `DockWorldOrigin` 一并注册进 `PortalXYs` 避让表，防止入口生出苗圃/泥土或石凳；若静态入场区使用自定义高度图地形（如 `SM_HM_CampTerrain`），必须在对接线前精准压低边缘地形（`-38 cm`）并延伸桥接石板，杜绝地形鼓包顶穿枢纽西入口地砖。
- **复用全图共享地标的材质隔离**：在 Boss 房复用主神空间喷泉（`AColdSteelFountain`）等既有 Actor 时，**严禁改写原包材质**；须在 `/Game/Dungeons/<Dungeon>/Materials/` 下独立二次开发材质并在运行时覆写槽位，保持原场景零受影响。

## 2. 有机树篱高墙：墙芯材质统一与门肩/凹角防埋叶

- **墙芯与表层叶片色相同源**：若高墙内部实心墙芯使用棕褐泥土/枯木材质，透过外层 Masked 树叶缝隙会出现明显色差和稀疏破洞。墙芯（Opaque）必须改用与外层树叶同色相、同宏观世界漂移、同哑光粗糙度的常青叶基底材质，使缝隙呈现深绿叶影层次。
- **门肩与凹角实心墙芯必须内缩**：当外层 3D 覆叶面板厚度为 `18–20 cm` 时，实心碰撞墙芯在门肩（`CheekCore`）若仅内缩 `<1 cm` 会埋没 `95%` 叶片。实测门肩墙芯须内缩 **`13.8 cm`**、凹拐角墙芯缩至 **`0.90×`（约 `12.5 cm`）**，同时在 Blender 重导加密收紧修剪面的树篱端板与墙片，彻底消除门口突刺草片与稀疏斑秃。
- **Nanite / LOD 分流铁律**：
  - `BLEND_MASKED` 树篱墙片、垂藤叶帘、灌木（即使 `100K–226K` tris）一律 **Non-Nanite + 4 级 LOD + HISM 距离剔除**，防止 Nanite Masked Overdraw 爆炸；
  - 纯 `BLEND_OPAQUE` 复杂木质藤蔓门拱（如 `103K` tris × 65 HISM 实例）启用 **Nanite（`fallback_percent_triangles = 0.15`）** 降顶点带宽并消除门拱 LOD 跳变，伴生 Masked 叶片拆为独立网格维持 Non-Nanite + 4-LOD。

## 3. 门拱融合地下升降门禁（防门框叠门框）

- 装饰性藤蔓拱门处若再套方形矿洞门框会产生严重结构重叠。复用 `AMineCavernPortcullisGate` 时，通过权威复制布尔 `bNetGroundRisingStyle` 切换样式（默认 `false` 100% 兼容矿洞与地下室）：
  - `bNetGroundRisingStyle = true` 时隐藏矿洞门框，于拱门正中加载贴地暗槽 `FloorSlot` 与单扇哥特锻铁矛栅 `Grille`（`Movable` E 类，保持 **Non-Nanite + 3 级 Auto-LOD**）；
  - 关闭升起至 `Z = 0`，开启完全沉入地下 `Z = -475 cm`；完整保留 `GateBarrier` 碰撞、`Entry-Only` 队友单向入场、晚加入静音防爆音与专用服零视觉加载；
  - `OnRep_GateState` 须比较 `bAppliedGroundRisingVisuals != bNetGroundRisingStyle` 防首次复制竞态漏切样式。

## 4. 随机高度图高堆土壤苗圃与火盆统一

- **避免顶点色石板误混**：当共用地面材质把 `VC.a = 1.0` 映射为石板时，若直接在苗圃区域复用旧地面切片会导致苗圃变灰石板。应独立制作 `24×24` 随机高度图隆起土床（3 款变体，边缘齐平 `+2.5 cm`、中心隆起 `+15..18 cm`、保留 LOD0 `CTF_USE_COMPLEX_AS_SIMPLE` 地形碰撞 + **3 级 Auto-LOD**），配纯世界空间无平铺深湿泥炭土材质，内部仅植自然灌木，避免堆砌重复摆件。
- **火盆与活火规范**：同地牢内统一石质火盆造型（不与钢制支架火盆混放导致重复），内部配实体焦木余烬床 + 项目认可双层 3D 体积活火（`SM_HearthFlameVolume`）+ `NS_CampfireTorchFire` + 无影暖光；所有动态点光强制 `SetCastShadows(false)`、`bCastVolumetricShadow = false`、`MaxDrawDistance = 4800`、`MaxDistanceFadeRange = 800` 配合 `5100 cm` 客户端距离休眠实现零突闪平滑淡出，Niagara 火焰必须显式关闭碰撞/导航/阴影/RT/DF 并设 `CullDistance`。
