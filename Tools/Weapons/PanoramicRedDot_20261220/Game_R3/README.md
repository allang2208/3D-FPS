# Panoramic Red Dot (`RD-01` · `panoramic_red_dot`) — Full 21-Weapon UE 5.8 Game R3

2026-12-20. Completes UE 5.8 integration & visual/ballistic audit of the upgraded 4K PBR `RD-01` panoramic red dot across **ALL 21 supported weapons** (completing the remaining 20 weapons alongside `Saiga-12K`'s existing `S12K_Game_R3` seat+optic package).

## Published UE 5.8 Package (`/Game/Weapons/PanoramicRedDot_20261220/`)
- **20 `.uasset` packages** (`F:\FPSGAMEData\Content\Weapons\PanoramicRedDot_20261220\`):
  - **7 Textures**: `T_RD01_Housing_{BaseColor,NormalDX,ORM}_4K`, `T_RD01_Optics_{BaseColor,NormalDX,ORM,Emissive}_4K`.
  - **4 SM6 Materials**: `M_RD01_Housing`, `M_RD01_Optics` (ruby LED + tritium emissive), `M_RD01_Lens` (unlit translucent emerald-cyan Fresnel AR coating, zero scene capture), `M_RD01_Reticle` (unlit additive high-visibility ruby 2 MOA laser dot, single-layer eye-facing).
  - **9 Unique 3-LOD Non-Nanite StaticMeshes** (`screen_sizes = [1.0, 0.072, 0.032]`, MikkTSpace locked via `-FinishPanoramicRedDot`, all 4 ballistic sockets `SightRear / SightFront / SightUp / AimCenter` verified `0.0000 mm` error):
    - `SM_RD01_Picatinny` (12 weapons: `M4A1`, `SVCh`, `AKM` [+RedRidge/+BlackFalcon], `QBZ-191` [+Obsidian/+Argent], `A762`, `SVD`, `PKM`, `LMG201`, `M249`, `M24` [+AdvancedAction], `Super90`, `M870`)
    - `SM_RD01_HK416` (`-5°` cant + `90°` yaw), `SM_RD01_M16A2` (carry-handle shoe), `SM_RD01_ASH12` (ASH-12 shoe), `SM_RD01_M1911` (`0.62×` slide saddle), `SM_RD01_G18` (`0.62×` slide saddle), `SM_RD01_PitViper2011` (`0.62×, Z=-3.445 mm` slide saddle), `SM_RD01_DanWesson715` (`0.62×` rib mount), `SM_RD01_RSH12` (`0.78×, Z=-3.50 mm` + rail).
    - `ue_saiga12k` retains its dedicated `S12K_Game_R3` optic + rebuilt rail seat.

## C++ & Ballistic Fix
- New zero-Tick header [`Source/FPSGAME/Weapons/PanoramicRedDotAssets.h`](../../../../Source/FPSGAME/Weapons/PanoramicRedDotAssets.h).
- Wired via `ON_SCOPE_EXIT` in `AFPSGAMECharacter::SetGunsmithOpticVariant()` (`M4GunsmithVisual.cpp`), covering 1P, 3P remote weapon snapshots, dual-wield/lone-left pistols (`PistolDualEquipment.cpp`), gunsmith preview, and icon catalog studio.
- **Fixed legacy `RSh-12` ballistic offset (`10.65 mm → 0.0000 mm`)**: `OpticLocalAimPoint()` now reads `SightRear` directly for `panoramic_red_dot`, locking all 21 weapons' ADS crosshair and ballistic shot trace onto the exact 3D center of the ruby dot (`err = 0.86–0.89 px` in live 768×768 D3D12 ADS audit).
- Preload & Packaging: `ColdSteelIconResources.cpp`, `WeaponOwnershipPreloadSubsystem.cpp`, `FPSBodyAssetPreloader.cpp`, `Config/DefaultGame.ini` (`AlwaysCook`), `RedLaserFinish.inl`, `ColdSteelWeaponIconCatalogCommandlet.cpp`.

## Rollback
- **All legacy `panoramic_red_dot` `.uasset` packages are preserved untouched in-place.**
- Rollback C++/INI patch saved to `F:\FPSGAMEData\ArtProduction\PanoramicRedDot_20261220\Game_R3\Release\RD01_VG_Game_R3.patch`.
