# M249 MW19 R2 — UE 5.8 Full Game Integration Pipeline

Built from approved `M249_MW19_GMod_20261221` R2 (`arc9_cod2019_lm_bruenmk9` / GMA `3258297368`).

## Scope Delivered
1. **24 Full MW19 60 Hz AnimSequences + 5 Foregrip Reference Poses** on `/Game/Weapons/M249/SK_M249_Skeleton` (196 bones) under `/Game/Weapons/M249_MW19_R2/{Animations,Grips}/`:
   - `draw_first`, `idle`, `ads_in`, `aim_idle`, `fire_ads`, `ads_out`, `fire`, `reload`, `reload_empty`, `reload_smag`, `reload_smag_empty`, `inspect`, `inspect_smag`, `draw`, `holster`, `walk_loop`, `sprint_in`, `sprint_loop`, `sprint_out`, `super_sprint_in`, `super_sprint_loop`, `super_sprint_out`, `melee_miss_01`, `melee_hit_01`.
   - 5 foregrip reference poses (`angled`, `vertical`, `canted`, `prism`, `stability`) synthesized inside MW19 `idle[0]` for runtime `FGripPoseLayer`.
   - Exact inverse of `SK_M249_V7`'s 5.000° canted `WPN_root` bind (`SightUp_world = [0, 0, 1]`, `roll = -0.000°`), static `M249_Factory_Carry` right-hand lock, 32-frame C2 Hermite inspect regrip smoothing, and exact rigid similarity mapping for `PKM_Cover`, `PKM_Tray`, `PKM_Charge`, `PKM_Box`/`New_PKM_Box`, 9-station `PKM_Belt_00..08`/`New_PKM_Belt_00..08`, and `WPN_SOCKET_Magazine` (anchored at `L_ref`).
2. **54 MW19 48 kHz / 16-bit Stereo PCM `FORCE_INLINE` SoundWaves** under `/Game/Weapons/M249_MW19_R2/Audio/`:
   - 4 normal fire variants (`S_M249_MW19_Fire_01..04`) + 4 suppressed variants (`S_M249_MW19_Suppressed_01..04`) + 46 mechanical Foley cues (`draw_first`, `draw`, `holster`, `ads_in/out`, box & side-mag reloads, inspect, heavy melee).
3. **Removed `SM_M249_SidePort` Adapter & Re-aligned 30/45-rd Side Magazines**:
   - `M249SideMagazine::Configure()` removes any `SM_M249_SidePort` adapter and seats aligned `SM_m249_side_mag_30` & `SM_m249_side_mag_45` directly in the native `SK_M249_V7` left-side STANAG magwell (7 UV channels & `MI_M249_SideMagazine{30,45}_29` preserved; originals backed up in `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M249_MW19_GMod_20261221/Game_R1/Before/`).
4. **C++ & Multiplayer/Dedicated-Server Parity**:
   - `M249MW19Assets.h`, `M249MW19Camera.inl`, `LongGunAudio.cpp`, `LongGunReloadAudio.cpp`, `M249SideMagazine.{h,cpp}`, `PKMLowpolyWeaponAssets.h`, `M249BeltDynamics.cpp`, `M4DrumVisual.cpp`, `WeaponReloadStages.cpp`, `ColdSteelMagazineAuthority.cpp`, `WeaponMagazineDrop.cpp`, `M24BipodBoltStabilizeNode.h`, `GripPoseLayer.cpp`, `FPSGunplayAnimInstance.cpp`, `M4TacticalSprintComponent.cpp`, `WeaponOwnershipPreloadSubsystem.cpp`, `FPSPlayerBodyGunEffects.cpp`, `ColdSteelIconResources.cpp`, `FPSGAMECharacter*`, `Config/DefaultGame.ini`, `Content/ColdSteelData/gunsmith.json`.

## Reproduction Order
1. `UnrealEditor-Cmd.exe ... -run=pythonscript -script=probe_ue_m249.py` & `probe_ue_m249_grips.py`
2. `blender.exe -b -P build_aligned_sidemags.py`
3. `python extract_audio.py`
4. `python convert_tracks.py`
5. `UnrealEditor-Cmd.exe ... -run=pythonscript -script=import_to_ue.py`
6. `UnrealEditor-Cmd.exe ... -run=pythonscript -script=fix_m249_box_flicker_ue.py`
7. `Build.bat FPSGAMEEditor Win64 Development "-Project=d:/FPS3D/FPSGAME/FPSGAME.uproject" -NoHotReload`

