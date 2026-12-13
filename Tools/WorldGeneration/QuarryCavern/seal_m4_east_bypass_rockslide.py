"""Author & install a natural collapsed rockslide (boulders, fractured limestone slabs & rubble/gravel)
sealing the East cliff bypass path (Y=+435..+860, X=560..1460) in M4_ChasmTimberBridge (「诡异的桥」).

Idempotent: tags added HISM groups with `"tag": "M4_EastBypassRockslide"` so re-runs cleanly replace them
without duplicating entries, removes the 2 legacy flat rubble patches previously sitting mid-bypass,
and relocates `E_FlankB` off the blocked rockslide to open Entry-side floor `[360, -280, 0]`.

All referenced meshes & materials already exist in AlwaysCook cavern packages (0 new VRAM).
Solid boulders/slabs (`solid=True`) spawn with `BlockAll / QueryAndPhysics` on BOTH Dedicated Server & Clients;
loose gravel/rubble scatter (`solid=False`) is client-visual-only with zero server overhead.
"""
from __future__ import annotations

import json
from pathlib import Path

CATALOG_PATH = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\mine_cavern_catalog.json")
DARK_BOULDER_MAT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineBoulderDark"

TAG_KEY = "M4_EastBypassRockslide"


def inst(loc, rot_pyr, scale):
    return {
        "loc": [round(float(v), 2) for v in loc],
        "rot_pyr": [round(float(v), 2) for v in rot_pyr],
        "scale": [round(float(v), 3) for v in scale],
    }


