#!/usr/bin/env python3
"""Read-only C++-faithful fact extractor for FPSGAME Full Magic Numerical Audit (DSH).

Extracts into <out_dir>:
  - magic_baseline_facts.json   : Complete structured truth for all 16 magic skills,
                                  all 113 specialization nodes, exact C++ runtime formulas
                                  and timings, combat/mitigation/status/mana/CD/castSpeed
                                  rules, staff/spellbook/gear modifiers, 27 monsters,
                                  4 standardized player progression profiles, weapon DPS
                                  reference anchors, pre-computed Base Lv1/Lv10/Lv20 DPH/DPC/CD/DPS
                                  anchors, legacy Light Tier2/Tier3 specs, and 22 verified
                                  C++ preflags (PF_MAGIC_001..PF_MAGIC_022).
  - magic_preflag_summary.json  : Compact index of all preflags & skill coverage targets.

Strictly read-only against Content/ColdSteelData/ and E:/ game-dev backup.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(r"D:/FPS3D/FPSGAME")
DATA_DIR = PROJECT_ROOT / "Content/ColdSteelData"
LEGACY_GAMEDEV = Path(r"E:/无尽轮回/长期备份/2026-7-13-1/game-dev")

# Authoritative C++ runtime formula metadata audited from Source/FPSGAME/Skills/* & Combat/*
CPP_RUNTIME_SPECS: dict[str, dict[str, Any]] = {
    "fireball": {
        "school": "fire",
        "tier": 1,
        "role": "burst_projectile_aoe",
        "requires_staff": False,
        "damage_type": "UFireballDamage",
        "is_magic": True,
        "is_fire": True,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": True,
        "level_index_damage": "L-1",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "two_step_hover_projectile",
            "gather_sec_div_cs": 0.95,
            "release_palm_sec_div_cs": 0.2267,
            "release_staff_sec_div_cs": 0.38,
            "hover_max_sec": 30.0,
            "cd_starts_at": "release",
            "note": "Normal cycle uses gather+release; quick tap fires after gather+release. Interrupted gather refunds MP/CD; hover cancel does not."
        },
        "base_formulas": {
            "damage_expr": "floor(floor(Matk * (8.5 + 0.5*(L-1)) * Impl) * StaffDmgFactor)",
            "radius_cm_expr": "(80 + 5*L) * 1.5 * 1.65 * (1 + StaffFireballRadiusPct)",
            "range_cm_expr": "(1200 * 1.5 * (1 + StaffRangePct) + SpecFarCM) * MagicRangeMul",
            "mana_base_expr": "50 + 2*(L-1)",
            "cooldown_base_expr": "Lerp(12.0, 8.0, (L-1)/19.0)",
            "cooldown_rule": "Unstaffed clamps BaseCD*(1-SetCD) >= 8.0 before runes; Staffed DROPS the 8.0s floor!",
            "edge_falloff": "1.0 - 0.5 * clamp(Dist/Radius, 0, 1) (direct hit Dist=0 -> 100%)",
            "base_hits_per_cast_1t": 1,
            "base_burn_stacks": 0,
            "base_toughness_rule": "AppliedHP * 1.25 * (1 - ImpactRes)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelFireballModel.cpp",
            "Source/FPSGAME/Skills/FPSFireballComponent.cpp",
            "Source/FPSGAME/Skills/FPSFireballProjectile.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "molten_aftershock_dps", "label": "熔核余震爆发流 (spread4+quake3+ignite2+wildfire2+core1+flat1=20pt)", "ranks": {"spread": 4, "quake": 3, "ignite": 2, "wildfire": 2, "core": 1, "flat": 1}},
            {"id": "molten_sniper_far", "label": "熔核平射狙击流 (spread2+quake3+ignite2+flat3+far3+core1=19pt)", "ranks": {"spread": 2, "quake": 3, "ignite": 2, "flat": 3, "far": 3, "core": 1}}
        ],
        "cpp_notes": [
            "moltenCore 3.0s charge timer starts at Raising spawn (~2.05s hover after gather), gives +25% damage, +20% radius, and boosts quake aftershock by +25%.",
            "quake aftershock triggers 0.6s after impact at (10%+15%*rank)=25/40/55% damage, can crit, re-applies burns.",
            "wildfire triggers on burning target kill (4.0/5.5m, 25/45% live Fireball damage, 0.35 falloff, recursion depth<2)."
        ]
    },
    "fireTornado": {
        "school": "fire",
        "tier": 2,
        "role": "moving_zone_dot_cc",
        "requires_staff": True,
        "damage_type": "UFireTornadoDamage",
        "is_magic": True,
        "is_fire": True,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "two_step_hover_zone",
            "gather_sec_div_cs": 0.95,
            "release_staff_sec_div_cs": 0.38,
            "hover_max_sec": 30.0,
            "cd_starts_at": "release",
            "note": "Hover cancel/staff swap refunds full PaidMana and clears CD."
        },
        "base_formulas": {
            "damage_expr": "floor(floor(18 + 2.5*(L-1) + Matk*(3.2 + 0.16*(L-1))) * Impl * StaffDmgFactor)",
            "radius_cm_expr": "Lerp(160, 320, (L-1)/19)",
            "distance_cm_expr": "Lerp(1200, 2400, (L-1)/19) * (1 + StaffRangePct) * MagicRangeMul",
            "move_speed_cm_s": 400.0,
            "duration_sec_expr": "DistanceCM / MoveSpeedCM (base Lv1=3.0s, Lv20=6.0s; scales with StaffRange, BlueMage +50%, and infernoCore 0.85x speed!)",
            "tick_interval_sec": 0.4,
            "max_ticks_stationary_expr": "1 + floor((Duration - 1e-4)/0.4)",
            "realistic_moving_ticks_1t": "Target hit count depends on target movement / obstacle wall pin; simulate BOTH realistic open-field pass-through (3-5 ticks base, 5-8 with slow/pull) AND pinned/boss-wall max ticks (100% duration)!",
            "mana_base_expr": "75 + floor(45*(L-1)/19)",
            "cooldown_base_expr": "20 - floor(4*(L-1)/19)",
            "base_toughness_rule": "AppliedHP * 1.25 * (1 - ImpactRes); blastShock passes 180/320 as arg3 FixedBaseDamage (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelFireTornadoModel.cpp",
            "Source/FPSGAME/Skills/FPSFireTornadoComponent.cpp",
            "Source/FPSGAME/Skills/FPSFireTornado.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "inferno_burn_detonate", "label": "炼狱引燃终爆流 (cinderStack3+searingHeat2+endBlast3+blastShock2+infernoCore1+heatDrag3=20pt)", "ranks": {"cinderStack": 3, "searingHeat": 2, "endBlast": 3, "blastShock": 2, "infernoCore": 1, "heatDrag": 3}},
            {"id": "vortex_pull_control", "label": "聚引控场灼烧流 (cinderStack3+searingHeat1+heatDrag4+vortexPull3+endBlast2+infernoCore1=20pt)", "ranks": {"cinderStack": 3, "searingHeat": 1, "heatDrag": 4, "vortexPull": 3, "endBlast": 2, "infernoCore": 1}}
        ],
        "cpp_notes": [
            "Duration = Distance / MoveSpeed: Blue Mage +50% castRange and Staff +25% range secretly inflate duration & total ticks; infernoCore -15% speed inflates duration by +17.65%.",
            "infernoCore adds floor(min(BurnCount, 12) * Matk * 0.55) pre-mitigation to EndBlast without consuming burns, and sets min EndBlast% = 140%.",
            "blastShock passes FixedBaseDamage=180/320 as arg3, replacing AppliedHP*1.25 poise."
        ]
    },
    "flameArmor": {
        "school": "fire",
        "tier": 2,
        "role": "self_buff_onhit_aura",
        "requires_staff": False,
        "damage_type": "UFireMagicDamage",
        "is_magic": True,
        "is_fire": True,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "instant_self_buff",
            "gather_sec_div_cs": 0.95,
            "cd_starts_at": "release",
            "note": "Staff modifiers snapshot at cast time even if player swaps to melee/gun afterwards."
        },
        "base_formulas": {
            "weapon_onhit_damage_expr": "floor(floor(10 + 2.5*L + Matk*(0.35 + 0.06*L) + Int*(0.35 + 0.06*L)) * StaffDmgFactor)",
            "aura_tick_damage_expr": "floor(floor(5 + 2*L + Matk*(0.12 + 0.03*L) + Int*(0.12 + 0.03*L)) * StaffDmgFactor)",
            "aura_radius_cm_expr": "(130 + 6*L) * 1.5",
            "duration_sec_expr": "12 + floor(18*(L-1)/19)",
            "tick_interval_sec": 0.5,
            "aura_ticks_expr": "floor(Duration / 0.5)",
            "assumed_weapon_hits_per_sec": "Simulate at 2.0 hits/s (melee/pistol) AND 8.0 hits/s (AR/LMG fast-firing gun) because weapon bonus has ZERO ICD!",
            "mana_base_expr": "40 + floor(40*(L-1)/19)",
            "cooldown_base_expr": "60.0 (flat all levels; lastingEmber subtracts 4*rank BEFORE %CDR)",
            "base_toughness_rule": "AppliedHP * 1.25 * (1 - ImpactRes); cinderSunder (45/80) & cinderDetonateCore (180) use arg3 FixedBaseDamage (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelFireMagicModel.cpp",
            "Source/FPSGAME/Skills/FPSFireMagicComponent.cpp",
            "Source/FPSGAME/Skills/ColdSteelSkillModel.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "cinder_detonate_melee", "label": "余烬引爆魔战流 (blazingEdge3+cinderSunder2+searingRing2+emberMire2+cinderDetonateCore1+lastingEmber3=20pt)", "ranks": {"blazingEdge": 3, "cinderSunder": 2, "searingRing": 2, "emberMire": 2, "cinderDetonateCore": 1, "lastingEmber": 3}},
            {"id": "eternal_ring_ward", "label": "永燃护体环烧流 (searingRing3+emberMire2+lastingEmber3+flameWard2+blazingEdge2+cinderDetonateCore1=20pt)", "ranks": {"searingRing": 3, "emberMire": 2, "lastingEmber": 3, "flameWard": 2, "blazingEdge": 2, "cinderDetonateCore": 1}}
        ],
        "cpp_notes": [
            "Weapon bonus triggers on EVERY non-magic weapon hit (melee/gun/bow) with NO ICD! Fast-firing firearms (10-12 rps) multiply FlameArmor weapon damage dramatically.",
            "cinderDetonateCore (cost 4, ICD 2.5s/target): consumes up to 3 burns, blasts 3.2m for floor(WeaponDmg*1.40 + Matk*0.25*Consumed) + extends duration +1s (max +6s).",
            "BUG: blazingEdge R1 (0.25) lowers flameWard retaliate burn mul below its default fallback 0.35.",
            "BUG: shield full-absorb (IceArmor/HolyAegis) skips flameWard retaliate."
        ]
    },
    "meteor": {
        "school": "fire",
        "tier": 3,
        "role": "nuke_aoe_cc_ground_dot",
        "requires_staff": True,
        "damage_type": "UFireMagicDamage",
        "is_magic": True,
        "is_fire": True,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "ground_preview_delayed_nuke",
            "release_staff_sec_div_cs": 0.38,
            "impact_delay_sec": 0.65,
            "hover_max_sec": 30.0,
            "cd_starts_at": "release",
            "note": "swiftOrbit cuts impact delay 0.65 -> 0.41s. Hover cancel refunds MP/CD."
        },
        "base_formulas": {
            "impact_damage_expr": "floor(floor(80 + 10*(L-1) + Matk*(20.0 + 1.2*(L-1))) * Impl * StaffDmgFactor)",
            "lava_tick_damage_expr": "floor(floor(10 + 1*(L-1) + Matk*(1.3 + 0.09*(L-1))) * Impl * StaffDmgFactor)",
            "impact_radius_cm_expr": "(420 + 15*L) * 1.5",
            "lava_radius_cm_expr": "(360 + 12*L) * 1.5",
            "lava_duration_sec_expr": "3 + floor(3*(L-1)/19)",
            "lava_tick_interval_sec": 0.5,
            "lava_ticks_expr": "floor(EffectiveDuration / 0.5)",
            "base_burn_stacks": 2,
            "base_burn_sec": 3.5,
            "base_burn_mul": 0.5,
            "edge_falloff": "Lerp(1.0, ImpactEdgeMinRatio(0.5), Dist/Radius)",
            "mana_base_expr": "100 + floor(50*(L-1)/19)",
            "cooldown_base_expr": "32 - floor(4*(L-1)/19)",
            "base_toughness_rule": "Base uses AppliedHP * 1.25; armorShatter (180/320/460) & starfallCore (150) pass arg3 FixedBaseDamage (SEVERE NERF BUG!)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelFireMagicModel.cpp",
            "Source/FPSGAME/Skills/FPSMeteorStrike.cpp",
            "Source/FPSGAME/Skills/FPSMeteorStrike.h"
        ],
        "spec_archetypes_20pt": [
            {"id": "starfall_shatter_nuke", "label": "星陨碎甲爆发流 (cataclysmBlast3+armorShatter3+scorchedEarth3+magmaMire1+starfallCore1+swiftOrbit3=20pt)", "ranks": {"cataclysmBlast": 3, "armorShatter": 3, "scorchedEarth": 3, "magmaMire": 1, "starfallCore": 1, "swiftOrbit": 3}},
            {"id": "starfall_reflux_cycle", "label": "星陨回涌循环流 (cataclysmBlast2+armorShatter2+scorchedEarth2+swiftOrbit3+astralReflux2+starfallCore1+magmaMire1=20pt)", "ranks": {"cataclysmBlast": 2, "armorShatter": 2, "scorchedEarth": 2, "swiftOrbit": 3, "astralReflux": 2, "starfallCore": 1, "magmaMire": 1}}
        ],
        "cpp_notes": [
            "starfallCore adds 3 shards (0.35/0.70/1.05s) each dealing 35% of impact damage + 2 burn stacks + armorShatter FireVuln (+28%), and extends lava +1.5s (+3 ticks). Single target locked by all 3 shards takes +105% direct impact damage!",
            "astralReflux refunds up to 6 * 1.5s = 9s CD & 48 MP on multi-target main impact.",
            "CRITICAL BUG: armorShatter passes FixedBaseDamage=460 as arg3, nerfing Meteor's massive base AppliedHP*1.25 toughness!"
        ]
    },
    "dragonBreath": {
        "school": "fire",
        "tier": 4,
        "role": "channeled_cone_beam",
        "requires_staff": True,
        "damage_type": "UFireMagicDamage",
        "is_magic": True,
        "is_fire": True,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "channeled_cone",
            "release_staff_sec_div_cs": 0.38,
            "channel_duration_sec_expr": "6 + floor(2*(L-1)/19) (+3s deepBreath R3)",
            "cd_starts_at": "release",
            "note": "Continuous channel; dragonScale refunds RemainingRatio*0.35/0.60 CD on early cancel."
        },
        "base_formulas": {
            "tick_damage_expr": "floor(floor(25 + 3*(L-1) + Matk*(3.4 + 0.24*(L-1))) * Impl * StaffDmgFactor)",
            "radius_cm_expr": "Lerp(1000, 3000, (L-1)/19) (IGNORES StaffRange & BlueMage MagicRangeMul!)",
            "arc_degrees": 90.0,
            "duration_sec_expr": "6 + floor(2*(L-1)/19)",
            "tick_interval_sec": 0.5,
            "focused_core_tick_interval_sec": 0.35,
            "ticks_base_expr": "floor(Duration / 0.5) (Lv1=12, Lv20=16)",
            "ticks_focused_core_expr": "1 + floor((Duration - 1e-4) / 0.35) (8s=23, 11s=32 ticks!)",
            "mana_base_expr": "160 + floor(60*(L-1)/19)",
            "cooldown_base_expr": "45 - floor(7*(L-1)/19)",
            "base_toughness_rule": "AppliedHP * 1.25; dragonPressure passes 50/90 as arg3 FixedBaseDamage (SEVERE NERF BUG!)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelFireMagicModel.cpp",
            "Source/FPSGAME/Skills/FPSDragonBreath.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "focused_melt_boss", "label": "聚束熔甲对单流 (thermalRamp3+armorMelt3+deepBreath3+dragonScale2+focusedCore1=19pt)", "ranks": {"thermalRamp": 3, "armorMelt": 3, "deepBreath": 3, "dragonScale": 2, "focusedCore": 1}},
            {"id": "wide_sweep_cleave", "label": "广域吐息清场流 (thermalRamp3+armorMelt2+wideSweeping3+dragonPressure2+deepBreath3+focusedCore1=20pt)", "ranks": {"thermalRamp": 3, "armorMelt": 2, "wideSweeping": 3, "dragonPressure": 2, "deepBreath": 3, "focusedCore": 1}}
        ],
        "cpp_notes": [
            "focusedCore central ±18°: interval 0.35s (+42.9% tick rate), *1.25x damage, +20% MagicPen, +2 ramp stacks/hit up to 10 stacks (+100% ramp with thermalRamp R3) -> multiplicative 1.25 * 2.00 = 2.50x per tick at 2.86 ticks/s!",
            "armorMelt grants +18% crit & 38% MagicResistanceShred from 3rd/4th hit onwards.",
            "BUG: Ignores MagicRangeMultiplier() & Staff magicRangePercent completely; dragonPressure arg3 toughness nerf."
        ]
    },
    "iceSpike": {
        "school": "ice",
        "tier": 1,
        "role": "multi_projectile_volley_sniper",
        "requires_staff": False,
        "damage_type": "UIceSpikeDamage",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Blade",
        "attack_form_power": 1.0,
        "can_crit": True,
        "can_headshot_weakpoint_crit": True,
        "level_index_damage": "L",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "two_step_hover_volley",
            "gather_sec_div_cs": 0.95,
            "release_palm_sec_div_cs": 0.2267,
            "release_staff_sec_div_cs": 0.38,
            "lance_charge_sec": 1.2,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "per_spike_damage_expr": "floor(floor(21 + 3.5*L + Matk*(1.4 + 0.2917*L)) * StaffDmgFactor * Impl)",
            "spike_count_expr": "clamp(2 + floor((L-1)/5) + StaffIceSpikeCountDelta + SpecExtra, 1, 32) (Lv1=2, Lv6=3, Lv11=4, Lv16-20=5)",
            "mana_base_expr": "30 + 2*(L-1)",
            "cooldown_base_expr": "max(8.0, Lerp(12.0, 8.0, (L-1)/19.0)) (CDR CAN drop below 8.0s with or without staff)",
            "base_toughness_rule": "AppliedHP * 1.0 * (1 - BladeRes); deadeyeFrost (70/120) & glacialLanceCore (320) use arg3 FixedBaseDamage (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelIceSpikeModel.cpp",
            "Source/FPSGAME/Skills/FPSIceSpikeComponent.cpp",
            "Source/FPSGAME/Skills/FPSIceSpikeVolley.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "glacial_lance_headshot", "label": "极冰贯枪爆头狙杀流 (extraShards2+glacialRail3+deadeyeFrost2+frostbite2+brittleShatter3+glacialLanceCore1=20pt)", "ranks": {"extraShards": 2, "glacialRail": 3, "deadeyeFrost": 2, "frostbite": 2, "brittleShatter": 3, "glacialLanceCore": 1}},
            {"id": "piercing_shatter_volley", "label": "穿透碎冰齐射流 (extraShards2+piercingVolley2+frostbite3+brittleShatter3+glacialRail2+glacialLanceCore1=20pt)", "ranks": {"extraShards": 2, "piercingVolley": 2, "frostbite": 3, "brittleShatter": 3, "glacialRail": 2, "glacialLanceCore": 1}}
        ],
        "cpp_notes": [
            "Total volley DPH = Count * PerSpikeDamage! At Lv20 base = 5 * (91 + 7.234*Matk) = 455 + 36.17*Matk! With Frozen Crystal (+1) + extraShards R2 (+2) = 8 spikes (728 + 57.87*Matk), and glacialLanceCore fuses into 1.25x = 10x single-spike DPH (910 + 72.34*Matk BEFORE brittleShatter +52.5% and headshot +45% crit damage)!",
            "QUIRK: Staff iceDamagePercent (+25%) requires HasStaffSpecialty('ice') on iceSpike, unlike blizzard/absoluteZero.",
            "deadeyeFrost refunds 2.5s CD & 20 MP once per volley on headshot."
        ]
    },
    "iceWall": {
        "school": "ice",
        "tier": 2,
        "role": "utility_barrier_physical_slam_shatter",
        "requires_staff": True,
        "damage_type": "Physical(slam) / UIceSpikeDamage(thorns,shatter)",
        "is_magic": False,
        "is_fire": False,
        "attack_form": "Impact(slam) / Blade(thorns,shatter)",
        "attack_form_power": 1.25,
        "can_crit": False,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "two_step_hover_placement",
            "gather_sec_div_cs": 0.95,
            "release_staff_sec_div_cs": 0.38,
            "land_delay_sec": 0.14,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "slam_damage_expr": "floor(floor(80 + 12*(L-1) + (Int+Wis)*(3.5 + 0.35*(L-1))) * (1 + Chain*StaffChainPct)) (NO Matk, NO StaffMagicDmg/IceDmg, NO Crit!)",
            "wall_hp_expr": "300 + 50*(L-1)",
            "duration_sec_expr": "10 + 0.5*(L-1)",
            "mana_base_expr": "100.0 (flat all levels)",
            "cooldown_base_expr": "30.0 (flat all levels; tacticalCover subtracts 4/8s BEFORE %CDR)",
            "base_toughness_rule": "Slam physical AppliedHP * 1.25; glacierCrush(120/220/320), thornedFrost(40/75), shatterBastionCore(220) use arg3 FixedBaseDamage (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelIceWallModel.cpp",
            "Source/FPSGAME/Skills/FPSIceWall.cpp",
            "Source/FPSGAME/Skills/IceWallCombat.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "shatter_bastion_combo", "label": "碎壁冰爆控制流 (glacierCrush3+frostShockwave3+permafrostBulwark2+thornedFrost2+shatterBastionCore1+bitterFog2=20pt)", "ranks": {"glacierCrush": 3, "frostShockwave": 3, "permafrostBulwark": 2, "thornedFrost": 2, "shatterBastionCore": 1, "bitterFog": 2}},
            {"id": "tactical_mana_fortress", "label": "战术回蓝壁垒流 (permafrostBulwark3+thornedFrost2+bitterFog3+tacticalCover2+glacierCrush3+shatterBastionCore1=20pt)", "ranks": {"permafrostBulwark": 3, "thornedFrost": 2, "bitterFog": 3, "tacticalCover": 2, "glacierCrush": 3, "shatterBastionCore": 1}}
        ],
        "cpp_notes": [
            "UNIQUE SCALING: Uses Int+Wis ONLY (completely ignores Matk, staff magicDamagePercent/iceDamagePercent, MagicPen, and Crit!).",
            "BUG: tacticalCover MP regen (5 MP/s) stacks across up to 4 active walls -> 20 MP/s! Also skips friendly NPCs.",
            "shatterBastionCore caster-destroyed blast deals 200% magic damage in 5m and checks Chill>=8 AFTER adding 6 chill (so >=2 pre-chill freezes!)."
        ]
    },
    "iceArmor": {
        "school": "ice",
        "tier": 2,
        "role": "defensive_buff_shield_thorns_nova",
        "requires_staff": False,
        "damage_type": "UIceSpikeDamage(spec hits)",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Blade",
        "attack_form_power": 1.0,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "instant_self_buff",
            "gather_sec_div_cs": 0.95,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "phys_def_expr": "floor(18 + 2*(L-1) + 0.20*Matk)",
            "magic_def_expr": "floor(5 + 0.5*(L-1) + 0.05*Matk)",
            "duration_sec_expr": "12 + floor(12*(L-1)/19)",
            "pulse_interval_sec": 2.0,
            "mana_base_expr": "30 + 1.2*(L-1)",
            "cooldown_base_expr": "32 - floor(4*(L-1)/19) (enduringFrost subtracts 2.5*rank BEFORE %CDR)",
            "base_damage_expr": "0 base damage; damage comes from glacialThorns, frostbindChill pulse, and shatterAegisCore 5.5m nova (floor(1.10*Matk + 1.50*PhysDef)).",
            "base_toughness_rule": "glacialThorns(70/130), frostbindChill(60/110), shatterAegisCore(260) use arg3 FixedBaseDamage (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelIceArmorModel.cpp",
            "Source/FPSGAME/Skills/FPSIceArmorComponent.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "shatter_aegis_recast_nova", "label": "碎盾新星循环流 (permafrostPlate3+glacialThorns2+enduringFrost3+frostRecovery2+shatterAegisCore1+bitterAura2=20pt)", "ranks": {"permafrostPlate": 3, "glacialThorns": 2, "enduringFrost": 3, "frostRecovery": 2, "shatterAegisCore": 1, "bitterAura": 2}},
            {"id": "frostbind_aura_tank", "label": "寒气脉冲控场流 (permafrostPlate2+bitterAura3+frostbindChill2+enduringFrost3+frostRecovery2+shatterAegisCore1=20pt)", "ranks": {"permafrostPlate": 2, "bitterAura": 3, "frostbindChill": 2, "enduringFrost": 3, "frostRecovery": 2, "shatterAegisCore": 1}}
        ],
        "cpp_notes": [
            "EXPLOIT: Lv20 + enduringFrost R3 has Duration 33s > Base CD 20.5s BEFORE %CDR or frostRecovery (-8.4s)! Recasting while active triggers shatterAegisCore 5.5m nova & refreshes full frost shield every ~5-10s!",
            "STAFF GAP: Ignores staff magicDamagePercent, iceDamagePercent, ApplyCriticalStats, chainSpell, MagicImplementMult; hardcodes MagicPen = 0."
        ]
    },
    "blizzard": {
        "school": "ice",
        "tier": 3,
        "role": "sustained_aoe_zone_cc",
        "requires_staff": True,
        "damage_type": "UBlizzardDamage",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Blade",
        "attack_form_power": 1.0,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "two_step_hover_zone",
            "gather_sec_div_cs": 0.95,
            "release_staff_sec_div_cs": 0.38,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "tick_damage_expr": "floor(floor(12 + 1*(L-1) + Matk*(1.6 + 0.12*(L-1))) * Impl * StaffDmgFactor)",
            "radius_cm_expr": "(200 + 8*L) * 1.5",
            "duration_sec_expr": "5 + floor(5*(L-1)/19)",
            "tick_interval_sec": 0.5,
            "ticks_expr": "floor(Duration / 0.5) (Lv1=10, Lv20=20; endlessWinter R3=29 ticks)",
            "mana_base_expr": "150.0 (flat all levels)",
            "cooldown_base_expr": "40 - floor(5*(L-1)/19)",
            "base_toughness_rule": "AppliedHP * 1.0; hypothermia(25/45/65) & eyeOfStormCore spire(160) use arg3 FixedBaseDamage (SEVERE NERF BUG!)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelBlizzardModel.cpp",
            "Source/FPSGAME/Skills/FPSBlizzardZone.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "eye_spire_hypothermia", "label": "风眼冰锥失温流 (deepFreeze3+hypothermia3+expansiveFront2+heavyHail2+eyeOfStormCore1+endlessWinter2=20pt)", "ranks": {"deepFreeze": 3, "hypothermia": 3, "expansiveFront": 2, "heavyHail": 2, "eyeOfStormCore": 1, "endlessWinter": 2}},
            {"id": "endless_reflux_zone", "label": "永冬回涌持续流 (deepFreeze2+hypothermia2+endlessWinter3+frostReflux2+expansiveFront2+heavyHail1+eyeOfStormCore1=20pt)", "ranks": {"deepFreeze": 2, "hypothermia": 2, "endlessWinter": 3, "frostReflux": 2, "expansiveFront": 2, "heavyHail": 1, "eyeOfStormCore": 1}}
        ],
        "cpp_notes": [
            "eyeOfStormCore spawns giant glacier spires at t=0.70s then every 1.5s (10s=7 spires, 14.5s=10 spires), each dealing 240% (320% if frozen) tick damage in 2.6m + 4 chill + pulls enemies inward.",
            "heavyHail adds +28% damage, +16% crit, and 2.4m 85% non-crit splash on crit.",
            "frostReflux refunds up to 6 * (2.0s CD + 14 MP) = 12s CD & 84 MP."
        ]
    },
    "absoluteZero": {
        "school": "ice",
        "tier": 4,
        "role": "channeled_pbaoe_nuke_shatter",
        "requires_staff": True,
        "damage_type": "UAbsoluteZeroDamage(magic) + UAbsoluteZeroShatterDamage(physical)",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Blade(wave) / Impact(shatter,shards)",
        "attack_form_power": 1.0,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "channeled_pbaoe_nova",
            "channel_sec_expr": "(bIceArmor ? 1.1 : 1.5) * rapidCondenseMul / max(0.25, CastSpeed)",
            "recover_sec": 0.44,
            "wave_expand_sec": 0.35,
            "wave2_delay_sec": 1.5,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "wave_damage_expr": "floor(floor(90 + 12*(L-1) + Matk*(16.0 + 1.15*(L-1))) * DamageFactor) * (1 + min(ChillCap, PriorChill*ChillPerStack))",
            "shatter_damage_expr": "floor(floor(40 + 6*(L-1) + Matk*(6.0 + 0.45*(L-1))) * DamageFactor) (PHYSICAL, NO crit, gets Frozen 1.5x!)",
            "wall_shard_damage_expr": "floor(floor(25 + 4*(L-1) + Matk*(2.2 + 0.18*(L-1))) * DamageFactor) (PHYSICAL, 4..24 shards, first 6 full dmg then 0.25x)",
            "radius_cm_expr": "1000 + 30*(L-1) (IGNORES StaffRange & MagicRangeMul)",
            "mana_base_expr": "150 + 3*(L-1)",
            "cooldown_base_expr": "42 - floor(7*(L-1)/19)",
            "base_toughness_rule": "Primary wave fixed 380 (+210 glacialExpanse) / wave2 fixed 220; Shatter & Shards use uncapped AppliedHP * 1.25!"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelAbsoluteZeroModel.cpp",
            "Source/FPSGAME/Skills/FPSAbsoluteZeroComponent.cpp",
            "Source/FPSGAME/Skills/FPSAbsoluteZeroNova.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "dual_collapse_shatter", "label": "双坍碎冰核爆流 (chillAmplify3+shatterExecution3+rapidCondense3+glacialBastion2+dualCollapseCore1+glacialExpanse1=20pt)", "ranks": {"chillAmplify": 3, "shatterExecution": 3, "rapidCondense": 3, "glacialBastion": 2, "dualCollapseCore": 1, "glacialExpanse": 1}},
            {"id": "wall_barrage_detonate", "label": "爆墙碎砾联动流 (chillAmplify2+shatterExecution3+glacialExpanse3+wallBarrage2+dualCollapseCore1+rapidCondense2=20pt)", "ranks": {"chillAmplify": 2, "shatterExecution": 3, "glacialExpanse": 3, "wallBarrage": 2, "dualCollapseCore": 1, "rapidCondense": 2}}
        ],
        "cpp_notes": [
            "dualCollapseCore Wave 1 chills targets (16 inner / 12 outer with chillAmplify R3) so Wave 2 (1.5s later, 75% wave dmg * up to 2.15x chill bonus) AUTOMATICALLY triggers Absolute Shatter (180% ShatterDamage with shatterExecution R3 + 50% ArmorPen + 35% PhysVuln) even from 0 prior chill!",
            "glacialBastion refunds up to 6 * (2.5s CD + 16 MP) = 15s CD & 96 MP.",
            "BUG: wallBarrage 3.2m detonation blast lacks LOS/wall occlusion check."
        ]
    },
    "lightningStrike": {
        "school": "storm",
        "tier": 1,
        "role": "instant_chain_overload_cc",
        "requires_staff": False,
        "damage_type": "ULightningDamage",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "instant_release",
            "release_palm_sec_div_cs": 0.2267,
            "release_staff_sec_div_cs": 0.38,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "damage_expr": "floor(floor(20 + 10*L + Matk*(1.15 + 0.25*L) + Int*(1.0 + 0.25*L)) * StaffDmgFactor * Impl)",
            "overload_damage_expr": "floor(20 + 1.2*Matk + 1.2*Int) (level-independent, NO StaffDmgFactor)",
            "chain_targets_expr": "clamp(1 + floor((L-1)/5) + StaffChainDelta + SpecArcRelay, 1, 16) (Lv1=1, Lv6=2, Lv11=3, Lv16-20=4)",
            "chain_decay": 0.10,
            "mana_base_expr": "30.0 (flat all levels)",
            "cooldown_base_expr": "12.0 (flat all levels; farReach subtracts 1*rank BEFORE %CDR)",
            "base_toughness_rule": "AppliedHP * 1.25; surgeConduct passes 80/150 as arg3 FixedBaseDamage (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelLightningModel.cpp",
            "Source/FPSGAME/Skills/FPSLightningComponent.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "voltaic_bounce_reflux", "label": "回弹零冷过载流 (arcRelay3+surgeConduct2+highVoltage2+superconduct2+farReach3+staticReflux2+voltaicBounceCore1=23->trim to 20pt: arcRelay2+surgeConduct2+highVoltage2+superconduct1+farReach3+staticReflux2+voltaicBounceCore1=20pt)", "ranks": {"arcRelay": 2, "surgeConduct": 2, "highVoltage": 2, "superconduct": 1, "farReach": 3, "staticReflux": 2, "voltaicBounceCore": 1}},
            {"id": "superconduct_overload_dps", "label": "超导过载连环流 (arcRelay3+surgeConduct2+highVoltage3+superconduct3+voltaicBounceCore1+farReach1=20pt)", "ranks": {"arcRelay": 3, "surgeConduct": 2, "highVoltage": 3, "superconduct": 3, "voltaicBounceCore": 1, "farReach": 1}}
        ],
        "cpp_notes": [
            "CRITICAL INFINITE-LOOP RISK: farReach R3 -> 9s base CD; staticReflux R2 refunds up to 4 * 2.0s = 8.0s CD & 56 MP -> at >=12% gear CDR, 0.0s instant reset costing NET 0 MP (refund > 30 MP cost)!",
            "voltaicBounceCore bounces between 2+ targets (0.75x hop, retaining surgeConduct +12%/hop ramp!) OR drops 140% Sky Thunder on lone target after 0.28s.",
            "Overload cascades recursively up to 12 overloads/cast."
        ]
    },
    "stormDomain": {
        "school": "storm",
        "tier": 2,
        "role": "mobile_or_anchored_aura_chain_synergy",
        "requires_staff": True,
        "damage_type": "ULightningDamage",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "instant_release_aura",
            "release_staff_sec_div_cs": 0.38,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "bolt_damage_expr": "floor(floor(20 + 3*(L-1) + Matk*(2.2 + 0.16*(L-1))) * StaffDmgFactor * Impl)",
            "radius_cm_expr": "(440 + 16*L) * 1.5 * StaffRange (IGNORES BlueMage MagicRangeMul)",
            "duration_sec_expr": "10 + floor(3*(L-1)/19)",
            "strike_interval_sec": 0.9,
            "ticks_expr": "1 + floor(Duration / StrikeSeconds) (Lv1=12, Lv20=15 base; up to ~40+ with Beacon/Resonance)",
            "chain_targets_expr": "2 + floor((L-1)/8) (Lv1=2, Lv9=3, Lv17-20=4)",
            "chain_decay": 0.30,
            "mana_base_expr": "80 + floor(40*(L-1)/19)",
            "cooldown_base_expr": "30.0 (flat all levels; eyeOfStorm subtracts 4/8s BEFORE %CDR)",
            "base_toughness_rule": "AppliedHP * 1.25; staticPressure passes 80/140/200 as arg3 FixedBaseDamage on Bolt 0 Hop 0 only (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelElectricMagicModel.cpp",
            "Source/FPSGAME/Skills/FPSElectricMagicComponent.cpp",
            "Source/FPSGAME/Skills/FPSStormDomainNetwork.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "conduit_resonance_core_dps", "label": "引雷共鸣核心流 (tempestCanopy3+forkedSquall2+staticPressure3+overloadCatalyst2+conduitResonanceCore1+stormStride2=19pt)", "ranks": {"tempestCanopy": 3, "forkedSquall": 2, "staticPressure": 3, "overloadCatalyst": 2, "conduitResonanceCore": 1, "stormStride": 2}},
            {"id": "storm_beacon_core_perm", "label": "风暴灯塔永续流 (tempestCanopy3+forkedSquall2+stormStride3+eyeOfStorm2+stormBeaconCore1+staticPressure3=20pt)", "ranks": {"tempestCanopy": 3, "forkedSquall": 2, "stormStride": 3, "eyeOfStorm": 2, "stormBeaconCore": 1, "staticPressure": 3}}
        ],
        "cpp_notes": [
            "ONLY magic skill with 2 mutually exclusive cores (stormDomainCore: conduitResonanceCore vs stormBeaconCore).",
            "PERMANENT >100% UPTIME AT 0% GEAR CDR: eyeOfStorm R2 -> 22s base CD - 10s reflux = 12s CD vs 22.3s (Resonance) or 20.5s (Beacon) duration!",
            "conduitResonanceCore grants +20% global electric crit & 115% resonance bolt every 0.5s on any electric hit (NO radius check -> procs at 54m+ ThunderLance range!).",
            "stormBeaconCore anchors cloud: +3s duration, 1.35x strike rate (0.493s interval), + 6m 220% finale blast.",
            "Overload in StormDomain does NOT cascade Electrified."
        ]
    },
    "lightningHaste": {
        "school": "storm",
        "tier": 2,
        "role": "utility_action_speed_crit_buff",
        "requires_staff": False,
        "damage_type": "ULightningDamage(blinkArcCore only)",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "instant_self_buff",
            "gather_sec_div_cs": 0.95,
            "cd_starts_at": "release",
            "note": "Cannot recast while active; cooldown ticks during buff."
        },
        "base_formulas": {
            "move_bonus_expr": "0.10 + 0.01*(L-1)",
            "action_bonus_expr": "0.05 + 0.005*(L-1) (multiplies ALL spell castSpeed, ThunderLance charge speed, gun RoF/reload, melee attack speed!)",
            "duration_sec_expr": "20 + 0.5*(L-1)",
            "mana_base_expr": "40 + 2*(L-1)",
            "cooldown_base_expr": "50.0 (flat; sustainedCurrent subtracts 4*rank BEFORE %CDR)",
            "blink_arc_damage_expr": "Dodge(1.2s ICD): floor(45 + 0.75*Matk) 3.8m AoE; Kill: floor(35 + 0.65*Matk) 5.5m zap",
            "base_toughness_rule": "AppliedHP * 1.25"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelLightningHasteModel.cpp",
            "Source/FPSGAME/Skills/FPSLightningHasteComponent.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "surge_crit_blink_arc", "label": "超频暴击闪弧流 (staticWeapon3+thunderMomentum2+sustainedCurrent3+phaseShield2+blinkArcCore1+voltVelocity2=20pt)", "ranks": {"staticWeapon": 3, "thunderMomentum": 2, "sustainedCurrent": 3, "phaseShield": 2, "blinkArcCore": 1, "voltVelocity": 2}},
            {"id": "max_speed_uptime", "label": "永续极速赋能流 (voltVelocity3+flashStep2+staticWeapon3+sustainedCurrent3+phaseShield2+thunderMomentum1=20pt)", "ranks": {"voltVelocity": 3, "flashStep": 2, "staticWeapon": 3, "sustainedCurrent": 3, "phaseShield": 2, "thunderMomentum": 1}}
        ],
        "cpp_notes": [
            "PERMANENT >100% UPTIME AT 0% GEAR CDR: Lv20 sustainedCurrent R3 = 40s (+9s kill extend = 49s) duration vs 38s CD (down to 15.5s with phaseShield dodge refunds).",
            "Global DPS multiplier for ALL spells/weapons: +12% CritChance, +24% CritDamage, +41% ActionSpeed (14.5% base + 9% voltVelocity + 17.5% thunderMomentum 5 stacks)!",
            "CRITICAL BUG: blinkArcCore ignores AddElectrified bool return -> hitting 5 stacks wipes Electrified with ZERO Overload damage & ZERO stun! Also core costs 4 pts (vs 3 for other cores)."
        ]
    },
    "thunderLance": {
        "school": "storm",
        "tier": 3,
        "role": "charged_railgun_pierce_sniper",
        "requires_staff": True,
        "damage_type": "ULightningDamage",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": True,
        "level_index_damage": "L-1",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "charged_beam_sniper",
            "release_staff_sec_div_cs": 0.38,
            "min_charge_sec_div_as": 0.5,
            "max_charge_sec_div_as": 2.5,
            "overcharge_sec_wallclock": 1.0,
            "cd_starts_at": "release",
            "note": "MaxCharge scaled by ActionSpeed & rapidCapacitor (-38%); Overcharge 1.0s is wall-clock."
        },
        "base_formulas": {
            "base_damage_expr": "floor(floor(80 + 12*(L-1) + Matk*(18.0 + 1.25*(L-1))) * StaffDmgFactor * Impl)",
            "final_hit_expr": "floor(BaseDamage * Ratio(1.0) * 1.30 * OverchargeMul(1.0..1.35) * PierceMul * (1 + ElectrifiedStacks * StackDamage(0.10..0.22)))",
            "range_cm_expr": "(3600 + 60*L) * 1.5 * StaffRange * MagicRangeMul + SpecWideRailCM",
            "mana_base_expr": "120 + floor(35*(L-1)/19)",
            "cooldown_base_expr": "32 - floor(4*(L-1)/19)",
            "base_toughness_rule": "AppliedHP * 1.25; pierceSurge passes 160/300 as arg3 FixedBaseDamage (SEVERE NERF BUG!)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelElectricMagicModel.cpp",
            "Source/FPSGAME/Skills/FPSElectricMagicComponent.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "overcharge_sniper_one_shot", "label": "超载爆头穿甲狙击流 (voltAmplify3+railSunder3+rapidCapacitor3+arcReflux2+mobileOverchargeCore1+wideRail1=20pt)", "ranks": {"voltAmplify": 3, "railSunder": 3, "rapidCapacitor": 3, "arcReflux": 2, "mobileOverchargeCore": 1, "wideRail": 1}},
            {"id": "pierce_surge_line_cleave", "label": "贯涌穿列清场流 (wideRail3+pierceSurge2+voltAmplify2+railSunder2+rapidCapacitor3+mobileOverchargeCore1=20pt)", "ranks": {"wideRail": 3, "pierceSurge": 2, "voltAmplify": 2, "railSunder": 2, "rapidCapacitor": 3, "mobileOverchargeCore": 1}}
        ],
        "cpp_notes": [
            "EXTREME SINGLE-SHOT DPH CEILING: Lv20 Base (308 + 41.75*Matk) * 1.30 (full charge) * 1.35 (overcharge) * (1 + 4*0.22 = 1.88 on 4 Electrified stacks; up to 3.20x at 10 stacks!) * (1 + 42% MagicPen + 30% Shred) * guaranteed headshot crit (+65% CritDmgBonus from railSunder R3)!",
            "0s CD RISK: Lv20 28s - 6s arcReflux = 22s, refunds up to 12s (headshot+kill on 1 enemy = 2 triggers!) -> 0s CD at >=46% gear CDR.",
            "Overload does not cascade and overload splash kills don't trigger arcReflux."
        ]
    },
    "thunderJudgment": {
        "school": "storm",
        "tier": 4,
        "role": "multi_stage_ultimate_zone_detonation",
        "requires_staff": True,
        "allows_thunder_hammer": True,
        "damage_type": "UThunderJudgmentDamage",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L-1",
        "level_index_radius": "L-1",
        "cast_phase": {
            "mode": "two_step_hover_3stage_zone",
            "gather_sec_div_cs": 0.95,
            "release_staff_sec_div_cs": 0.38,
            "hammer_cast_sec": 0.0,
            "verdict_delay_sec_base": 4.40,
            "eternal_core_extra_sec": 3.0,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "barrage_damage_expr": "floor(floor(30 + 4*(L-1) + Matk*(3.2 + 0.20*(L-1))) * Impl * StaffDmgFactor)",
            "verdict_damage_expr": "floor(floor(110 + 14*(L-1) + Matk*(17.5 + 1.25*(L-1))) * Impl * StaffDmgFactor)",
            "stage1_web_damage_expr": "floor(BarrageDamage * 0.15) + 2 Electrified",
            "stage2_waves": 5,
            "stage2_max_hits_per_target": "5 (once per wave max; each adds +2 Electrified -> triggers Overload at 5 stacks!)",
            "stage3_verdict_expr": "floor(VerdictDamage * (bInner ? 1.0 : 0.70) * (1 + min(PriorElectrified, 10) * DetonationBonusPerStack(0.12..0.21)))",
            "mana_base_expr": "160 + 3*(L-1)",
            "cooldown_base_expr": "44 - floor(8*(L-1)/19)",
            "base_toughness_rule": "Stage1 fixed 120; Barrage base AppliedHP*1.25 (stormBarrage 60/110 arg3 NERF BUG!); Verdict fixed 450 (+100 Hammer); EternalCore Collapse fixed 200."
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelThunderJudgmentModel.cpp",
            "Source/FPSGAME/Skills/FPSThunderJudgmentComponent.cpp",
            "Source/FPSGAME/Skills/FPSThunderJudgmentZone.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "eternal_verdict_nuke", "label": "永驻神裁核爆流 (conduitDetonation3+divineSunder3+swiftTempest3+stormReflux2+eternalCore1+skyWeb1=20pt)", "ranks": {"conduitDetonation": 3, "divineSunder": 3, "swiftTempest": 3, "stormReflux": 2, "eternalCore": 1, "skyWeb": 1}},
            {"id": "sky_barrage_aoe", "label": "天罗群雷清场流 (skyWeb3+stormBarrage2+conduitDetonation3+divineSunder2+eternalCore1+swiftTempest3=20pt)", "ranks": {"skyWeb": 3, "stormBarrage": 2, "conduitDetonation": 3, "divineSunder": 2, "eternalCore": 1, "swiftTempest": 3}}
        ],
        "cpp_notes": [
            "Total single-target damage = Web(0.15*B) + 5*Barrage + Overloads + Verdict*(up to 3.10x with 10 stacks & conduitDetonation R3 + 50% MagicPen) + EternalCore (4 ticks * 0.35*B + 0.65*Verdict collapse)!",
            "DRIFT: eternalCore 3.0s/0.6s fires 4 ticks (0.6/1.2/1.8/2.4s), skipping 5th tick due to CoreEnd - 0.05 guard.",
            "0s CD RISK: stormReflux R2 refunds up to 15s CD & 96 MP -> 0s CD at >=59% gear CDR (capped by MaxActiveZones=2)."
        ]
    },
    "holyLight": {
        "school": "holy",
        "tier": 2,
        "role": "hybrid_heal_cleanse_undead_smite",
        "requires_staff": False,
        "damage_type": "UHolyLightDamage",
        "is_magic": True,
        "is_fire": False,
        "attack_form": "Impact",
        "attack_form_power": 1.25,
        "can_crit": True,
        "can_headshot_weakpoint_crit": False,
        "level_index_damage": "L",
        "level_index_radius": "L",
        "cast_phase": {
            "mode": "instant_release",
            "release_palm_sec_div_cs": 0.2267,
            "release_powerfist_self_sec_div_cs": 0.26,
            "release_staff_sec_div_cs": 0.38,
            "cd_starts_at": "release"
        },
        "base_formulas": {
            "base_amount_expr": "floor(5 + 5*L + Matk*(0.25 + 0.25*L) + Int*(1.0 + 0.5*L) + Wis*(1.0 + 0.5*L))",
            "heal_expr": "floor(Base * HealFactor) (NO crit, NO chainSpell, NO Impl)",
            "damage_expr": "floor(Base * DamageFactor * Impl)",
            "undead_damage_expr": "floor(Damage * ZombieMul) (Base 2.0x -> 3.0x searingRadiance R3 -> 4.05x with martyrAegisCore!)",
            "mana_base_expr": "30.0 (flat all levels)",
            "cooldown_base_expr": "10 - floor((L-1)/5) (Lv1=10s, Lv6=9s, Lv11=8s, Lv16-20=7s; beaconReach subtracts 0.8*rank BEFORE %CDR)",
            "base_toughness_rule": "AppliedHP * 1.25; searingRadiance passes 120/200/280 as arg3 FixedBaseDamage (BUG)"
        },
        "cpp_files": [
            "Source/FPSGAME/Skills/ColdSteelHolyLightModel.cpp",
            "Source/FPSGAME/Skills/FPSHolyLightComponent.cpp",
            "Source/FPSGAME/Skills/HolyLightTargets.cpp"
        ],
        "spec_archetypes_20pt": [
            {"id": "martyr_smite_loop", "label": "圣裁无限零冷惩戒流 (searingRadiance3+judgmentBrand3+beaconReach3+graceOverflow2+martyrAegisCore1=19pt)", "ranks": {"searingRadiance": 3, "judgmentBrand": 3, "beaconReach": 3, "graceOverflow": 2, "martyrAegisCore": 1}},
            {"id": "martyr_aegis_healer", "label": "净盾殉道辅助治疗流 (radiantMend3+purifyAegis2+beaconReach3+graceOverflow2+martyrAegisCore1+searingRadiance3=20pt)", "ranks": {"radiantMend": 3, "purifyAegis": 2, "beaconReach": 3, "graceOverflow": 2, "martyrAegisCore": 1, "searingRadiance": 3}}
        ],
        "cpp_notes": [
            "CRITICAL P0 BUG: HolyLightTargets.cpp Vitals() cannot target 10 modern Elite/Lord/Boss monsters (FleshHand, HundredEyedSlag, HangingBellM09, SpiralPillarM14, VortexCofferM25, BoundCongregate, M10Mawcrawler, RootCrown, M66, HeQue)!",
            "CRITICAL P0 BUG: HolyLightTargets::IsZombie() misses 5 zombie/undead monsters (SpitterZombie, MinerZombie, LanternMinerZombie, ForemanZombie, InfectedDogMonster)!",
            "CRITICAL INFINITE-LOOP BUG: Lv20 CD 7s - beaconReach R3 2.4s = 4.6s; at >=15% gear CDR (3.91s) - graceOverflow R2 4.0s refund = 0.0s CD costing NET 1 MP (floor(30*0.70) - 20 = 1 MP) -> machine-gun 2.6 casts/s (or 5+ casts/s with haste/spellbook)!",
            "Skill-tree slot note: currently placed at col=1 (II · 中级) with characterLevel=15 instead of col=0."
        ]
    }
}

# Verified C++ Monsters from MonsterCoreStats.cpp & monster-toughness.json
MONSTERS_CPP: list[dict[str, Any]] = [
    {"id": "nurse_zombie", "class": "ANurseZombie", "name": "护士僵尸", "level": 3, "rank": "normal", "hp": 250, "def": 0, "mdef": 0, "crit_res": 0, "tclass": "Light", "impact_res": 0.10, "blade_res": 0.0, "toughness": 0, "is_zombie_cpp": True, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "spitter_zombie", "class": "ASpitterZombie", "name": "毒液僵尸", "level": 5, "rank": "normal", "hp": 120, "def": 36, "mdef": 10, "crit_res": 20, "tclass": "Light", "impact_res": 0.10, "blade_res": 0.0, "toughness": 0, "is_zombie_cpp": False, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "miner_zombie", "class": "AMinerZombie", "name": "矿工僵尸", "level": 4, "rank": "normal", "hp": 150, "def": 31, "mdef": 5, "crit_res": 18, "tclass": "Light", "impact_res": 0.10, "blade_res": 0.0, "toughness": 0, "is_zombie_cpp": False, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "fat_zombie", "class": "AFatZombie", "name": "胖子僵尸", "level": 4, "rank": "normal", "hp": 600, "def": 35, "mdef": 4, "crit_res": 20, "tclass": "Heavy", "impact_res": 0.25, "blade_res": 0.25, "toughness": 0, "is_zombie_cpp": True, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "wolf", "class": "AWolfMonster", "name": "野狼", "level": 5, "rank": "normal", "hp": 220, "def": 12, "mdef": 8, "crit_res": 5, "tclass": "Canine", "impact_res": 0.05, "blade_res": 0.0, "toughness": 0, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": True},
    {"id": "bellow_sac_lobber", "class": "ABellowSacLobber", "name": "鸣囊喷射体", "level": 3, "rank": "normal", "hp": 240, "def": 12, "mdef": 8, "crit_res": 5, "tclass": "Canine", "impact_res": 0.05, "blade_res": 0.0, "toughness": 0, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": True},
    {"id": "infected_dog", "class": "AInfectedDogMonster", "name": "感染犬", "level": 7, "rank": "normal", "hp": 220, "def": 34, "mdef": 13, "crit_res": 18, "tclass": "Canine", "impact_res": 0.05, "blade_res": 0.0, "toughness": 0, "is_zombie_cpp": False, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "small_hand", "class": "AFleshHandMonster(Minion)", "name": "小皮肤手", "level": 1, "rank": "normal", "hp": 80, "def": 21, "mdef": 55, "crit_res": 10, "tclass": "Light", "impact_res": 0.10, "blade_res": 0.0, "toughness": 0, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "lantern_miner_zombie", "class": "ALanternMinerZombie", "name": "提灯矿工", "level": 6, "rank": "elite", "hp": 650, "def": 40, "mdef": 32, "crit_res": 18, "tclass": "Heavy", "impact_res": 0.25, "blade_res": 0.25, "toughness": 200, "is_zombie_cpp": False, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "poison_maggot", "class": "APoisonMaggotMonster", "name": "毒蛆", "level": 4, "rank": "elite", "hp": 1500, "def": 35, "mdef": 36, "crit_res": 22, "tclass": "Caster", "impact_res": 0.25, "blade_res": 0.0, "toughness": 400, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": True},
    {"id": "mantis_m27", "class": "AMantisM27Monster", "name": "M-27螳螂", "level": 7, "rank": "elite", "hp": 1400, "def": 20, "mdef": 12, "crit_res": 14, "tclass": "Light", "impact_res": 0.10, "blade_res": 0.0, "toughness": 200, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": True},
    {"id": "lurker_m08", "class": "ALurkerM08Monster", "name": "M-08潜伏者", "level": 8, "rank": "elite", "hp": 1500, "def": 22, "mdef": 14, "crit_res": 14, "tclass": "Canine", "impact_res": 0.05, "blade_res": 0.0, "toughness": 200, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": True},
    {"id": "mutant3", "class": "AMutant3", "name": "突变体-3", "level": 9, "rank": "elite", "hp": 2000, "def": 75, "mdef": 13, "crit_res": 40, "tclass": "Heavy", "impact_res": 0.25, "blade_res": 0.25, "toughness": 400, "is_zombie_cpp": True, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "hundred_eyed_slag", "class": "AHundredEyedSlagMonster", "name": "百目炉渣M-12", "level": 8, "rank": "elite", "hp": 2000, "def": 40, "mdef": 34, "crit_res": 26, "tclass": "Heavy", "impact_res": 0.25, "blade_res": 0.25, "toughness": 400, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "hanging_bell_m09", "class": "AHangingBellM09", "name": "悬钟M-13", "level": 8, "rank": "elite", "hp": 2000, "def": 30, "mdef": 38, "crit_res": 22, "tclass": "Caster", "impact_res": 0.25, "blade_res": 0.0, "toughness": 200, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "spiral_pillar_m14", "class": "ASpiralPillarM14", "name": "螺柱M-14", "level": 10, "rank": "elite", "hp": 2200, "def": 38, "mdef": 22, "crit_res": 25, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 600, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "witch", "class": "AWitchMonster", "name": "巫婆", "level": 8, "rank": "lord", "hp": 1300, "def": 55, "mdef": 55, "crit_res": 33, "tclass": "Caster", "impact_res": 0.25, "blade_res": 0.0, "toughness": 200, "is_zombie_cpp": True, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "giant_hand", "class": "AFleshHandMonster(Giant)", "name": "异变巨手", "level": 12, "rank": "lord", "hp": 1500, "def": 84, "mdef": 30, "crit_res": 45, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 600, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "hand_brain", "class": "AHandBrainMonster", "name": "手脑", "level": 12, "rank": "lord", "hp": 1500, "def": 75, "mdef": 65, "crit_res": 40, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 600, "is_zombie_cpp": True, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "foreman_zombie", "class": "AForemanZombie", "name": "僵尸工头", "level": 8, "rank": "lord", "hp": 1600, "def": 87, "mdef": 22, "crit_res": 45, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 600, "is_zombie_cpp": False, "is_zombie_intended": True, "holylight_targetable": True},
    {"id": "vortex_coffer_m25", "class": "AVortexCofferM25", "name": "涡电匣M-30", "level": 8, "rank": "lord", "hp": 2800, "def": 30, "mdef": 42, "crit_res": 18, "tclass": "Caster", "impact_res": 0.25, "blade_res": 0.0, "toughness": 400, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "blind_supplicant_m07", "class": "ABlindSupplicantMonster", "name": "盲祷者M-31", "level": 7, "rank": "lord", "hp": 3000, "def": 30, "mdef": 28, "crit_res": 16, "tclass": "Light", "impact_res": 0.10, "blade_res": 0.0, "toughness": 400, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": True},
    {"id": "bound_congregate", "class": "ABoundCongregate", "name": "缚群M-32", "level": 10, "rank": "lord", "hp": 3500, "def": 46, "mdef": 28, "crit_res": 25, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 600, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "mawcrawler_m10", "class": "AM10Mawcrawler", "name": "沉匣M-33", "level": 10, "rank": "lord", "hp": 3600, "def": 46, "mdef": 24, "crit_res": 25, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 1000, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "root_crown", "class": "ARootCrownRigPreview", "name": "根冠M-34", "level": 12, "rank": "lord", "hp": 4200, "def": 45, "mdef": 30, "crit_res": 25, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 800, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "incinerator_m66", "class": "AM66IncineratorMonster", "name": "焚骸M-35", "level": 12, "rank": "lord", "hp": 6000, "def": 45, "mdef": 35, "crit_res": 25, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 600, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
    {"id": "heque", "class": "AHeQueMonster", "name": "合阙M-36", "level": 12, "rank": "boss", "hp": 6000, "def": 45, "mdef": 35, "crit_res": 25, "tclass": "Colossal", "impact_res": 0.20, "blade_res": 0.20, "toughness": 1000, "is_zombie_cpp": False, "is_zombie_intended": False, "holylight_targetable": False},
]

# 22 Verified C++ Preflags (DSH MUST triage 100% of these in audit_findings.json)
PREFLAGS: list[dict[str, Any]] = [
    {
        "flag_id": "PF_MAGIC_001",
        "severity_hint": "P0_Bug",
        "category_hint": "toughness_arg3_bug",
        "skill_id": "*",
        "spec_node_id": "*",
        "source_ref": "Source/FPSGAME/Monsters/MonsterCombatComponent.cpp:396-422",
        "summary": "跨全部16魔法专精削韧 arg3 误传 FixedBaseDamage 覆写原伤害削韧（反变大削弱）",
        "evidence": "ApplyHitWithToughnessScale(Mult, Fn, FixedBaseDamage, BonusBaseDamage) 在 arg3>=0 时直接替换 AppliedHP*FormPower；火龙卷/灼锋焰甲/陨星/龙息/冰锥/冰墙/坚冰铠甲/暴风雪/闪电/雷暴领域/贯穿雷枪/天罚神雷/圣光共计14个专精节点把加值传成 arg3，在高魔攻下使削韧大幅倒退。"
    },
    {
        "flag_id": "PF_MAGIC_002",
        "severity_hint": "P0_Bug",
        "category_hint": "targeting_bug",
        "skill_id": "holyLight",
        "spec_node_id": "*",
        "source_ref": "Source/FPSGAME/Skills/HolyLightTargets.cpp:13-34",
        "summary": "圣光无法锁定/命中 10 种新地牢精英/领主/Boss（FleshHand/M12/M13/M14/M30/M32/M33/M34/M35/M36）",
        "evidence": "HolyLightTargets::Vitals() 未适配 UMonsterCombatComponent，导致 10 种独立 ACharacter 怪物 IsAlive() 返回 false，圣光主目标完全无法选中。"
    },
    {
        "flag_id": "PF_MAGIC_003",
        "severity_hint": "P0_Bug",
        "category_hint": "targeting_bug",
        "skill_id": "holyLight",
        "spec_node_id": "searingRadiance",
        "source_ref": "Source/FPSGAME/Skills/HolyLightTargets.cpp:35-39",
        "summary": "圣光 IsZombie() 漏判 5 种僵尸/不死怪物（毒液/矿工/提灯矿工/工头/感染犬）",
        "evidence": "IsZombie() 仅查 Zombie/NurseZombie/FatZombie/HandBrain/Mutant3/Witch；SpitterZombie/MinerZombie/LanternMinerZombie/ForemanZombie 及带 Undead 标签的 InfectedDogMonster 均吃不到 2.0x~4.05x 僵尸倍伤。"
    },
    {
        "flag_id": "PF_MAGIC_004",
        "severity_hint": "P0_Bug",
        "category_hint": "infinite_cd_loop",
        "skill_id": "holyLight",
        "spec_node_id": "graceOverflow",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelHolyLightModel.cpp:142-186",
        "summary": "圣光 Lv20 + beaconReach R3 + graceOverflow R2 在 >=15% 装备 CDR 下实现 0.0s 瞬发无限连发且净耗仅 1 MP",
        "evidence": "Lv20 基础 CD 7s - 2.4s = 4.6s；乘 0.85 = 3.91s < 4.0s 退还，净耗 floor(30*0.7)-20 = 1 MP，单目标半血奶或击杀可每秒施放 2.6~5+ 次。"
    },
    {
        "flag_id": "PF_MAGIC_005",
        "severity_hint": "P0_Bug",
        "category_hint": "infinite_cd_loop",
        "skill_id": "lightningStrike",
        "spec_node_id": "staticReflux",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelLightningModel.cpp:118-165",
        "summary": "闪电 farReach R3 + staticReflux R2 在 >=12% 装备 CDR 下实现 0.0s 无限连发且净赚蓝量（退蓝 56 > 耗蓝 30）",
        "evidence": "12s - 3s = 9s；4 次过载/击杀退 8s CD + 56 MP，搭配 voltaicBounceCore + superconduct R3 极易稳定 4 触发，形成 0CD 永动且回蓝机枪。"
    },
    {
        "flag_id": "PF_MAGIC_006",
        "severity_hint": "P0_Bug",
        "category_hint": "uptime_overflow",
        "skill_id": "iceArmor",
        "spec_node_id": "shatterAegisCore",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelIceArmorModel.cpp:94-110",
        "summary": "坚冰铠甲 0% 装备 CDR 即 >100% 永续（33s 持续 vs 20.5s CD），且可主动重放反复白嫖 5.5m 碎盾新星与满盾",
        "evidence": "Lv20 + enduringFrost R3 持续 33s、基础 CD 20.5s，叠加 frostRecovery (-8.4s) 与装备 CDR 后每 5~10s 可主动重放直接引爆 shatterAegisCore 新星并补满护盾。"
    },
    {
        "flag_id": "PF_MAGIC_007",
        "severity_hint": "P0_Bug",
        "category_hint": "status_bug",
        "skill_id": "lightningHaste",
        "spec_node_id": "blinkArcCore",
        "source_ref": "Source/FPSGAME/Skills/FPSLightningHasteComponent.cpp:218",
        "summary": "雷电迅捷核心 blinkArcCore 吞掉感电 5 层过载（清零层数但 0 过载伤害、0 眩晕）",
        "evidence": "ApplyElectricArcHit 调用 Status->AddElectrified(...) 忽略 bool 返回值，叠满 5 层直接清空感电且不触发 Overload；且核心消耗 4 专精点高于其他技能的 3 点。"
    },
    {
        "flag_id": "PF_MAGIC_008",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "uptime_overflow",
        "skill_id": "stormDomain",
        "spec_node_id": "eyeOfStorm",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelElectricMagicModel.cpp:240-307",
        "summary": "雷暴领域 0% 装备 CDR 即 >100% 永续（12s 净 CD vs 20.5~22.3s 持续），且引雷共鸣核心无半径判定（54m 外雷枪照样触发）",
        "evidence": "30s - 8s - 10s 回涌 = 12s CD；conduitResonanceCore 的 TryTriggerStormResonance 未校验目标是否在 DomainCast.Radius 内。"
    },
    {
        "flag_id": "PF_MAGIC_009",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "uptime_overflow",
        "skill_id": "lightningHaste",
        "spec_node_id": "sustainedCurrent",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelLightningHasteModel.cpp:95-115",
        "summary": "雷电迅捷 0% 装备 CDR + 0 闪避即可永续（40~49s 持续 vs 38s CD），全局提供 +41% 动作速/+12% 暴击/+24% 暴伤",
        "evidence": "Lv20 29.5s + 10.5s sustainedCurrent + 9s blinkArcCore 击杀延长 = 49s vs 38s CD（phaseShield 可进一步压至 15.5s）。"
    },
    {
        "flag_id": "PF_MAGIC_010",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "dph_outlier",
        "skill_id": "iceSpike",
        "spec_node_id": "glacialLanceCore",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelIceSpikeModel.cpp:33-164",
        "summary": "初级冰锥满级 5~8 锥叠加极冰贯枪核心单发倍率高达 72.3x Matk（未计碎冰+52.5%与爆头暴击），严重倒挂中/高级魔法",
        "evidence": "Lv20 单锥 91+7.234*Matk，5 锥基础即 36.17*Matk（已逼近高级陨星 42.8*Matk 与雷枪 41.75*Matk），搭配永冻冰晶+extraShards R2 (8锥) + glacialLanceCore (1.25x) 达 10x 单锥 = 72.34*Matk 仅 8s CD / 68 MP！"
    },
    {
        "flag_id": "PF_MAGIC_011",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "dph_outlier",
        "skill_id": "thunderLance",
        "spec_node_id": "mobileOverchargeCore",
        "source_ref": "Source/FPSGAME/Skills/FPSElectricMagicComponent.cpp:1241-1248",
        "summary": "贯穿雷枪满蓄+超载+感电叠伤+穿甲爆头单发 DPH 乘区叠爆，且 >=46% CDR 时可 0s 连发",
        "evidence": "Base(41.75*Matk) * 1.30 * 1.35 * (1 + up to 10*0.22 = 3.20x) * 爆头必暴(+65% 暴伤) + 42% 魔穿 + 30% 减魔抗，且单目标爆头+击杀即触发 2 次 arcReflux (-6s CD)。"
    },
    {
        "flag_id": "PF_MAGIC_012",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "scaling_anomaly",
        "skill_id": "flameArmor",
        "spec_node_id": "blazingEdge",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelSkillModel.cpp:775-776",
        "summary": "灼锋焰甲附伤无内置冷却（高频枪械 10发/s 触发呈几何级放大），且 blazingEdge R1 反而削弱 flameWard 反伤灼烧倍率",
        "evidence": "OnWeaponHit 对一切非魔法武器命中无 ICD 附加 60+1.55*Matk+1.55*Int；同时 FPSFireMagicComponent.cpp:527 用 ArmorWeaponBurnMultiplier 替代 0.35 兜底，点 R1(0.25) 反而倒退。"
    },
    {
        "flag_id": "PF_MAGIC_013",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "scaling_anomaly",
        "skill_id": "iceWall",
        "spec_node_id": "tacticalCover",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelIceWallModel.cpp:32-62",
        "summary": "冰墙完全不吃 Matk/法杖魔伤/暴击（纯 Int+Wis 物理砸落），且 tacticalCover 4 墙叠 20 MP/s 回蓝但漏掉友军 NPC",
        "evidence": "高强化法杖的巨额 Matk 对冰墙 0 增益；FPSIceWall.cpp:735 仅遍历 PlayerController 且 4 面墙叠加回复 20 MP/s；shatterBastionCore 冻结判定写在加 6 层寒冷之后（前置 2 层即冻）。"
    },
    {
        "flag_id": "PF_MAGIC_014",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "formula_drift",
        "skill_id": "fireTornado",
        "spec_node_id": "infernoCore",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelFireTornadoModel.cpp:80,127,164",
        "summary": "火龙卷持续时间耦合 Distance/MoveSpeed：蓝法师套 +50% 射程与炼狱核心 -15% 移速隐性膨胀总跳数 +18%~+87%",
        "evidence": "Duration = Distance / MoveSpeed，使射程词条直接变成总伤害倍率词条，且未在描述中体现。"
    },
    {
        "flag_id": "PF_MAGIC_015",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "floor_bypass",
        "skill_id": "*",
        "spec_node_id": "*",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelSpellMana.cpp:42-99",
        "summary": "专精减耗绕过 20% 蓝耗下限、符文减冷绕过 20% 冷却下限、火球持杖绕过 8s 最低冷却下限",
        "evidence": "6 个专精减耗节点在 SpellManaCost() 20% 下限之后继续乘算可压至 12.9%；Rune.SkillCD*MagicCD 在 0.2 下限外乘算；Fireball 持杖丢弃 minimumCooldown=8s。"
    },
    {
        "flag_id": "PF_MAGIC_016",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "staff_hookup_gap",
        "skill_id": "iceArmor",
        "spec_node_id": "*",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelIceArmorModel.cpp:27-29",
        "summary": "坚冰铠甲完全忽略法杖增伤/冰伤/暴击/魔穿/链式施法（硬编码 MagicPen=0）；冰锥冰伤又额外锁死冰杖头专精",
        "evidence": "ColdSteelIceArmorModel 仅读取 staff CDR 与 castSpeed；ColdSteelIceSpikeModel:60 额外校验 HasStaffSpecialty('ice')，与暴风雪/绝对零度口径不一致。"
    },
    {
        "flag_id": "PF_MAGIC_017",
        "severity_hint": "P2_Tuning",
        "category_hint": "formula_drift",
        "skill_id": "dragonBreath",
        "spec_node_id": "focusedCore",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelFireMagicModel.cpp:153-244",
        "summary": "龙息与绝对零度完全无视法杖/套装射程加成；龙息 focusedCore 中心轴 0.35s 跳速 × 1.25 × 2.0 叠伤在 11s 满引导可达 32 跳",
        "evidence": "DragonBreath 用 C.Radius 而非 C.Range，AbsoluteZero 不读 RangeMul；同时 focusedCore + thermalRamp R3 + deepBreath R3 在站桩木桩上总 DPC 极高，需对比风险（长时间引导站桩）。"
    },
    {
        "flag_id": "PF_MAGIC_018",
        "severity_hint": "P2_Tuning",
        "category_hint": "occlusion_bug",
        "skill_id": "absoluteZero",
        "spec_node_id": "wallBarrage",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelAbsoluteZeroModel.cpp:339-372",
        "summary": "绝对零度 wallBarrage 3.2m 冰墙爆破无墙体遮挡检测（穿墙打怪），且暴风雪/绝对零度缺少 StarMarrow 命中回能挂钩",
        "evidence": "WallDetonationBlast 未调 BlastExposure；Blizzard 与 AbsoluteZero 均未接入 StarMarrow::FHitRecovery。"
    },
    {
        "flag_id": "PF_MAGIC_019",
        "severity_hint": "P2_Tuning",
        "category_hint": "status_bug",
        "skill_id": "*",
        "spec_node_id": "*",
        "source_ref": "Source/FPSGAME/Combat/CombatStatusFormula.cpp:602-623,1096-1181",
        "summary": "状态系统多处无上限/覆写陷阱：灼烧无层数上限且全局覆写 BurnInterval；感电/圣愈/寒冷(非刷新)/链式时间无上限累加；暴风雪 deepFreeze R2 刷新反而缩减寒冷持续",
        "evidence": "ElectrifiedBonus 被低级施法者从 +6%/层覆写回 +3%/层；bRefresh=false 的寒冷累加时间而 R2 bRefresh=true 改为取 max。"
    },
    {
        "flag_id": "PF_MAGIC_020",
        "severity_hint": "P2_Tuning",
        "category_hint": "overload_inconsistency",
        "skill_id": "stormDomain",
        "spec_node_id": "overloadCatalyst",
        "source_ref": "Source/FPSGAME/Skills/FPSElectricMagicComponent.cpp:983-1014",
        "summary": "雷暴领域与贯穿雷枪的过载不向溅射目标附加感电/不连锁（与闪电 12 次/天罚 24 次级联不一致），且雷枪过载溅射击杀不触发 arcReflux",
        "evidence": "UFPSElectricMagicComponent::Overload 溅射循环未调用 AddElectrified，造成雷系四技能过载群伤效率割裂。"
    },
    {
        "flag_id": "PF_MAGIC_021",
        "severity_hint": "P2_Tuning",
        "category_hint": "formula_drift",
        "skill_id": "thunderJudgment",
        "spec_node_id": "eternalCore",
        "source_ref": "Source/FPSGAME/Skills/FPSThunderJudgmentZone.cpp:1833-1837",
        "summary": "天罚神雷 eternalCore 3.0s/0.6s 实际仅触发 4 跳（漏掉第 5 跳），且雷锤形态 0s 抬手跳过法杖前摇",
        "evidence": "TickAt < CoreEnd - 0.05f 守卫跳过 3.0s 第 5 跳；另外 >=59% 装备 CDR 下 stormReflux R2 (-15s) 也可触发 0s CD（受 2 领域上限兜底）。"
    },
    {
        "flag_id": "PF_MAGIC_022",
        "severity_hint": "P2_Tuning",
        "category_hint": "level_index_and_slot_drift",
        "skill_id": "*",
        "spec_node_id": "*",
        "source_ref": "Content/ColdSteelData/skill-tree.json",
        "summary": "等级索引 L vs L-1 混用（冰锥/灼锋/闪电/圣光伤害用 L，其余用 L-1；火球/陨星/暴风雪/雷暴半径用 L）及圣光位于 col=1 中级槽位",
        "evidence": "Lv1 即吃 1 级成长跳变；且 holyLight 放在 column=1 (II · 中级, charLv=15) 导致新光系中级魔法接入需评估槽位整体对齐。"
    },
    {
        "flag_id": "PF_MAGIC_023",
        "severity_hint": "P1_SevereImbalance",
        "category_hint": "dps_outlier",
        "skill_id": "*",
        "spec_node_id": "*",
        "source_ref": "Content/ColdSteelData/skills.json + staffs.json",
        "summary": "魔法全局数值膨胀失衡：法杖+法书强化把 Matk 推至 485~964，叠加 18x~43x 技能倍率后单次基础施法已达 Boss 血量 1.4x~10.4x（专精前！）",
        "evidence": "P3_Endgame_Lv30 (Matk=485) 对 6000 HP 合阙 Boss：基础火球 8613、基础冰锥 21300 (3.55x Boss HP!)、基础陨星 41028、基础雷枪爆头 51422、基础龙息 62208，专精后更再翻 1.8x~3.5x，与物理枪械/大剑及怪物血池严重脱节。"
    },
    {
        "flag_id": "PF_MAGIC_024",
        "severity_hint": "P2_Tuning",
        "category_hint": "scaling_anomaly",
        "skill_id": "holyLight",
        "spec_node_id": "martyrAegisCore",
        "source_ref": "Source/FPSGAME/Skills/ColdSteelHolyLightModel.cpp:25-57",
        "summary": "圣光单次治疗量严重溢出玩家生命上限（Lv30 基础治疗 3751 ≈ 7.6x 玩家 MaxHP），导致过量治疗转盾几乎必满",
        "evidence": "holyLight 治疗与伤害共用同一 Base 公式（含 5.25*Matk + 11*Int + 11*Wis），Lv30 基础即奶 3751（radiantMend R3 达 5439），而玩家 30 级 MaxHP 仅 ~490。"
    }
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def player_stats(level: int, str_v: int, dex_v: int, int_v: int, con_v: int, wis_v: int, luck_v: int,
                 staff_enh: int | None = 0, spellbook_enh: int | None = None,
                 matk_pct: float = 0.0, magic_dmg_bonus: float = 0.0,
                 staff_elem_dmg_pct: float = 0.0, staff_crit_pct: float = 0.0,
                 staff_cdr: float = 0.0, set_cdr: float = 0.0, equip_cdr: float = 0.0,
                 equip_mp_cost_pct: float = 0.0, staff_mp_cost_pct: float = 0.0,
                 cast_speed_bonus: float = 0.0, range_pct: float = 0.0,
                 crit_skill_lv: int = 1, staff_ice_spike_delta: int = 0,
                 staff_chain_delta: int = 0) -> dict[str, Any]:
    """Exact mirror of CoreCombatFormula::Player + staffs.json + ue_alchemy_spellbook."""
    base_matk = math.floor(int_v * 1.5 + wis_v * 0.5)
    base_atk = math.floor(10 + str_v * 0.05 + dex_v * 0.1 + 0.5)
    base_crit = math.floor(2 + luck_v)
    max_hp = 100 + con_v * 10 + (level - 1) * 10
    max_mp = 100 + wis_v * 10 + int_v * 5 + (level - 1) * 10
    mp_regen = max(0.0, math.floor((1 + wis_v * 0.08 + int_v * 0.02) * 100 + 0.5) / 100.0)

    staff_matk = 0
    if staff_enh is not None:
        staff_matk = math.floor(
            (5 + 1 * staff_enh + int_v * (0.5 + 0.2 * staff_enh) + wis_v * (0.5 + 0.2 * staff_enh)) + 0.5
        )
    book_matk = 0
    if spellbook_enh is not None:
        book_matk = math.floor(
            (2 + 0.4 * spellbook_enh + int_v * (0.2 + 0.08 * spellbook_enh) + wis_v * (0.2 + 0.08 * spellbook_enh)) + 0.5
        )
    total_matk = math.floor((base_matk + staff_matk + book_matk) * (1.0 + matk_pct))
    total_crit_chance = base_crit + staff_crit_pct * 100.0
    crit_dmg_bonus = 0.50 + 0.05 * (crit_skill_lv - 1)
    effective_set_cdr = 1.0 - (1.0 - set_cdr) * max(0.1, 1.0 + equip_cdr)
    cd_mult = max(0.2, (1.0 - staff_cdr) * (1.0 - effective_set_cdr))
    mp_mult = max(0.2, (1.0 + equip_mp_cost_pct) * max(0.0, 1.0 + staff_mp_cost_pct))

    return {
        "level": level,
        "attributes": {"str": str_v, "dex": dex_v, "int": int_v, "con": con_v, "wis": wis_v, "luck": luck_v},
        "base_matk": base_matk,
        "staff_enh": staff_enh,
        "staff_matk": staff_matk,
        "spellbook_enh": spellbook_enh,
        "spellbook_matk": book_matk,
        "matk_pct_bonus": matk_pct,
        "total_matk": total_matk,
        "base_atk": base_atk,
        "max_hp": max_hp,
        "max_mp": max_mp,
        "mp_regen_per_sec": mp_regen,
        "crit_chance_pct": total_crit_chance,
        "crit_damage_bonus": round(crit_dmg_bonus, 3),
        "magic_damage_bonus": magic_dmg_bonus,
        "staff_elem_damage_pct": staff_elem_dmg_pct,
        "staff_cdr": staff_cdr,
        "set_cdr": set_cdr,
        "equip_cdr": equip_cdr,
        "combined_cd_mult": round(cd_mult, 4),
        "combined_mp_mult": round(mp_mult, 4),
        "cast_speed": round(1.0 + cast_speed_bonus, 4),
        "magic_range_mult": round(1.0 + range_pct, 4),
        "staff_ice_spike_delta": staff_ice_spike_delta,
        "staff_chain_delta": staff_chain_delta,
    }


def defense_mitigate(dmg: float, mdef: float, b_magic: bool = True, pen: float = 0.0, shred: float = 0.0) -> float:
    if dmg <= 0:
        return 0.0
    d = mdef
    if b_magic:
        d = math.floor(d * (1.0 - max(0.0, min(0.95, shred))))
    if pen != 0.0:
        d = math.floor(d * (1.0 - max(0.0, min(1.0, pen))))
    return max(math.floor(dmg * (1.0 - d / (d + 60.0))), math.floor(dmg * 0.1))


def compute_base_sanity_anchors(prof: dict[str, Any], skill_lv: int) -> dict[str, dict[str, Any]]:
    """Compute exact base (unspecialized, MDef=13 Mutant3 & MDef=35 HeQue) DPH/DPC/CD anchors
    for all 16 magic skills so DSH has a verified cross-check oracle."""
    L = skill_lv
    K = L - 1
    G = K / 19.0
    M = prof["total_matk"]
    I = prof["attributes"]["int"]
    W = prof["attributes"]["wis"]
    dmg_fac = 1.0 + prof["staff_elem_damage_pct"]
    m_bonus = 1.0 + prof["magic_damage_bonus"]
    cd_mul = prof["combined_cd_mult"]
    mp_mul = prof["combined_mp_mult"]
    cs = prof["cast_speed"]
    rng_mul = prof["magic_range_mult"]

    def mit_expected(raw: float, mdef: float, crit_res: float, can_crit: bool, b_magic: bool = True, weakpoint: bool = False) -> float:
        r = defense_mitigate(raw, mdef, b_magic=b_magic)
        if b_magic:
            r = math.floor(r * m_bonus)
        if can_crit:
            cc = 1.0 if weakpoint else max(0.0, min(1.0, (prof["crit_chance_pct"] - crit_res) / 100.0))
            r = r * (1.0 + cc * prof["crit_damage_bonus"])
        return round(r, 2)

    out: dict[str, dict[str, Any]] = {}

    # 1. fireball
    fb_raw = math.floor(math.floor(M * (8.5 + 0.5 * K)) * dmg_fac)
    fb_cd = (12.0 - 4.0 * G) * cd_mul
    fb_mp = (50 + 2 * K) * mp_mul
    fb_cast = (0.95 + 0.38) / cs
    out["fireball"] = {
        "raw_dph": fb_raw, "hits_1t": 1, "raw_dpc_1t": fb_raw,
        "mit_dpc_1t_mdef13": mit_expected(fb_raw, 13, 40, True),
        "mit_dpc_1t_mdef35": mit_expected(fb_raw, 35, 25, True),
        "base_cd_sec": round(12.0 - 4.0 * G, 2), "eff_cd_sec": round(fb_cd, 2),
        "cast_commit_sec": round(fb_cast, 2), "eff_cycle_sec": round(max(fb_cast, fb_cd), 2),
        "eff_mp": round(fb_mp, 2),
    }

    # 2. fireTornado
    ft_raw = math.floor(math.floor(18 + 2.5 * K + M * (3.2 + 0.16 * K)) * dmg_fac)
    ft_dist = (1200 + 1200 * G) * rng_mul
    ft_dur = ft_dist / 400.0
    ft_ticks_max = 1 + math.floor((ft_dur - 1e-4) / 0.4)
    ft_cd = (20 - math.floor(4 * G)) * cd_mul
    ft_mp = (75 + math.floor(45 * G)) * mp_mul
    ft_cast = (0.95 + 0.38) / cs
    out["fireTornado"] = {
        "raw_dph": ft_raw, "hits_1t_max": ft_ticks_max, "raw_dpc_1t_max": ft_raw * ft_ticks_max,
        "mit_dpc_1t_max_mdef13": round(mit_expected(ft_raw, 13, 40, True) * ft_ticks_max, 2),
        "mit_dpc_1t_max_mdef35": round(mit_expected(ft_raw, 35, 25, True) * ft_ticks_max, 2),
        "duration_sec": round(ft_dur, 2), "base_cd_sec": 20 - math.floor(4 * G),
        "eff_cd_sec": round(ft_cd, 2), "cast_commit_sec": round(ft_cast, 2),
        "eff_cycle_sec": round(max(ft_cast, ft_cd), 2), "eff_mp": round(ft_mp, 2),
    }

    # 3. flameArmor
    fa_weap = math.floor(math.floor(10 + 2.5 * L + M * (0.35 + 0.06 * L) + I * (0.35 + 0.06 * L)) * dmg_fac)
    fa_aura = math.floor(math.floor(5 + 2 * L + M * (0.12 + 0.03 * L) + I * (0.12 + 0.03 * L)) * dmg_fac)
    fa_dur = 12 + math.floor(18 * G)
    fa_ticks = math.floor(fa_dur / 0.5)
    fa_cd = 60.0 * cd_mul
    fa_mp = (40 + math.floor(40 * G)) * mp_mul
    out["flameArmor"] = {
        "raw_dph_weapon": fa_weap, "raw_dph_aura": fa_aura, "aura_ticks": fa_ticks,
        "raw_dpc_1t_aura_plus_2hps": fa_aura * fa_ticks + fa_weap * (fa_dur * 2),
        "duration_sec": fa_dur, "base_cd_sec": 60.0, "eff_cd_sec": round(fa_cd, 2),
        "cast_commit_sec": round(0.95 / cs, 2), "eff_cycle_sec": round(max(0.95 / cs, fa_cd), 2),
        "eff_mp": round(fa_mp, 2),
    }

    # 4. meteor
    mt_imp = math.floor(math.floor(80 + 10 * K + M * (20.0 + 1.2 * K)) * dmg_fac)
    mt_lava = math.floor(math.floor(10 + 1 * K + M * (1.3 + 0.09 * K)) * dmg_fac)
    mt_dur = 3 + math.floor(3 * G)
    mt_ticks = math.floor(mt_dur / 0.5)
    mt_burn_total = 2 * math.floor(M * 0.5) * 7  # 2 stacks, 3.5s / 0.5s = 7 ticks
    mt_cd = (32 - math.floor(4 * G)) * cd_mul
    mt_mp = (100 + math.floor(50 * G)) * mp_mul
    out["meteor"] = {
        "raw_dph_impact": mt_imp, "raw_dph_lava": mt_lava, "lava_ticks": mt_ticks,
        "raw_burn_total": mt_burn_total, "raw_dpc_1t": mt_imp + mt_lava * mt_ticks + mt_burn_total,
        "mit_dpc_1t_mdef13": round(mit_expected(mt_imp, 13, 40, True) + mit_expected(mt_lava, 13, 40, True) * mt_ticks + mit_expected(mt_burn_total, 13, 40, False), 2),
        "mit_dpc_1t_mdef35": round(mit_expected(mt_imp, 35, 25, True) + mit_expected(mt_lava, 35, 25, True) * mt_ticks + mit_expected(mt_burn_total, 35, 25, False), 2),
        "base_cd_sec": 32 - math.floor(4 * G), "eff_cd_sec": round(mt_cd, 2),
        "cast_commit_sec": round(0.38 / cs + 0.65, 2), "eff_cycle_sec": round(max(0.38 / cs, mt_cd), 2),
        "eff_mp": round(mt_mp, 2),
    }

    # 5. dragonBreath
    db_tick = math.floor(math.floor(25 + 3 * K + M * (3.4 + 0.24 * K)) * dmg_fac)
    db_dur = 6 + math.floor(2 * G)
    db_ticks = math.floor(db_dur / 0.5)
    db_cd = (45 - math.floor(7 * G)) * cd_mul
    db_mp = (160 + math.floor(60 * G)) * mp_mul
    out["dragonBreath"] = {
        "raw_dph": db_tick, "hits_1t": db_ticks, "raw_dpc_1t": db_tick * db_ticks,
        "mit_dpc_1t_mdef13": round(mit_expected(db_tick, 13, 40, True) * db_ticks, 2),
        "mit_dpc_1t_mdef35": round(mit_expected(db_tick, 35, 25, True) * db_ticks, 2),
        "duration_sec": db_dur, "base_cd_sec": 45 - math.floor(7 * G),
        "eff_cd_sec": round(db_cd, 2), "cast_commit_sec": round(0.38 / cs + db_dur, 2),
        "eff_cycle_sec": round(max(0.38 / cs + db_dur, db_cd), 2), "eff_mp": round(db_mp, 2),
    }

    # 6. iceSpike
    is_one = math.floor(math.floor(21 + 3.5 * L + M * (1.4 + 0.2917 * L)) * dmg_fac)
    is_cnt = 2 + (K // 5) + prof["staff_ice_spike_delta"]
    is_cd = max(8.0, 12.0 - 4.0 * G) * cd_mul
    is_mp = (30 + 2 * K) * mp_mul
    is_cast = (0.95 + 0.38) / cs
    out["iceSpike"] = {
        "raw_dph_single": is_one, "spike_count": is_cnt, "raw_dpc_1t": is_one * is_cnt,
        "mit_dpc_1t_mdef13": round(mit_expected(is_one, 13, 40, True) * is_cnt, 2),
        "mit_dpc_1t_mdef35": round(mit_expected(is_one, 35, 25, True) * is_cnt, 2),
        "base_cd_sec": round(max(8.0, 12.0 - 4.0 * G), 2), "eff_cd_sec": round(is_cd, 2),
        "cast_commit_sec": round(is_cast, 2), "eff_cycle_sec": round(max(is_cast, is_cd), 2),
        "eff_mp": round(is_mp, 2),
    }

    # 7. iceWall (PHYSICAL slam, NO Matk!)
    iw_raw = math.floor(80 + 12 * K + (I + W) * (3.5 + 0.35 * K))
    iw_cd = 30.0 * cd_mul
    iw_mp = 100.0 * mp_mul
    out["iceWall"] = {
        "raw_dph_slam_phys": iw_raw, "hits_1t": 1, "raw_dpc_1t": iw_raw,
        "mit_dpc_1t_def75": mit_expected(iw_raw, 75, 40, False, b_magic=False),
        "mit_dpc_1t_def45": mit_expected(iw_raw, 45, 25, False, b_magic=False),
        "wall_hp": 300 + 50 * K, "duration_sec": 10 + 0.5 * K,
        "base_cd_sec": 30.0, "eff_cd_sec": round(iw_cd, 2),
        "cast_commit_sec": round((0.95 + 0.38) / cs + 0.14, 2),
        "eff_cycle_sec": round(max((0.95 + 0.38) / cs, iw_cd), 2), "eff_mp": round(iw_mp, 2),
    }

    # 8. iceArmor
    ia_pdef = math.floor(18 + 2 * K + 0.20 * M)
    ia_mdef = math.floor(5 + 0.5 * K + 0.05 * M)
    ia_dur = 12 + math.floor(12 * G)
    ia_cd = (32 - math.floor(4 * G)) * cd_mul
    ia_mp = (30 + 1.2 * K) * mp_mul
    out["iceArmor"] = {
        "raw_dph": 0, "raw_dpc_1t": 0, "phys_def_bonus": ia_pdef, "magic_def_bonus": ia_mdef,
        "duration_sec": ia_dur, "base_cd_sec": 32 - math.floor(4 * G),
        "eff_cd_sec": round(ia_cd, 2), "cast_commit_sec": round(0.95 / cs, 2),
        "eff_cycle_sec": round(max(0.95 / cs, ia_cd), 2), "eff_mp": round(ia_mp, 2),
    }

    # 9. blizzard
    bz_tick = math.floor(math.floor(12 + 1 * K + M * (1.6 + 0.12 * K)) * dmg_fac)
    bz_dur = 5 + math.floor(5 * G)
    bz_ticks = math.floor(bz_dur / 0.5)
    bz_cd = (40 - math.floor(5 * G)) * cd_mul
    bz_mp = 150.0 * mp_mul
    out["blizzard"] = {
        "raw_dph": bz_tick, "hits_1t": bz_ticks, "raw_dpc_1t": bz_tick * bz_ticks,
        "mit_dpc_1t_mdef13": round(mit_expected(bz_tick, 13, 40, True) * bz_ticks, 2),
        "mit_dpc_1t_mdef35": round(mit_expected(bz_tick, 35, 25, True) * bz_ticks, 2),
        "duration_sec": bz_dur, "base_cd_sec": 40 - math.floor(5 * G),
        "eff_cd_sec": round(bz_cd, 2), "cast_commit_sec": round((0.95 + 0.38) / cs, 2),
        "eff_cycle_sec": round(max((0.95 + 0.38) / cs, bz_cd), 2), "eff_mp": round(bz_mp, 2),
    }

    # 10. absoluteZero
    az_wave = math.floor(math.floor(90 + 12 * K + M * (16.0 + 1.15 * K)) * dmg_fac)
    az_shat = math.floor(math.floor(40 + 6 * K + M * (6.0 + 0.45 * K)) * dmg_fac)
    az_cd = (42 - math.floor(7 * G)) * cd_mul
    az_mp = (150 + 3 * K) * mp_mul
    az_cast = 1.5 / max(0.25, cs) + 0.44
    out["absoluteZero"] = {
        "raw_dph_wave": az_wave, "raw_dph_shatter_phys": az_shat,
        "raw_dpc_1t_no_prior_chill": az_wave, "raw_dpc_1t_with_shatter": az_wave + az_shat,
        "mit_dpc_1t_no_chill_mdef13": mit_expected(az_wave, 13, 40, True),
        "mit_dpc_1t_no_chill_mdef35": mit_expected(az_wave, 35, 25, True),
        "base_cd_sec": 42 - math.floor(7 * G), "eff_cd_sec": round(az_cd, 2),
        "cast_commit_sec": round(az_cast, 2), "eff_cycle_sec": round(max(az_cast, az_cd), 2),
        "eff_mp": round(az_mp, 2),
    }

    # 11. lightningStrike
    ls_raw = math.floor(math.floor(20 + 10 * L + M * (1.15 + 0.25 * L) + I * (1.0 + 0.25 * L)) * dmg_fac)
    ls_cnt = 1 + (K // 5) + prof["staff_chain_delta"]
    ls_cd = 12.0 * cd_mul
    ls_mp = 30.0 * mp_mul
    ls_cast = 0.38 / cs
    out["lightningStrike"] = {
        "raw_dph": ls_raw, "chain_targets": ls_cnt, "raw_dpc_1t": ls_raw,
        "mit_dpc_1t_mdef13": mit_expected(ls_raw, 13, 40, True),
        "mit_dpc_1t_mdef35": mit_expected(ls_raw, 35, 25, True),
        "base_cd_sec": 12.0, "eff_cd_sec": round(ls_cd, 2),
        "cast_commit_sec": round(ls_cast, 2), "eff_cycle_sec": round(max(ls_cast, ls_cd), 2),
        "eff_mp": round(ls_mp, 2),
    }

    # 12. stormDomain
    sd_raw = math.floor(math.floor(20 + 3 * K + M * (2.2 + 0.16 * K)) * dmg_fac)
    sd_dur = 10 + math.floor(3 * G)
    sd_ticks = 1 + math.floor(sd_dur / 0.9)
    sd_ovl = math.floor(20 + 1.2 * M + 1.2 * I)
    sd_ovls = sd_ticks // 5
    sd_cd = 30.0 * cd_mul
    sd_mp = (80 + math.floor(40 * G)) * mp_mul
    out["stormDomain"] = {
        "raw_dph": sd_raw, "hits_1t": sd_ticks, "overload_procs_1t": sd_ovls,
        "raw_dpc_1t": sd_raw * sd_ticks + sd_ovl * sd_ovls,
        "mit_dpc_1t_mdef13": round(mit_expected(sd_raw, 13, 40, True) * sd_ticks + mit_expected(sd_ovl, 13, 40, False) * sd_ovls, 2),
        "mit_dpc_1t_mdef35": round(mit_expected(sd_raw, 35, 25, True) * sd_ticks + mit_expected(sd_ovl, 35, 25, False) * sd_ovls, 2),
        "duration_sec": sd_dur, "base_cd_sec": 30.0, "eff_cd_sec": round(sd_cd, 2),
        "cast_commit_sec": round(0.38 / cs, 2), "eff_cycle_sec": round(max(0.38 / cs, sd_cd), 2),
        "eff_mp": round(sd_mp, 2),
    }

    # 13. lightningHaste
    lh_dur = 20 + 0.5 * K
    lh_cd = 50.0 * cd_mul
    lh_mp = (40 + 2 * K) * mp_mul
    out["lightningHaste"] = {
        "raw_dph": 0, "raw_dpc_1t": 0, "move_bonus": round(0.10 + 0.01 * K, 3),
        "action_bonus": round(0.05 + 0.005 * K, 3), "duration_sec": lh_dur,
        "base_cd_sec": 50.0, "eff_cd_sec": round(lh_cd, 2),
        "cast_commit_sec": round(0.95 / cs, 2), "eff_cycle_sec": round(max(0.95 / cs, lh_cd), 2),
        "eff_mp": round(lh_mp, 2),
    }

    # 14. thunderLance
    tl_base = math.floor(math.floor(80 + 12 * K + M * (18.0 + 1.25 * K)) * dmg_fac)
    tl_full = math.floor(tl_base * 1.30)
    tl_cd = (32 - math.floor(4 * G)) * cd_mul
    tl_mp = (120 + math.floor(35 * G)) * mp_mul
    tl_cast = 0.38 / cs + 2.5
    out["thunderLance"] = {
        "raw_dph_full_charge": tl_full, "hits_1t": 1, "raw_dpc_1t": tl_full,
        "mit_dpc_1t_mdef13": mit_expected(tl_full, 13, 40, True),
        "mit_dpc_1t_mdef35": mit_expected(tl_full, 35, 25, True),
        "mit_dpc_1t_headshot_mdef35": mit_expected(tl_full, 35, 25, True, weakpoint=True),
        "base_cd_sec": 32 - math.floor(4 * G), "eff_cd_sec": round(tl_cd, 2),
        "cast_commit_sec": round(tl_cast, 2), "eff_cycle_sec": round(max(tl_cast, tl_cd), 2),
        "eff_mp": round(tl_mp, 2),
    }

    # 15. thunderJudgment
    tj_bar = math.floor(math.floor(30 + 4 * K + M * (3.2 + 0.20 * K)) * dmg_fac)
    tj_ver = math.floor(math.floor(110 + 14 * K + M * (17.5 + 1.25 * K)) * dmg_fac)
    tj_web = max(1, math.floor(tj_bar * 0.15))
    tj_ovl = math.floor(20 + 1.2 * M + 1.2 * I)
    # 1T base: web (+2), 5 waves (+10 -> triggers 2 overloads leaving 2 stacks), verdict (1 + 2*0.12 = 1.24x)
    tj_ver_1t = math.floor(tj_ver * 1.24)
    tj_raw_1t = tj_web + 5 * tj_bar + 2 * tj_ovl + tj_ver_1t
    tj_cd = (44 - math.floor(8 * G)) * cd_mul
    tj_mp = (160 + 3 * K) * mp_mul
    out["thunderJudgment"] = {
        "raw_dph_barrage": tj_bar, "raw_dph_verdict_inner": tj_ver_1t, "raw_dpc_1t": tj_raw_1t,
        "mit_dpc_1t_mdef13": round(mit_expected(tj_web, 13, 40, True) + 5 * mit_expected(tj_bar, 13, 40, True) + 2 * mit_expected(tj_ovl, 13, 40, False) + mit_expected(tj_ver_1t, 13, 40, True), 2),
        "mit_dpc_1t_mdef35": round(mit_expected(tj_web, 35, 25, True) + 5 * mit_expected(tj_bar, 35, 25, True) + 2 * mit_expected(tj_ovl, 35, 25, False) + mit_expected(tj_ver_1t, 35, 25, True), 2),
        "base_cd_sec": 44 - math.floor(8 * G), "eff_cd_sec": round(tj_cd, 2),
        "cast_commit_sec": round((0.95 + 0.38) / cs, 2), "verdict_delay_sec": 4.40,
        "eff_cycle_sec": round(max((0.95 + 0.38) / cs, tj_cd), 2), "eff_mp": round(tj_mp, 2),
    }

    # 16. holyLight
    hl_base = math.floor(5 + 5 * L + M * (0.25 + 0.25 * L) + I * (1.0 + 0.5 * L) + W * (1.0 + 0.5 * L))
    hl_cd = (10 - (K // 5)) * cd_mul
    hl_mp = 30.0 * mp_mul
    out["holyLight"] = {
        "raw_dph_living": hl_base, "raw_dph_undead": hl_base * 2, "raw_heal": hl_base,
        "mit_dpc_1t_living_mdef35": mit_expected(hl_base, 35, 25, True),
        "mit_dpc_1t_undead_mdef13": mit_expected(hl_base * 2, 13, 40, True),
        "base_cd_sec": 10 - (K // 5), "eff_cd_sec": round(hl_cd, 2),
        "cast_commit_sec": round(0.38 / cs, 2), "eff_cycle_sec": round(max(0.38 / cs, hl_cd), 2),
        "eff_mp": round(hl_mp, 2),
    }

    return out


def compute_weapon_reference_dps(combat_formulas: dict[str, Any]) -> dict[str, Any]:
    """Reference physical weapon DPH/DPS at identical player levels (M4A1 AR & Forged Steel Greatsword)."""
    def eval_weapon(wid: str, attrs: dict[str, int], enh: int) -> float:
        wf = combat_formulas.get(wid, {})
        dmg = float(wf.get("base", 10.0)) + enh * float(wf.get("enhanceFlat", 0.5))
        for a in wf.get("attrs", []):
            k = a["key"]
            dmg += attrs.get(k, 10) * (float(a["base"]) + enh * float(a["perEnhance"]))
        return math.floor(dmg + 0.5)

    refs = {}
    scenarios = [
        ("P1_Early_Lv5", {"str": 18, "dex": 14, "int": 18, "wis": 14}, 0),
        ("P2_Mid_Lv15", {"str": 38, "dex": 24, "int": 38, "wis": 24}, 5),
        ("P3_Endgame_Lv30", {"str": 64, "dex": 36, "int": 64, "wis": 36}, 10),
        ("P4_BIS_Lv50", {"str": 100, "dex": 55, "int": 100, "wis": 55}, 15),
    ]
    for pname, attrs, enh in scenarios:
        m4_shot = eval_weapon("ue_m4a1", attrs, enh)
        # M4A1 ~10 rps (0.10s interval), 30 rd mag, ~2.2s reload -> sustained ~5.77 rps
        m4_burst_dps = m4_shot * 10.0
        m4_sustained_dps = m4_shot * (30.0 / (3.0 + 2.2))
        gs_hit = eval_weapon("ue_forged_steel_greatsword", attrs, enh)
        # Greatsword ~1.05s swing -> ~0.95 hits/s
        gs_dps = gs_hit * 0.95
        refs[pname] = {
            "m4a1_raw_shot_dph": m4_shot,
            "m4a1_raw_burst_dps": round(m4_burst_dps, 1),
            "m4a1_raw_sustained_dps_incl_reload": round(m4_sustained_dps, 1),
            "greatsword_raw_hit_dph": gs_hit,
            "greatsword_raw_sustained_dps": round(gs_dps, 1),
            "note": "Raw physical pre-Def benchmarks at identical character level & enhancement tier for cross-archetype Magic vs Weapon sanity comparison."
        }
    return refs


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract FPSGAME Magic stat facts for DSH audit")
    parser.add_argument("--out-dir", required=True, help="Output inputs/ directory")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    skills_json = load_json(DATA_DIR / "skills.json")
    tree_json = load_json(DATA_DIR / "skill-tree.json")
    staffs_json = load_json(DATA_DIR / "staffs.json")
    staff_gunsmith_json = load_json(DATA_DIR / "staff-gunsmith.json")
    toughness_json = load_json(DATA_DIR / "monster-toughness.json")
    combat_weapons_json = load_json(DATA_DIR / "combat-weapon-formulas.json")

    legacy_light_spells: dict[str, Any] = {}
    legacy_skills_path = LEGACY_GAMEDEV / "data/skills.json"
    if legacy_skills_path.exists():
        lsk = load_json(legacy_skills_path).get("skills", {})
        for sid in ("holyLight", "sanctuaryDomain", "holyJudgment"):
            if sid in lsk:
                legacy_light_spells[sid] = lsk[sid]

    magic_skill_ids = [sid for sid, meta in tree_json["skills"].items() if meta.get("kind") == "magic"]
    assert len(magic_skill_ids) == 16, f"Expected 16 magic skills, found {len(magic_skill_ids)}"

    skills_payload: dict[str, Any] = {}
    total_spec_nodes = 0
    for sid in magic_skill_ids:
        tree_node = tree_json["skills"][sid]
        skill_def = skills_json.get(sid, {})
        spec_def = tree_json["specializations"].get(sid, {})
        nodes = spec_def.get("nodes", [])
        total_spec_nodes += len(nodes)

        # Compute max spec total cost honoring exclusiveGroup
        non_ex = sum(int(n.get("maxRank", 1)) * int(n.get("cost", 1)) for n in nodes if not n.get("exclusiveGroup"))
        ex_groups: dict[str, int] = {}
        for n in nodes:
            g = n.get("exclusiveGroup")
            if g:
                ex_groups[g] = max(ex_groups.get(g, 0), int(n.get("maxRank", 1)) * int(n.get("cost", 1)))
        total_spec_cost = non_ex + sum(ex_groups.values())

        skills_payload[sid] = {
            "skill_id": sid,
            "name": skill_def.get("name", sid),
            "tree_meta": tree_node,
            "skills_json_raw": skill_def,
            "cpp_runtime": CPP_RUNTIME_SPECS[sid],
            "specialization": {
                "title": spec_def.get("title", ""),
                "rows": spec_def.get("rows", []),
                "node_count": len(nodes),
                "total_tree_cost": total_spec_cost,
                "max_earned_points_lv20": 20,
                "nodes": nodes,
            },
        }

    # Standardized Player Progression Profiles (exact CoreCombatFormula + staffs.json + spellbook + belt/armor)
    profiles = {
        "P1_Early_Lv5": player_stats(
            level=5, str_v=10, dex_v=10, int_v=18, con_v=10, wis_v=14, luck_v=10,
            staff_enh=0, spellbook_enh=None, crit_skill_lv=1
        ),
        "P2_Mid_Lv15": player_stats(
            level=15, str_v=10, dex_v=10, int_v=38, con_v=10, wis_v=24, luck_v=10,
            staff_enh=5, spellbook_enh=3, matk_pct=0.10, range_pct=0.50,
            equip_cdr=-0.05, equip_mp_cost_pct=-0.15, crit_skill_lv=5
        ),
        "P3_Endgame_Lv30_Standard": player_stats(
            level=30, str_v=10, dex_v=10, int_v=64, con_v=10, wis_v=36, luck_v=17,
            staff_enh=10, spellbook_enh=10, magic_dmg_bonus=0.25, staff_elem_dmg_pct=0.25,
            staff_crit_pct=0.0, staff_cdr=0.0, set_cdr=0.18, equip_cdr=-0.075,
            equip_mp_cost_pct=-0.20, cast_speed_bonus=0.16, crit_skill_lv=10,
            staff_ice_spike_delta=1, staff_chain_delta=1
        ),
        "P4_BIS_Lv50_CDR_Crit": player_stats(
            level=50, str_v=10, dex_v=10, int_v=100, con_v=10, wis_v=55, luck_v=22,
            staff_enh=15, spellbook_enh=15, magic_dmg_bonus=0.35, staff_elem_dmg_pct=0.25,
            staff_crit_pct=0.25, staff_cdr=0.25, set_cdr=0.28, equip_cdr=-0.10,
            equip_mp_cost_pct=-0.25, staff_mp_cost_pct=0.25, cast_speed_bonus=0.25,
            crit_skill_lv=20, staff_ice_spike_delta=1, staff_chain_delta=1
        ),
    }

    # Pre-computed Base Lv1 / Lv10 / Lv20 sanity anchors
    base_anchors = {
        "P1_Early_Lv5_SkillLv5": compute_base_sanity_anchors(profiles["P1_Early_Lv5"], 5),
        "P2_Mid_Lv15_SkillLv12": compute_base_sanity_anchors(profiles["P2_Mid_Lv15"], 12),
        "P3_Endgame_Lv30_SkillLv1": compute_base_sanity_anchors(profiles["P3_Endgame_Lv30_Standard"], 1),
        "P3_Endgame_Lv30_SkillLv10": compute_base_sanity_anchors(profiles["P3_Endgame_Lv30_Standard"], 10),
        "P3_Endgame_Lv30_SkillLv20": compute_base_sanity_anchors(profiles["P3_Endgame_Lv30_Standard"], 20),
        "P4_BIS_Lv50_SkillLv20": compute_base_sanity_anchors(profiles["P4_BIS_Lv50_CDR_Crit"], 20),
    }

    benchmark_monsters = [
        next(m for m in MONSTERS_CPP if m["id"] == mid)
        for mid in ("miner_zombie", "mutant3", "hand_brain", "heque")
    ]

    facts = {
        "meta": {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "project_root": PROJECT_ROOT.as_posix(),
            "magic_skill_count": len(magic_skill_ids),
            "magic_skill_ids": magic_skill_ids,
            "total_spec_nodes": total_spec_nodes,
            "monster_count": len(MONSTERS_CPP),
            "preflag_count": len(PREFLAGS),
            "skill_tree_columns": tree_json.get("columns", []),
        },
        "combat_formulas": {
            "player_core": {
                "attributes_start": 10,
                "points_per_level": 3,
                "matk": "floor(Int*1.5 + Wis*0.5) + Round(EquipMatk) + StaffMatk + SpellbookMatk",
                "max_mp": "100 + Wis*10 + Int*5 + (Level-1)*10",
                "mp_regen_per_sec": "Round((1 + Wis*0.08 + Int*0.02)*100)/100",
                "crit_chance_pct": "floor(2 + Luck) + StaffCritPct*100 + LightningHasteCrit + StormResonanceCrit(20)",
                "crit_damage_bonus": "0.50 + 0.05*(CriticalStrikeLv - 1) + LightningHasteCritDmg",
            },
            "mitigation_pipeline": {
                "defense": "EffMDef = floor(floor(MDef*(1-clamp(MagicShred,0,0.95))) * (1-clamp(MagicPen,0,1.0))); Mit = max(floor(Raw*(1 - EffMDef/(EffMDef+60))), floor(Raw*0.10))",
                "post_defense_order": [
                    "1 + MagicDamageBonus ((1+SetMagicDmg)*RuneMagicDmg - 1)",
                    "1 + MountMagicBonus",
                    "MagicVulnerability ((1 + 0.05*Stacks)*(1+RuneVuln))",
                    "FireVulnerability (1 + FireVulnBonus, IsFire only)",
                    "PetrifiedMagic (1.5x)",
                    "ElectricMultiplier (1 + ElectrifiedStacks*ElectrifiedBonus, ULightningDamage only)",
                    "Frozen 1.5x (PHYSICAL ONLY — magic NEVER gets Frozen 1.5x!)",
                    "Crit: bWeakpoint || rand*100 < max(0, CritChance - MonsterCritRes) -> floor(Val*(1+CritDamageBonus))"
                ],
                "cooldown_floor": "max(0.2, (1 - StaffCDR)*(1 - SetCDR)) * RuneSkillCD * RuneMagicCD (Runes bypass 0.2 floor; spec flat CDR subtracts before mult; reflux subtracts after cast down to 0.0s)",
                "mana_floor": "BaseCost * max(0.2, CombinedEquipStaffChainRuneFocusMul); Spec MP reductions multiply AFTER 0.2 floor down to max(1, floor(...))",
                "toughness": "Normal: AppliedHP * FormPower(Impact=1.25, Blade=1.0) * (1 - Res); BUG when arg3 FixedBaseDamage>=0: FixedBaseDamage * (1 - Res) REPLACES HP-derived toughness!"
            },
            "status_effects": {
                "burn": {"stack_cap": None, "tick_sec": 0.5, "default_mul": 0.5, "damage_type": "UFireballDamage", "can_crit": False, "gets_fire_vuln": True, "gets_set_magic_dmg": True},
                "electrified": {"overload_threshold": 5, "bonus_per_stack_base": 0.03, "overload_dmg": "floor(20+1.2*Matk+1.2*Int)", "overload_stun_sec": 1.2, "note": "Duration additive unbounded; BonusPerStack overwritten by latest applier."},
                "chill_frozen": {"slow_per_stack": 0.05, "freeze_threshold": 20, "freeze_consumes_stacks": 10, "physical_shatter_mult": 1.5, "magic_shatter_mult": 1.0},
                "magic_shred": {"cap": 0.95, "mode": "max(ratio), max(time)"},
                "fire_vuln": {"mode": "max(bonus), max(time)"},
                "weakness": {"cap": 5, "per_stack": -0.10, "duration_sec": 8.0},
            },
            "staff_and_gear": {
                "apprentice_staff": staffs_json.get("ue_apprentice_staff", {}),
                "staff_gunsmith_columns": staff_gunsmith_json.get("columns", []),
                "armor_sets_magic": {
                    "blue_mage_5pc": {"magicAttack": 0.10, "castRange": 0.50},
                    "robe": {"magicDamage": 0.18, "cooldown": 0.12},
                    "eclipse": {"magicDamage": 0.25, "cooldown": 0.18},
                    "lunar": {"magicDamage": 0.30, "cooldown": 0.22},
                    "oracle_robe": {"magicDamage": 0.35, "cooldown": 0.28},
                },
                "alchemy_spellbook": {
                    "matkFormula": {"base": 2, "intMul": 0.2, "wisMul": 0.2, "enhanceBase": 0.4, "enhanceIntMul": 0.08, "enhanceWisMul": 0.08},
                    "focusEffects": {"castSpeedMultiplier": 2.0, "manaCostMultiplier": 0.75}
                },
                "arcane_conduit_belt": {
                    "maxEnhance": 15,
                    "magicCooldownPercent": "-0.025 - 0.005*enh (-2.5% to -10%)",
                    "magicCostPercent": "-0.10 - 0.01*enh (-10% to -25%)"
                }
            }
        },
        "player_profiles": profiles,
        "weapon_dps_reference": compute_weapon_reference_dps(combat_weapons_json),
        "benchmark_monsters": benchmark_monsters,
        "all_monsters": MONSTERS_CPP,
        "monster_toughness_rules": toughness_json,
        "skills": skills_payload,
        "base_sanity_anchors": base_anchors,
        "legacy_light_magic_reference": legacy_light_spells,
        "preflags": PREFLAGS,
    }

    facts_path = out_dir / "magic_baseline_facts.json"
    facts_path.write_text(json.dumps(facts, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "generated_at": facts["meta"]["generated_at"],
        "magic_skill_ids": magic_skill_ids,
        "total_spec_nodes": total_spec_nodes,
        "preflag_count": len(PREFLAGS),
        "preflag_ids": [p["flag_id"] for p in PREFLAGS],
        "p0_preflags": [p["flag_id"] for p in PREFLAGS if p["severity_hint"] == "P0_Bug"],
        "p1_preflags": [p["flag_id"] for p in PREFLAGS if p["severity_hint"] == "P1_SevereImbalance"],
        "p2_preflags": [p["flag_id"] for p in PREFLAGS if p["severity_hint"] == "P2_Tuning"],
        "benchmark_monsters": [m["id"] for m in benchmark_monsters],
        "player_profiles": list(profiles.keys()),
    }
    (out_dir / "magic_preflag_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(
        f"EXTRACTED OK: skills={len(magic_skill_ids)}, spec_nodes={total_spec_nodes}, "
        f"monsters={len(MONSTERS_CPP)}, preflags={len(PREFLAGS)}, bytes={facts_path.stat().st_size}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
