# 武器配件 · 霰弹枪四款专属枪口改造件升级（CK-12F / BC-12V / SV-12X / DB-12W）· Concept R1

2026-12-26。沿用 `M7-3B / KRS-42 / NT4-S / KESTREL-9K / VEX-30M / BPG-18M` 家族硬表面 5 轴 CNC 工艺、线性光 Special 级材质分区与 FPSGAME 切角工业字库，完成全部 4 款霰弹枪专属枪口特殊改造件的精细概念设计图与可编辑 CAD 源。**本批次仅为 Concept R1 概念出图与审验，尚未构建游戏低模，未改动任何 `.uasset` 或 C++ 代码。**

## 概念源与 4 套审验图入口（WORKFLOW.md §4.1）

- **可编辑 CAD 概念源（F 盘）**：[ShotgunMuzzles_concept.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ShotgunMuzzles_20261226/Concept_R1/ShotgunMuzzles_concept.blend) · [实测包围盒元数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ShotgunMuzzles_20261226/Concept_R1/concept_r1_meta.json)
  - `01_CK12F_Choke`：`CK-12F` 精密收束器（`shotgun_choke`）
  - `02_BC12V_Birdcage`：`BC-12V` 破门鸟笼消焰器（`shotgun_birdcage_flash_hider`）
  - `03_SV12X_Suppressor`：`SV-12X` 模块化霰弹消音器（`shotgun_suppressor`）
  - `03B_SV12X_LP_TubeFit`：`SV-12X-LP` 横置低剖面避让版（`M4 Super90` 装备扩容管式弹仓时自动切换）
  - `04_DB12W_Duckbill`：`DB-12W` 五轴 CNC 鸭舌收束器（`shotgun_duckbill`）
  - `99_Legacy_UE_Reference`：直接经 UE 5.8 无头导出的 4 份现役旧版网格同源对照
- **4 套 3200×2240（@2× DPR）审验设计板（F 盘）**：[Concept_R1/](F:/FPSGAMEData/ArtReviews/Weapons/ShotgunMuzzles_20261226/Concept_R1/)
  - [01 四款主视觉、平衡数值与 PBR 材质总览](F:/FPSGAMEData/ArtReviews/Weapons/ShotgunMuzzles_20261226/Concept_R1/SG_MZ_01_Hero_Quartet.png)
  - [02 正交工程三视图与 Super90 扩容弹仓净空契约](F:/FPSGAMEData/ArtReviews/Weapons/ShotgunMuzzles_20261226/Concept_R1/SG_MZ_02_Orthographic.png)
  - [03 现役 UE 旧版 vs 升级方案 1:1 实寸对比](F:/FPSGAMEData/ArtReviews/Weapons/ShotgunMuzzles_20261226/Concept_R1/SG_MZ_03_Legacy_Comparison.png)
  - [04 核心硬表面 CNC 工艺与切角工业字微距特写](F:/FPSGAMEData/ArtReviews/Weapons/ShotgunMuzzles_20261226/Concept_R1/SG_MZ_04_Macro_Details.png)

## 覆盖范围与接驳契约（`gunsmith.json` + `M4MuzzleVisual.cpp`）

- 覆盖武器：`M4 Super90`（含原厂与 `super90_extended_tube` 扩容弹仓）与 `Saiga 12K`（均属 `ammo_12g` 12 号霰弹，`特殊改造` 档位：解锁 1000 魂 / 更换 200 魂）。
- 后端接驳：统一对齐 12G 枪管外径 `Ø 26.2 mm`（`R = 13.1 mm`）、后重叠 `-0.2 cm`；前端均内建 `Muzzle` / `AimGuide` 双挂点。
- `Super90_ExtendedTube` 净空校验：实测扩容管顶缘位于枪管轴线下 `Z = -13.98 mm` 且向前探出 `164.6 mm`。`CK-12F`、`BC-12V`（6 点钟封闭防尘平底）、`DB-12W` 与 `SV-12X-LP` 底面统一收束至 `Z = -13.60 mm`（`+0.38 mm` 绝对零穿模余量）。

## 重建顺序

1. UE 5.8 只读审计旧模：`audit_legacy_shotgun_muzzles.py`
2. Blender 5.1 建 CAD 源并棚拍：`concept.py`
3. Python + Playwright 拼合 4 套 2× DPI 审验板：`plates.py`
