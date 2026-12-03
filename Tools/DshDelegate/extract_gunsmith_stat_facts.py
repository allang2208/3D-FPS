#!/usr/bin/env python3
"""Extract C++-faithful baseline stat facts, stacking extremes, and P0/P1 pre-flags
for all FPSGAME weapons & tools across all 17 numeric gunsmith JSON catalogs.

Outputs into <out_dir>:
  - baseline_facts.json          : full resolved weapon/slot/option facts + preflags[]
  - weapon_stacking_summary.json : multi-slot stacking extremes, same-slot dominance,
                                   zero-drawback counts, and class-level comparison
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

# Exact stat key whitelists parsed by each C++ loader
FIREARM_LOADER_KEYS = {
    "ads_percent",
    "ads_seconds",
    "recoil_mult",
    "shake_mult",
    "stability_mult",
    "equip_speed_bonus",
    "physical_damage_mult",
    "semi_auto_only",
    "crit_damage_bonus",
    "critical_stun_seconds",
    "fire_interval_seconds",
    "fire_interval_mult",
    "bullet_speed_mult",
    "hip_spread_mult",
    "range_mult",
    "reload_mult",
    "empty_reload_mult",
    "mag_delta",
    "pellet_spread_mult",  # GunsmithSystem.cpp:279
}

MELEE_LOADER_KEYS = {
    "damage_mult", "physical_damage_mult", "physical_attack_mult", "melee_hit_bleed_stacks",
    "attack_speed_mult", "range_mult", "stamina_mult", "normal_attack_stamina_mult",
    "kill_stamina_max_ratio", "hit_reaction_mult", "toughness_damage_mult",
    "physical_armor_penetration", "block_reduction_mult", "block_stamina_mult",
    "physical_defense_mult", "damage_taken_mult", "dodge_stamina_mult", "sprint_stamina_mult",
    "dragon_seconds", "dragon_cooldown", "dragon_damage_mult", "dragon_toughness_base",
    "phoenix_seconds", "phoenix_cooldown", "phoenix_attack_speed_mult", "phoenix_heal_max_ratio",
    "phoenix_heal_hits", "combo_second_damage_mult", "combo_third_damage_mult",
    "combo_third_toughness_mult", "skill_cooldown_mult", "martial_cooldown_mult",
    "martial_damage_mult", "martial_range_mult", "magic_cooldown_mult",
    "cooldown_reduce_seconds_per_hit", "magic_damage_mult", "magic_attack_mult",
    "rune_blade_count_add", "rune_blade_damage_multiplier", "rune_blade_count_override",
    "rune_blade_blast_radius_cm", "rune_blade_cooldown_mult", "magic_cost_mult",
    "heavy_damage_mult", "heavy_toughness_mult", "heavy_damage_add", "whirlwind_damage_add",
    "heavy_charge_speed_bonus", "oath_heavy_physical_mult", "oath_charge_stamina_mult",
    "physical_attack_add", "knockback_mult", "all_attack_knockback_mult",
    "all_attack_damage_mult", "quick_combat_damage_add", "quick_combat_knockback_mult",
    "quick_combat_range_mult", "quick_combat_toughness_mult", "quick_combat_bleed_chance",
    "quick_combat_tiger_roar_toughness_bonus", "quick_combat_tiger_roar_seconds",
    "quick_combat_physical_vulnerability_bonus", "quick_combat_physical_vulnerability_seconds",
    "quick_combat_aoe", "quick_combat_rune_vulnerability", "quick_combat_rune_vulnerability_seconds",
    "rune_intelligence", "rune_wisdom", "innate_erosion_mult", "time_sand_echo_ratio",
    "time_sand_echo_delay", "hit_health_return_ratio", "hit_mana_return_ratio",
    "rune_vulnerability", "rune_vulnerability_seconds", "parry_window_mult",
    "riposte_attack_speed_mult", "riposte_stamina_mult", "riposte_seconds",
    "cloven_seconds", "cloven_physical_mult", "cloven_toughness_mult",
    "critical_chance_add", "melee_critical_chance_add", "melee_critical_damage_bonus",
    "zhenmo_seconds", "zhenmo_radius_cm", "zhenmo_damage_taken_bonus", "zhenmo_slow",
    "jingang_bonus", "jingang_high_threshold", "jingang_low_threshold",
    "jingang_leech_seconds", "jingang_leech_ratio", "panchi_seconds", "panchi_max_stacks",
    "panchi_toughness_per_stack", "panchi_cooldown", "panchi_radius_cm",
    "panchi_angle_degrees", "panchi_pull_cm", "panchi_magic_damage_scale",
}

WARHAMMER_LOADER_KEYS = {
    "physical_damage_mult", "physical_attack_add", "attack_speed_mult", "range_mult",
    "stamina_mult", "normal_attack_stamina_mult", "kill_stamina_max_ratio", "critical_chance_add",
    "melee_critical_chance_add", "melee_critical_damage_bonus", "block_stamina_mult",
    "toughness_damage_mult", "melee_hit_bleed_stacks", "physical_armor_penetration",
    "heavy_charge_speed_bonus", "heavy_release_stamina_mult", "heavy_damage_mult",
    "heavy_toughness_mult", "quick_combat_damage_add", "quick_combat_aoe",
    "quick_combat_weapon_damage", "quick_combat_knockback_mult", "quick_combat_toughness_mult",
    "skill_cooldown_mult", "martial_cooldown_mult", "martial_damage_mult",
    "magic_cooldown_mult", "magic_damage_mult", "rune_intelligence", "rune_wisdom",
    "rune_vulnerability", "rune_vulnerability_seconds",
    "shockwave_radius_mult",  # WarhammerCombat.cpp:35
    # RuneboundHammerTuning JSON-backed keys (ProductionRuneboundStarOath.cpp, 2026-12-02)
    "physical_attack_mult", "magic_attack_mult", "intelligence_mult", "wisdom_mult",
}

# Keys known to be hardcoded in C++ tuning headers rather than dynamically read from JSON
HARDCODED_CPP_KEYS: dict[tuple[str, str, str], str] = {}

BOW_LOADER_KEYS = {
    "damage_mult", "draw_mult", "draw_speed_bonus", "rhythm_window_bonus",
    "shot_damage_mult", "physical_damage_mult", "range_mult", "crit_damage_bonus",
    "speed_mult", "stamina_mult", "nock_mult", "charge_stamina_mult",
    "magic_damage_mult", "mana_cost_mult", "piercing_damage_mult",
    "sway_mult", "spread_mult", "ads_mult",
}

TOOL_LOADER_KEYS = {
    "damage_mult", "attack_speed_mult", "stamina_mult", "combat_reach_mult",
    "toughness_damage_mult", "harvest_yield_mult", "harvest_reach_mult",
    "harvest_radius_add_cm", "bonus_harvest_chance", "crit_chance_add",
    "harvest_hits_add",
}

# Direction table: +1 means higher is better (beneficial), -1 means lower is better (beneficial)
STAT_DIRECTION = {
    # Firearms
    "physical_damage_mult": +1, "bullet_speed_mult": +1, "range_mult": +1,
    "stability_mult": +1, "equip_speed_bonus": +1, "crit_damage_bonus": +1,
    "critical_stun_seconds": +1, "mag_delta": +1,
    "recoil_mult": -1, "shake_mult": -1, "hip_spread_mult": -1,
    "pellet_spread_mult": -1, "fire_interval_mult": -1, "reload_mult": -1,
    "empty_reload_mult": -1, "ads_percent": -1, "ads_seconds": -1,
    # Melee / Warhammer / Kukri
    "damage_mult": +1, "physical_attack_mult": +1, "physical_attack_add": +1,
    "attack_speed_mult": +1, "toughness_damage_mult": +1,
    "physical_armor_penetration": +1, "block_reduction_mult": +1,
    "physical_defense_mult": +1, "hit_reaction_mult": +1,
    "kill_stamina_max_ratio": +1, "melee_hit_bleed_stacks": +1,
    "combo_second_damage_mult": +1, "combo_third_damage_mult": +1,
    "combo_third_toughness_mult": +1, "martial_damage_mult": +1,
    "martial_range_mult": +1, "magic_damage_mult": +1, "magic_attack_mult": +1,
    "cooldown_reduce_seconds_per_hit": +1, "heavy_damage_mult": +1,
    "heavy_toughness_mult": +1, "heavy_damage_add": +1, "whirlwind_damage_add": +1,
    "heavy_charge_speed_bonus": +1, "oath_heavy_physical_mult": +1,
    "knockback_mult": +1, "all_attack_knockback_mult": +1, "all_attack_damage_mult": +1,
    "quick_combat_damage_add": +1, "quick_combat_knockback_mult": +1,
    "quick_combat_range_mult": +1, "quick_combat_toughness_mult": +1,
    "quick_combat_bleed_chance": +1, "rune_intelligence": +1, "rune_wisdom": +1,
    "innate_erosion_mult": +1, "hit_health_return_ratio": +1, "hit_mana_return_ratio": +1,
    "rune_vulnerability": +1, "parry_window_mult": +1, "riposte_attack_speed_mult": +1,
    "critical_chance_add": +1, "melee_critical_chance_add": +1,
    "melee_critical_damage_bonus": +1, "shockwave_radius_mult": +1,
    "intelligence_mult": +1, "wisdom_mult": +1,
    "stamina_mult": -1, "normal_attack_stamina_mult": -1, "block_stamina_mult": -1,
    "damage_taken_mult": -1, "dodge_stamina_mult": -1, "sprint_stamina_mult": -1,
    "skill_cooldown_mult": -1, "martial_cooldown_mult": -1, "magic_cooldown_mult": -1,
    "rune_blade_cooldown_mult": -1, "magic_cost_mult": -1,
    "oath_charge_stamina_mult": -1, "heavy_release_stamina_mult": -1,
    "riposte_stamina_mult": -1,
    # Bow
    "draw_speed_bonus": +1, "rhythm_window_bonus": +1, "shot_damage_mult": +1,
    "speed_mult": +1, "piercing_damage_mult": +1,
    "draw_mult": -1, "nock_mult": -1, "charge_stamina_mult": -1,
    "mana_cost_mult": -1, "sway_mult": -1, "spread_mult": -1, "ads_mult": -1,
    # Tool
    "combat_reach_mult": +1, "harvest_yield_mult": +1, "harvest_reach_mult": +1,
    "harvest_radius_add_cm": +1, "bonus_harvest_chance": +1, "crit_chance_add": +1,
    "harvest_hits_add": -1,
    # Staff
    "castSpeedPercent": +1, "chainSpellDamagePercent": +1, "electricDamagePercent": +1,
    "electricStunExtendMs": +1, "fireBurnDamageMul": +1, "fireDamagePercent": +1,
    "fireballExplosionRadiusPercent": +1, "holyLightHoTStacks": +1,
    "iceChillSlowPercent": +1, "iceDamagePercent": +1, "iceSpikeCountDelta": +1,
    "lightHasteStacks": +1, "lightHealPercent": +1, "lightningChainTargetsDelta": +1,
    "magicCooldownPercent": +1, "magicCritPercent": +1, "magicDamagePercent": +1,
    "magicRangePercent": +1, "castHasteStacks": +1,
    "magicMpCostPercent": -1, "chainSpellMpCostPercent": -1,
}

# Baseline neutral value for each stat key (1.0 for *_mult, 0.0 for additive)
def stat_neutral(key: str) -> float:
    if key.endswith("_mult") or key.endswith("Multiplier") or key in ("fireBurnDamageMul",):
        return 1.0
    return 0.0


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def classify_weapon(wid: str, group: str) -> str:
    if group == "firearm":
        if wid in ("ue_m1911", "ue_g18", "ue_pit_viper2011", "ue_dan_wesson715", "ue_rsh12"):
            return "firearm_pistol"
        if wid in ("ue_pkm_lowpoly", "ue_m249", "ue_lmg201"):
            return "firearm_lmg"
        if wid in ("ue_super90", "ue_m870", "ue_saiga12k"):
            return "firearm_shotgun"
        if wid in ("ue_svd", "ue_svch", "ue_m24"):
            return "firearm_sniper"
        return "firearm_ar"
    if group == "melee":
        return "melee_greatsword"
    if group == "warhammer":
        return "melee_onehand" if wid in ("ue_kukri", "ue_tactical_hatchet") else "melee_warhammer"
    return group


def parse_tiers_from_header(header_path: Path) -> dict[tuple[str, str, str], str]:
    """Best-effort exact mirror of GunsmithModificationTier.h rules."""
    txt = header_path.read_text(encoding="utf-8-sig")
    # Build direct evaluator matching GunsmithModificationTier.h logic
    return {"_src": txt}  # We implement resolve_tier() directly below matching the C++ lines 22-181


LMG_WEAPONS = {"ue_m249", "ue_lmg201", "ue_pkm_lowpoly"}
SECONDARY_TACTICAL_WEAPONS = {
    "ue_m4a1", "ue_akm", "ue_qbz191", "ue_ash12", "ue_m16a2", "ue_a762",
    "ue_svd", "ue_svch", "ue_pkm_lowpoly", "ue_lmg201", "ue_hk416", "ue_saiga12k",
}
WARHAMMER_WEAPONS = {"ue_steel_warhammer", "ue_runebound_warhammer", "ue_thunder_god_hammer"}
COMMON_RUNES = {"strength_rune", "haste_rune", "resonance_rune", "erosion_rune", "conduction_rune"}


def is_warhammer_rune(weapon: str, rune: str) -> bool:
    if rune in COMMON_RUNES:
        return True
    if weapon == "ue_thunder_god_hammer" and rune in ("lei_ming_rune", "hui_xiang_rune"):
        return True
    if weapon == "ue_runebound_warhammer" and rune in ("swift_mana_rune", "destruction_mana_rune"):
        return True
    return False


def resolve_tier(weapon: str, slot: str, oid: str, is_factory: bool) -> str:
    if is_factory or oid in ("", "false", "none"):
        return "Factory"
    if weapon == "ue_akm" and slot == "body" and oid == "iron_sturgeon_red_ridge":
        return "Legendary"
    if weapon == "ue_apprentice_staff":
        if slot == "crown" and oid in ("spike_crown", "current_crown", "wreath_crown", "heat_crown"):
            return "Legendary"
        if slot == "head_crystal" and oid in ("frozen_crystal", "magma_core", "jade_spirit_crystal", "storm_core"):
            return "Special"
        if slot == "tail_charm" and oid in ("ice_soul_pendant", "thunder_bell", "purification_vine", "flame_pendant"):
            return "Special"
        return "Common"
    if weapon == "ue_zhanmadao" and slot == "grip" and oid == "pojun_longhaft":
        return "Special"
    if slot == "underbarrel" and oid == "lmg_stability_foregrip" and weapon in LMG_WEAPONS:
        return "Special"
    if weapon == "ue_highland_claymore" and slot == "blade_1" and oid in ("highland_broadblade", "highland_ridge_piercer"):
        return "Legendary"
    if weapon == "ue_forged_steel_greatsword" and slot == "blade_1" and oid in ("hollow_blade", "executioner_blade"):
        return "Legendary"
    if weapon == "ue_forged_steel_greatsword" and slot == "pommel" and oid in ("ring_chain_pommel", "fishtail_pommel"):
        return "Special"
    if weapon == "ue_tactical_hatchet" and slot == "blade_1" and oid in ("hatchet_ghost_scythe", "hatchet_falcon_edge"):
        return "Legendary"
    if weapon == "ue_tactical_hatchet" and slot == "grip" and oid in ("hatchet_grip_long", "hatchet_grip_agile"):
        return "Special"
    if weapon in ("ue_tactical_hatchet", "ue_kukri") and slot == "pommel" and oid in ("knife_pommel_chenheng", "knife_pommel_yangu"):
        return "Special"
    if weapon == "ue_rune_sword" and slot == "blade_material" and oid in ("time_sand_gold", "frost_crystal"):
        return "Legendary"
    if weapon == "ue_frost_crystal_sword" and slot == "blade_material" and oid in ("red_magic_crystal", "high_energy_magic_crystal"):
        return "Special"
    if slot == "blade_material" and oid in ("damascus_steel", "meteoric_iron"):
        return "Special"
    if weapon == "ue_highland_claymore" and slot == "blade_material" and oid in ("blackthorn_steel", "whitehart_mithril"):
        return "Special"
    if weapon == "ue_tactical_hatchet" and slot == "lanyard" and oid in ("hatchet_lanyard_ember_wedge", "hatchet_lanyard_raven_whistle"):
        return "Special"
    if weapon == "ue_kukri" and slot == "lanyard" and oid in ("kukri_lanyard_relentless", "kukri_lanyard_decisive"):
        return "Legendary"
    if weapon == "ue_m24" and slot == "stock" and oid == "m24_carbon_spine_stock":
        return "Special"
    if slot == "stock" and oid == "sniper_skeleton_stock" and weapon in ("ue_m24", "ue_svd", "ue_svch"):
        return "Special"
    if weapon == "ue_m24" and slot == "body" and oid == "m24_advanced_action":
        return "Special"
    if weapon == "ue_m24" and slot == "bolt" and oid == "m24_carbon_light_bolt":
        return "Special"
    if weapon == "ue_thunder_god_hammer" and slot == "head_mount" and oid in ("guan_lei_seat", "ji_lei_seat"):
        return "Legendary"
    if weapon == "ue_thunder_god_hammer" and slot == "pommel" and oid in ("lei_xi_pommel", "zhen_ting_pommel"):
        return "Special"
    if weapon == "ue_thunder_god_hammer" and slot == "rune" and oid in ("lei_ming_rune", "hui_xiang_rune"):
        return "Special"
    if weapon == "ue_thunder_god_hammer" and slot == "grip" and oid in ("static_field_grip", "coil_grip"):
        return "Special"
    if weapon == "ue_kukri" and slot == "blade_1" and oid in ("hunter_blade", "canine_blade"):
        return "Special"
    if weapon == "bow_frontier_compound" and slot == "riser" and oid in ("frontier_eclipse", "frontier_aurora"):
        return "Legendary"
    if weapon == "bow_frontier_compound" and slot == "stabilizer" and oid in ("shade_compact", "far_ridge"):
        return "Special"
    if slot == "string" and oid in ("highland_mountain_echo", "highland_cadence"):
        return "Special"
    if weapon == "bow_woodsteel" and slot == "sight" and oid == "highland_peakwatch_3_6x":
        return "Special"
    if weapon == "bow_woodsteel" and slot == "riser" and oid in ("highland_far_peak", "highland_cloudpiercer"):
        return "Special"
    if weapon in WARHAMMER_WEAPONS and slot == "head_mount" and oid in ("ancient_breaking_seal_seat", "storm_drive_seat", "conical_seat"):
        return "Special"
    if weapon == "ue_runebound_warhammer" and slot == "pommel" and oid in ("empowered_mana_orb", "star_tide_core"):
        return "Special"
    if weapon == "ue_runebound_warhammer" and slot == "rune" and oid in ("swift_mana_rune", "destruction_mana_rune"):
        return "Special"
    if slot == "muzzle" and ((oid == "sniper_heavy_suppressor" and weapon in ("ue_svd", "ue_svch")) or (oid == "sniper_zhiming" and weapon in ("ue_svd", "ue_svch", "ue_m24"))):
        return "Special"
    if weapon == "ue_rune_sword" and slot == "guard" and oid in ("twin_star_guard", "starfall_nexus_guard"):
        return "Legendary"
    if weapon == "ue_saiga12k" and slot == "stock" and oid == "saiga12k_bump_stock":
        return "Special"
    if weapon == "ue_saiga12k" and slot == "magazine" and oid == "saiga12k_drum20":
        return "Legendary"
    if weapon == "ue_steel_warhammer" and slot == "hammer_heads" and oid == "meteor_core":
        return "Legendary"
    if weapon == "ue_runebound_warhammer" and slot == "hammer_heads" and oid in ("star_oath_sealing_anvil", "final_toll_soul_bell"):
        return "Legendary"
    if slot == "optic" and oid == "thermal_scope":
        return "Legendary"
    if slot == "trigger" and oid == "legendary_full_auto_trigger":
        return "Legendary"
    if slot == "stock" and oid == "legendary_adjustable_tactical_stock":
        return "Legendary"
    if slot in ("tactical", "tactical_secondary") and oid == "blessed_laser":
        return "Legendary"
    if weapon == "ue_xuanchi_zhenyue" and slot == "blade_2" and oid in ("zhenmo_rune", "jingang_rune"):
        return "Legendary"
    if weapon == "ue_zhanmadao" and slot == "blade_2" and oid == "beiwei_rune":
        return "Special"
    if weapon == "ue_frost_crystal_sword" and slot == "blade_1" and oid in ("star_marrow", "rift_piercer"):
        return "Legendary"
    if weapon == "ue_zhanmadao" and slot == "blade_2" and oid in ("chixiao_rune", "zhufeng_rune"):
        return "Legendary"
    if slot == "hammer_heads" and oid == "pointed_hammer":
        return "Special"
    special_checks = (
        (weapon == "ue_pit_viper2011" and slot == "reargrip" and oid == "pit_viper_vip_scales")
        or (weapon == "ue_pit_viper2011" and slot == "muzzle" and oid == "pit_viper_si_compensator")
        or (weapon == "ue_g18" and slot == "magazine" and oid == "g18_drum_50")
        or (slot == "muzzle" and oid in ("shotgun_choke", "shotgun_birdcage_flash_hider", "shotgun_suppressor", "shotgun_duckbill"))
        or (slot == "magazine" and ((weapon == "ue_super90" and oid == "super90_extended_tube") or (weapon == "ue_m870" and oid == "m870_tube_extension")))
        or (weapon == "ue_m870" and slot == "trigger" and oid == "m870_lightweight_trigger_kit")
        or (weapon in ("ue_frost_crystal_sword", "ue_rune_sword") and slot == "pommel" and oid in ("pommel_mana_orb", "ballast_rune"))
        or (weapon == "ue_xuanchi_zhenyue" and slot == "guard" and oid == "panchi_zhanyue")
        or (weapon == "ue_rsh12" and slot == "muzzle" and oid in ("rsh12_heavy_suppressor", "rsh12_large_caliber_brake"))
        or (weapon == "ue_rsh12" and slot == "grip_body" and oid in ("rsh12_heavy_grip", "rsh12_quickdraw_grip"))
        or (weapon == "ue_rsh12" and slot == "optic" and oid in ("rsh12_square_sight", "rsh12_tactical_square_sight"))
        or (weapon == "ue_zhanmadao" and slot == "blade_1" and oid in ("yanling_edge", "tengyun_dragon"))
        or (weapon in ("ue_tang_dao", "ue_xuanchi_zhenyue") and (
            (slot == "blade_1" and oid in ("yanling_edge", "tengyun_dragon"))
            or (slot == "blade_2" and oid in ("auspicious_cloud_rune", "mountain_rune"))
            or (slot == "guard" and oid in ("xuan_cloud_dragon", "phoenix_feather"))
            or (slot == "pommel" and oid in ("yanling_breaker", "tiger_mountain"))
        ))
        or (weapon == "ue_highland_claymore" and (
            (slot == "blade_2" and oid in ("wild_rune", "highland_oath_rune"))
            or (slot == "guard" and oid in ("highland_cloven_guard", "highland_gale_wing"))
            or (slot == "pommel" and oid in ("highland_thorn_crown", "highland_gale_oath"))
        ))
        or (weapon == "ue_frost_crystal_sword" and slot == "blade_2" and oid == "spirit_burst_rune")
        or (weapon == "ue_rune_sword" and slot == "blade_2" and oid in ("golden_glow_rune", "silver_glow_rune"))
        or (weapon == "ue_ash12" and (
            (slot == "muzzle" and oid in ("ash12_tactical_suppressor", "ash12_tactical_brake"))
            or (slot == "stock" and oid == "ash12_cheek_rest")
        ))
    )
    return "Special" if special_checks else "Common"


TIER_UNLOCK_SOULS = {"Factory": 0, "Common": 200, "Special": 500, "Legendary": 1200}

# Copy-vs-stat check helpers (maps Chinese pill keywords -> expected stat key + expected sign mapping)
PILL_PCT_RE = re.compile(r"([+\-])\s*(\d+(?:\.\d+)?)\s*%")
PILL_SEC_RE = re.compile(r"([+\-])\s*(\d+(?:\.\d+)?)\s*秒")
PILL_MAG_RE = re.compile(r"弹[匣容巢筒].*?([+\-])\s*(\d+)")

# Keyword -> (stat_key, mode)
# mode: 'mult_direct' (text +X% => val = 1 + X/100; -X% => val = 1 - X/100)
#       'mult_inv_speed' (text 射速+X% => fire_interval_mult ~ 1/(1+X/100) or 1-X/100)
#       'add_frac' (text +X% => val = +X/100)
#       'add_pct' (text +X% => val = +X)
PILL_CHECKS = [
    ("后坐力", "recoil_mult", "mult_direct"),
    ("镜头抖动", "shake_mult", "mult_direct"),
    ("枪械稳定性", "stability_mult", "mult_direct"),
    ("腰射散布", "hip_spread_mult", "mult_direct"),
    ("弹丸散布", "pellet_spread_mult", "mult_direct"),
    ("有效射程", "range_mult", "mult_direct"),
    ("子弹速度", "bullet_speed_mult", "mult_direct"),
    ("开镜耗时", "ads_percent", "add_frac"),
    ("空仓换弹", "empty_reload_mult", "mult_direct"),
    ("换弹耗时", "reload_mult", "mult_direct"),
    ("切枪速度", "equip_speed_bonus", "add_frac"),
    ("拔枪速度", "equip_speed_bonus", "add_frac"),
    ("攻速", "attack_speed_mult", "mult_direct"),
    ("挥速", "attack_speed_mult", "mult_direct"),
    ("蓄力速度", "heavy_charge_speed_bonus", "add_frac"),
    ("重击伤害", "heavy_damage_mult", "mult_direct"),
    ("重击削韧", "heavy_toughness_mult", "mult_direct"),
    ("韧性伤害", "toughness_damage_mult", "mult_direct"),
    ("削韧", "toughness_damage_mult", "mult_direct"),
    ("格挡体耗", "block_stamina_mult", "mult_direct"),
    ("格挡减伤", "block_reduction_mult", "mult_direct"),
    ("弹反窗口", "parry_window_mult", "mult_direct"),
    ("物理穿透", "physical_armor_penetration", "add_frac"),
    ("穿甲", "physical_armor_penetration", "add_frac"),
    ("武技冷却", "martial_cooldown_mult", "mult_direct"),
    ("技能冷却", "skill_cooldown_mult", "mult_direct"),
    ("魔法冷却", "magic_cooldown_mult", "mult_direct"),
    ("受击伤害", "damage_taken_mult", "mult_direct"),
    ("闪避体耗", "dodge_stamina_mult", "mult_direct"),
    ("拉弓速度", "draw_speed_bonus", "add_frac"),
    ("采集产量", "harvest_yield_mult", "mult_direct"),
    ("体力消耗", "stamina_mult", "mult_direct"),
    ("普攻体耗", "normal_attack_stamina_mult", "mult_direct"),
    ("普攻体力", "normal_attack_stamina_mult", "mult_direct"),
    ("物理伤害", "physical_damage_mult", "mult_direct"),
    ("暴击伤害", "crit_damage_bonus", "add_frac"),
    ("近战暴伤", "melee_critical_damage_bonus", "add_frac"),
    ("暴击率", "melee_critical_chance_add", "add_pct"),
    ("射速", "fire_interval_mult", "mult_inv_speed"),
]


def eval_stat_polarity(stats: dict[str, Any], effects: Any) -> tuple[int, int]:
    """Count (positive_mods, negative_mods) from stats and effects."""
    pos = neg = 0
    for k, v in stats.items():
        if isinstance(v, bool):
            if v:
                if k == "semi_auto_only":
                    neg += 1
                else:
                    pos += 1
            continue
        if not isinstance(v, (int, float)):
            continue
        d = STAT_DIRECTION.get(k)
        if d is None:
            continue
        neutral = stat_neutral(k)
        delta = v - neutral
        if abs(delta) < 1e-6:
            continue
        if delta * d > 0:
            pos += 1
        else:
            neg += 1
    if isinstance(effects, list):
        e_pos = sum(1 for e in effects if isinstance(e, dict) and e.get("benefit", 0) > 0)
        e_neg = sum(1 for e in effects if isinstance(e, dict) and e.get("benefit", 0) < 0)
        pos = max(pos, e_pos)
        neg = max(neg, e_neg)
    return pos, neg


def check_copy_vs_stats(group: str, stats: dict[str, Any], effects: Any) -> list[str]:
    issues: list[str] = []
    if not isinstance(effects, list):
        return issues
    for eff in effects:
        if not isinstance(eff, dict):
            continue
        text = str(eff.get("text", "")).strip()
        benefit = eff.get("benefit", 0)
        m = PILL_PCT_RE.search(text)
        if m:
            sign = +1 if m.group(1) == "+" else -1
            pct = float(m.group(2))
            for kw, skey, mode in PILL_CHECKS:
                if kw not in text:
                    continue
                # Skip specialized compound phrases
                if kw == "削韧" and ("重击削韧" in text or "三段" in text or "速战" in text or "震" in text or "冲" in text):
                    continue
                if kw == "换弹耗时" and "空仓" in text:
                    continue
                if kw == "后坐力" and ("连射" in text or "叠加" in text):
                    continue
                if kw == "体力消耗" and ("格挡" in text or "闪避" in text or "冲刺" in text or "蓄力" in text or "重击" in text or "普攻" in text):
                    continue
                if kw == "物理伤害" and ("重击" in text or "连段" in text or "技能" in text or "武技" in text or "冲" in text):
                    continue
                if kw == "暴击伤害" and "melee_critical_damage_bonus" in stats:
                    skey = "melee_critical_damage_bonus"
                if kw == "暴击率":
                    if "melee_critical_chance_add" in stats:
                        skey = "melee_critical_chance_add"
                    elif "critical_chance_add" in stats:
                        skey = "critical_chance_add"
                    elif "crit_chance_add" in stats:
                        skey = "crit_chance_add"
                if skey not in stats:
                    # Handle common alias (e.g. reload_mult covers empty_reload_mult if not split)
                    if skey == "empty_reload_mult" and "reload_mult" in stats:
                        continue
                    if skey == "draw_speed_bonus" and "draw_mult" in stats:
                        val = stats["draw_mult"]
                        eff_speed_pct = (1.0 / max(0.05, val) - 1.0) * 100.0
                        if abs(eff_speed_pct - sign * pct) > 2.0:
                            issues.append(f"text='{text}' vs draw_mult={val} (speed={eff_speed_pct:+.1f}%)")
                        break
                    continue
                val = stats[skey]
                if not isinstance(val, (int, float)):
                    break
                if mode == "mult_direct":
                    expected = 1.0 + sign * (pct / 100.0)
                    # Check both direct (1 +/- p) and inverse (1 / (1 +/- p)) tolerance
                    if abs(val - expected) > 0.015:
                        issues.append(f"text='{text}' vs {skey}={val} (expected ~{expected:.3f})")
                elif mode == "mult_inv_speed":
                    expected_inv = 1.0 / max(0.05, 1.0 + sign * (pct / 100.0))
                    expected_lin = 1.0 - sign * (pct / 100.0)
                    if min(abs(val - expected_inv), abs(val - expected_lin)) > 0.025:
                        issues.append(f"text='{text}' vs {skey}={val} (expected ~{expected_inv:.3f} or {expected_lin:.3f})")
                elif mode == "add_frac":
                    expected = sign * (pct / 100.0)
                    if abs(val - expected) > 0.015:
                        issues.append(f"text='{text}' vs {skey}={val} (expected ~{expected:.3f})")
                elif mode == "add_pct":
                    # Support either fraction (0.05) or percent (5.0)
                    expected_pct = sign * pct
                    expected_frac = sign * (pct / 100.0)
                    if min(abs(val - expected_pct), abs(val - expected_frac)) > 0.15:
                        issues.append(f"text='{text}' vs {skey}={val} (expected ~{expected_pct} or {expected_frac})")
                # Check benefit sign against stat direction
                sdir = STAT_DIRECTION.get(skey)
                if sdir is not None and benefit in (-1, 1):
                    neutral = stat_neutral(skey)
                    actual_good = (val - neutral) * sdir > 0
                    if actual_good and benefit < 0:
                        issues.append(f"BENEFIT_SIGN: text='{text}' benefit=-1 but {skey}={val} is beneficial")
                    elif (not actual_good) and abs(val - neutral) > 1e-6 and benefit > 0:
                        issues.append(f"BENEFIT_SIGN: text='{text}' benefit=+1 but {skey}={val} is detrimental")
                break
        # Check magazine delta
        mm = PILL_MAG_RE.search(text)
        if mm and "mag_delta" in stats:
            sign = +1 if mm.group(1) == "+" else -1
            num = int(mm.group(2))
            if int(stats["mag_delta"]) != sign * num:
                issues.append(f"text='{text}' vs mag_delta={stats['mag_delta']}")
    return issues


def resolve_all_weapons(project_root: Path, override_dir: Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    data_dir = project_root / "Content" / "ColdSteelData"
    def load_data(name: str) -> Any:
        if override_dir is not None:
            cand = override_dir / name
            if cand.exists():
                return load_json(cand)
        return load_json(data_dir / name)

    items_raw = load_data("items.json")
    items_map: dict[str, dict[str, Any]] = {}
    if isinstance(items_raw, list):
        for it in items_raw:
            if isinstance(it, dict) and "id" in it:
                items_map[it["id"]] = it
    elif isinstance(items_raw, dict):
        for it in items_raw.get("items", []):
            if isinstance(it, dict) and "id" in it:
                items_map[it["id"]] = it
        for k, v in items_raw.items():
            if isinstance(v, dict) and k != "items":
                items_map.setdefault(k, v)

    formulas = load_data("combat-weapon-formulas.json")
    weapons: list[dict[str, Any]] = []
    preflags: list[dict[str, Any]] = []
    flag_seq = 0

    def add_flag(severity: str, kind: str, weapon_id: str, slot: str, option_id: str, source_file: str, detail: str) -> str:
        nonlocal flag_seq
        flag_seq += 1
        fid = f"PF-{flag_seq:03d}"
        preflags.append({
            "flag_id": fid,
            "severity": severity,
            "kind": kind,
            "weapon_id": weapon_id,
            "slot": slot,
            "option_id": option_id,
            "source_file": source_file,
            "detail": detail,
        })
        return fid

    # 1. FIREARMS (gunsmith.json)
    gs = load_data("gunsmith.json")
    common_opts = gs.get("common_options", {})
    lmg_opts = gs.get("lmg_options", {})
    pistol_grip_opts = gs.get("pistol_grip_surface_options", [])

    for w in gs.get("weapons", []):
        wid = w["id"]
        allowed = list(w.get("allowed", []))
        raw_opts = {k: list(v) for k, v in w.get("options", {}).items()}
        opt_source: dict[tuple[str, str], str] = {}
        for s, arr in raw_opts.items():
            for o in arr:
                opt_source[(s, o["id"])] = "gunsmith.json"

        inherit_common = w.get("inherit_common_options", True)
        if inherit_common or wid == "ue_m24":
            for s, arr in common_opts.items():
                if not inherit_common and s != "tactical":
                    continue
                if s not in allowed:
                    allowed.append(s)
                cur = raw_opts.setdefault(s, [])
                cur_ids = {x["id"] for x in cur}
                for entry in arr:
                    if entry["id"] not in cur_ids:
                        cur.append(entry)
                        cur_ids.add(entry["id"])
                        opt_source[(s, entry["id"])] = "gunsmith.json#common_options"

        if wid in LMG_WEAPONS:
            for s, arr in lmg_opts.items():
                if s not in allowed:
                    allowed.append(s)
                cur = raw_opts.setdefault(s, [])
                cur_ids = {x["id"] for x in cur}
                for entry in arr:
                    if entry["id"] not in cur_ids:
                        cur.append(entry)
                        cur_ids.add(entry["id"])
                        opt_source[(s, entry["id"])] = "gunsmith.json#lmg_options"

        pgs = w.get("pistol_grip_surface")
        if isinstance(pgs, dict) and pgs.get("mesh"):
            if "reargrip" not in allowed:
                allowed.append("reargrip")
            cur = raw_opts.setdefault("reargrip", [])
            cur_ids = {x["id"] for x in cur}
            for entry in pistol_grip_opts:
                if entry["id"] not in cur_ids:
                    cur.append(entry)
                    cur_ids.add(entry["id"])
                    opt_source[("reargrip", entry["id"])] = "gunsmith.json#pistol_grip_surface_options"

        if wid in SECONDARY_TACTICAL_WEAPONS and "tactical" in raw_opts:
            if "tactical_secondary" not in allowed:
                allowed.append("tactical_secondary")
            raw_opts["tactical_secondary"] = list(raw_opts["tactical"])
            for entry in raw_opts["tactical_secondary"]:
                opt_source[("tactical_secondary", entry["id"])] = opt_source.get(("tactical", entry["id"]), "gunsmith.json")

        default_parts = w.get("default_parts", {})
        base = dict(w.get("base", {}))
        if wid in formulas:
            base["formula"] = formulas[wid]
        options_by_slot: dict[str, list[dict[str, Any]]] = {}
        for s in allowed:
            slot_entries = []
            for entry in raw_opts.get(s, []):
                oid = entry["id"]
                is_factory = (oid in ("false", "none")) or (default_parts.get(s) == oid)
                stats = dict(entry.get("stats", {}))
                effects = entry.get("effects", [])
                se = entry.get("special_effects", [])
                src_fn = opt_source.get((s, oid), "gunsmith.json")
                tier = resolve_tier(wid, s, oid, is_factory)
                pos, neg = eval_stat_polarity(stats, effects)
                aflags = []
                for sk in stats:
                    if sk not in FIREARM_LOADER_KEYS:
                        aflags.append(add_flag("P0", "UNPARSED_STAT_KEY", wid, s, oid, src_fn, f"Firearm loader does not parse stats.{sk}={stats[sk]}"))
                for msg in check_copy_vs_stats("firearm", stats, effects):
                    # Avoid duplicating identical common-option copy mismatch across 20 weapons — flag once on first weapon or weapon-specific
                    sev = "P0" if "BENEFIT_SIGN" in msg else "P1"
                    aflags.append(add_flag(sev, "COPY_STAT_MISMATCH", wid, s, oid, src_fn, msg))
                if not is_factory and not stats and not se and oid not in ("none", "false") and s not in ("optic", "tactical", "tactical_secondary", "blade_material"):
                    aflags.append(add_flag("P1", "EMPTY_STATS_NON_FACTORY", wid, s, oid, src_fn, "Non-factory option has empty stats and no special_effects"))
                slot_entries.append({
                    "option_id": oid,
                    "name": entry.get("name", oid),
                    "tier": tier,
                    "unlock_souls": TIER_UNLOCK_SOULS[tier],
                    "is_factory": is_factory,
                    "source_file": src_fn,
                    "stats": stats,
                    "effects": effects,
                    "special_effects": se,
                    "pos_count": pos,
                    "neg_count": neg,
                    "zero_drawback": (not is_factory) and pos > 0 and neg == 0,
                    "preflag_ids": aflags,
                })
            options_by_slot[s] = slot_entries

        weapons.append({
            "weapon_id": wid,
            "name": w.get("name", wid),
            "group": "firearm",
            "category": classify_weapon(wid, "firearm"),
            "source_file": "gunsmith.json",
            "base_stats": base,
            "default_parts": default_parts,
            "slots": allowed,
            "options_by_slot": options_by_slot,
        })

    # 2. TWO-HANDED SWORDS (melee-gunsmith.json)
    mg = load_data("melee-gunsmith.json")
    melee_cols = mg.get("columns", [])
    melee_slots = [c["key"] for c in melee_cols]
    for w_entry in mg.get("weapons", []):
        wid = w_entry["id"] if isinstance(w_entry, dict) else str(w_entry)
        it = items_map.get(wid, {})
        base = {
            "melee_damage": it.get("melee_damage", 55),
            "attack_seconds": it.get("attack_seconds", 1.0),
            "melee_reach_cm": it.get("melee_reach_cm", 180),
        }
        if wid in formulas:
            base["formula"] = formulas[wid]
        options_by_slot = {}
        for col in melee_cols:
            s = col["key"]
            slot_entries = [{
                "option_id": "false",
                "name": col.get("default", "原厂"),
                "tier": "Factory",
                "unlock_souls": 0,
                "is_factory": True,
                "source_file": "melee-gunsmith.json",
                "stats": {},
                "effects": [],
                "special_effects": [],
                "pos_count": 0,
                "neg_count": 0,
                "zero_drawback": False,
                "preflag_ids": [],
            }]
            for entry in col.get("options", []):
                compat = entry.get("weapons", [])
                if compat and wid not in compat:
                    continue
                oid = entry["id"]
                stats = dict(entry.get("stats", {}))
                effects = entry.get("effects", [])
                se = entry.get("special_effects", [])
                tier = resolve_tier(wid, s, oid, False)
                pos, neg = eval_stat_polarity(stats, effects)
                aflags = []
                for sk in stats:
                    if sk not in MELEE_LOADER_KEYS:
                        aflags.append(add_flag("P0", "UNPARSED_STAT_KEY", wid, s, oid, "melee-gunsmith.json", f"MeleeGunsmith.cpp does not parse stats.{sk}={stats[sk]}"))
                for msg in check_copy_vs_stats("melee", stats, effects):
                    sev = "P0" if "BENEFIT_SIGN" in msg else "P1"
                    aflags.append(add_flag(sev, "COPY_STAT_MISMATCH", wid, s, oid, "melee-gunsmith.json", msg))
                if not stats and not se:
                    aflags.append(add_flag("P1", "EMPTY_STATS_NON_FACTORY", wid, s, oid, "melee-gunsmith.json", "Non-factory melee option has empty stats and no special_effects"))
                slot_entries.append({
                    "option_id": oid,
                    "name": entry.get("name", oid),
                    "tier": tier,
                    "unlock_souls": TIER_UNLOCK_SOULS[tier],
                    "is_factory": False,
                    "source_file": "melee-gunsmith.json",
                    "stats": stats,
                    "effects": effects,
                    "special_effects": se,
                    "pos_count": pos,
                    "neg_count": neg,
                    "zero_drawback": pos > 0 and neg == 0,
                    "preflag_ids": aflags,
                })
            options_by_slot[s] = slot_entries
        weapons.append({
            "weapon_id": wid,
            "name": it.get("name", wid),
            "group": "melee",
            "category": classify_weapon(wid, "melee"),
            "source_file": "melee-gunsmith.json",
            "base_stats": base,
            "default_parts": {},
            "slots": melee_slots,
            "options_by_slot": options_by_slot,
        })

    # 3. WARHAMMERS & ONE-HAND MELEE (WarhammerGunsmith.cpp)
    wh_files = [
        "warhammer-gunsmith.json",
        "runebound-warhammer-gunsmith.json",
        "thunder-god-hammer-gunsmith.json",
        "kukri-gunsmith.json",
        "tactical-hatchet-gunsmith.json",
    ]
    lib_cache: dict[str, Any] = {}
    for wh_fn in wh_files:
        root = load_data(wh_fn)
        wid = root["weapon"]
        it = items_map.get(wid, {})
        is_kukri = wid in ("ue_kukri", "ue_tactical_hatchet")
        base = {
            "melee_damage": it.get("melee_damage", 40),
            "attack_seconds": it.get("attack_seconds" if is_kukri else "swing_seconds", 1.0),
            "reach_cm": it.get("melee_reach_cm" if is_kukri else "combat_reach_cm", 180),
        }
        if wid in formulas:
            base["formula"] = formulas[wid]
        slots = []
        options_by_slot = {}
        for col in root.get("columns", []):
            s = col["key"]
            slots.append(s)
            excluded = set(col.get("excluded_options", []))
            copy_overrides = col.get("option_copy", {})
            raw_list: list[tuple[dict[str, Any], str]] = []
            for o in col.get("options", []):
                raw_list.append((o, wh_fn))
            lib_fn = col.get("options_library")
            if lib_fn:
                if lib_fn not in lib_cache:
                    lib_cache[lib_fn] = load_data(lib_fn)
                lib_data = lib_cache[lib_fn]
                src_col = col.get("options_column")
                if src_col:
                    for lc in lib_data.get("columns", []):
                        if lc.get("key") == src_col:
                            for o in lc.get("options", []):
                                raw_list.append((o, f"{lib_fn}#{src_col}"))
                else:
                    for o in lib_data.get("options", []):
                        raw_list.append((o, lib_fn))

            slot_entries = [{
                "option_id": "false",
                "name": col.get("default", "原厂"),
                "tier": "Factory",
                "unlock_souls": 0,
                "is_factory": True,
                "source_file": wh_fn,
                "stats": {},
                "effects": [],
                "special_effects": [],
                "pos_count": 0,
                "neg_count": 0,
                "zero_drawback": False,
                "preflag_ids": [],
            }]
            for o_orig, src_fn in raw_list:
                oid = o_orig["id"]
                if oid in excluded:
                    continue
                if s == "blade_material" and o_orig.get("weapons") and wid not in o_orig["weapons"]:
                    continue
                if s == "rune" and not is_warhammer_rune(wid, oid):
                    continue
                o = dict(o_orig)
                if oid in copy_overrides and isinstance(copy_overrides[oid], dict):
                    for ck in ("description", "effects", "special_effects"):
                        if ck in copy_overrides[oid]:
                            o[ck] = copy_overrides[oid][ck]
                stats = dict(o.get("stats", {}))
                effects = o.get("effects", [])
                se = o.get("special_effects", [])
                tier = resolve_tier(wid, s, oid, False)
                pos, neg = eval_stat_polarity(stats, effects)
                aflags = []
                for sk in stats:
                    if sk not in WARHAMMER_LOADER_KEYS:
                        hc = HARDCODED_CPP_KEYS.get((wid, oid, sk))
                        if hc:
                            aflags.append(add_flag("P1", "HARDCODED_CPP_SYNC_RISK", wid, s, oid, src_fn, f"WarhammerGunsmith.cpp ignores stats.{sk}={stats[sk]}; runtime uses hardcoded {hc}"))
                        else:
                            aflags.append(add_flag("P0", "UNPARSED_STAT_KEY", wid, s, oid, src_fn, f"WarhammerGunsmith.cpp does NOT parse stats.{sk}={stats[sk]} (silently dropped at runtime!)"))
                for msg in check_copy_vs_stats("warhammer", stats, effects):
                    sev = "P0" if "BENEFIT_SIGN" in msg else "P1"
                    aflags.append(add_flag(sev, "COPY_STAT_MISMATCH", wid, s, oid, src_fn, msg))
                if not stats and not se:
                    aflags.append(add_flag("P1", "EMPTY_STATS_NON_FACTORY", wid, s, oid, src_fn, "Non-factory option has empty stats and no special_effects"))
                slot_entries.append({
                    "option_id": oid,
                    "name": o.get("name", oid),
                    "tier": tier,
                    "unlock_souls": TIER_UNLOCK_SOULS[tier],
                    "is_factory": False,
                    "source_file": src_fn,
                    "stats": stats,
                    "effects": effects,
                    "special_effects": se,
                    "pos_count": pos,
                    "neg_count": neg,
                    "zero_drawback": pos > 0 and neg == 0,
                    "preflag_ids": aflags,
                })
            options_by_slot[s] = slot_entries

        weapons.append({
            "weapon_id": wid,
            "name": it.get("name", wid),
            "group": "warhammer",
            "category": classify_weapon(wid, "warhammer"),
            "source_file": wh_fn,
            "base_stats": base,
            "default_parts": {},
            "slots": slots,
            "options_by_slot": options_by_slot,
        })

    # 4. BOWS (bow-gunsmith.json)
    bg = load_data("bow-gunsmith.json")
    bow_cols = bg.get("columns", [])
    bow_col_map = {c["key"]: c for c in bow_cols}
    for w_entry in bg.get("weapons", []):
        wid = w_entry["id"]
        it = items_map.get(wid, {})
        raw_slots = str(it.get("bow_part_slots", ""))
        allowed_slots = [c["key"] for c in bow_cols if (not raw_slots or c["key"] in raw_slots.split(","))]
        overrides = w_entry.get("part_overrides", {})
        base = {
            "full_damage": it.get("full_damage", 69),
            "draw_seconds": it.get("draw_seconds", 1.4),
            "bow_innate_draw_speed_bonus": it.get("bow_innate_draw_speed_bonus", 0.0),
            "bow_innate_hip_spread_mult": it.get("bow_innate_hip_spread_mult", 1.0),
            "full_speed_cm": it.get("full_speed_cm", 10000),
            "range_cm": it.get("range_cm", 28000),
            "bow_ads_in_seconds": it.get("bow_ads_in_seconds", 0.24),
        }
        if wid in formulas:
            base["formula"] = formulas[wid]
        options_by_slot = {}
        for s in allowed_slots:
            col = bow_col_map[s]
            slot_entries = [{
                "option_id": "false",
                "name": col.get("default", "原厂"),
                "tier": "Factory",
                "unlock_souls": 0,
                "is_factory": True,
                "source_file": "bow-gunsmith.json",
                "stats": {},
                "effects": [],
                "special_effects": [],
                "pos_count": 0,
                "neg_count": 0,
                "zero_drawback": False,
                "preflag_ids": [],
            }]
            for entry in col.get("options", []):
                compat = entry.get("weapons", [])
                if compat and wid not in compat:
                    continue
                oid = entry["id"]
                name = overrides.get(s, {}).get(oid, {}).get("name", entry.get("name", oid))
                stats = dict(entry.get("stats", {}))
                effects = entry.get("effects", [])
                se = entry.get("special_effects", [])
                tier = resolve_tier(wid, s, oid, False)
                pos, neg = eval_stat_polarity(stats, effects)
                aflags = []
                for sk in stats:
                    if sk not in BOW_LOADER_KEYS:
                        aflags.append(add_flag("P0", "UNPARSED_STAT_KEY", wid, s, oid, "bow-gunsmith.json", f"BowGunsmith.cpp does not parse stats.{sk}={stats[sk]}"))
                for msg in check_copy_vs_stats("bow", stats, effects):
                    sev = "P0" if "BENEFIT_SIGN" in msg else "P1"
                    aflags.append(add_flag(sev, "COPY_STAT_MISMATCH", wid, s, oid, "bow-gunsmith.json", msg))
                slot_entries.append({
                    "option_id": oid,
                    "name": name,
                    "tier": tier,
                    "unlock_souls": TIER_UNLOCK_SOULS[tier],
                    "is_factory": False,
                    "source_file": "bow-gunsmith.json",
                    "stats": stats,
                    "effects": effects,
                    "special_effects": se,
                    "pos_count": pos,
                    "neg_count": neg,
                    "zero_drawback": pos > 0 and neg == 0,
                    "preflag_ids": aflags,
                })
            options_by_slot[s] = slot_entries
        weapons.append({
            "weapon_id": wid,
            "name": it.get("name", wid),
            "group": "bow",
            "category": "bow",
            "source_file": "bow-gunsmith.json",
            "base_stats": base,
            "default_parts": {},
            "slots": allowed_slots,
            "options_by_slot": options_by_slot,
        })

    # 5. STAFFS (staff-gunsmith.json)
    sg = load_data("staff-gunsmith.json")
    staff_cols = sg.get("columns", [])
    staff_slots = [c["key"] for c in staff_cols]
    for w_entry in sg.get("weapons", []):
        wid = w_entry["id"]
        it = items_map.get(wid, {})
        base = {"melee_damage": it.get("melee_damage", 3)}
        options_by_slot = {}
        for col in staff_cols:
            s = col["key"]
            slot_entries = [{
                "option_id": "false",
                "name": col.get("default", "原厂"),
                "tier": "Factory",
                "unlock_souls": 0,
                "is_factory": True,
                "source_file": "staff-gunsmith.json",
                "stats": {},
                "effects": {},
                "special_effects": [],
                "pos_count": 0,
                "neg_count": 0,
                "zero_drawback": False,
                "preflag_ids": [],
            }]
            for entry in col.get("options", []):
                oid = entry["id"]
                eff_dict = dict(entry.get("effects", {})) if isinstance(entry.get("effects"), dict) else {}
                se = entry.get("special_effects", [])
                tier = resolve_tier(wid, s, oid, False)
                pos, neg = eval_stat_polarity(eff_dict, None)
                slot_entries.append({
                    "option_id": oid,
                    "name": entry.get("name", oid),
                    "tier": tier,
                    "unlock_souls": TIER_UNLOCK_SOULS[tier],
                    "is_factory": False,
                    "source_file": "staff-gunsmith.json",
                    "requires_specialty": entry.get("requires_specialty", ""),
                    "stats": eff_dict,
                    "effects": eff_dict,
                    "special_effects": se,
                    "pos_count": pos,
                    "neg_count": neg,
                    "zero_drawback": pos > 0 and neg == 0,
                    "preflag_ids": [],
                })
            options_by_slot[s] = slot_entries
        weapons.append({
            "weapon_id": wid,
            "name": it.get("name", wid),
            "group": "staff",
            "category": "staff",
            "source_file": "staff-gunsmith.json",
            "base_stats": base,
            "default_parts": {},
            "slots": staff_slots,
            "options_by_slot": options_by_slot,
        })

    # 6. TOOLS (tool-gunsmith.json)
    tg = load_data("tool-gunsmith.json")
    tool_cols = tg.get("columns", [])
    tool_slots = [c["key"] for c in tool_cols]
    for w_entry in tg.get("weapons", []):
        wid = w_entry["id"]
        it = items_map.get(wid, {})
        base = {
            "melee_damage": it.get("melee_damage", 12),
            "swing_seconds": it.get("swing_seconds", 1.1),
            "combat_reach_cm": it.get("combat_reach_cm", 180),
        }
        if wid in formulas:
            base["formula"] = formulas[wid]
        options_by_slot = {}
        for col in tool_cols:
            s = col["key"]
            slot_entries = [{
                "option_id": "false",
                "name": col.get("default", "原厂"),
                "tier": "Factory",
                "unlock_souls": 0,
                "is_factory": True,
                "source_file": "tool-gunsmith.json",
                "stats": {},
                "effects": [],
                "special_effects": [],
                "pos_count": 0,
                "neg_count": 0,
                "zero_drawback": False,
                "preflag_ids": [],
            }]
            for entry in col.get("options", []):
                compat = entry.get("weapons", [])
                if compat and wid not in compat:
                    continue
                oid = entry["id"]
                stats = dict(entry.get("stats", {}))
                effects = entry.get("effects", [])
                se = entry.get("special_effects", [])
                pos, neg = eval_stat_polarity(stats, effects)
                aflags = []
                for sk in stats:
                    if sk not in TOOL_LOADER_KEYS:
                        aflags.append(add_flag("P0", "UNPARSED_STAT_KEY", wid, s, oid, "tool-gunsmith.json", f"ToolGunsmith.cpp does not parse stats.{sk}={stats[sk]}"))
                for msg in check_copy_vs_stats("tool", stats, effects):
                    sev = "P0" if "BENEFIT_SIGN" in msg else "P1"
                    aflags.append(add_flag(sev, "COPY_STAT_MISMATCH", wid, s, oid, "tool-gunsmith.json", msg))
                slot_entries.append({
                    "option_id": oid,
                    "name": entry.get("name", oid),
                    "tier": "Common",
                    "unlock_souls": 200,
                    "is_factory": False,
                    "source_file": "tool-gunsmith.json",
                    "stats": stats,
                    "effects": effects,
                    "special_effects": se,
                    "pos_count": pos,
                    "neg_count": neg,
                    "zero_drawback": pos > 0 and neg == 0,
                    "preflag_ids": aflags,
                })
            options_by_slot[s] = slot_entries
        weapons.append({
            "weapon_id": wid,
            "name": it.get("name", wid),
            "group": "tool",
            "category": "tool",
            "source_file": "tool-gunsmith.json",
            "base_stats": base,
            "default_parts": {},
            "slots": tool_slots,
            "options_by_slot": options_by_slot,
        })

    return weapons, preflags


def find_same_slot_dominance(w: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect pairs (A, B) in same slot where A >= B on every stat and strictly > on >=1,
    and B has no special_effects to justify lower stats (ignores Factory vs Non-Factory)."""
    doms = []
    for slot, opts in w["options_by_slot"].items():
        # Optics differ by magnification/reticle picture, not purely numeric stats
        if slot in ("optic", "sight"):
            continue
        non_fac = [o for o in opts if not o["is_factory"]]
        for i in range(len(non_fac)):
            for j in range(len(non_fac)):
                if i == j:
                    continue
                a, b = non_fac[i], non_fac[j]
                if b["special_effects"]:
                    continue
                if a["stats"].get("semi_auto_only") and not b["stats"].get("semi_auto_only"):
                    continue
                all_keys = set(a["stats"].keys()) | set(b["stats"].keys())
                if not all_keys:
                    continue
                ge_all = True
                strictly_gt = False
                for k in all_keys:
                    va = a["stats"].get(k, stat_neutral(k))
                    vb = b["stats"].get(k, stat_neutral(k))
                    if isinstance(va, bool) or isinstance(vb, bool) or not isinstance(va, (int, float)) or not isinstance(vb, (int, float)):
                        if va != vb:
                            ge_all = False
                            break
                        continue
                    d = STAT_DIRECTION.get(k)
                    if d is None:
                        if abs(va - vb) > 1e-6:
                            ge_all = False
                            break
                        continue
                    diff = (va - vb) * d
                    if diff < -1e-6:
                        ge_all = False
                        break
                    if diff > 1e-6:
                        strictly_gt = True
                if ge_all and strictly_gt:
                    doms.append({
                        "weapon_id": w["weapon_id"],
                        "slot": slot,
                        "dominant_id": a["option_id"],
                        "dominant_tier": a["tier"],
                        "dominated_id": b["option_id"],
                        "dominated_tier": b["tier"],
                        "same_or_cheaper_tier": TIER_UNLOCK_SOULS[a["tier"]] <= TIER_UNLOCK_SOULS[b["tier"]],
                    })
    return doms


