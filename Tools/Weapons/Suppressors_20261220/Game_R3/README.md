# Universal Suppressors (`NT4-S` / `KESTREL-9K`) & Legendary `VEX-30M Heavy` — Game R3 (UE 5.8 Integration & D3D12 14-Gun QA)

## Production UE Content (Rollback-Safe New Package Root)
- `/Game/Weapons/Suppressors_20261220/` (`F:\FPSGAMEData\Content\Weapons\Suppressors_20261220\`, **42 `.uasset` packages**)
  - 9 4K PBR Textures (`T_{NT4S_Suppressor,KESTREL9K_Suppressor,VEX30M_Heavy}_{BaseColor,NormalDX,ORM}_4K`)
  - 3 SM6 PBR Materials (`M_NT4S_Suppressor`, `M_KESTREL9K_Suppressor`, `M_VEX30M_Heavy`)
  - 30 3-LOD StaticMeshes (`SM_{NT4S,KESTREL9K,VEX30M}_{Rifle,AKM,QBZ191,HK416,ASH12,M24,S12K,M1911,G18,PitViper2011}`, explicit Non-Nanite LODs `[1.0, 0.065, 0.020]`, MikkTSpace tangents locked via `-FinishSuppressors` `30/30 normals=0`, exact `Muzzle` & `AimGuide` sockets)
  - **All legacy `suppressor`, `tactical_suppressor`, and `multi_caliber_suppressor` `.uasset`s remain untouched for 100% rollback safety.**

## Legendary Universal Attachment: `vex_30m_heavy`（「重型VEX消音器」）
- **Tier & Blueprint Plan**: `EGunsmithModificationTier::Legendary` (`GunsmithModificationTier.h`) + `mod_plan_shared_muzzle_vex_30m_heavy` (`Content/ColdSteelData/items.json`, auto-enrolled in `ModificationPlans` legendary pool & Design Folio).
- **Exact Catalog Stats (`Content/ColdSteelData/gunsmith.json`)**:
  - Physical Damage `+10%` (`physical_damage_mult: 1.1`) | Crit Damage `+15%` (`crit_damage_bonus: 0.15`) | Recoil `-20%` (`recoil_mult: 0.8`)
  - Hip Spread `+20%` (`hip_spread_mult: 1.2`) | ADS Time `+20%` (`ads_percent: 0.2`) | Bullet Velocity `-10%` (`bullet_speed_mult: 0.9`)
  - Suppressed sound, reduced muzzle flash & stealth noise (`LongGunAudio.cpp`, `WeaponShotNoise.h`, `WeaponOwnershipPreloadSubsystem.cpp`, `PistolDualWieldComponent.cpp`).
- **Legendary Passive (`UVexHeavySuppressorComponent`, server-authoritative & multiplayer-replicated)**:
  - On confirmed target kill (`ColdSteelSkillCombat::ApplyHit` + `NotifyKillByOwner`), arms that exact weapon instance (`COND_OwnerOnly` replicated 2-slot state supporting single & dual-wield, zero Tick cost, cleared on death or unequip).
  - Next fired shot consumes the charge once at launch (shared across all pellets of a `Saiga-12K` shot) and forces `Prepared.Critical = true` on ANY body part hit with `+50%` bonus critical damage (`ColdSteelSkillModel.cpp`).
  - Anti-cheat server launch ledgers wired across all 3 multiplayer firing channels: `ColdSteelGenericLaunch.cpp` (`GenericLaunches`), `ColdSteelM24Launch.cpp` (`M24Launches`), `ColdSteelPlayerHitValidation.cpp` (`RegisteredPistolShots`), reconstructed strictly on server in `ColdSteelPlayerHitSettlement.cpp`.
  - Owning-client instant HUD status readout (`VEX 处决强弹就绪 · 下发必暴 (+50% 暴伤)`) in `ColdSteelAmmoReadout.cpp` + guaranteed crit ding in `FPSBallisticsComponent.cpp` & `FPSGAMECharacterFiring.cpp`.

## Covered Scope (14 Weapons × 3 Suppressors = 42 Combinations)
- **Assault Rifles (7)**: `ue_m4a1` (+FrostArcane), `ue_akm` (+RedRidge/BlackFalcon), `ue_qbz191` (+Obsidian/Argent), `ue_m16a2` (+DawnVerdict/AstralOrrery), `ue_a762` (+EMRail/Amethyst), `ue_hk416` (+HeavyHydraulic; SilentHunter keeps integrated silencer), `ue_ash12` (+Eclipse; unlocks `tactical_suppressor` + `vex_30m_heavy`, keeps bespoke `ash12_tactical_suppressor`)
- **Pistols (3)**: `ue_m1911`, `ue_g18`, `ue_pit_viper2011` (single & dual-wield; revolvers & Desert Eagle untouched)
- **Snipers/DMRs (3)**: `ue_svd`, `ue_svch`, `ue_m24` (+AdvancedAction; unlocks `true`, `tactical_suppressor`, `vex_30m_heavy`, keeps `m24_factory_suppressor` & `sniper_zhiming`)
- **Shotgun (1)**: `ue_saiga12k` (unlocks `true`, `tactical_suppressor`, `vex_30m_heavy`, keeps `shotgun_suppressor` & chokes)
- **Untouched (Pending Rebuild)**: LMGs (`ue_m249`, `ue_pkm_lowpoly`, `ue_lmg201`), remaining Shotguns (`ue_super90`, `ue_m870`), and legacy `multi_caliber_suppressor`.

## Scripts & Rollback
- `stage.ps1` / `import_sup.py` — Isolated `SupArt` UE 5.8 import
- `publish.ps1` — Atomic move + `-FinishSuppressors` tangent lock (`30/30 normals=0`)
- `stitch_qa.py` — 52-shot UE 5.8 D3D12 SM6 multi-gun QA & 2-sheet macro muzzle-junction audit (`failures=0`)
- Rollback archives: `F:\FPSGAMEData\ArtProduction\Suppressors_20261220\Game_R3\Release\` (`Suppressors_Game_R3.patch`, `gunsmith.json.bak`, `items.json.bak`) & `published.json`.