## 2026-12-22 Ammo Box Flicker & Z-Fighting Fix (`fix_m249_box_flicker_ue.py`)
- **Backup & Rollback**: `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M249_MW19_GMod_20261221/Game_R1/Before_BoxFlickerFix/` (24 `.uasset` SHA-256 manifest + `restore_before.ps1`).
- **Animation Fixes (20 clips patched, `after_box=0.0000 cm / 0.000°`, `guard_drift=0.0000 cm`)**:
  - Locked `PKM_Box`, `New_PKM_Box`, `PKM_Cover`, `PKM_Tray` (plus non-charging `PKM_Charge`/`PKM_InnerCarrier`/`WPN_bolt`, non-firing `PKM_Trigger`/`WPN_Trigger`, and detached locomotion/melee/holster belt tracks) to exact `idle[0]` `L_ref` across all non-reload clips (`convert_tracks.py` synced).
  - Eliminated `melee_{hit,miss}_01` `11.75 cm / 41.53°` box & `15.68 cm / 42.39°` belt/cover teleport spikes, `sprint_loop` `2.80 cm` (`4.13 cm` p2p) bouncing box & `9.51 cm` detached belt, `holster` `2.51 cm` drop, `fire` `1.86° / 0.29 cm` hipfire rattle, and `sprint_{in,out}`/`jog_out` seam drift; preserved `draw_first` (`11.53 cm`) / `reload_smag_empty` (`11.46 cm`) charging travel and `reload`/`reload_empty` untouched.
- **C++ Z-Fighting & Overlap Fixes**:
  - `PKMLowpolyWeaponAssets.h` + `FPSPlayerBodyMotion.cpp` + `FPSPlayerBodyEquipment.cpp`: shared `EvaluateFeedSectionVisibility()` eliminates Dedicated Server `-NullRHI` `OldBox`+`NewBox` (`1,030` coplanar faces) simultaneous Z-fighting during remote reloads and hides `OldBox`/`OldBelt` on DS when SideMag is fitted.
  - `M4GunsmithPreview.cpp` + `ColdSteelWeaponIcons.cpp` + `ColdSteelPickupWeapon.cpp`: explicitly exclude `__New` sections so Gunsmith, Icons, and Pickups can never double-render `OldBox + NewBox`.
  - `M249MW19Assets.h`: tightened `BoxReloadDrop` (`1.48s -> 1.55s`) and `BoxReloadEmptyDrop` (`3.92s -> 4.017s`) to 1 frame before `BoxReloadSwap`/`BoxReloadEmptySwap` to eliminate 5–7 frame `SM_DropMag_m249` double-box overlap.
- **Receipt & D3D12 Proof**: `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M249_MW19_GMod_20261221/Game_R1/ue_box_flicker_fix_receipt.json` · `F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/Game_R1_QA/UE58_D3D12_QA_M249_BoxFlicker_BeforeAfter.png`

## 2026-12-23 PIE Persistent Ammo Box Flicker Root-Cause Fix (`modular_outfits.json` + C++ Guard)
- **Root Cause**: After the 2026-12-21 26-slot clean reimport of `/Game/Weapons/M249/SK_M249_V7`, `M249_Bipod` / `M249_Surface__OldBox` / `M249_Surface__NewBox` moved to material slots `[7, 8, 9]` while arm slots moved to `[21, 22, 23]` (`Skin_UpperArm`, `Skin_Forearm`, `Skin_Hand`). Both Jason and Kaitlin entries in `Content/ColdSteelData/modular_outfits.json` still had stale `"hide_source_materials": [7, 8, 9]`, causing `UFPSModularOutfitComponent::TickComponent` (`TG_PostUpdateWork`) to fight `PKMLowpolyWeaponAssets::SetSections` (`TG_PrePhysics`) every frame (simultaneous coplanar `OldBox`+`NewBox` Z-fighting in bare-arm mode; every-frame `OldBox` hiding/strobing in clothed mode).
- **Fixes**:
  - Updated `/Game/Weapons/M249/SK_M249_V7.SK_M249_V7` `hide_source_materials` to `[21, 22, 23]` for both Jason and Kaitlin in `Content/ColdSteelData/modular_outfits.json` (audited all `498` 1P weapon arm slots across both body variants: `498/498` PASS, `0` other mismatches).
  - Added `FPSModularOutfit::SourceArmMaterials()` in `Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp` validating 1P weapon slots with `WeaponPresentationMaterials::IsArmSection()` and falling back to name-based arm resolution on stale indices.
  - Updated `Source/FPSGAME/Weapons/M4DrumVisual.cpp` (`SetGunsmithMagazineAttachment`) to pass live reload state (`IsReloading()`, `bPendingEmptyReload`, `ReloadSourceTime(WeaponStateElapsed)`) into `PKMLowpolyWeaponAssets::SetSections`.
- **Verification**: `FPSGAMEEditor Win64 Development` `BUILD_EXIT=0` (`UnrealEditor-FPSGAME.dll` `2026-12-23 01:28:22`); headless UE 5.8 check confirmed `Bipod(7)=False, OldBox(8)=True, NewBox(9)=False` in both bare-arm and clothed states (`runtime_tested=false`).
