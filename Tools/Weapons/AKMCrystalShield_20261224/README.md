# AKM 魔晶护盾系统 R7 升级优化（AEGIS-74MC · `ue_akm / body / black_falcon_chassis`）

## 目录与双盘资产落盘清单（严格遵循 `WORKFLOW.md §4.1`）

### 1. D 盘可复用生产与验收脚本（`D:\FPS3D\FPSGAME\Tools\Weapons\AKMCrystalShield_20261224\`）
- **概念设计 R1–R4（用户签字定案 Concept R4）**：`akm_aegis_common.py`、`akm_aegis_receiver_r4.py`、`render_akm_aegis_r4.py`、`plates_akm_aegis_r4.py`（及历史迭代脚本 R1–R3）
- **正式高低模 CAD**：`build_akm_aegis_hilo.py`
  - **100% 原样保留旧 R6 弧形前半段护木**（`Y ≥ 199.34 mm`，96 件弧形金属件 + 24 块前置多切面魔晶 + 4 条导轨 `0.000 mm` 基准零偏移）
  - **ESR-24M 级 CNC 重构后半段机匣**（`Y ≤ 247 mm`）：30° 后掠闭合防尘盖鼻端 + 暖钨钢铰链轭/不锈钢销轴 + 上侧机瞄闭口裙边（`Y=176..247 mm` 彻底消除截断透光，中央机瞄通道 100% 净空）、10 站 G2 双色耳轴导流罩 + 3 道 CNC 散热槽 + `T25 · 45 IN-LBS` 锁块 + 双沉头 6 瓣梅花螺钉、按实枪待机位（`A_AKM_MW19_idle`）严格三区分离的下机匣（`Y=-10..+52 mm` 护弓与弯曲扳机 / `Y=+52..+73.5 mm` AKM 弹匣释放拨片护颊 / `Y=+73..+160 mm, Z=-9.0..+25.0 mm` 四面 22° 扩口 CNC 弹匣井 + 12 道侧齿 + 6 齿前挡楔，100% 兼容 30 发 / 40 发扩容 / 75 发弹鼓）、真 0 金属度哑光 G10 18° 防滑侧片、三层阶梯 `AEGIS-74MC` 激光铭牌座、右侧 `SAFE / AUTO / SEMI` 定位板、1P 尾侧 3 格晶能表与 14 块后段导能魔晶
  - 高模 `163,438` tris → 游戏低模 `46,215` tris（导入 UE 5.8 清理极微退化面后 LOD0 **`41,526` tris**，较旧 R6 单 LOD `116,026` tris 降面 **`-64.2%`**）
- **双 4K UV 排布 & 20 张 Embree 4 PBR 烘焙 + 2K 晶脉图**：`bake_akm_aegis_pbr.py`
  - 正交 MaxRects UV：`Receiver` 利用率 **`70.75%`**（`5.15 px/mm`）、`Forend` **`49.58%`**（`5.04 px/mm`），零重叠、7 px 4K 安全边距
  - 20 采样跨组互遮挡 Embree 4 高转低烘焙 + 世界空间 4K 激光蚀刻直写（`AEGIS-74MC`、`T25 · 45 IN-LBS`、`SAFE/AUTO/SEMI`、顶轨 `T2..T44`，零贴花片）+ 项目现役武器标定双色军工 Cerakote（`Receiver sRGB_mean=65.0 / Met=0.673`，`Forend sRGB_mean=67.6 / Met=0.656`）
  - 额外生成 2K 精细多切面晶脉图 `T_AKM_Aegis_Crystal_Fracture_2K.png`（R=细解理晶脉、G=晶面深度、B=内折微闪）
- **3 槽 4-LOD FBX 导出 & Cycles 4K 烘焙质检**：`export_akm_aegis_fbx.py`
- **铆钉金属改枪图标与质检板合成**：`compose_akm_aegis_icons.py`
- **UE 5.8 无头导入、独立冷启回读与 D3D12 6 格实拍**：`import_akm_aegis_ue5.py`、`qa_akm_aegis_d3d12.py`、`compose_akm_aegis_d3d12_qa.py`

