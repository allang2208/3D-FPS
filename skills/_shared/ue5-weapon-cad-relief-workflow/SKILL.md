---
name: ue5-weapon-cad-relief-workflow
description: FPSGAME 武器与冷兵器「CAD 贴面珠宝浮雕工艺」标准（含 V5 传说纯 3D 珠宝浮雕 & 混合 V4 CAD 流线轻薄外壳×v3.2 AI 微浮雕 POM）。当用户指定按「CAD 珠宝浮雕工艺 / CAD 贴面珠宝浮雕 / V5 精雕标准 / 混合 V4 通用符文」制作武器符文、浮雕徽章、护手雕纹或宝石镶嵌时使用。涵盖曲面共形贴合、零像素阈值纯解析 CAD 放样、多孔对称轴与尖角闭环、CNC 双阶斜切、BVHTree AO 烘焙、v3.2 POM 贴图入库与联机/双趟 D3D12 门禁。
---

# FPSGAME 武器 CAD 贴面珠宝浮雕工艺标准工作流（CAD-Conformal Jewelry Relief）

**第一条　FPSGAME 文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

---

## 1. 触发口令与路线分流

当用户指定 **「CAD 珠宝浮雕工艺」**、**「CAD 贴面珠宝浮雕」** 或 **「V5 精雕标准」** 制作近战传说符文、徽章、护手雕纹、镶嵌宝石或硬表面高精度浮雕饰件时，按本技能执行。

| 需求类型 | 选用工作流 |
| --- | --- |
| 需 4x 微距实体级金属双阶斜棱、深凹釉面镶嵌、爪镶宝石与多刃型批量适配（近景实模 `16k–30k` 面，3 槽零贴图 `3 LODs`） | **V5 传说纯 3D 标准**：见总纲 + [子章节一](references/cad-geometry-and-ao-baking.md) + [子章节二](references/ue5-import-shader-and-wiring.md) |
| 多刃型通用符文需轻薄 CAD 金属框架（`0.06–0.15 cm`）+ v3.2 烘焙 AI 微浮雕 POM（`4 LODs`, `12` 张贴图 `never_stream=False`） | **混合 V4 标准（CAD × v3.2 POM）**：[子章节三](references/hybrid-v4-streamline-pom-and-mp-guard.md) |
| 纯 2D POM 表面符文（零几何/零额外 Draw Call） | `Tools/Weapons/MeleeUniversalRunesV4_20261208/` |
| 兽首配重、龙凤护手等由灰度/三视图引导的多面锥实体建模 | [纹饰浮雕、立体轮廓与装饰接座](../../asset-model-workflow/references/ornamental-relief-and-solid-shapes.md) |

---

## 2. 五大核心工艺铁律总览

1. **曲面共形贴合与清隙门禁**：沿武器中心线与平滑面法线向 `+Y/-Y` 双面投射；可见底盆清隙 `>= +0.01 cm`（标准基线 `+0.042 cm`，高脊刃型按实际脊高抬升底床如 `CrystalStrata bed_h=0.115 cm`），外裙边埋入 `-0.035 cm` 消隙，镂空刀身保持实桥分段且 `hole_intrusion_verts == 0`。
2. **纯解析 CAD 净边流拓扑**：全部采用解析三次 Bezier 翼弧、双圆精确交集渐变新月（`r_in + shift_dist > r_out` 且端点尖锐封口）、翼根埋入外环内侧并渐隐压盖，以及斜接爪镶与 64 面晶核直接放样，**严禁像素高度图切块与破坏性减面**。
3. **CNC 双阶斜切截面 + 纵向硬边拆线**：单筋线采用 11 节点陡壁斜切截面，主框与大新月采用 13 节点双阶造型截面；仅对纵长特征棱线标记 `edge.smooth = False` 后执行 `EDGE_SPLIT(use_edge_angle=False, use_edge_sharp=True)`，实现顺曲线光滑、跨截面锋利拉线。
4. **3 材质槽收敛 + 24 射线 `BVHTree` 半球 AO 烘焙**：外圈石刃咬合槽并入 `IndigoEnamel` 通道，全模型严格收敛为 **3 个材质槽**（`M_AstralRelief_Platinum` / `M_AstralRelief_IndigoEnamel` / `M_AstralRelief_StarGem`）；离线烘焙 24 射线余弦权重半球 AO 并写入 FBX `BYTE_COLOR` 顶点色 `"Color"`。
5. **单原胚 4x 审片过关 → 全刃型适配 → UE 5.8 无头入库闭环**：先做 `Factory` 原胚 4x 微距验证，再批量适配全部变体并经 UE 5.8 无头导入、`ModularSwordVisual` 挂接与 Audit Commandlet 全量核验。

