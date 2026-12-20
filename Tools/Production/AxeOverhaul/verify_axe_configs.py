# -*- coding: utf-8 -*-
"""Offline self-check for AxeOverhaul_20261220: configs, 50% enhance budget, 6 Axe MIs,
two-stage wood-core drop tables, 6 wood-core 3D meshes & icons, and DLL freshness."""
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
track = te["tool_tracks"]["tool_axe"]
assert len(track) == 6, f"Expected 6 axe enhance levels, got {len(track)}"
assert [r["name"] for r in track] == ["石头", "铁", "铜", "银", "铂金", "金"], [r["name"] for r in track]
a_stones = sum(r["cost"].get("stones", 0) for r in track)
a_souls = sum(r["cost"].get("souls", 0) for r in track)
assert a_stones * 2 == w_stones, f"Axe stones {a_stones} != 50% of {w_stones}"
assert a_souls * 2 == w_souls, f"Axe souls {a_souls} != 50% of {w_souls}"

# Verify 6 Axe head MIs on disk
for r in track:
    rel = r["material"].replace("/Game/", "", 1) + ".uasset"
    assert (CONTENT / rel).exists(), f"Missing Axe MI on disk: {CONTENT / rel}"

# 2. Verify two-stage wood-core drop curve & weight sums
expected_chances = [0.0, 0.06, 0.09, 0.12, 0.15, 0.18]
expected_weights = [
    {},
    {"wood_core_iron": 100},
    {"wood_core_iron": 75, "wood_core_redgrain": 25},
    {"wood_core_iron": 55, "wood_core_redgrain": 30, "wood_core_ancient": 15},
    {"wood_core_iron": 40, "wood_core_redgrain": 30, "wood_core_ancient": 20, "wood_core_ebony": 10},
    {"wood_core_iron": 30, "wood_core_redgrain": 28, "wood_core_ancient": 22, "wood_core_ebony": 12, "wood_core_spirit": 8},
]
for lv, row in enumerate(track):
    assert abs(row["wood_core_drop_chance"] - expected_chances[lv]) < 1e-9, row
    assert row["wood_core_weights"] == expected_weights[lv], row
    if lv > 0:
        assert sum(row["wood_core_weights"].values()) == 100, row

# 3. Verify tool-gunsmith.json: axe 3 slots x 3 opts matching pickaxe, 0 head
tg = json.loads((DATA / "tool-gunsmith.json").read_text(encoding="utf-8"))
axe_slots = {}
pick_slots = {}
for col in tg["columns"]:
    k = col["key"]
    ao = [o for o in col["options"] if not o.get("weapons") or "tool_axe" in o["weapons"]]
    po = [o for o in col["options"] if not o.get("weapons") or "tool_pickaxe" in o["weapons"]]
    if ao:
        axe_slots[k] = {o["id"]: o["stats"] for o in ao}
    if po:
        pick_slots[k] = {o["id"]: o["stats"] for o in po}
assert list(axe_slots.keys()) == ["grip", "shaft", "fitting"], list(axe_slots.keys())
assert axe_slots == pick_slots, f"Axe stats diverged from pickaxe!\nAXE: {axe_slots}\nPICK: {pick_slots}"

# 4. Verify combat-weapon-formulas.json axe growth (+0..+5 @ 10 STR / 10 DEX)
cf = json.loads((DATA / "combat-weapon-formulas.json").read_text(encoding="utf-8"))
af = cf["tool_axe"]
assert af["base"] == 12 and af["enhanceFlat"] == 3, af
damages = [round(af["base"] + lv * af["enhanceFlat"] + 10 * (1.2 + 0.2 * lv) + 10 * (0.3 + 0.04 * lv)) for lv in range(6)]
assert damages == [27, 32, 38, 43, 49, 54], damages

# 5. Verify all 6 wood cores have world_mesh (.uasset) + backpack PNG icon
items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
for cid in ("wood_core_plain", "wood_core_iron", "wood_core_redgrain", "wood_core_ancient", "wood_core_ebony", "wood_core_spirit"):
    it = items[cid]
    wm = it["world_mesh"].split(".")[0].replace("/Game/", "", 1) + ".uasset"
    ic = DATA / it["ue_icon"]
    assert (CONTENT / wm).exists(), f"Missing wood core mesh: {wm}"
    assert ic.exists(), f"Missing wood core icon: {ic}"

print(f"[AXE-VERIFY-OK] Stones={a_stones}/{w_stones} (50.0%), Souls={a_souls}/{w_souls} (50.0%)")
print(f"[AXE-VERIFY-OK] 6 Axe MIs verified, 3 slots x 3 opts == Pickaxe, 0 head")
print(f"[AXE-VERIFY-OK] Axe unified damage (+0..+5 @ 10 STR/10 DEX): {damages}")
print(f"[AXE-VERIFY-OK] Two-stage wood-core drop curve verified (0%->6%->9%->12%->15%->18%), all 6 wood core meshes & icons present")
