# SVCh (`ue_svch`) 原厂消焰器拆分与 8 款改装枪口无缝衔接（2026-12-23）

## 1. 功能定位与资产路径
- **正式骨骼资产**：`/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights`
  - 原有 `0..8` 材质槽顺序与材质实例 100% 保持不变（`0: MI_Manny_01`、`1: MI_Manny_02` 保持与 `modular_outfits.json` 完全一致；`18` 个 V9 裸臂矫正 MorphTarget 完整保留；`SightsR2` 857 顶点 `WPN_bolt` 预补偿完整保留）。
  - 新增槽位 `9: SVCH_FactoryMuzzle`（复用 `M_KVInhibitor_barrel`），承接原厂消焰器独立焊接几何岛（`2,681` 顶点 / `3,132` 面，`Y_bl = [75.2885, 81.6267] cm`），拆离后完整暴露原厂裸枪管端面（`Y_bl = [64.5156, 75.3589] cm`，外径 `17.22 mm`，自带闭合平端面与内膛孔，零破洞）。
- **外置制作源与备份（F 盘，遵循 WORKFLOW 4.1）**：
  - 备份与校验：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MuzzleRefit_20261223/Backup_BeforeSplit/SK_SVCH_RealFoldingSights.uasset`（`backup_sha256.json`）
  - 可编辑主工程：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MuzzleRefit_20261223/SVCH_RealFoldingSights_SplitMuzzle_Editable.blend`
  - 导出 FBX：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MuzzleRefit_20261223/SK_SVCH_RealFoldingSights_SplitMuzzle.fbx`
  - 导入与矫正回执：`ue_reimport_receipt.json` / `arm_correctives_receipt.json` / `split_receipt.json`
- **视觉验收图（F 盘）**：
  - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MuzzleRefit_20261223/SVCH_MuzzleRefit_Macro3Q_D3D12.png`
  - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MuzzleRefit_20261223/SVCH_MuzzleRefit_SeamZoom_D3D12.png`
  - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MuzzleRefit_20261223/SVCH_MuzzleRefit_1P_And_Regression_D3D12.png`

## 2. 关键坐标与 C++ 运行时接线
- `Source/FPSGAME/Weapons/SVCHWeaponAssets.h`
  - 保留 `MuzzlePoint(-0.008399854, 0.672519303, 0.061431614)` 用于裸枪原厂消焰器火光/弹道出射点。
  - 新增 `MuzzleMount(-0.008399698, 0.609842476, 0.061431048)`（对应裸枪管端面 `Y_bl = 75.359 cm`）与 `FactoryMuzzle(USkeletalMeshComponent*, bool)` 隐藏/显示槽位 `SVCH_FactoryMuzzle`。
- `Source/FPSGAME/Weapons/M4MuzzleVisual.cpp`
  - 步枪消音/制退分支（`true` NT4-S、`tactical_suppressor` KESTREL-9K、`vex_30m_heavy` VEX-30M、`brake` M7-3B、`titanium_brake` KRS-42）及多口径消音（`multi_caliber_suppressor`）统一安装到 `SVCHWeaponAssets::MuzzleMount`，装上时隐藏 `SVCH_FactoryMuzzle`，卸下恢复显示。
  - 狙击重型消音/止鸣分支（`sniper_heavy_suppressor` / `sniper_zhiming`）隐藏 `SVCH_FactoryMuzzle`，并以 `MuzzleMount - Forward * 0.004f`（`0.40 cm` 紧配套接重叠）无缝贴合裸枪管端面。
- `Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp`
  - 第三人称镜像与专用服（`-NullRHI`）同步检查 `SVCH_FactoryMuzzle`（`bDSCustomMuzzle || !Source->IsMaterialSectionShown(I, 0)`），避免联机/专用服下第三人称出现双枪口重影；改枪台 3D 预览、掉落物、背包图标均通过现有 `IsMaterialSectionShown` 自动镜像。

## 3. 脚本清单与一键回滚
- `split_svch_factory_muzzle.py`：Blender 5.1 拆分原厂消焰器、保留 857 顶点 `WPN_bolt` 预补偿与严格 10 槽顺序及面数校验。
- `regen_v9_arm_morphs.py`：使用 `BareSkinV9Rollout_20261017` 官方管线重算 18 组裸臂矫正 MorphTarget 载荷。
- `reimport_svch_split_muzzle.py`：UE 5.8 无头原位重导入、校验 10 槽与 18 组 MorphTarget。
- `qa_svch_muzzles_d3d12.py` + `compose_qa_sheets.py`：UE 5.8 D3D12 SM6 全 9 态（原厂 + 裸管口 + 8 改装枪口）微距接缝与 1P 零回归验收。
- **回滚命令**：
  ```powershell
  Copy-Item -Force 'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVCH_MuzzleRefit_20261223\Backup_BeforeSplit\SK_SVCH_RealFoldingSights.uasset' 'D:\FPS3D\FPSGAME\Content\Weapons\SVCH\Replacement20261018\RealSights20261019\SK_SVCH_RealFoldingSights.uasset'
  ```
