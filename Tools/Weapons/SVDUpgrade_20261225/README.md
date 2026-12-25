# SVD Dragunov (`ue_svd`) AAA 4K PBR Model Upgrade Toolchain (`SVDUpgrade_20261225`)

## Scope & Preserved Contracts
- **Upgraded Main SkeletalMesh**: `/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock` (`Non-Nanite`, `1 -> 4 SkeletalMesh LODs` bound to `/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD` `[1.0, 0.195, 0.087, 0.038]`, LOD0 `HighPrecisionTangentBasis + FullPrecisionUVs`, verts `96,326 / 28,520 / 15,011 / 7,222`, `113,590` LOD0 tris, `17` C++-verified material slots, `0` MorphTargets).
  - **100% Preserved**: shared `/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton` (`update_skeleton_reference_pose=False`), Manny V9 bare hands (`MI_Manny_01/02 -> MI_BareSkinV9`), 2026-12-23 upgraded `PSO1Refined_20261223` (`SM_SVD_ScopeBody/Lens/Mount/Ocular_001`), all 60 `SVD_MW19_20261223` animations, and all 6 aftermarket stocks + 20 live attachment datums (`0.00 mm` drift).
- **Upgraded 3 Companion Non-Nanite 4-LOD StaticMeshes** (`[1.0, 0.30, 0.12, 0.04]`, `0` simple / `0` convex collisions, MikkTSpace, HighPrecisionTangents, FullPrecisionUVs, `recompute_normals=False`):
  - `/Game/Weapons/SVDDragunov20260922/ExtendedMagazine20260927/SM_SVD_ext_mag` (`2,728 / 1,146 / 492 / 190` tris, shares `M_SVD_Upgraded_Magazines`, `+0 MB` extra VRAM)
  - `/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_svd` (`2,544 / 1,069 / 458 / 179` tris, 1:1 synced with factory mag, `+0 MB` extra VRAM, runtime collision on `WeaponMagazineDrop` `UBoxComponent + Chaos CCD`)
  - `/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_optic_bridge` (`5,440 / 2,285 / 980 / 380` tris, `Z_top = +8.600 cm` exact)
- **New Isolated 4K PBR Package**: `/Game/Weapons/SVDUpgrade_20261225/{Textures,Materials}` (`16` `.uasset`, `138.03 MB`)
  - 12 × 4K runtime textures (`TC_BC7` / `TC_NORMALMAP`, `never_stream=False`, `flip_green_channel=False`)
  - 4 × SM6 self-wet opaque PBR materials (`M_SVD_Upgraded_{ReceiverMetal,Furniture,Magazines,OpticBridge}`, `ps=211 / vs=314`, native `WeaponWetness`, `used_with_skeletal_mesh=True`, `used_with_static_lighting=True`, `used_with_instanced_static_meshes=True`, registered in `Config/DefaultGame.ini` AlwaysCook & `WeaponSurfaceStandard.h`).
- **Refreshed Inventory Icon**: `Content/ColdSteelData/Icons/ue_svd.png` (`800×320` transparent RGBA) + synced `/Game/ColdSteelData/Icons/ue_svd` (`ue_svd.uasset`, `TC_EDITOR_ICON / TEXTUREGROUP_UI / sRGB=True / NoMipmaps`).
- **Closeout Hardening (C++)**:
  - `FPSPlayerBodyEquipment.cpp`: added SVD `Scope` slot hiding in `CaptureWeapon` (`bDSCustomOptic || !IsMaterialSectionShown`) to prevent Dedicated Server `-NullRHI` / 3P double-optic ghosting when modern optics + `SM_SVD_optic_bridge` are fitted.
  - `SVDAttachments.h` & `M4DrumVisual.cpp`: disabled `VisibleInRayTracing`, `AffectDistanceFieldLighting`, `AffectDynamicIndirectLighting` on 1P attachment spawn.
  - `WeaponOwnershipPreloadSubsystem.cpp` (local host hook): preloads SVD `optic_bridge` / `ext_mag` when fitted and guards `WeaponMagazineDrop::AppendPreloadPaths` with `!IsRunningDedicatedServer()`.
  - `WeaponSurfaceStandard.h`: registered `/Game/Weapons/SVDUpgrade_20261225/` in `SelfWetSource()`.

## Kept Final Production Toolchain (10 files on D:)
- `svd_cad_common.py` / `svd_cad_assemblies.py`: shared millimeter CAD helpers (incl. `setup_studio`) + final V4 seamless 360° grip↔stock, level upper spine (`65.4/65.4/65.2 mm`), co-axial iron sights (`Z=75.80 mm`), Legacy-envelope grip shaft & trigger, waffle magazines & CNC optic bridge.
- `build_svd_model_r1_hilo.py`: Model R1 Hi/Lo CAD builder & custom-normal NPZ exporter (`svol > 0` + `72/72` split-normal seam gates).
- `bake_svd_4k_pbr.py`: 4-set Orthogonal MaxRects 4K UV + MikkTSpace + Embree 4 10-map PBR baker (40 × 4K archival PNGs).
- `assemble_svd_model_r1.py`: 17-slot `SK_SVD_ModularStock_Upgraded.fbx` + 3 companion FBX assembler.
- `render_svd_inventory_icon.py`: 800×320 transparent RGBA inventory icon renderer (`ue_svd.png`).
- `import_svd_upgrade_ue5.py`: UE 5.8 headless importer (textures, SM6 self-wet materials, `DA_FactoryWeapon_LOD` 4-LOD `SK_SVD_ModularStock`, 3 × 4-LOD companions & synced `/Game/ColdSteelData/Icons/ue_svd`).
- `coldstart_audit_svd_ue5.py`: independent cold-start D3D12 verification audit (`COLDSTART_AUDIT_OK=True / ERRORS=0`).
- `backup_legacy_svd.ps1`: pre-upgrade SHA-256 immutable backup & rollback generator.

## Dual-Drive Storage & Closeout Archival (`SVDUpgradeCloseout_20261225`)
- **F: Final Approved Production Masters, 40×4K Textures, FBXs & Receipts**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1\`
- **F: Immutable Pre-Upgrade Backup (8 SHA-256 files) & One-Click Rollback**: `F:\FPSGAMEData\ArtProduction\SVDUpgrade_20261225\Backup_BeforeReplace\` (`backup_manifest.json` + `restore_legacy_svd.ps1`)
- **Retired Intermediate / Review Artifacts (Same-Drive Reversible Archive, `44` files / `56.47 MiB`, `space_released_bytes=0`)**:
  - D: `D:\FPS3D\FPSGAME\trash\SVDUpgradeCloseout_20261225\` (`16` files: 12 retired one-off diag/concept/QA scripts + 4 `__pycache__` `.pyc`)
  - F: `F:\FPSGAMEData\trash\SVDUpgradeCloseout_20261225\` (`28` files: 6 superseded `Concept_R1..3` blends/meta + 22 review/QA PNG screenshots)
  - Full SHA-256 recovery manifest (outside `trash/`): `F:\FPSGAMEData\ArtProduction\SVDUpgrade_20261225\retired.json` (summary in `Docs/Publication/SVDUpgradeCloseout_20261225/retired-summary.json`).

## One-Click Rollback
```powershell
powershell -ExecutionPolicy Bypass -File "F:\FPSGAMEData\ArtProduction\SVDUpgrade_20261225\Backup_BeforeReplace\restore_legacy_svd.ps1"
```
