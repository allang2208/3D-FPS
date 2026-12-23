# QJB-201（`ue_lmg201`）Wave 1 · 5 款 4K 通用枪口 + V7 双侧 5 槽 CNC 皮轨 + Direct R3 战术挂件一体夹具（2026-12-22）

## 交付范围
1. **5 款 4K PBR 通用枪口（0 额外显存，复用 `/Game/Weapons/{MuzzleBrakes,Suppressors}_20261220` 4K 材质，显式 3-LOD Non-Nanite）**：
   - `SM_M73B_LMG201`（`brake`）、`SM_KRS42_LMG201`（`titanium_brake`）、`SM_NT4S_LMG201`（`true`/`suppressor`）、`SM_KESTREL9K_LMG201`（`tactical_suppressor`）与新增传说级 **`SM_VEX30M_LMG201`**（`vex_30m_heavy`，含处决强弹暴击加成）。
   - `LMG201WeaponAssets::MuzzleMount` Z 轴修正为 `0.04650` m（严格对齐 V7 6 槽重枪管中心 `+46.50 mm`），全 5 款枪口轴心误差 `0.000 mm`、后端与枪管肩部 `682.0 mm` 零缝贴合。
2. **V7 前护木 Contact R1 双侧 5 槽（6 齿）CNC MIL-STD-1913 皮轨**：
   - 无布尔纯解析建模落于 `HG_ForwardNoseShroud` 两侧（`Y ∈ [-449.30, -391.70] mm`，中心 `Y = -420.50 mm, Z = +36.50 mm`，轨冠 `X = CX ± 28.00 mm = +28.80 / -27.20 mm`，5 槽宽 `5.23 mm × 深 3.00 mm`，每侧 2 颗沉头 M4 Torx 螺钉隐藏于槽底之下），完全避让全部 30 个上散热孔、双脚架与全 5 款前握把。
   - 重烘 Set 4 `BarrelHandguard` 4K 贴图（UV `85.25% / 6.21 px/mm`）并原位更新 17 槽 4-LOD `SK_LMG201_Cover10`（`289,755 tris`）与官方图标 `Content/ColdSteelData/Icons/ue_lmg201.png`。
3. **Direct R3 一体化 CNC U 型夹具战术挂件（保留双战术槽 `tactical` + `tactical_secondary`）**：
   - GeometryScript 剥离旧座拼接新锻 U 型 3 键 Torx 夹具，生成 4-LOD `SM_Direct_LMG201_0_1_RL` 与 `SM_Direct_LMG201_0_1_BL`（保留原生 `Emitter`/`AimGuide` 插槽），手电 0 显存复用 `SM_FL01_Direct_Std`。
   - BVHTree 二分求解接触间隙 `dx = 0.00033–0.00036 mm`（Slot 1 & Slot 2 均为 `0` 穿插，`touches_within_1um=True`），全 30 组战术挂件 × 5 款升级前握把 `0` 穿插（最小净距 `10.02 mm`）。
   - 接入 `MuzzleBrakeAssets.h`、`SuppressorAssets.h`、`LMG201WeaponAssets.h`、`M4MuzzleVisual.cpp`、`RailLockAssets.h`、`RailLockOffsets.inl`、`TacticalDeviceComponent.cpp`（纯 180° 刚体滚转，彻底取代旧 `OppositeTacticalMount`）、`FPSPlayerBodyEquipment.cpp`（双侧同款手电/激光 3P 专服同步键确定性）与 `Content/ColdSteelData/gunsmith.json`。

## 重建与恢复入口
- 制作与导入脚本：`fit_lmg201_muzzles.py` → `../LMG201Upgrade_V3_20261221/{build_hero_handguard_barrel,run_sets3to8_uv_bake,assemble_lmg201_v3_master}.py` → `build_lmg201_direct_r3_tacticals.py` → `import_lmg201_wave1_ue.py` → `verify_lmg201_wave1_ue.py` → `ColdSteelWeaponIconCatalog` (`wave1_d3d12_batch.txt`) → `compose_wave1_d3d12_qa.py`。
- 改前 SHA-256 原包备份：`F:/FPSGAMEData/ArtProduction/LMG201TacticalAndMuzzles_20261222/Backup_BeforeWave1/`。
- F 盘制作源：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201TacticalAndMuzzles_20261222/`。
- 实机 D3D12 验收总板：`F:/FPSGAMEData/ArtReviews/Weapons/LMG201TacticalAndMuzzles_20261222/QA_Wave1_UE5_D3D12_Muzzles_Rails_DirectR3.png`。
