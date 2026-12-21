# 棱镜阻手器（`prism_handstop` · PRX-7H）— Game R3（UE 5.8 全 16 枪 / 30 枪身接入与回滚指南）

## 正式资产（`/Game/Weapons/PrismHandstop_20261220/` → `F:\FPSGAMEData\Content\Weapons\PrismHandstop_20261220\`）
- **23 个独立新包（非破坏性接入；100% 原位保留全部旧版 `prism` `.uasset` 供瞬时回滚）**：
  - `3` 张 4K PBR 贴图：`T_PRX7H_PrismHandstop_BaseColor_4K`（sRGB）、`NormalDX_4K`（BC5 `-Y`）、`ORM_4K`（Masks）
  - `1` 套单槽 SM6 PBR 材质：`M_PRX7H_PrismHandstop`
  - `19` 份显式 3 档 Non-Nanite 静态网格（屏占比 `[1.0, 0.065, 0.020]`，全数 MikkTSpace 锁紧）：
    `SM_PRX7H_{M4, AKM, AKM_BF, HK416, A762, ASH12, ASH12_G1, ASH12_G2, M16_R3_0, M16_R3_1, M16_R3_2, SVD, M249, PKM, LMG201, Super90, M870, Saiga12K, RSH12}`，覆盖全部 **16 支武器 / 30 种枪身配置**。
- **全 20 份旧模 `0.000 mm` 刚体配准**：经 `analyze_legacy_20.py` 与 `prx_fit_all19.py` 以 `0.000 mm` 中位误差对齐各枪原生导轨/护木座，自定义护木转接座无损重排入顶部 `256 px` 暗色 CNC 带（保持单 Draw Call）；`M16_R3_*` 与 `ASH12*` 剔除旧夹座外壁保留上护木桥接，`Saiga12K` 与 `AKM_BF` 剥离旧适配器直接敞口燕尾夹持原生下皮轨。

## C++、打包与文案接入
- `Source/FPSGAME/Weapons/PrismHandstopAssets.h`：零 Tick 统一 19 变体路由与 `Seat(...)` 替换入口。
- `Source/FPSGAME/Weapons/M4HandstopVisual.cpp`：在 `SetGunsmithHandstop` 的 `ON_SCOPE_EXIT` 中调用 `PrismHandstopAssets::Seat(...)`（严格排除 `IsM24Weapon()` 防干扰 M24 枪托通道，同时打通 1P、3P 远程联机武器快照、双持/副手 `RSh-12`、枪匠与图标棚拍）。
- `Source/FPSGAME/Weapons/AKMRedRidge.cpp`：识别 `SM_PRX7H_AKM_BF` 为黑隼直夹导轨件。
- `Source/FPSGAME/UI/ColdSteelIconResources.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`、`FPSBodyAssetPreloader.cpp`、`Config/DefaultGame.ini`：图标依赖、拥有预加载、远端 3P 预热与 AlwaysCook 打包覆盖。
- `Source/FPSGAME/Development/RedLaserFinish.inl` & `ColdSteelWeaponIconCatalogCommandlet.cpp`：`-FinishPrismHandstop` MikkTSpace 切线基锁紧命令项。
- `Content/ColdSteelData/gunsmith.json`：保持全部 16 枪名称为 `棱镜阻手器`，顺手修正 6 支武器（`M249 / HK416 / Super 90 / M870 / SVCh / Saiga-12K`）`description` 中串写的旧枪名（原文件备份于 `F:\FPSGAMEData\ArtProduction\PrismHandstop_20261220\Game_R3\Release\gunsmith.json.bak`）。

## 瞬时回滚
撤回上述 C++ 修改（或移除 `M4HandstopVisual.cpp` 中的 `PrismHandstopAssets::Seat` 调用）并重编 `FPSGAMEEditor`；如需还原文案，复制 `Release\gunsmith.json.bak` 覆回即可。全部旧版 `prism` `.uasset` 未被修改。
