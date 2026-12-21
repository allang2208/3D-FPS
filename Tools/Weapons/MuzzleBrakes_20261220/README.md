# 武器配件 · 枪口制退器（M7-3B）& 竞赛制退器（KRS-42）外观升级 · Concept R1

2026-12-20。沿用家族硬表面 CNC 工艺与切角工业字库，采用独立差异化军标/工坊型号，完成标准枪口制退器（`brake` → **`M7-3B`**）与竞赛钛合金制退器（`titanium_brake` → **`KRS-42`**）的精细概念设计图。**本批次仅为 Concept R1 概念出图与可编辑 CAD 源，尚未建游戏低模，未改动任何 `.uasset` 或 C++ 代码。**

## 概念源与 4 套审验图入口

- **可编辑概念源（F 盘）**：[MuzzleBrakes_concept.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/MuzzleBrakes_20261220/Concept_R1/MuzzleBrakes_concept.blend)
  - `01 M7-3B | Tactical 3-Chamber Muzzle Brake`（`78.0 × 32.56 × 30.62 mm`，对标现役 `78.0 × Ø32.4 mm`）
  - `02 KRS-42 | Competition Titanium Brake`（`74.5 × 36.84 × 32.00 mm`，对标现役 `74.5 × Ø36.4 mm`）
  - `03–04`：现役旧版对照模型（同原点同尺度重合叠放）
- **4 套精致设计审验板（F 盘）**：[Concept_R1/](F:/FPSGAMEData/ArtReviews/Weapons/MuzzleBrakes_20261220/Concept_R1/)
  - [01 双款主视觉与材质方案](F:/FPSGAMEData/ArtReviews/Weapons/MuzzleBrakes_20261220/Concept_R1/MB_CB_01_Hero_Duo.png)
  - [02 正交工程三视图与外包络核验](F:/FPSGAMEData/ArtReviews/Weapons/MuzzleBrakes_20261220/Concept_R1/MB_CB_02_Orthographic.png)
  - [03 现役旧版 vs 升级方案 1:1 同机位对照](F:/FPSGAMEData/ArtReviews/Weapons/MuzzleBrakes_20261220/Concept_R1/MB_CB_03_Legacy_Comparison.png)
  - [04 核心工业结构微距特写](F:/FPSGAMEData/ArtReviews/Weapons/MuzzleBrakes_20261220/Concept_R1/MB_CB_04_Macro_Details.png)

## 覆盖范围与接驳契约（`gunsmith.json` + `M4MuzzleVisual.cpp`）

- **`M7-3B`（`brake` · 枪口制退器 · 14 支武器）**：11 支长枪（`M4A1`、`AKM`、`QBZ-191`、`M16A2`、`A762`、`SVD`、`M249`、`PKM`、`LMG-201`、`HK416`、`SVCh`）+ 3 支紧凑手枪（`M1911`、`PitViper 2011`、`G18`）。严格锁死 `X ∈ [-68.0, +10.0] mm`（枪口延伸 `6.80 cm`）。
- **`KRS-42`（`titanium_brake` · 竞赛制退器 · 10 支长枪）**：`M4A1`、`AKM`、`QBZ-191`、`M16A2`、`A762`、`SVD`、`M249`、`PKM`、`LMG-201`、`SVCh`。严格锁死 `X ∈ [-72.5, +2.0] mm`（枪口延伸 `7.25 cm`）。

## 重建顺序

1. Blender 5.1：`concept.py`（构建 `M7-3B`、`KRS-42`、导入旧版对照、保存 `MuzzleBrakes_concept.blend` 并渲染 14 帧棚拍源图）
2. Python + Playwright：`plates.py`（拼合 4 套 2× DPI 审验板至 `F:/FPSGAMEData/ArtReviews/Weapons/MuzzleBrakes_20261220/Concept_R1/`）
