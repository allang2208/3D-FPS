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
6. `Build.bat FPSGAMEEditor Win64 Development "-Project=d:/FPS3D/FPSGAME/FPSGAME.uproject" -NoHotReload`
