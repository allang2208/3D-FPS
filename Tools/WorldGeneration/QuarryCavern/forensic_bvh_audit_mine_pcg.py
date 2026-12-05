"""Blender 5.1 3D BVH Forensic Grounding, Clearance & Layer-Coverage Audit
for Dedicated Mine Area PCG (`PCG_MineCavernMaster` mounted on Mine Room 01).

Audits EVERY generated HISM instance exported in:
  F:/FPSGAMEData/ArtProduction/QuarryCavern/MinePCG/mine01-pcg-generated-instances.json
against the REAL 230,912-tri displaced `SM_CAV_R10_Mine01Terrain.fbx` BVH & Mine Room 01 layout:
  1. floating_above_terrain       (instance pivot > +4.5 cm above terrain surface OR missed terrain)
  2. ceiling_or_deck_misplacement (instance mistakenly landed on ceiling/mezzanine Z > 145 cm)
  3. turntable_or_cart_intrusion  (instance inside Central Turntable R<182cm or Cart A / Cart B)
  4. solid_blocking_walkways      (solid/colliding PCG rock intruding within 115cm of FPS walkways)
  5. oversized_moss_pillows       (moss scale XY > 0.42 or Z > 0.25)
  6. forbidden_light_fixtures     (0 lamps/torches/braziers)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
import build_cavern_r8_camp_and_terrain as R8
import build_cavern_r10_mine_room01 as R10

PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/MinePCG")
INST_JSON = PROD_DIR / "mine01-pcg-generated-instances.json"
OUT_JSON = PROD_DIR / "mine01-pcg-forensic-audit.json"
TERRAIN_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01/SM_CAV_R10_Mine01Terrain.fbx")


def min_dist_to_walkways(x: float, y: float) -> float:
    best = 99999.0
    for path in R10.MINE_WALK_PATHS:
        d, _, _, _, _, _ = R8.query_polyline_signed(x, y, path)
        if d < best:
            best = d
    return best


def main():
    data = json.loads(INST_JSON.read_text(encoding="utf-8"))
    instances = data.get("instances", [])
    verts, tris = R10.load_fbx_ue_mesh(TERRAIN_FBX)
    terr_bvh = BVHTree.FromPolygons(verts, tris)

    issues = {
        "floating_above_terrain": [],
        "edge_corner_overhang": [],
        "abnormal_pitch_roll": [],
        "ceiling_or_deck_misplacement": [],
        "turntable_or_cart_intrusion": [],
        "solid_blocking_walkways": [],
        "oversized_moss_pillows": [],
        "chalky_material_leak": [],
        "forbidden_light_fixtures": [],
    }

    ALLOWED_DARK_MAT_TOKENS = (
        "cav_r10", "cav_r4", "cav_r8", "cav_r3", "moss", "darkforgediron",
        "carpentersteel", "tenttimber", "minewall", "mineboulder", "mineweatheredoak",
        "darkkarst", "quarry", "slate", "wood", "iron", "tool",
    )

    for idx, inst in enumerate(instances):
        mname = inst["mesh_name"]
        lx, ly, lz = inst["loc"]
        sx, sy, sz = inst["scale"]
        coll = inst.get("collision", "NO_COLLISION")
        is_solid = "NO_COLLISION" not in coll.upper()
        mats = inst.get("materials", [])

        # 1) Ceiling / deck misplacement & upright pitch/roll orientation gate
        if lz > 145.0:
            issues["ceiling_or_deck_misplacement"].append({"idx": idx, "mesh": mname, "loc": inst["loc"]})
        rp, ry, rr = inst.get("rot_pyr", [0.0, 0.0, 0.0])
        if abs(rp) > 18.0 or abs(rr) > 18.0:
            issues["abnormal_pitch_roll"].append({"idx": idx, "mesh": mname, "rot_pyr": inst.get("rot_pyr")})

        # 2) Terrain BVH grounding check (center + 4-corner overhang check for larger clusters)
        hit, _ = R8.bvh_ray_down(terr_bvh, lx, ly, start_z=450.0)
        if hit is None:
            issues["floating_above_terrain"].append({"idx": idx, "mesh": mname, "loc": inst["loc"], "reason": "no_terrain_below"})
        else:
            gap = lz - hit.z
            if gap > 4.5:
                issues["floating_above_terrain"].append({
                    "idx": idx, "mesh": mname, "loc": inst["loc"],
                    "terr_z": round(hit.z, 2), "gap_cm": round(gap, 2),
                })
            # Check 4 perimeter points for wide meshes (must stay within skirt burial depth!)
            probe_r = 0.0
            skirt_allow = 10.0
            low_m = mname.lower()
            if "orespoilheap_a" in low_m:
                probe_r, skirt_allow = 45.0 * max(sx, sy), 18.0
            elif "brokenplanks" in low_m or "shoringoffcut" in low_m:
                probe_r, skirt_allow = 35.0 * max(sx, sy), 14.0
            elif "stalagmite" in low_m:
                probe_r, skirt_allow = 24.0 * max(sx, sy), 14.0
            elif "moss" in low_m:
                probe_r, skirt_allow = 28.0 * max(sx, sy), 9.0
            if probe_r > 0.0:
                worst = -999.0
                for dx, dy in ((probe_r, 0), (-probe_r, 0), (0, probe_r), (0, -probe_r)):
                    ch, _ = R8.bvh_ray_down(terr_bvh, lx + dx, ly + dy, start_z=450.0)
                    if ch is None:
                        worst = 999.0
                    else:
                        worst = max(worst, lz - ch.z)
                if worst > skirt_allow:
                    issues["edge_corner_overhang"].append({
                        "idx": idx, "mesh": mname, "loc": inst["loc"],
                        "worst_corner_gap_cm": round(worst, 2), "allow_cm": skirt_allow,
                    })

        # 3) Turntable & Ore Cart intrusion
        d_tt = math.hypot(lx - R10.TURNTABLE_XY[0], ly - R10.TURNTABLE_XY[1])
        d_ca = math.hypot(lx - 5185.0, ly + 6100.0)
        d_cb = math.hypot(lx - 6210.0, ly + 6225.0)
        if d_tt < 182.0 or d_ca < 85.0 or d_cb < 85.0:
            issues["turntable_or_cart_intrusion"].append({
                "idx": idx, "mesh": mname, "loc": inst["loc"],
                "d_tt": round(d_tt, 1), "d_ca": round(d_ca, 1), "d_cb": round(d_cb, 1),
            })

        # 4) Solid/colliding instance blocking FPS combat walkways
        if is_solid:
            dw = min_dist_to_walkways(lx, ly)
            if dw < 115.0:
                issues["solid_blocking_walkways"].append({
                    "idx": idx, "mesh": mname, "loc": inst["loc"], "dist_walk_cm": round(dw, 1),
                })

        # 5) Oversized moss pillow guard
        if "moss" in mname.lower() and (sx > 0.42 or sy > 0.42 or sz > 0.25):
            issues["oversized_moss_pillows"].append({"idx": idx, "mesh": mname, "scale": inst["scale"]})

        # 6) Chalky bright limestone material leak guard
        if any(k in mname.lower() for k in ("quarrychip", "stonechunk", "wallrubble", "rubblepile", "fieldstone", "shorelimestone")):
            for mt in mats:
                ml = mt.lower()
                if "limestone" in ml or "whitecliff" in ml or "chalk" in ml or "default" in ml or not any(tok in ml for tok in ALLOWED_DARK_MAT_TOKENS):
                    issues["chalky_material_leak"].append({"idx": idx, "mesh": mname, "mat": mt})

        # 7) Forbidden light fixture guard
        low = mname.lower()
        if any(k in low for k in ("lamp", "lantern", "torch", "brazier", "gibbet")):
            issues["forbidden_light_fixtures"].append({"idx": idx, "mesh": mname})

    summary = {k: len(v) for k, v in issues.items()}
    total = sum(summary.values())
    report = {
        "total_instances_audited": len(instances),
        "per_mesh_counts": data.get("per_mesh_counts", {}),
        "total_issues": total,
        "summary": summary,
        "issues": {k: v[:25] for k, v in issues.items()},
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MINE-PCG-FORENSIC] audited={len(instances)} total_issues={total} summary={json.dumps(summary)}")
    if total > 0:
        raise RuntimeError(f"Mine PCG forensic audit found {total} issues! See {OUT_JSON}")
    print("MINE_PCG_FORENSIC_AUDIT_CLEAN_0_ISSUES")


if __name__ == "__main__":
    main()