---

## 3. 四阶段端到端生产闭环

1. **阶段 1 · 原胚 CAD 雕刻与 4x 微距定型**：在 Blender 5.1 中以 `Factory` 刃型完成纯解析放样、CNC 双阶斜切、纵向 `EdgeSplit`、24 射线 `BVHTree` AO 烘焙与 Cycles OPTIX 同机位 4x 斜拍微距验收。
2. **阶段 2 · 全家族刃型自适应适配与几何审计**：沿 `BladeSurfaceField` 中心弯弧偏移与镂空实桥重构全部衍生刃型（如 `Swift`、`HeavyBack`、`FoldedBalanced`、`CrescentRecurve`、`CrystalStrata`），输出每变体三角面数、清隙范围、`ao_min` 与 `hole_intrusion_verts == 0` 审计清单。
3. **阶段 3 · UE 5.8 无头 FBX 导入与 3 槽 SM6 材质**：禁用 `Interchange.FeatureFlags.Import.FBX 0` 走经典 `FbxFactory`，按 `VertexColorImportOption.REPLACE` 导入 `Nanite=False` / `NoCollision` / `3 LODs` 网格并生成 3 套共享 SM6 `VertexColor` 材质。
4. **阶段 4 · 模块化挂接、联机防护与编译审计**：在 `*-modules.json` 启用符文槽 `mesh_by_blade` 挂接（通用 POM 符文设 `"hidden": true`），C++ 兼容子网格材质识别与 3P 星屑延后刷新；仅按需编译 `FPSGAMEEditor Win64 Development`，跑通无头 Audit Commandlet（`failures == 0`）并更新 [Docs/Production/README.md](../../../Docs/Production/README.md)（标明 `runtime_tested=false`）。

---

## 4. 子章节目录与参考实现索引

- **子章节一（Blender CAD 放样、CNC 硬边与 BVH AO 烘焙）**：[cad-geometry-and-ao-baking.md](references/cad-geometry-and-ao-baking.md)
- **子章节二（UE 5.8 导入、SM6 材质、模块挂接与联机审计）**：[ue5-import-shader-and-wiring.md](references/ue5-import-shader-and-wiring.md)
- **子章节三（混合 V4 CAD×v3.2 POM、多孔对称闭环与双趟 D3D12/联机防雷）**：[hybrid-v4-streamline-pom-and-mp-guard.md](references/hybrid-v4-streamline-pom-and-mp-guard.md)
- **V5 传说批产参考脚本**：`Tools/Weapons/CrystalDaggerAstralEclipse_20261208/build_astral_relief_v5_all6.py`
- **V5 无头导入参考脚本**：`Tools/Weapons/CrystalDaggerAstralEclipse_20261208/import_astral_relief_v5_ue5.py`
- **混合 V4 批产与导入脚本**：`Tools/Weapons/CrystalDaggerUniversalRelief_20261209/{streamline_frame.py,build_v4_hybrid_all18.py,import_universal_relief_ue5.py}`
- **无头审计 Commandlet 参考**：`Source/FPSGAME/Weapons/Kukri/AstralEclipseAuditCommandlet.cpp`
