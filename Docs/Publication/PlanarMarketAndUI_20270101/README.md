# PlanarMarket Grand Sanctum V3.9e, Gunsmith M1911 & Cold Steel V2 UI Publication Record (`2027-01-01`)

## 1. Publication Scope & Clean `origin/main` Boundary

This publication records the three completed workstreams from the `2026-12-30 ~ 2027-01-01` session while strictly obeying `WORKFLOW.md` Section 8 (never sweeping unrelated unpublished parallel-session upstream refactors into `origin/main`):

- **Published directly to live paths on `origin/main`**:
  - `Tools/WorldGeneration/PlanarMarket/` (17 active Blender 5.1 / UE 5.8 production, v3.2 relief bake, Meshy prep, lossless retopology, V3.9d/e material/Nanite/LOD patch, cold-reload audit, and D3D12 verification scripts).
  - `Source/FPSGAME/WorldGeneration/TemperateChapelSite.h` (`IsInOptionACryptCutout` Option A sanctuary stairwell geometry helper).
  - `Config/DefaultGame.ini` (`+DirectoriesToAlwaysCook=(Path="/Game/WorldGeneration/PlanarMarket")`; `UI/VillageConstruction` UFS staging already present).
  - `Docs/Gameplay/world-lore-transit-plane-20261128.md` (Crossroads transit plane, Channel Collapse, and G/O/A multi-chapter worldview lore).
  - `Docs/Tasks/gunsmith-assembly-apprenticeship-20261228.md` (6-step M1911 Gunsmith Apprenticeship & ammo wheel tutorial spec).
  - `Docs/Production/README.md` (PlanarMarket V3.9e closeout & same-volume `trash/` handoff entry).
  - Distilled reusable skills:
    - `skills/ue5-multiplayer-netcode/SKILL.md` (Iron Law #52: subterranean async-assembled portal late-join blocking-collision sync, narrow-corridor 2D co-op arrival slots, PIE DS preload guard & `GetValueOnAnyThread` CVar rule).
    - `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md` (Section 2 & 3 entries for underground portals, Blender open-vault normal inversion, Meshy retopology & UE 5.8 Python `Rotator(roll, pitch, yaw)` positional arg pitfall).
    - `skills/_shared/ue5-hard-surface-relief-v32/SKILL.md` (mirror-polished dark marble floor calibration, `MSM_DEFAULT_LIT` vs hidden `MP_CUSTOM_DATA0`, `used_with_static_lighting=True`, deep subterranean `IBlendableInterface` + local-camera fog isolation).
- **Versioned reference copies in `PlanarMarketSanctum_Sources/` (compiled & verified in local `D:/FPS3D/FPSGAME`)**:
  - `PlanarMarketSanctum.h`, `PlanarMarketSanctum.cpp`, `PlanarMarketLayout.inl` (depend on local unpublished 2026-12-16..31 `ASceneTestPortal::ConfigureLocalTeleport` / `SetUseCyanVortexVisual` base, matching commit `6625f189c`'s scope boundary).
  - `GunsmithApprenticeship.h`, `GunsmithApprenticeship.cpp`, `GunsmithLessonText.h` (depend on local unpublished `FColdSteelProfile::GunsmithApprenticeshipStage` & `AColdSteelPlayerState::ClientGunsmithLesson` base).
  - Local host integration files compiled & verified in `UnrealEditor-FPSGAME.dll` (not swept onto `origin/main` to avoid pulling unrelated parallel-session diffs): `TemperateHillsChapel.cpp`, `ChapelNavigationGeometry.cpp`, `ForestVillage.cpp`, `TemperateHillsStreamingMesh.cpp`, `SceneTestPortal.cpp`, `ColdSteelHUDInteractHint.cpp`, `ColdSteelVillageTree.cpp`, `SOutpostUpgradePanel.cpp`, `ColdSteelNpcDialogueCatalog.cpp`, `ColdSteelNpcDialogueQuests.cpp`, `ColdSteelProgressNotification.cpp`, `GunAssemblySystem.cpp`, `ChapelDialogueSmithTraining.cpp`.

## 2. Local V4.2 Build & Headless Verification Evidence (`runtime_tested=false`)

- **UE 5.8 Editor Build (V4.2 real compile + link)**:
  - Batch: `0639343909308346474-350cf02413104d69b998443482651bd4`
  - Result: `ExitCode=0 / Reused=false / LinkedModule=true / Completed=11/11 / ForcedUHT=true / LinkPlan=Seed / LinkActual=Seeded / LinkFallback=false / IntegrityState=Verified / CheckedObjects=2460 / CheckedTypes=2104 / LayoutMismatches=0 / PublishedSlot=green`
  - Formal `Binaries/Win64/UnrealEditor-FPSGAME.dll`: SHA-256 `8E8BE0A4F709656778AE49AD3DD8C7C9FBDEFC3C054B1C22D0A9C6F2C1B555B1`, `OUR_STALE=0`.
- **UE 5.8 Independent Cold-Reload `-NullRHI` Asset Audit (Batch `0639343912922364518`)**:
  - `29` active StaticMeshes (`24` Nanite + `2` Non-Nanite 3-LOD [`SM_PM_CentralAstrolabe_Refined` `61,736/27,782/11,112`, `SM_PM_Chandelier_DropChain_1m` `3,200/1,440/640`] + `3` Non-Nanite POM/walkable `<12k`), `31` Materials (all 6 opaque masters `used_with_nanite=True / used_with_ism=True / used_with_static_lighting=True`), `67` Textures (`never_stream=0 / TC_Grayscale=0 / >2K=0`), `DefaultKillZ=-1048575.0`.
  - 8 over-dense Meshy balustrade/wall-lantern meshes retopologized in Blender 5.1 (`1,948,996 -> 363,989` source tris `-81.3%`; `.uasset` `73.02 -> 19.67 MB -73.1%`), 4 sloped/arc balustrades upgraded to exact pitch/yaw-oriented `KBoxElems`.
- **UE 5.8 D3D12 9-Shot Visual Audit (V3.9d)**: `SM6_COMPILE_FAILS=0`, Grand Entry `Mean Luma 23.1 -> 115.4`, `Blk% 61.76% -> 10.0%`, `Clip 0.006%`.
- **Runtime Status**: `runtime_tested=false` (interactive Editor / PIE not launched per global rule).

## 3. Dual-Drive Same-Volume `trash/` Handoff & Recovery

- **Receipt outside trash**: `F:/FPSGAMEData/ArtProduction/StorageLayout/20270101-PlanarMarketCloseout/{summary.json, manifest.jsonl}`
- **Handed to user for manual deletion (NO NAS write, NO auto-delete, `actual_freed_bytes=0` until user empties trash)**:
  - D drive (`D:/FPS3D/FPSGAME/trash/PlanarMarketAndUI_Closeout_20270101/`): **34 files (`2.78 MB`)**
  - F drive (`F:/FPSGAMEData/trash/PlanarMarketAndUI_Closeout_20270101/`): **196 files (`2,460.33 MB`)**
  - Total: **230 files (`2,463.11 MB`)**, SHA-256 readback verified `230/230`, `errors=0`.
- **Retained Latest Accepted Production Sources (F drive)**:
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32/04_Architecture/{PM_Sanctum_V39_FullHero_Master.blend, PM_Chapel_OptA_CryptEntry_Master.blend, sanctum_v39_ue5_manifest.json, FBX_UE5/}` (29 active V3.9e FBXs)
  - `06_MeshyAssets/{PM_Meshy_Refined_Kit_Library.blend, Raw/Meshy_*_80k.glb, Textures/T_PM_*.png}`
  - `PM_V32_Relief_4Surfaces_Master.blend` + `Surface_{Floor,Stair,Vault,Wall}/{01_Images, 02_Relief/*depth*, 03_BakedPBR}`
  - Active UE5 `.uasset` package tree: `F:/FPSGAMEData/Content/WorldGeneration/PlanarMarket/` (`127` assets) and `F:/FPSGAMEData/Content/UI/VillageConstruction/` (5 new icons).
- **Binary Assets Dependency**: Binary `.uasset` / `.blend` / `.glb` / `.fbx` / `.png` files remain on local D/F drives and are excluded from public Git per `Docs/AssetSetup.md`.
