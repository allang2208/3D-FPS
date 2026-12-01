# 捏脸、Groom 与 NPC 换头代码地图与校准索引

## 1. 核心 C++ 模块

| 模块 | 文件 | 职责 |
|---|---|---|
| 数据结构与目录声明 | `Source/FPSGAME/Characters/FPSFaceCustomizationTypes.h` | `FFPSFaceCustomization`（40 滑条、发型/胡须/眉毛/发色/瞳色/肤色、男女双槽位）及 `FPSFaceCatalog` 声明（仅声明，不内联大表） |
| 资产路径、预设表与运行应用 | `Source/FPSGAME/Characters/FPSFaceCustomizationApply.{h,cpp}` | 16 男 + 16 女预设表、`M_hair_v4` 发色曲线、男女分立瞳色 LUT（含 `FemaleEyeColors[8]`）、Groom 挂载/解绑、肤色材质参数写入 |
| 3D 实时捏脸工作台 UI | `Source/FPSGAME/UI/ColdSteelFaceCustomizerWidget.{h,cpp}` | V3 极简冷钢 3D 工作室、男女双性切换、16 套肖像卡片、`SColdSteelCenterSlider`、单通道 Lit `FColdSteelPreviewScene` |
| 玩家身体与服装肤色联动 | `Source/FPSGAME/Characters/FPSModularOutfitComponent.{h,cpp}`、`FPSPlayerBodyAppearance.cpp`、`FPSPlayerFirstPersonBody.cpp`、`FPSPlayerBodyEquipment.cpp` | `SetFaceSkinTone` 全身 3P/1P/模块化服装肤色同步、头盔自动隐藏胡须与发束 |
| 存档、联机复制与入口 | `Source/FPSGAME/Multiplayer/ColdSteelPlayerState.{h,cpp}`、`ColdSteelPlayerProfileSync.cpp`、`UI/ColdSteelProfileRuntime.cpp`、`UI/DevelopmentTuningPanel.cpp`、`FPSGAMEPlayerController.{h,cpp}` | 男女双槽位持久化、`OnRep` 同步、开发面板直达入口与存档读取门禁 |
| NPC 工人换头组件 | `Source/FPSGAME/WorldGeneration/FPSWorkerHeadAppearance.{h,cpp}`、`LumberMillWorkerActor.{h,cpp}`、`QuarryWorkerActor.{h,cpp}` | 3 采石场 + 3 伐木场工人换头、`pelvis` 对齐、Slot 5 `NeckSeam` 遮罩、`MFC_WorkerCollarTuck = 1.0`、专服跳过与光追 BLAS 剔除 |

## 2. 正式 UE 资产与配置入口

- 男性资产包：`/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129`（物理路径 `F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129`）
  - 可定制头模：`SKM_Jason_head_Customizable`（40 `MFC_*` + `MFC_WorkerCollarTuck`）、20 组 Groom/Binding、16 张肖像 `UI/T_MFC_Preset_01..16`
- 女性资产包：`/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130`（物理路径 `F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130`）
  - 可定制头模：`SKM_Kaitlin_head_Customizable`（40 `MFC_*`）、21 组 Groom/Binding、16 张肖像 `UI/T_FFC_Preset_01..16`
- 打包白名单：`Config/DefaultGame.ini` -> `DirectoriesToAlwaysCook` 同时包含以上两目录。
- 玩家配置：`Content/ColdSteelData/player_body.json` -> `heads.jason` 与 `body_variants.kaitlin.heads.kaitlin`（按 `Tools/PlayerBody/config_transaction.py` 事务规则修改）。

## 3. 可复用离线制作与验收工具

- 男性与工人换头：`Tools/MaleFaceCustomizer/`
  - `setup_author_host.py`、`extract_presets.py`、`compute_morphs.py`、`build_face_assets.py`、`publish_face_assets.py`
  - `bake_worker_collar_tuck.py`、`verify_worker_neck_seams_d3d12.py`、`compose_worker_seam_sheets.py`
  - `render_qa_live.py`、`render_10_new_presets.py`、`compose_10_new_presets.py`、`import_preset_portraits.py`
- 女性：`Tools/FemaleFaceCustomizer/`
  - `setup_author_host.py`、`extract_presets.py`、`extract_presets_lod1.py`、`compute_morphs.py`、`build_face_assets.py`、`patch_head_and_updobuns.py`、`publish_face_assets.py`
  - `render_qa_author.py`、`compose_qa_sheets.py`、`render_all_16_presets.py`、`compose_all_16_presets.py`、`export_all_16_portraits.py`、`import_preset_portraits.py`

## 4. 关键标定数值速查

- **`M_hair_v4` 发色 Melanin 档位**（`hairDye.A = 0`）：黑 `0.99` / 深棕 `0.82` / 栗棕 `0.68` / 亚麻金 `0.48` / 红棕 `0.60` / 银白 `0.32`（冷银眉须 `Desat = 0.85`）。
- **女性 Kaitlin 预设审美基线**：`EyeSpacing = -44..-48`、`EyeTilt = -16..-38`、`MouthWidth = -32..-44`、`LipThickness = -30..-44`。
- **Groom 绑定必设项**：`enable_global_interpolation = False`、`enable_simulation = False`、`SkinCacheUsage = Enabled`、`bUseAttachParentBound = true`。
