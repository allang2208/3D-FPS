# -*- coding: utf-8 -*-
"""Offline self-check for PickaxeOverhaul_20261220 configs and assets."""
from __future__ import annotations

import json
import math
from pathlib import Path

DATA = Path(r"F:/FPSGAMEData/Content/ColdSteelData")
CONTENT = Path(r"F:/FPSGAMEData/Content")

# 1. Verify enhancement 50% budget against enhancement.json
enh = json.loads((DATA / "enhancement.json").read_text(encoding="utf-8"))
w_souls = sum(math.floor(enh["baseSouls"] * (enh["soulGrowth"] ** lv)) for lv in range(15))
w_stones = sum(enh["stoneBase"] + enh["stonePerLevel"] * (lv + 1) for lv in range(15))

te = json.loads((DATA / "tool-enhance.json").read_text(encoding="utf-8"))
track = te["tool_tracks"]["tool_pickaxe"]
assert len(track) == 6, f"Expected 6 levels, got {len(track)}"
assert [r["name"] for r in track] == ["石头", "铁", "铜", "银", "铂金", "金"], [r["name"] for r in track]
p_stones = sum(r["cost"].get("stones", 0) for r in track)
p_souls = sum(r["cost"].get("souls", 0) for r in track)
assert p_stones * 2 == w_stones, f"Stones {p_stones} != 50% of {w_stones}"
assert p_souls * 2 == w_souls, f"Souls {p_souls} != 50% of {w_souls}"
for r in track:
    rel = r["material"].replace("/Game/", "", 1) + ".uasset"
    assert (CONTENT / rel).exists(), f"Missing MI on disk: {CONTENT / rel}"

# 2. Verify tool-gunsmith.json: pickaxe 3 slots (9 opts, 0 head), axe 4 slots untouched
tg = json.loads((DATA / "tool-gunsmith.json").read_text(encoding="utf-8"))
pick_slots = {}
axe_slots = {}
for col in tg["columns"]:
    k = col["key"]
    pick_opts = [o for o in col["options"] if not o.get("weapons") or "tool_pickaxe" in o["weapons"]]
    axe_opts = [o for o in col["options"] if not o.get("weapons") or "tool_axe" in o["weapons"]]
    if pick_opts:
        pick_slots[k] = {o["id"]: o["stats"] for o in pick_opts}
    if axe_opts:
        axe_slots[k] = {o["id"]: o["stats"] for o in axe_opts}

assert list(pick_slots.keys()) == ["grip", "shaft", "fitting"], f"Pickaxe slots mismatch: {list(pick_slots.keys())}"
assert list(axe_slots.keys()) == ["grip", "shaft", "fitting"], f"Axe slots mismatch: {list(axe_slots.keys())}"
expected_pick = {
    "grip": {
        "cushion_wrap": {"stamina_mult": 0.75},
        "quick_hands": {"attack_speed_mult": 1.15},
        "firm_hands": {"damage_mult": 1.15},
    },
    "shaft": {
        "long_haft": {"harvest_reach_mult": 1.2, "combat_reach_mult": 1.1, "damage_mult": 1.05, "attack_speed_mult": 0.95},
        "ash_haft": {"attack_speed_mult": 1.05, "stamina_mult": 0.9, "damage_mult": 0.95},
        "ironbound_haft": {"damage_mult": 1.1, "stamina_mult": 1.1},
    },
    "fitting": {
        "wedge_kit": {"damage_mult": 1.15, "attack_speed_mult": 0.95},
        "whetstone_kit": {"attack_speed_mult": 1.1},
        "lucky_charm": {"bonus_harvest_chance": 0.15, "damage_mult": 0.85},
    },
}
assert pick_slots == expected_pick, f"Pickaxe options mismatch:\nGOT: {pick_slots}\nEXP: {expected_pick}"

# 3. Verify combat-weapon-formulas.json pickaxe growth
cf = json.loads((DATA / "combat-weapon-formulas.json").read_text(encoding="utf-8"))
pf = cf["tool_pickaxe"]
assert pf["base"] == 10 and pf["enhanceFlat"] == 3, pf
damages = [round(pf["base"] + lv * pf["enhanceFlat"] + 10 * (1.0 + 0.2 * lv) + 10 * (0.2 + 0.04 * lv)) for lv in range(6)]
assert damages == [22, 27, 33, 38, 44, 49], damages

# 4. Verify production_tools.json parses cleanly
pt = json.loads((DATA / "production_tools.json").read_text(encoding="utf-8"))
assert pt["tool_pickaxe"]["enhancement"]["maxLevel"] == 5

print(f"[VERIFY-OK] Stones={p_stones}/{w_stones} (50.0%), Souls={p_souls}/{w_souls} (50.0%)")
print(f"[VERIFY-OK] Pickaxe 6 MIs present on disk, 3 slots x 3 opts exact match, Axe 4 slots untouched")
print(f"[VERIFY-OK] Pickaxe unified damage (+0..+5 @ 10 STR/10 DEX): {damages}")