def build_rockslide_groups() -> list[dict]:
    # 1) Massive core collapsed cavern boulders (SM_CAV_R3_boulder_mossy_wet, 235x210x155cm, CTF_USE_COMPLEX_AS_SIMPLE)
    #    Completely wedges the East bypass corridor from handrail (Y=+435) deep into East cave wall (Y=+820),
    #    stacking up to Z~380cm so players can neither squeeze past nor jump/climb over!
    mega_boulders = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_boulder_mossy_wet",
        "mat_overrides": [DARK_BOULDER_MAT],
        "solid": True,
        "cast_shadow": True,
        "author_tag": TAG_KEY,
        "instances": [
            # Core Center-East wall-wedged mega boulder (X~840..1180, Y~530..830, Z~-55..+215)
            inst([1010, 680, -32], [10, 28, -12], [1.48, 1.42, 1.75]),
            # Core Chasm-edge mega boulder pressing against/burying mid handrail (Y~390..625, Z~-50..+185)
            inst([980, 508, -28], [-8, 118, 14], [1.26, 1.16, 1.50]),
            # Core Upper Crown mega boulder sealing upper headroom against East wall overhang (reaches Z~375)
            inst([1015, 625, 145], [14, -64, 18], [1.40, 1.30, 1.58]),
            # Core Upper Chasm-lip cap boulder preventing handrail parkour over Y=435 (reaches Z~305)
            inst([1012, 485, 122], [-12, 42, -16], [1.08, 0.95, 1.28]),
            # Entry-side shoulder mega boulder choking X=665..930
            inst([798, 598, -24], [12, -38, 8], [1.18, 1.12, 1.40]),
            # Exit-side shoulder mega boulder choking X=1090..1355
            inst([1218, 602, -24], [-10, 148, -11], [1.18, 1.12, 1.40]),
        ],
    }

    # 2) Mid-size tumbled cavern stones A (SM_CAV_R8_BoulderWet_A, 120x104x103cm, CTF_USE_COMPLEX_AS_SIMPLE)
    mid_boulders_a = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_BoulderWet_A",
        "mat_overrides": [DARK_BOULDER_MAT],
        "solid": True,
        "cast_shadow": True,
        "author_tag": TAG_KEY,
        "instances": [
            # Entry handrail & toe boulders
            inst([715, 488, -18], [8, 52, -14], [1.28, 1.22, 1.36]),
            inst([858, 458, 72], [18, 134, -9], [1.16, 1.08, 1.24]),
            inst([618, 525, -20], [6, 15, -8], [1.02, 0.96, 0.92]),
            inst([775, 685, 58], [-12, -74, 14], [1.28, 1.22, 1.35]),
            # Exit handrail & toe boulders
            inst([1295, 492, -18], [-10, -128, 12], [1.28, 1.22, 1.36]),
            inst([1158, 462, 74], [-16, -42, 11], [1.16, 1.08, 1.24]),
            inst([1392, 528, -20], [-7, -165, 9], [1.02, 0.96, 0.92]),
            inst([1245, 688, 58], [12, 108, -14], [1.28, 1.22, 1.35]),
        ],
    }

    # 3) Mid-size tumbled cavern stones B (SM_CAV_R8_BoulderWet_B, 96x79x107cm, CTF_USE_COMPLEX_AS_SIMPLE)
    mid_boulders_b = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_BoulderWet_B",
        "mat_overrides": [DARK_BOULDER_MAT],
        "solid": True,
        "cast_shadow": True,
        "author_tag": TAG_KEY,
        "instances": [
            # Entry side wall & slope lock
            inst([665, 588, -16], [-12, -24, 15], [1.38, 1.28, 1.32]),
            inst([895, 742, 92], [-14, 78, 16], [1.36, 1.28, 1.52]),
            inst([645, 462, -14], [9, 102, -11], [0.92, 0.88, 0.86]),
            # High center ceiling-gap plugs (guarantees zero jump-over gap even on top of crown!)
            inst([1010, 560, 255], [16, 35, -18], [1.32, 1.25, 1.38]),
            inst([920, 645, 228], [-14, -48, 12], [1.28, 1.22, 1.35]),
            inst([1105, 648, 228], [12, 124, -15], [1.28, 1.22, 1.35]),
            # Exit side wall & slope lock
            inst([1345, 582, -16], [11, 162, -14], [1.36, 1.26, 1.28]),
            inst([1132, 745, 92], [15, -92, -15], [1.36, 1.28, 1.52]),
            inst([1368, 465, -14], [-9, -82, 11], [0.92, 0.88, 0.86]),
        ],
    }

    # 4) Jagged fractured limestone slabs wedged solidly into the rockslide (SM_ub3rcjzda_tier_2, 69x157x38cm)
    #    Every slab bottom edge is sunk deep into the underlying boulder/floor bed (0 cantilevered overhangs!).
    slabs = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_a_ub3rcjzda/ub3rcjzda_tier_2/StaticMeshes/SM_ub3rcjzda_tier_2",
        "mat_overrides": [DARK_BOULDER_MAT],
        "solid": True,
        "cast_shadow": True,
        "author_tag": TAG_KEY,
        "instances": [
            inst([768, 548, 22], [18, 28, -18], [1.16, 1.08, 1.18]),
            inst([918, 476, 78], [-22, 108, 16], [1.15, 1.12, 1.20]),
            inst([1090, 548, 118], [20, -54, -22], [1.20, 1.12, 1.18]),
            inst([1242, 548, 22], [-18, 152, 18], [1.16, 1.08, 1.18]),
            inst([702, 628, 2], [14, -42, 12], [1.06, 1.02, 1.10]),
            inst([1312, 626, 2], [-14, -138, -12], [1.06, 1.02, 1.10]),
        ],
    }

    # 5) Limestone rubble talus mounds spilling from both toes of the collapse (SM_ubxbejwda_tier_2, 288x132x22cm)
    rubble_mounds = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rubble_ubxbejwda/ubxbejwda_tier_2/StaticMeshes/SM_ubxbejwda_tier_2",
        "mat_overrides": [DARK_BOULDER_MAT],
        "solid": False,
        "cast_shadow": False,
        "author_tag": TAG_KEY,
        "instances": [
            # Entry talus apron
            inst([560, 528, -3.5], [0, 26, 0], [1.06, 1.06, 1.15]),
            inst([645, 488, -2.5], [0, -34, 0], [1.12, 1.10, 1.25]),
            inst([698, 615, -2.0], [0, 68, 0], [1.02, 1.02, 1.18]),
            # Exit talus apron
            inst([1450, 530, -3.5], [0, -28, 0], [1.06, 1.06, 1.15]),
            inst([1365, 490, -2.5], [0, 42, 0], [1.12, 1.10, 1.25]),
            inst([1310, 615, -2.0], [0, -72, 0], [1.02, 1.02, 1.18]),
        ],
    }

    # 6) Fine fractured cave gravel/rubble scatter fanning out onto the floor (SM_CAV_NaturalRubbleScatter_A/B/C)
    scatter_a = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_A",
        "mat_overrides": [],
        "solid": False,
        "cast_shadow": False,
        "author_tag": TAG_KEY,
        "instances": [
            inst([505, 492, -3.0], [0, 18, 0], [1.15, 1.15, 1.15]),
            inst([592, 578, -2.0], [0, -64, 0], [1.22, 1.22, 1.18]),
            inst([1495, 495, -2.0], [0, 142, 0], [1.15, 1.15, 1.15]),
            inst([1418, 575, -1.5], [0, -112, 0], [1.22, 1.22, 1.18]),
        ],
    }
    scatter_b = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_B",
        "mat_overrides": [],
        "solid": False,
        "cast_shadow": False,
        "author_tag": TAG_KEY,
        "instances": [
            inst([538, 456, -3.2], [0, -32, 0], [1.10, 1.10, 1.10]),
            inst([622, 452, -2.8], [0, 88, 0], [1.08, 1.08, 1.12]),
            inst([1468, 458, -2.5], [0, 52, 0], [1.10, 1.10, 1.10]),
            inst([1385, 455, -2.0], [0, -148, 0], [1.08, 1.08, 1.12]),
        ],
    }
    scatter_c = {
        "mesh": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_C",
        "mat_overrides": [],
        "solid": False,
        "cast_shadow": False,
        "author_tag": TAG_KEY,
        "instances": [
            inst([475, 520, -3.5], [0, 74, 0], [1.05, 1.05, 1.05]),
            inst([575, 495, -3.0], [0, -118, 0], [1.18, 1.18, 1.12]),
            inst([1525, 515, -2.0], [0, -45, 0], [1.05, 1.05, 1.05]),
            inst([1430, 502, -1.8], [0, 126, 0], [1.18, 1.18, 1.12]),
        ],
    }

    return [
        mega_boulders,
        mid_boulders_a,
        mid_boulders_b,
        slabs,
        rubble_mounds,
        scatter_a,
        scatter_b,
        scatter_c,
    ]