def compute_weapon_stacking(w: dict[str, Any]) -> dict[str, Any]:
    wid = w["weapon_id"]
    grp = w["group"]
    base = w["base_stats"]
    slots = w["slots"]
    opts_by_slot = w["options_by_slot"]

    non_fac_total = sum(sum(1 for o in opts_by_slot[s] if not o["is_factory"]) for s in slots)
    zero_drawback_total = sum(sum(1 for o in opts_by_slot[s] if o["zero_drawback"]) for s in slots)

    summary: dict[str, Any] = {
        "weapon_id": wid,
        "name": w["name"],
        "category": w["category"],
        "group": grp,
        "slot_count": len(slots),
        "non_factory_options": non_fac_total,
        "zero_drawback_options": zero_drawback_total,
        "zero_drawback_ratio": round(zero_drawback_total / max(1, non_fac_total), 3),
        "extremes": {},
        "extreme_flags": [],
    }

    def slot_best(stat_key: str, want_max: bool, neutral: float = 1.0, is_mult: bool = True) -> tuple[float, list[str]]:
        total = 1.0 if is_mult else 0.0
        picks = []
        # Handle laser de-duplication for tactical / tactical_secondary
        laser_used = False
        for s in slots:
            best_v = neutral
            best_id = "false"
            for o in opts_by_slot[s]:
                if s == "tactical_secondary" and o["option_id"] in ("laser", "blessed_laser") and laser_used:
                    continue
                v = o["stats"].get(stat_key, neutral)
                if not isinstance(v, (int, float)):
                    continue
                if (want_max and v > best_v) or ((not want_max) and v < best_v):
                    best_v = float(v)
                    best_id = o["option_id"]
            if s == "tactical" and best_id in ("laser", "blessed_laser"):
                laser_used = True
            if is_mult:
                total *= best_v
            else:
                total += best_v
            if best_id != "false":
                picks.append(f"{s}:{best_id}={best_v}")
        return round(total, 4), picks

    if grp == "firearm":
        min_rec, rec_picks = slot_best("recoil_mult", False, 1.0, True)
        min_shk, _ = slot_best("shake_mult", False, 1.0, True)
        max_stb, _ = slot_best("stability_mult", True, 1.0, True)
        min_spr, spr_picks = slot_best("hip_spread_mult", False, 1.0, True)
        min_rel, rel_picks = slot_best("reload_mult", False, 1.0, True)
        max_dmg, dmg_picks = slot_best("physical_damage_mult", True, 1.0, True)
        min_itv, itv_picks = slot_best("fire_interval_mult", False, 1.0, True)
        # Also include fire_interval_seconds overrides
        base_itv = float(base.get("fire_interval", 0.13))
        max_rof_mult = 1.0 / max(0.05, min_itv)
        best_dps_mult = 1.0
        dps_picks = []
        for s in slots:
            best_slot_dps = 1.0
            best_oid = "false"
            for o in opts_by_slot[s]:
                dm = float(o["stats"].get("physical_damage_mult", 1.0))
                im = float(o["stats"].get("fire_interval_mult", 1.0))
                if "fire_interval_seconds" in o["stats"] and base_itv > 0:
                    im = float(o["stats"]["fire_interval_seconds"]) / base_itv
                slot_dps = dm / max(0.05, im)
                if slot_dps > best_slot_dps:
                    best_slot_dps = slot_dps
                    best_oid = o["option_id"]
            best_dps_mult *= best_slot_dps
            if best_oid != "false":
                dps_picks.append(f"{s}:{best_oid}={best_slot_dps:.2f}x")
        max_rng, _ = slot_best("range_mult", True, 1.0, True)
        max_crit_dmg, _ = slot_best("crit_damage_bonus", True, 0.0, False)
        min_ads_pct, _ = slot_best("ads_percent", False, 0.0, False)
        max_mag_delta, _ = slot_best("mag_delta", True, 0.0, False)
        max_eq_spd, _ = slot_best("equip_speed_bonus", True, 0.0, False)
        base_rec = float(base.get("recoil", 100.0))
        summary["extremes"] = {
            "min_recoil_mult": min_rec,
            "min_recoil_index_est": round(base_rec * min_rec, 1),
            "recoil_picks": rec_picks,
            "min_shake_mult": min_shk,
            "max_stability_mult": max_stb,
            "min_hip_spread_mult": min_spr,
            "spread_picks": spr_picks,
            "min_reload_mult": min_rel,
            "reload_picks": rel_picks,
            "max_physical_damage_mult": max_dmg,
            "min_fire_interval_mult": min_itv,
            "max_dps_mult": round(best_dps_mult, 4),
            "dps_picks": dps_picks,
            "max_crit_damage_bonus": max_crit_dmg,
            "max_range_mult": max_rng,
            "min_ads_percent": min_ads_pct,
            "base_mag": int(base.get("mag_size", 30)),
            "max_mag": int(base.get("mag_size", 30)) + int(max_mag_delta),
            "max_equip_speed_bonus": max_eq_spd,
        }
        if min_rec <= 0.45:
            summary["extreme_flags"].append(f"EXTREME_RECOIL_STACK: min_recoil_mult={min_rec}")
        if min_spr <= 0.35:
            summary["extreme_flags"].append(f"EXTREME_SPREAD_STACK: min_hip_spread_mult={min_spr}")
        if min_rel <= 0.55:
            summary["extreme_flags"].append(f"EXTREME_RELOAD_STACK: min_reload_mult={min_rel}")
        if best_dps_mult >= 1.65:
            summary["extreme_flags"].append(f"EXTREME_DPS_STACK: max_dps_mult={best_dps_mult:.3f}")

    elif grp in ("melee", "warhammer"):
        # Compute combined panel damage mult (damage_mult * physical_damage_mult * all_attack_damage_mult)
        max_dmg_mult = 1.0
        dmg_picks = []
        max_dps_mult = 1.0
        dps_picks = []
        for s in slots:
            bd = 1.0
            bd_id = "false"
            bp = 1.0
            bp_id = "false"
            for o in opts_by_slot[s]:
                st = o["stats"]
                d = float(st.get("damage_mult", 1.0)) * float(st.get("physical_damage_mult", 1.0)) * float(st.get("all_attack_damage_mult", 1.0))
                spd = float(st.get("attack_speed_mult", 1.0))
                if d > bd:
                    bd, bd_id = d, o["option_id"]
                if d * spd > bp:
                    bp, bp_id = d * spd, o["option_id"]
            max_dmg_mult *= bd
            max_dps_mult *= bp
            if bd_id != "false":
                dmg_picks.append(f"{s}:{bd_id}={bd:.2f}x")
            if bp_id != "false":
                dps_picks.append(f"{s}:{bp_id}={bp:.2f}x")
        max_spd, _ = slot_best("attack_speed_mult", True, 1.0, True)
        max_heavy, _ = slot_best("heavy_damage_mult", True, 1.0, True)
        max_tough, tough_picks = slot_best("toughness_damage_mult", True, 1.0, True)
        max_apen, _ = slot_best("physical_armor_penetration", True, 0.0, False)
        min_stam, _ = slot_best("stamina_mult", False, 1.0, True)
        max_crit_add, _ = slot_best("melee_critical_chance_add", True, 0.0, False)
        max_crit_gen, _ = slot_best("critical_chance_add", True, 0.0, False)
        max_crit_dmg, _ = slot_best("melee_critical_damage_bonus", True, 0.0, False)
        min_scd, _ = slot_best("skill_cooldown_mult", False, 1.0, True)
        min_mcd, _ = slot_best("martial_cooldown_mult", False, 1.0, True)
        min_magcd, _ = slot_best("magic_cooldown_mult", False, 1.0, True)
        max_magdmg, _ = slot_best("magic_damage_mult", True, 1.0, True)
        max_rng, _ = slot_best("range_mult", True, 1.0, True)
        min_dtaken, _ = slot_best("damage_taken_mult", False, 1.0, True)
        summary["extremes"] = {
            "max_panel_damage_mult": round(max_dmg_mult, 4),
            "damage_picks": dmg_picks,
            "max_attack_speed_mult": max_spd,
            "max_sustained_dps_mult": round(max_dps_mult, 4),
            "dps_picks": dps_picks,
            "max_heavy_damage_mult": max_heavy,
            "max_toughness_mult": max_tough,
            "toughness_picks": tough_picks,
            "max_armor_pen": max_apen,
            "min_stamina_mult": min_stam,
            "max_total_crit_chance_add": round(max_crit_add + max_crit_gen, 2),
            "max_melee_crit_damage_bonus": max_crit_dmg,
            "min_martial_cd_mult": round(min_scd * min_mcd, 4),
            "min_magic_cd_mult": min_magcd,
            "max_magic_damage_mult": max_magdmg,
            "max_range_mult": max_rng,
            "min_damage_taken_mult": min_dtaken,
        }
        if max_dmg_mult >= 1.65:
            summary["extreme_flags"].append(f"EXTREME_MELEE_DMG_STACK: max_panel_damage_mult={max_dmg_mult:.3f}")
        if max_dps_mult >= 1.90:
            summary["extreme_flags"].append(f"EXTREME_MELEE_DPS_STACK: max_sustained_dps_mult={max_dps_mult:.3f}")
        if max_tough >= 1.85:
            summary["extreme_flags"].append(f"EXTREME_TOUGHNESS_STACK: max_toughness_mult={max_tough:.3f}")
        if min_stam <= 0.55:
            summary["extreme_flags"].append(f"EXTREME_STAMINA_STACK: min_stamina_mult={min_stam:.3f}")
        if max_apen >= 0.45:
            summary["extreme_flags"].append(f"EXTREME_ARMOR_PEN_STACK: max_armor_pen={max_apen:.3f}")

    elif grp == "bow":
        max_dmg = 1.0
        max_draw_bonus = float(base.get("bow_innate_draw_speed_bonus", 0.0))
        for s in slots:
            bd = 1.0
            bdr = 0.0
            for o in opts_by_slot[s]:
                st = o["stats"]
                d = float(st.get("damage_mult", 1.0)) * float(st.get("shot_damage_mult", 1.0)) * float(st.get("physical_damage_mult", 1.0))
                dr = float(st.get("draw_speed_bonus", 0.0)) + (1.0 / max(0.05, float(st.get("draw_mult", 1.0))) - 1.0)
                if d > bd:
                    bd = d
                if dr > bdr:
                    bdr = dr
            max_dmg *= bd
            max_draw_bonus += bdr
        max_rng, _ = slot_best("range_mult", True, 1.0, True)
        max_spd, _ = slot_best("speed_mult", True, 1.0, True)
        min_stam, _ = slot_best("stamina_mult", False, 1.0, True)
        max_mag, _ = slot_best("magic_damage_mult", True, 1.0, True)
        min_mana, _ = slot_best("mana_cost_mult", False, 1.0, True)
        max_cdmg, _ = slot_best("crit_damage_bonus", True, 0.0, False)
        min_draw_mult = 1.0 / max(0.05, 1.0 + max_draw_bonus)
        summary["extremes"] = {
            "max_damage_mult": round(max_dmg, 4),
            "max_draw_speed_bonus": round(max_draw_bonus, 4),
            "min_draw_time_mult": round(min_draw_mult, 4),
            "max_theoretical_dps_mult": round(max_dmg / min_draw_mult, 4),
            "max_range_mult": max_rng,
            "max_arrow_speed_mult": max_spd,
            "min_stamina_mult": min_stam,
            "max_magic_damage_mult": max_mag,
            "min_mana_cost_mult": min_mana,
            "max_crit_damage_bonus": max_cdmg,
        }
        if max_dmg / min_draw_mult >= 1.80:
            summary["extreme_flags"].append(f"EXTREME_BOW_DPS_STACK: {max_dmg / min_draw_mult:.3f}x")

    elif grp == "staff":
        # Per-specialty best additive stacks
        spec_best = {}
        for spec in ("fire", "ice", "electric", "light"):
            totals: dict[str, float] = defaultdict(float)
            for s in slots:
                # Pick matching specialty head/crown/tail or best general shaft/grip
                cands = []
                for o in opts_by_slot[s]:
                    req = o.get("requires_specialty", "")
                    if req and req != spec:
                        continue
                    if s == "head_crystal" and o["stats"].get("staffSpecialty", spec) != spec:
                        continue
                    cands.append(o)
                for k in ("magicDamagePercent", f"{spec}DamagePercent", "lightHealPercent", "castSpeedPercent", "magicCooldownPercent", "magicCritPercent", "magicRangePercent", "magicMpCostPercent"):
                    best_k = 0.0
                    for c in cands:
                        v = c["stats"].get(k, 0.0)
                        if isinstance(v, (int, float)):
                            if k == "magicMpCostPercent":
                                best_k = min(best_k, float(v))
                            else:
                                best_k = max(best_k, float(v))
                    if abs(best_k) > 1e-6:
                        totals[k] += best_k
            spec_best[spec] = {k: round(v, 4) for k, v in totals.items()}
        summary["extremes"] = {"by_specialty": spec_best}

    elif grp == "tool":
        max_yield, _ = slot_best("harvest_yield_mult", True, 1.0, True)
        min_hits, _ = slot_best("harvest_hits_add", False, 0.0, False)
        max_bonus, _ = slot_best("bonus_harvest_chance", True, 0.0, False)
        max_dmg, _ = slot_best("damage_mult", True, 1.0, True)
        max_spd, _ = slot_best("attack_speed_mult", True, 1.0, True)
        min_stam, _ = slot_best("stamina_mult", False, 1.0, True)
        summary["extremes"] = {
            "max_harvest_yield_mult": max_yield,
            "min_harvest_hits_add": int(min_hits),
            "max_bonus_harvest_chance": max_bonus,
            "max_damage_mult": max_dmg,
            "max_attack_speed_mult": max_spd,
            "min_stamina_mult": min_stam,
        }

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract C++-faithful gunsmith stat facts for DSH audit")
    parser.add_argument("--project-root", default=r"D:\FPS3D\FPSGAME")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--override-dir", default=None, help="Optional staged directory overriding Content/ColdSteelData/*.json")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    out_dir = Path(args.out_dir).resolve()
    override_dir = Path(args.override_dir).resolve() if args.override_dir else None
    out_dir.mkdir(parents=True, exist_ok=True)

    weapons, preflags = resolve_all_weapons(project_root, override_dir=override_dir)

    # Deduplicate noisy identical common_options COPY_STAT_MISMATCH across 20 firearms while keeping 1 canonical flag per (source_file, slot, option_id, detail)
    dedup_preflags = []
    seen_common = set()
    for pf in preflags:
        if "#" in pf["source_file"] and pf["kind"] == "COPY_STAT_MISMATCH":
            sig = (pf["source_file"], pf["slot"], pf["option_id"], pf["detail"])
            if sig in seen_common:
                continue
            seen_common.add(sig)
            pf["scope"] = "shared_option_all_inheriting_weapons"
        dedup_preflags.append(pf)

    stacking_rows = []
    dominance_pairs = []
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for w in weapons:
        st = compute_weapon_stacking(w)
        stacking_rows.append(st)
        by_category[w["category"]].append(st)
        doms = find_same_slot_dominance(w)
        dominance_pairs.extend(doms)
        for ef in st["extreme_flags"]:
            fid = f"PF-{len(dedup_preflags) + 1:03d}"
            dedup_preflags.append({
                "flag_id": fid,
                "severity": "P1",
                "kind": "STACKING_EXTREME",
                "weapon_id": w["weapon_id"],
                "slot": "*",
                "option_id": "*",
                "source_file": w["source_file"],
                "detail": ef,
            })

    # Add same-or-cheaper-tier strict dominance as P1 preflags
    seen_dom = set()
    for d in dominance_pairs:
        if d["same_or_cheaper_tier"]:
            sig = (d["slot"], d["dominant_id"], d["dominated_id"])
            if sig in seen_dom:
                continue
            seen_dom.add(sig)
            fid = f"PF-{len(dedup_preflags) + 1:03d}"
            dedup_preflags.append({
                "flag_id": fid,
                "severity": "P1",
                "kind": "SAME_SLOT_STRICT_DOMINANCE",
                "weapon_id": d["weapon_id"],
                "slot": d["slot"],
                "option_id": d["dominated_id"],
                "source_file": "see_weapon",
                "detail": f"{d['dominant_id']}({d['dominant_tier']}) strictly dominates {d['dominated_id']}({d['dominated_tier']}) in slot {d['slot']} with no special_effects on dominated option",
            })

    # Re-number flag_ids cleanly PF-001..PF-NNN
    for idx, pf in enumerate(dedup_preflags, 1):
        pf["flag_id"] = f"PF-{idx:03d}"

    # Build category summary
    cat_summary = {}
    for cat, rows in sorted(by_category.items()):
        cat_summary[cat] = {
            "weapon_count": len(rows),
            "weapons": [r["weapon_id"] for r in rows],
            "avg_non_factory_options": round(sum(r["non_factory_options"] for r in rows) / max(1, len(rows)), 1),
            "avg_zero_drawback_ratio": round(sum(r["zero_drawback_ratio"] for r in rows) / max(1, len(rows)), 3),
        }

    facts_payload = {
        "schema_version": 1,
        "weapon_count": len(weapons),
        "pricing_tiers": TIER_UNLOCK_SOULS,
        "loader_key_whitelists": {
            "firearm": sorted(FIREARM_LOADER_KEYS),
            "melee": sorted(MELEE_LOADER_KEYS),
            "warhammer": sorted(WARHAMMER_LOADER_KEYS),
            "bow": sorted(BOW_LOADER_KEYS),
            "tool": sorted(TOOL_LOADER_KEYS),
        },
        "preflag_count": len(dedup_preflags),
        "preflags": dedup_preflags,
        "weapons": weapons,
    }

    stacking_payload = {
        "schema_version": 1,
        "weapon_count": len(weapons),
        "category_summary": cat_summary,
        "same_slot_dominance_pairs": dominance_pairs,
        "weapons": stacking_rows,
    }

    (out_dir / "baseline_facts.json").write_text(json.dumps(facts_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "weapon_stacking_summary.json").write_text(json.dumps(stacking_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Print compact console summary
    by_kind: dict[str, int] = defaultdict(int)
    for pf in dedup_preflags:
        by_kind[f"{pf['severity']}:{pf['kind']}"] += 1
    print(f"EXTRACTED weapons={len(weapons)} preflags={len(dedup_preflags)} dom_pairs={len(dominance_pairs)}")
    for k, v in sorted(by_kind.items()):
        print(f"  {k}: {v}")
    for cat, info in sorted(cat_summary.items()):
        print(f"  CAT {cat:<18} n={info['weapon_count']:<2} avg_opts={info['avg_non_factory_options']:<5} zero_drawback_ratio={info['avg_zero_drawback_ratio']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