### 2. C++ 实时蓝↔绯红同步修复
- [`D:\FPS3D\FPSGAME\Source\FPSGAME\Weapons\AKMGunShieldComponent.cpp`](../../../Source/FPSGAME/Weapons/AKMGunShieldComponent.cpp#L41-L45)：将 `BlackFalconExteriorTag` 由历史失配的 `TEXT("AKMBlackFalconExterior")` 修正为与 `AKMRedRidge.cpp:19` 一致的 `TEXT("AKM.BlackFalcon")`，修复 1P/3P 运行时找不到外壳网格导致 `BF_Crystal` 无法接收 `ShieldCharge` 与 `DangerRed` 动态材质驱动的缺陷；`FPSGAMEEditor Win64 Development` 编链 `BUILD_EXIT=0 / OUR_STALE=0`。

### 3. F 盘生产母本、20 张 4K PBR、4 份 LOD FBX 与改前完整备份（`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\`）
- `Backup_BeforeUpgrade/` — 升级前现役 `SM_AKM_BlackFalcon_Exterior_R6_BeforeR7.uasset` 与原版铆钉图标 `ue_akm_receiver_black_falcon_chassis.{png,uasset}` 不可变备份
- `Concept_R4/` — 定案概念工程 `AKM_Aegis74MC_ConceptR4.blend`
- `Model_R1/AKM_Aegis74MC_Production_Master.blend` — 高/低模双套可编辑 CAD 源工程
- `Model_R1/AKM_Aegis74MC_BakedGameMaster.blend` — 绑定烘焙后 4K PBR 纹理的 4-LOD 游戏主工程
- `Model_R1/Textures/{Receiver,Forend,Crystal}/` — **20 张 4K 档案级 PBR 贴图**（每套 10 张：`BaseColor`、`NormalDX`、`NormalGL`、`Roughness`、`Metallic`、`AO`、`Height16`、`Curvature`、`MaterialID`、`ORM`）+ `T_AKM_Aegis_Crystal_Fracture_2K.png`
- `Model_R1/FBX/` — `SM_AKM_BlackFalcon_Exterior_LOD0..3.fbx`
- `Model_R1/ue5_import_receipt.json` & `Model_R1/ue_coldstart_audit.json` — 导入回执与独立冷启回读报告（`all_passed=true`）

### 4. F 盘审片与验收图板（`F:\FPSGAMEData\ArtReviews\Weapons\AKMCrystalShield_20261224\`）
- `Concept_R4/AEGIS74MC_R4_01..04.png` — 用户批复的 4 张 3200px 概念设计评审图
- `Model_R1/UV_01_AKM_Aegis_Receiver_4K.png`、`Model_R1/UV_02_AKM_Aegis_Forend_4K.png` — 2K 高利用率 UV 展开检视图
- `Model_R1/AKM_Aegis74MC_ModelR1_Baked4KPBR_QA.png` — Blender Cycles 纯烘焙 4K PBR 质检板
- `Model_R1/Icon_AKM_Aegis74MC_RivetedMedallion.png` — 1254×1254 铆钉金属改枪图标成片
- `Model_R1/AKM_Aegis74MC_UE58_D3D12_QA.png` — UE 5.8 D3D12 SM6 真引擎 6 格实拍终验板（常态皇家蓝 / `DangerRed=1.0` 全枪 38 晶块绯红同步 / `WeaponWetness=1.0` 雨态高光 / 实枪待机位微距闭合铰链与扩口弹匣井 / 75 发弹鼓 + `HX-10` + `VGR-90S_AKM_BF` 联装 / 1P 红警视角）

### 5. UE 5.8 正式资产路径（`/Game/...`）与配置
- **AlwaysCook 覆盖**：`Config/DefaultGame.ini` 已存在 `+DirectoriesToAlwaysCook=(Path="/Game/Weapons/AKMBlackFalcon")`，自动覆盖 `/R3` 与新建 `/R7`。
- **新建隔离 PBR 包**：`/Game/Weapons/AKMBlackFalcon/R7/`
  - 纹理（6×4K + 1×2K，`TC_BC7` / `TC_NORMALMAP`，`never_stream=False`）：`Textures/T_AKM_Aegis_{Receiver,Forend}_{BaseColor_4K,ORM_4K,NormalDX_4K}`、`Textures/T_AKM_Aegis_Crystal_Fracture_2K`
  - 材质（3×SM6 Opaque DefaultLit，`used_with_static_lighting=True`）：
    - `Materials/M_AKM_Aegis_Receiver`（`ps=211 / vs=153`，原生 `WeaponWetness`）
    - `Materials/M_AKM_Aegis_Forend`（`ps=211 / vs=153`，原生 `WeaponWetness`）
    - `Materials/M_AKM_Aegis_Crystal`（`ps=229 / vs=153`，原生 `ShieldCharge` / `DangerRed` / `WeaponWetness`）
- **原位升级 4-LOD Non-Nanite 零碰撞 `StaticMesh`**（显式屏占比 `[1.0, 0.32, 0.14, 0.05]`，`MikkTSpace + HighPrecisionTangents + FullPrecisionUVs + recompute_normals=False`）：
  | 资产包名 | LOD0 | LOD1 | LOD2 | LOD3 | 材质槽 | 边界 (cm) |
  | --- | ---: | ---: | ---: | ---: | --- | --- |
  | `/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior` | 41,526 | 19,362 | 7,807 | 2,723 | `M_AKM_Aegis_Receiver`, `M_AKM_Aegis_Forend`, `BF_Crystal` | `[-3.09,-10.22,-0.9]..[2.895,53.146,9.86]` |
- **铆钉改枪图标（UFS PNG + `.uasset`）**：`Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_akm_receiver_black_falcon_chassis.{png,uasset}`
- **数据文案零改动**：`Content/ColdSteelData/gunsmith.json` 中 `black_falcon_chassis` 的现有外观文案与战斗词缀完全契合 R7 规格，0 改动。

## 一键回滚方案
如需恢复升级前 R6 资产：
1. 将 `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Backup_BeforeUpgrade\SM_AKM_BlackFalcon_Exterior_R6_BeforeR7.uasset` 拷回 `D:\FPS3D\FPSGAME\Content\Weapons\AKMBlackFalcon\R3\SM_AKM_BlackFalcon_Exterior.uasset`。
2. 将同目录下的 `ue_akm_receiver_black_falcon_chassis.{png,uasset}` 拷回 `D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\`。
3. 可选清理 `D:\FPS3D\FPSGAME\Content\Weapons\AKMBlackFalcon\R7\`（`AKMGunShieldComponent.cpp:43` 的 `AKM.BlackFalcon` 标签修复同样适用于 R6，建议保留）。