def main():
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    m4 = next((r for r in data.get("small_rooms", []) if r.get("code") == "M4"), None)
    if m4 is None:
        raise RuntimeError("M4 room not found in mine_cavern_catalog.json")

    # 1) Strip any previous M4_EastBypassRockslide groups + the 2 legacy flat rubble instances mid-bypass
    cleaned_hism = []
    removed_legacy = 0
    for grp in m4.get("his_instances", []):
        if grp.get("author_tag") == TAG_KEY:
            continue
        if "SM_ubxbejwda_tier_2" in grp.get("mesh", "") and not grp.get("solid", False):
            # Keep Entry/Exit corner rubble outside bypass; drop the 2 mid-bypass ones (X in [900..1350], Y > 500)
            kept_insts = []
            for it in grp.get("instances", []):
                lx, ly = it["loc"][0], it["loc"][1]
                if 850.0 <= lx <= 1350.0 and ly >= 500.0:
                    removed_legacy += 1
                    continue
                kept_insts.append(it)
            if not kept_insts:
                continue
            grp = dict(grp)
            grp["instances"] = kept_insts
        cleaned_hism.append(grp)

    new_groups = build_rockslide_groups()
    cleaned_hism.extend(new_groups)
    m4["his_instances"] = cleaned_hism

    # 2) Relocate E_FlankB off the blocked East bypass ([710, 545, 2]) to open Entry-side floor
    anchors = m4.get("event_anchors", {})
    old_flank_b = anchors.get("E_FlankB")
    anchors["E_FlankB"] = [360.0, -280.0, 0.0]
    m4["event_anchors"] = anchors

    CATALOG_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    solid_count = sum(len(g["instances"]) for g in new_groups if g["solid"])
    rubble_count = sum(len(g["instances"]) for g in new_groups if not g["solid"])
    print(
        f"M4_ROCKSLIDE_APPLIED: groups={len(new_groups)} solid_rocks={solid_count} "
        f"rubble_scatter={rubble_count} removed_legacy={removed_legacy} "
        f"E_FlankB={old_flank_b}->{anchors['E_FlankB']}"
    )


if __name__ == "__main__":
    main()
