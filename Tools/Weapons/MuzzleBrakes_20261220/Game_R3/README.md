# M7-3B & KRS-42 — Game R3 (UE 5.8 Integration & D3D12 Multi-Gun QA)

## Production UE Content (Rollback-Safe New Package Root)
- `/Game/Weapons/MuzzleBrakes_20261220/` (`F:\FPSGAMEData\Content\Weapons\MuzzleBrakes_20261220\`)
  - 6 4K PBR Textures (`T_M73B_Brake_{BaseColor,NormalDX,ORM}_4K`, `T_KRS42_Comp_{BaseColor,NormalDX,ORM}_4K`)
  - 2 SM6 PBR Materials (`M_M73B_Brake`, `M_KRS42_Comp`)
  - 20 3-LOD StaticMeshes (`SM_{M73B|KRS42}_{Rifle,AKM,QBZ191,HK416,ASH12,M24,S12K,M1911,G18,PitViper2011}`)
  - **All legacy brake `.uasset`s remain untouched for instant rollback.**

## Covered Scope (14 Weapons × 2 Brakes = 28 Combinations)
- **Assault Rifles (7)**: `ue_m4a1` (+FrostArcane), `ue_akm` (+RedRidge/BlackFalcon), `ue_qbz191` (+Obsidian/Argent), `ue_m16a2` (+DawnVerdict/AstralOrrery), `ue_a762` (+EMRail/Amethyst), `ue_hk416` (+HeavyHydraulic, unlocked `titanium_brake`), `ue_ash12` (+Eclipse, unlocked `brake` & `titanium_brake`, bespoke `ash12_tactical_brake` preserved)
- **Pistols (3)**: `ue_m1911`, `ue_g18`, `ue_pit_viper2011` (all unlocked `titanium_brake`, single & dual-wield supported; bespoke `pit_viper_si_compensator`, `dw715_*`, `rsh12_*` & `ue_desert_eagle` untouched)
- **Snipers/DMRs (3)**: `ue_svd`, `ue_svch`, `ue_m24` (+AdvancedAction, unlocked `brake` & `titanium_brake`)
- **Shotgun (1)**: `ue_saiga12k` (unlocked `brake` & `titanium_brake`)
- **Explicitly Untouched (Pending Rebuild)**: LMGs (`ue_m249`, `ue_pkm_lowpoly`, `ue_lmg201`) & remaining Shotguns (`ue_super90`, `ue_m870`).

## Scripts & Rollback
- `stage.ps1` / `import_mb.py` — Isolated UE 5.8 stage import (Zero project contamination)
- `publish.ps1` — Atomic move + `-FinishMuzzleBrakes` MikkTSpace tangent lock & validation
- `stitch_qa.py` — 38-shot UE 5.8 D3D12 SM6 multi-gun QA batch & 4-sheet contact/macro stitcher
- Rollback manifest & `gunsmith.json.bak` archived under `F:\FPSGAMEData\ArtProduction\MuzzleBrakes_20261220\Game_R3\`.
