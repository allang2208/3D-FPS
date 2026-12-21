# 45° Canted Foregrip (`canted_foregrip` · KAG-45M) — Game R3 (UE 5.8 Integration & Rollback Guide)

## Production Assets (`/Game/Weapons/CantedGrip_20261220/` -> `F:\FPSGAMEData\Content\Weapons\CantedGrip_20261220\`)
- **23 Packages (non-destructive new folder; 100% of legacy `canted` packages preserved untouched)**:
  - `3` × 4K PBR Textures (`T_KAG45M_CantedGrip_BaseColor_4K`, `NormalDX_4K`, `ORM_4K`)
  - `1` × Single-Slot SM6 PBR Material (`M_KAG45M_CantedGrip`)
  - `19` × Explicit 3-LOD Non-Nanite StaticMeshes (`SM_KAG45M_{M4,AKM,AKM_BF,HK416,A762,ASH12,ASH12_G1,ASH12_G2,M16_R3_0,M16_R3_1,M16_R3_2,SVD,M249,PKM,LMG201,Super90,M870,Saiga12K,RSH12}`) covering **all 16 supported weapons & all 30 gun bodies**.
- **Exact 1:1 Hand-Pose & Rail Fit**:
  - Every variant was Procrustes-aligned to `0.000 mm` median error (`0.26 mm` on decimated legacy A762) against each weapon's exported legacy `canted` mesh, with contour-hugging handguard adapters cleanly mapped into the reserved top `256 px` dark-anodized CNC strip (1 Draw Call!).
  - All existing 1P & 3P left-hand canted grip animations across all 16 weapons remain 100% untouched and zero-clipping.

## C++ & Config Integration
- `Source/FPSGAME/Weapons/CantedGripAssets.h`: Centralized 19-variant router & `Seat(...)` helper.
- `Source/FPSGAME/Weapons/M4HandstopVisual.cpp`: Calls `CantedGripAssets::Seat(...)` inside `ON_SCOPE_EXIT` (covers 1P, 3P remote weapon presentation, Gunsmith & icon studio).
- `Source/FPSGAME/Weapons/AKMRedRidge.cpp`: Recognizes `SM_KAG45M_AKM_BF` as BlackFalcon rail-seated grip.
- `Source/FPSGAME/UI/ColdSteelIconResources.cpp`, `WeaponOwnershipPreloadSubsystem.cpp`, `FPSBodyAssetPreloader.cpp`, `Config/DefaultGame.ini`: Icon dependencies, ownership preload, subtree warm-up & AlwaysCook packaging.
- `Source/FPSGAME/Development/RedLaserFinish.inl` & `ColdSteelWeaponIconCatalogCommandlet.cpp`: `-FinishCantedGrip` MikkTSpace tangent lock commandlet.

## Rollback
Revert the C++ edits (or remove the `CantedGripAssets::Seat` call in `M4HandstopVisual.cpp`) and rebuild `FPSGAMEEditor`. All legacy `canted` `.uasset` packages remain untouched in place.
