# M24 (`ue_m24`) COD MW19 SP-R 208 (`arc9_cod2019_mm_spr208`) UE 5.8 Formal Integration

## 1. Deliverables & Storage Boundaries
- **Isolated Formal UE 5.8 Package**: `/Game/Weapons/M24_MW19_20261223/` (`139` `.uasset` files; registered in `Config/DefaultGame.ini` `DirectoriesToAlwaysCook`):
  - `Animations/` (`50` 60 Hz `UAnimSequence` on `SK_M24_HoldV9_Skeleton`, `max_rot=0.0320°`, `max_pos=0.00000 cm`, `0.00 cm` bolt knob parity with Blender R2b):
    - Draw/Equip/Cycle: `draw_first`, `draw`, `holster`, `cycle`, `cycle_light`
    - Core/ADS/Fire: `idle`, `ads_in`, `aim_idle`, `ads_out`, `fire`, `fire_ads`, `fire_light`, `fire_ads_light`, `fire_last`, `dryfire`
    - 8 Reloads (5-rd & 10-rd × Tac & Empty × Std & Dual-Mag Fast): `reload`, `reload_empty`, `reload_fast`, `reload_fast_empty`, `reload_xmag`, `reload_xmag_empty`, `reload_xmag_fast`, `reload_xmag_fast_empty`
    - Dual Inspects / Bipod / Hybrid: `inspect`, `inspect_xmag`, `bipod_in`, `bipod_out`, `hybrid_on`, `hybrid_off`
    - Locomotion & Airborne: `walk_loop`, `jog_loop`, `jog_out`, `jump`, `freefall_loop`, `jump_land`, `sprint_in`, `sprint_loop`, `sprint_out`, `super_sprint_in`, `super_sprint_loop`, `super_sprint_out`
    - Dual Quick Melee (Factory Stock & CarbonSpine/Skeleton ModStock): `melee_miss_01/02`, `melee_hit_01/02/03`, `melee_modstock_miss_01/02`, `melee_modstock_hit_01/02`
  - `Audio/` (`89` 48 kHz 16-bit Stereo PCM `FORCE_INLINE` `USoundWave`):
    - **Audio Policy (User Approved)**:
      - **Factory Unsuppressed Gunfire**: **Retains existing UE `/Game/Weapons/M24/FireAudio20261104/S_M24_Fire`** (untouched).
      - **Suppressed Gunfire**: **New MOD SP-R 208 `/Game/Weapons/M24_MW19_20261223/Audio/S_M24_MW19_fire_suppressed`**.
      - **All Other Sounds (`88` cues)**: **100% New MOD SP-R 208** bolt/light-bolt rechamber, 8 reloads, dual inspects, ADS, hybrid, bipod, dryfire, and heavy melee cues.
- **F-Drive Archival Source & QA**:
  - Mastered WAVs & Import Receipt: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24_MW19_GMod_20261223\Game_R1\`
  - UE 5.8 D3D12 48-Panel Final QA Sheets: `F:\FPSGAMEData\ArtReviews\Weapons\M24_MW19_GMod_20261223\UE58_D3D12_Final\`
    - `M24_D3D12_Sheet1_CoreBoltAndReloads.png`
    - `M24_D3D12_Sheet2_AttachmentsAndIsolation.png`
    - `M24_D3D12_Melee_Audit.png`
    - `M24_D3D12_EquipAndInspect_Audit.png`
    - `M24_D3D12_MacroContact_Audit.png`
    - `M24_D3D12_Sprint_Audit.png`（2026-12-24 选项 2 二档抬枪对齐 SVD 构图 + 双臂解剖重构 + 6× 瞄具/碳纤托 12 格终验）
- **Strict Isolation**: Legacy `/Game/Weapons/M24/`, `/Game/Weapons/SVD_MW19_20261223/`, and `/Game/Weapons/SVCH_MW19_20261223/` remain 100% untouched for zero-risk rollback.

## 2. Pipeline Scripts (`Tools/M24_MW19_Game_20261223/`)
1. `probe_ue_m24.py`: Probes `SK_M24_MotionV9`, `SK_M24_HoldV9_Skeleton`, `A_M24_idle`, `A_M24_fire`, and verifies rest parity & isolation.
2. `extract_audio.py`: Masters 89 48 kHz 16-bit Stereo PCM WAVs (skipping loud gunfire) and generates `Source/FPSGAME/Weapons/M24MW19Assets.h`.
3. `convert_tracks.py`: Converts 50 60 Hz AnimSequence tracks (including exact `WPN_BoltCarrier` +0.1099 m / `WPN_BoltHandle` +67.16° / `interaction` dual-mag overlap / airborne transitions / CarbonSpine modstock melee), generates `Source/FPSGAME/Weapons/M24MW19Camera.inl` (24 tracks), and exports `LongGunCalibration.inl` recoil tracks (`EFill::Native`, 0.40s window).
4. `import_to_ue.py`: Headless UE 5.8 `-NullRHI` importer with readback verification (`max_rot=0.0320°`, `max_pos=0.00000 cm`).
5. `qa_m24_d3d12.py` + `compose_d3d12_sheets.py`: Headless UE 5.8 D3D12 SM6 32-panel visual QA + compiled C++ `AFPSGAMECharacter` smoke test.

## 3. Runtime Features & Rollback
- **Fast Dual-Mag Reload CVar**: `fps.Weapon.M24FastReload` (`0`=standard, `1`=Sleight-of-Hand dual-mag fast reload with simultaneous `KnockoutDrum` on `interaction`).
- **Carbon Light Bolt**: `m24_carbon_light_bolt` automatically routes to `fire_light`/`fire_ads_light`/`cycle_light` + dedicated `rechamber_boltl_*` audio & light-bolt casing ejection (`36f = 0.600s`).
- **One-Line Rollback**: Return `false` from `AFPSGAMECharacter::UsesMW19M24Motion()` in `Source/FPSGAME/FPSGAMECharacter.h`, revert `LongGunAudio.cpp` `M24` suppressed path, and rebuild `FPSGAMEEditor`.
