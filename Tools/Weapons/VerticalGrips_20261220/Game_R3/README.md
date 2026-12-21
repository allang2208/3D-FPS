# Vertical Foregrips Duo (`VGR-90S` & `SVF-4K`) — Full 16-Weapon UE 5.8 Game R3

2026-12-20. Integrates both 4K PBR vertical foregrips (`VGR-90S` `vertical_foregrip` & `SVF-4K` `tactical_vertical_foregrip`) across **ALL 16 supported weapons / 30 gun bodies** with exact 1:1 legacy hand-pose envelopes and contour-hugging upper handguard adapters mapped into each grip's reserved top `256 px` CNC strip (1 single Draw Call per grip).

## Published UE 5.8 Package (`/Game/Weapons/VerticalGrips_20261220/`)
- **45 `.uasset` packages** (`F:\FPSGAMEData\Content\Weapons\VerticalGrips_20261220\`):
  - **6 × 4K Textures**: `T_VGR90S_VerticalGrip_{BaseColor,NormalDX,ORM}_4K` & `T_SVF4K_TacticalGrip_{BaseColor,NormalDX,ORM}_4K`.
  - **2 × Single-Slot SM6 PBR Materials**: `M_VGR90S_VerticalGrip` & `M_SVF4K_TacticalGrip`.
  - **37 Fitted 3-LOD Non-Nanite StaticMeshes** (`screen_sizes = [1.0, 0.065, 0.020]`, MikkTSpace locked via `-FinishVerticalGrips`, `37/37` `corners=0 normals=0`):
    - **19 `SM_VGR90S_<Key>`**: `M4` (shared with `QBZ-191`), `AKM`, `AKM_BF`, `HK416` (exact `0.9169×` rail seat), `A762`, `ASH12`, `ASH12_G1`, `ASH12_G2`, `M16_R3_{0,1,2}`, `SVD` (shared with `SVCh`), `M249`, `PKM`, `LMG201`, `Super90`, `M870`, `Saiga12K`, `RSH12`.
    - **18 `SM_SVF4K_<Key>`**: same matrix with `ASH12` Factory sharing `SM_SVF4K_M4`.

## C++ & Packaging
- New zero-Tick header [`Source/FPSGAME/Weapons/VerticalGripAssets.h`](../../../../Source/FPSGAME/Weapons/VerticalGripAssets.h).
- Wired via `ON_SCOPE_EXIT` in `AFPSGAMECharacter::SetGunsmithHandstop()` (`M4HandstopVisual.cpp`), covering 1P, 3P remote weapon snapshots, gunsmith preview, and icon catalog studio; `AKMRedRidge.cpp` whitelists `SM_VGR90S_AKM_BF` & `SM_SVF4K_AKM_BF`.
- Preload & Packaging: `ColdSteelIconResources.cpp`, `WeaponOwnershipPreloadSubsystem.cpp`, `FPSBodyAssetPreloader.cpp`, `Config/DefaultGame.ini` (`AlwaysCook`), `RedLaserFinish.inl`, `ColdSteelWeaponIconCatalogCommandlet.cpp`.

## Rollback
- **All legacy `vertical` and `tactical_vertical` `.uasset` packages are preserved untouched in-place.**
- Rollback C++/INI patch saved to `F:\FPSGAMEData\ArtProduction\VerticalGrips_20261220\Game_R3\Release\RD01_VG_Game_R3.patch`.
