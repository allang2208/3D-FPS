# 全景薄框红点瞄具 RD-01 · 成品 4K PBR 模型与全 21 枪导轨适配（Model R2）

[S12K 全景红点与镜座游戏接入 Game R3](../S12K_Game_R3/README.md) · 本批仅涉及 S12K，原镜体与镜座可回退。

2026-12-20。严格按审定概念 [Concept R1（切角工业字）](../README.md) 完成 Blender 高低模生产、四材质槽多套 4K UV 极密排布、全套 24 张 4K PBR 贴图烘焙、3 档 LOD、全 21 支支持武器（20 套现役 UE 资产配置）导轨与专属转接座适配及 60 份 FBX 导出。**本批仅完成 Blender 母版、4K 贴图、全枪适配与 FBX 生产，尚未导入 UE 或改动任何游戏 `.uasset` 与 C++ 代码。**

## 成品源与审验入口

- **PBR 分件母版（F 盘）**：[RD01_Master.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2/RD01_Master.blend)
  - `01 RD-01 | PBR 4K Parts`（默认显示，毫米单位可编辑分件，保留完整四挂点 `SOCKET_SightRear`、`SOCKET_SightFront`、`SOCKET_SightUp`、`SOCKET_AimCenter`）
  - `02 RD-01 | Picatinny LOD0-2`：MIL-STD-1913 皮轨锁爪版（`21,706 / 9,766 / 5,208` 三角面）
  - `03 RD-01 | LowPlate LOD0-2`：平底无缝版（`Z ≥ 0.0 mm`，`21,294 / 9,582 / 5,110` 三角面，供 6 支专属转接座武器零穿模共用同一套 4K 贴图）
  - 独立高模源：[RD01_High.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2/RD01_High.blend)（`124,962` 三角面）
- **全 21 枪装配库与 60 份 FBX**：[RD01_Fitted.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2/RD01_Fitted.blend) · [FBX/](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2/FBX/) · [RD01_manifest.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2/RD01_manifest.json)
- **全套 24 张 4K PBR 贴图**：[Textures/](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2/Textures/)（通过相对路径 `//Textures/` 绑定）
- **4K 成品实渲、21 枪导轨适配与多套 UV 审验图**：[Model_R2_4K/](F:/FPSGAMEData/ArtReviews/Weapons/PanoramicRedDot_20261220/Model_R2_4K/)
  - [六视角 4K PBR 成品总览](F:/FPSGAMEData/ArtReviews/Weapons/PanoramicRedDot_20261220/Model_R2_4K/RD01_R2_00_Finished_Overview.png)
  - [全 21 枪导轨与专属转接座 3×3 适配总览](F:/FPSGAMEData/ArtReviews/Weapons/PanoramicRedDot_20261220/Model_R2_4K/RD01_R2_06_RailFit_Lineup.png)
  - [多套 UV 排布与 24 张 4K PBR 贴图验收板](F:/FPSGAMEData/ArtReviews/Weapons/PanoramicRedDot_20261220/Model_R2_4K/RD01_R2_07_UV_PBR_Atlas.png)
  - 单张大图：`RD01_R2_01_Front.png` ~ `RD01_R2_05_ADS.png`

## 多套 4K UV 与全流程 PBR 通道规格

| 材质槽 | 材质名 | 4K UV 有效填充率 | 基准像素密度 | 涵盖部位 | 全套 4K 贴图通道 |
|---|---|---:|---:|---|---|
| **Slot 0** | `M_RD01_Housing_4K` | **73.76%**（`4096×3856`，顶部另留 240 px 专属转接座带） | `18.96 px/mm`（`RD-01` 铭牌 `38.8 px/mm`） | 钛灰防撞双层薄框外护弓、CNC 7075 下机匣、防误触 `+ / -` 橡胶亮度键、`/// RD-01 · 1X 2 MOA · R020 + QR` 切角工业字铭牌、36 齿滚花 `CR2032 +` 电池盖、可拆式 MIL-STD-1913 皮轨锁爪与双 T20 横栓 | `BaseColor` (sRGB)、`NormalGL` (+Y)、`NormalDX` (-Y UE5)、`ORM` (R=AO/G=R/B=M)、`AO` (20 spp Embree)、`Roughness`、`Metallic`、`Height16` (16-bit)、`MaterialID`、`ShellMask`（共 10 张） |
| **Slot 1** | `M_RD01_Optics_4K` | **65.53%**（`4096×4096`，103 块规整嵌套岛） | `51.00 px/mm`（PV 太阳能 `~92 px/mm`、黄铜旋钮 `~85 px/mm`） | 斜置准直发射筒、防眩光百叶槽、绯红装饰环、红宝石 LED 芯片、后置微光太阳能电池条与银栅线、后照门双氚管瞄点、`UP / R` 黄铜机械调校旋钮 | `BaseColor` (sRGB)、`NormalGL` (+Y)、`NormalDX` (-Y)、`ORM`、`AO`、`Roughness`、`Metallic`、`Emissive` (sRGB 归一至强度 10)、`Height16`、`MaterialID`（共 10 张） |
| **Slot 2** | `M_RD01_Lens_AR` | **77.01%**（`4096×4096`，零拉伸曲面正投影） | `82.59 px/mm` | 翡翠青双色镀膜 AR 曲率全景反射镜 + 平光准直器蓝宝石窗口 | 独立物理透明 AR 玻璃材质 + `Roughness`、`ORM`、`NormalGL`、`NormalDX`（共 4 张） |
| **Slot 3** | `M_RD01_Reticle` | 居中单位圆盘 UV（`R = 2.40 mm`） | 程序化无限锐度 | 双层高饱和激光红宝石瞄点（`0.50 mm` 锐利红核 + 深绯红光学晕光，严格锁死 `(+2.125, 0, +3.25) cm` 弹道光轴并距镜片净空 `≥0.16 mm`，`LOD1/2` 锁定顶点永不塌陷） | 程序化双层高亮发射圆点材质（保留 `M_Panoramic_Reticle` 独立槽位，适配 UE5 Unlit 发光与透明叠光） |

