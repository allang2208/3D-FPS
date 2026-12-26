# M24 先进枪机系统升级优化（ESR-24M · `ue_m24 / body / m24_advanced_action`）

## 目录与双盘资产落盘清单（严格遵循 `WORKFLOW.md §4.1`）

### 1. D 盘可复用生产与验收脚本（`D:\FPS3D\FPSGAME\Tools\Weapons\M24AdvancedAction_20261224\`）
- **概念设计 R3（用户签字定案）**：`m24_aas_common.py`、`m24_aas_assemblies.py`、`m24_aas_decals.py`、`render_m24_aas_r3.py`、`plates_m24_aas_r3.py`
- **正式高低模 CAD**：`build_esr24m_hilo.py`（高模 `105,960` tris + 游戏 LOD0 低模 `32,964` tris，精雕 6 组 T 型燕尾衔接键、耳轴防转键、28/14 站 G2 凹弧下巴过渡、24/12 站上圆弧耳轴导流罩、48/28 段贝塞尔冬用护弓与 14 齿钢制阻挡楔）
- **4K UV 排布 & 20 张 Embree 4 PBR 烘焙**：`bake_esr24m_pbr.py`（正交 MaxRects UV：`Receiver 79.33% / 6.12 px/mm`，`Forend 72.24% / 5.18 px/mm`；20 采样互遮挡 Embree 4 高转低烘焙 + 世界空间 4K 激光铭文直写，零贴花片）
- **双变体 + 双独立托 4-LOD FBX 导出 & Cycles 质检**：`export_esr24m_fbx.py`
- **铆钉金属改枪图标合成**：`compose_esr24m_icons.py`
- **UE 5.8 无头导入、独立冷启回读与 D3D12 真引擎 6 格实拍**：`import_esr24m_ue5.py`、`audit_esr24m_ue5.py`、`qa_esr24m_d3d12.py`、`compose_esr24m_d3d12_qa.py`

### 2. F 盘生产母本、20 张 4K PBR、16 份 FBX 与改前完整备份（`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\`）
- `Backup_BeforeUpgrade/` — 升级前 4 份 UE 静态网格 `.uasset` 与 2 份改枪图标 `.png` 完整不可变备份
- `Concept_R3/` — 定案概念 `.blend` 与边界清单
- `Model_R1/M24_ESR24M_Production_Master.blend` — 高/低模双套可编辑 CAD 源工程（8 大分件 Collection）
- `Model_R1/M24_ESR24M_BakedGameMaster.blend` — 绑定烘焙后 4K PBR 纹理的 4-LOD 游戏主工程
- `Model_R1/Textures/{Receiver,Forend}/` — 共 **20 张 4K 档案级 PBR 贴图**（每套 10 张：`BaseColor`、`NormalDX`、`NormalGL`、`Roughness`、`Metallic`、`AO`、`Height16`、`Curvature`、`MaterialID`、`ORM`）
- `Model_R1/FBX/` — 16 份 4-LOD FBX（`SM_M24_m24_advanced_action`、`SM_M24_AdvancedFront_ForIndependentGrip`、`SM_M24_ReceiverStock_Advanced`、`SM_M24_CarbonSpine_Advanced` 各 `LOD0..LOD3`）
- `Model_R1/ue5_import_receipt.json` & `Model_R1/ue_coldstart_audit.json` — UE 5.8 导入回执与独立冷启持久回读报告（`all_passed=true`）

### 3. F 盘审片与验收图板（`F:\FPSGAMEData\ArtReviews\Weapons\M24AdvancedAction_20261224\`）
- `Concept_R3/ESR24M_R3_01..04_*.png` — 用户批复的 4 张 3200px 概念设计评审图
- `Model_R1/UV_01_ESR24M_Receiver_4K.png`、`Model_R1/UV_02_ESR24M_Forend_4K.png` — 2K 高利用率 UV 展开检视图
- `Model_R1/ESR24M_ModelR1_Baked4KPBR_QA.png` — Blender Cycles 4K 烘焙 PBR 实装质检板
- `Model_R1/Icon_ESR24M_RivetedMedallion.png` — 1254×1254 铆钉金属改枪图标成片
- `Model_R1/ESR24M_UE58_D3D12_QA.png` — UE 5.8 D3D12 SM6 真引擎 6 格实拍终验板（干态 / `WeaponWetness=1.0` 雨态 / 4K 铭文与弧面微距 / 原厂托·骨架托·碳脊托三托零重叠合装）

### 4. UE 5.8 正式资产路径（`/Game/...`）与配置
- **新建隔离 PBR 包**（已登记 `Config/DefaultGame.ini` AlwaysCook）：`/Game/Weapons/M24/AdvancedAction20261224/`
  - 纹理（6×4K `TC_BC7` / `TC_NORMALMAP`，`never_stream=False`）：`Textures/T_ESR24M_{Receiver,Forend}_{BaseColor_4K,ORM_4K,NormalDX_4K}`
  - 材质（2×SM6 不透明自湿，暴露原生 `WeaponWetness` 标量，`ps=211 / vs=153`，`used_with_static_lighting=True`）：`Materials/M_ESR24M_{Receiver,Forend}`
- **4 套 Non-Nanite 4-LOD 零碰撞 `StaticMesh`**（显式屏占比 `[1.0, 0.30, 0.12, 0.04]`，`MikkTSpace + HighPrecisionTangents + FullPrecisionUVs + recompute_normals=False`）：
  | 资产包名 | LOD0 | LOD1 | LOD2 | LOD3 | 材质槽 | 边界 (cm) |
  | --- | ---: | ---: | ---: | ---: | --- | --- |
  | `/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action` | 32,910 | 12,526 | 4,944 | 1,976 | `M_ESR24M_Receiver`, `M_ESR24M_Forend` | `[-2.855,-61.4,1.897]..[3.6,-2.0,14.483]` |
  | `/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_AdvancedFront_ForIndependentGrip` | 31,050 | 11,818 | 4,664 | 1,866 | `M_ESR24M_Receiver`, `M_ESR24M_Forend` | `[-2.855,-61.4,1.897]..[3.6,-5.72,14.483]` |
  | `/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced` | 219,799 | 89,587 | 35,292 | 11,658 | 原双槽保留 | `[-3.029,-13.883,-1.082]..[3.048,36.16,15.951]` |
  | `/Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Advanced` | 217,446 | 92,032 | 36,800 | 12,321 | 原双槽保留 | `[-2.576,-13.883,-1.296]..[2.577,35.997,11.436]` |
- **铆钉改枪图标（UFS PNG）**：
  - `Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/body_m24_advanced_action.png`
  - `Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m24_body_m24_advanced_action.png`
- **文案与数值门禁**：`Content/ColdSteelData/gunsmith.json` 仅更新 `m24_advanced_action.description` 外观文案，`stats`/`effects`/`special_effects` 零改动；`python FPSGAME/Tools/UI/validate_modification_copy_standard.py` 零违规通过。

## 一键回滚方案
如需恢复升级前资产，从 `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Backup_BeforeUpgrade\` 将 4 份 `.uasset` 与 2 份 `.png` 拷回各自原路径，并移除 `Config/DefaultGame.ini` 中的 `/Game/Weapons/M24/AdvancedAction20261224` 行及对应目录即可完整回退。