## 几何性能与全 21 枪导轨/转接座适配明细

- **单套贴图双底盘设计**：将双 T20 夹紧横栓整体抬升至 `Z_center = 2.65 mm`，确保整个上夹板、`•020/R•` 与 `///` 刻字完全位于 `Z ≥ 0.0 mm` 之上；仅可拆式皮轨下爪与止退块位于 `Z = -3.80..0.00 mm`。因此 `Picatinny` 与 `LowPlate` 两种底盘 100% 共享同一套 4K UV 与 24 张 PBR 贴图，零贴图浪费且手枪滑套零穿模。
- **全 21 支武器（20 套现役 UE 配置 / 60 份 3-LOD FBX）分组**：
  1. **13 支标准 `1.000×` 皮轨长枪（`Picatinny`）**：`M4A1` + `SVCh`（`M4_SVCh`）、`AKM`、`QBZ-191`、`A762`、`SVD`、`PKM`、`LMG-201`、`M249`、`M24`、`Saiga-12K`、`Super90`、`M870`（`LOD0 21,706 / LOD1 9,766 / LOD2 5,208`，Socket 与红点着弹点误差均为 `0.0000 mm`）。
  2. **HK416 偏角直装（`Picatinny 1.000×`）**：精确烘焙刚体 Kabsch 变换（`+90°` 偏航 × `-5°` 滚转，`det = +1.0`），完整导出含 `-5°` 滚转 `SightUp` 的全部 4 挂点，与旧版误差仅 **`0.0003 mm`**，红点中心与着弹点误差 **`0.0002 mm`**。
  3. **2 支专属长枪镜座（`LowPlate 1.000×` + 保留原厂精确座体）**：
     - `M16A2`：无缝锁合提把导轨（`LOD0 29,848` tris，误差 `0.0000 mm`）。
     - `ASH-12`：无缝锁合 `ASH_OpticShoe`（`LOD0 22,338` tris，误差 `0.0000 mm`）。
  4. **4 支紧凑手枪（`LowPlate 0.620×` + 保留原厂雕塑滑套/弧肋座）**：
     - `M1911`（`LOD0 26,134`）、`G18`（`LOD0 24,390`）、`PitViper 2011`（精确沉降 `Z = -3.445 mm`，`LOD0 31,096`，误差 `0.0000 mm`）、`DanWesson 715`（弧形枪肋座，`LOD0 22,910`）。全系导出 4 挂点，确保单手、双持左单手开镜（`PistolDualEquipment.cpp`）红点与着弹点误差均为 `0.0000 mm`。
  5. **RSH-12 重型左轮（`Picatinny 0.780×`，沉降 `Z = -3.50 mm`）**：精准贴合 `SM_RSH12_Rail_panoramic_red_dot`（`LOD0 21,706`，`SightRear / SightFront / SightUp / AimCenter` 与红点着弹点误差均为 `0.0000 mm`）。

## 重建顺序

工作目录 `Work/PanoramicRedDot_20261220/Model_R2/`，Python 脚本需挂载缓存库 `PYTHONPATH=F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py`：

1. UE 5.8 Python + Blender 5.1：`audit_legacy_optics.py` → `analyze_legacy_slots.py`（全 21 枪现役瞄具只读导出、挂点与座体测绘）
2. Blender 5.1：`rd_high_low.py`（高模 `RD01_High.blend` + 丝滑低模 `low.npz`）
3. Python：`rd_uv.py`（四槽极密多套 4K UV + 排布验收图）
4. Blender 5.1：`rd_tangents.py`（MikkTSpace 切线基）
5. Python：`rd_bake.py`（Embree + Numba 烘焙 24 张 4K PBR 贴图）
6. Blender 5.1：`rd_master.py`（`RD01_Master.blend` + `Picatinny / LowPlate` 双构型 3-LOD）
7. Blender 5.1：`rd_fitted.py`（`RD01_Fitted.blend` + 全 21 枪 60 份 FBX + `RD01_manifest.json`）
8. Blender 5.1 + Python：`rd_render_qa.py` → `rd_compose_qa.py`（5 视角 4K PBR 成品实渲、21 枪 3×3 适配总览与多套 UV 验收板）
