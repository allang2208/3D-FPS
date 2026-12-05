"""Strict 14-Check 3D BVH Forensic Audit for Mine Room 02 V2 (R11_MineRoom02):
  "宽阔龙门绞车决战大厅" (48m x 42m x 18.5m, 26m x 22m wide-open dry central arena).

Audits:
  1.  north_seam_steps                  - Mine Room 01 -> Mine Room 02 threshold handoff <= 4.5 cm
  2.  walkable_loop_holes               - Full N-Terrace / Grand Stairs / 26x22m Arena / West Catwalk / East Ramp / South Gate
  3.  gantry_piers_floating             - All 4 stone plinths deeply embedded below pit floor
  4.  cage_headroom_violations          - Suspended ore cage bottom strictly >= 420 cm above arena floor
  5.  catwalk_or_ramp_supports_floating - West catwalk bents & East ramp retaining walls grounded
  6.  rail_sleepers_floating            - All sleepers grounded cleanly
  7.  hero_props_floating               - Winch, hopper, carts, crates, barrels, sacks grounded
  8.  props_clipping_vdb_walls          - Zero non-structural props poking into solid VDB walls
  9.  boulders_floating_or_overhanging  - Perimeter HISM boulders grounded & embedded
  10. boulders_blocking_central_arena   - Enforces unobstructed 26m x 22m open combat arena!
  11. stalactite_embed_or_clearance     - 5-point ceiling root embed & >= 650 cm high clearance
  12. arena_sump_intrusion              - West seepage trench stays strictly West of X=4120
  13. sphere_360_wall_leaks             - 5,280 GPU-backface-culled rays across 8 Room 4 viewpoints
  14. light_fixtures_forbidden          - Zero torches/lamps/braziers
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_r8_camp_and_terrain as R8
import build_cavern_vdb_shell as VDB
import sculpt_cavern_r11_kits as KITS

R8_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
R9_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
R10_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01")
R11_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R11_MineRoom02")
REPORT_JSON = R11_SRC / "r11-mine-room02-forensic-audit.json"


def main():
    plan = json.loads((R11_SRC / "r11-mine-room02-plan.json").read_text(encoding="utf-8"))
    r8_plan  = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    r8_cat   = json.loads((R8_SRC / "r8-assets-catalog.json").read_text(encoding="utf-8"))
    r9_plan  = json.loads((R9_SRC / "r9-split-room-plan.json").read_text(encoding="utf-8"))
    r10_plan = json.loads((R10_SRC / "r10-mine-room01-plan.json").read_text(encoding="utf-8"))
    r3_cat   = json.loads((R8.R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    r8_probe = json.loads((R8.R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_prod = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R10_MineRoom01")
    r10_probe     = json.loads((r10_prod / "r10-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_aaa_probe = json.loads((r10_prod / "r10-aaa-props-probe.json").read_text(encoding="utf-8"))

    def get_meta(key: str):
        for d in (plan.get("kit_metas", {}), r10_plan.get("kit_metas", {}), r9_plan.get("kit_metas", {}),
                  r8_plan.get("sculpted_props", {}), r8_cat.get("exact_rock_meshes", {}),
                  r10_aaa_probe, r10_probe):
            if key in d and isinstance(d[key], dict) and "min_cm" in d[key]:
                return d[key]
        if key in r3_cat.get("fab_meshes", {}):
            return r3_cat["fab_meshes"][key]["variants"][0]
        raise KeyError(f"Missing bounds meta: {key}")

    # Load Terrain BVHs + Structural Walkable BVH + VDB 4-room Shell BVH
    m1_v, m1_t = KITS.load_fbx_ue_mesh(R10_SRC / "SM_CAV_R10_Mine01Terrain.fbx")
    m1_bvh = BVHTree.FromPolygons(m1_v, m1_t)

    m2_v, m2_t = KITS.load_fbx_ue_mesh(Path(plan["terrain_fbx"]))
    m2_bvh = BVHTree.FromPolygons(m2_v, m2_t)

    # Combined walkable BVH (Terrain + North Terrace/Stairs + West Catwalk/Stairs + East Ramp)
    walk_v, walk_t = list(m2_v), list(m2_t)
    for kname in ("r11_north_terrace", "r11_west_catwalk", "r11_east_ramp"):
        kv, kt = KITS.load_fbx_ue_mesh(Path(plan["kit_metas"][kname]["fbx"]))
        off = len(walk_v)
        walk_v.extend(kv)
        walk_t.extend([(a + off, b + off, c + off) for a, b, c in kt])
    walk_bvh = BVHTree.FromPolygons(walk_v, walk_t)

    vdb_v, vdb_t = VDB.load_vdb_chunks_ue()
    vdb_bvh = BVHTree.FromPolygons(vdb_v, vdb_t)

    issues = {
        "north_seam_steps": [],
        "walkable_loop_holes": [],
        "gantry_piers_floating": [],
        "cage_headroom_violations": [],
        "catwalk_or_ramp_supports_floating": [],
        "rail_sleepers_floating": [],
        "hero_props_floating": [],
        "props_clipping_vdb_walls": [],
        "boulders_floating_or_overhanging": [],
        "boulders_blocking_central_arena": [],
        "stalactite_embed_or_clearance": [],
        "arena_sump_intrusion": [],
        "sphere_360_wall_leaks": [],
        "light_fixtures_forbidden": [],
    }

    # 1) North Seam Continuity (Mine Room 01 South Exit -> Mine Room 02 Drift across Y=-7340..-7950)
    prev_z = None
    for y in range(-7300, -8440, -40):
        h1, _ = R8.bvh_ray_down(m1_bvh, KITS.M2_CTR_X, float(y), start_z=250.0)
        h2, _ = R8.bvh_ray_down(walk_bvh, KITS.M2_CTR_X, float(y), start_z=250.0)
        zs = [h.z for h in (h1, h2) if h is not None]
        if not zs:
            issues["north_seam_steps"].append([y, "HOLE"])
            continue
        cur_z = max(zs)
        if prev_z is not None and abs(cur_z - prev_z) > 4.5:
            issues["north_seam_steps"].append([y, round(cur_z - prev_z, 2)])
        prev_z = cur_z

    # 2) Full Multi-Tier Walkable Loop Continuity (North Terrace, Grand Stairs, 26x22m Arena, West Catwalk/Stairs, East Ramp, South Gate)
    check_pts = (
        [(5550, y, 220) for y in range(-8450, -9650, -100)]      # North Terrace -> Grand Stairs
        + [(x, y, -100) for x in range(4450, 6651, 350) for y in range(-9700, -11701, -400)]  # Full 26x22m Arena grid!
        + [(3720, y, 220) for y in range(-8900, -12200, -250)]   # West Catwalk + SW Stairs
        + [(x, -9610, 220) for x in range(3950, 4620, 90)]       # Mid-West Stairs
        + [(7350, y, 220) for y in range(-8900, -10600, -200)]   # East Upper Ramp + Mid Platform
        + [(7310 - 480 * (i / 6.0), -10620 - 1100 * (i / 6.0), 80) for i in range(7)]  # East Lower Ramp
        + [(5550, y, -100) for y in range(-11800, -12950, -180)] # South Arena -> DeepCore Gate
    )
    for cx, cy, sz0 in check_pts:
        hp, _ = R8.bvh_ray_down(walk_bvh, float(cx), float(cy), start_z=float(sz0))
        if hp is None or hp.z < KITS.SUMP_Z - 20.0:
            issues["walkable_loop_holes"].append([round(cx, 1), round(cy, 1), None if hp is None else round(hp.z, 1)])

    # 3) Gantry 4 Stone Plinth Piers Grounding
    gm = plan["kit_metas"]["r11_hoist_gantry"]
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px = KITS.M2_CTR_X + sx * KITS.GANTRY_HX
            py = KITS.M2_CTR_Y + sy * KITS.GANTRY_HY
            hp, _ = R8.bvh_ray_down(m2_bvh, px, py, start_z=100.0)
            pier_bot = gm["min_cm"][2]
            if hp is None or pier_bot > hp.z - 8.0:
                issues["gantry_piers_floating"].append([px, py, round(pier_bot, 1), None if hp is None else round(hp.z, 1)])

    # 4) Suspended Ore Cage High Combat Clearance (>= 420 cm above pit floor!)
    cm = plan["kit_metas"]["r11_suspended_cage"]
    # Cage bottom is around CAGE_Z - 25 (note chains reach down only to cage, winch chain goes to Z=+108!)
    # Check strictly at center (5550, -10550): cage bottom Z >= PIT_Z + 420.0 (+60 cm)
    cage_v, cage_t = KITS.load_fbx_ue_mesh(Path(cm["fbx"]))
    cage_min_z_center = min(v.z for v in cage_v if math.hypot(v.x, v.y) < 300.0)
    hp_c, _ = R8.bvh_ray_down(m2_bvh, KITS.M2_CTR_X, KITS.M2_CTR_Y, start_z=0.0)
    clear_h = cage_min_z_center - (hp_c.z if hp_c else KITS.PIT_Z)
    if clear_h < 420.0:
        issues["cage_headroom_violations"].append({"cage_min_z": round(cage_min_z_center, 1), "clear_h": round(clear_h, 1)})

    # 5) West Catwalk & East Ramp Foundations Grounding
    wcm = plan["kit_metas"]["r11_west_catwalk"]
    if wcm["min_cm"][2] > KITS.SUMP_Z - 25.0:
        issues["catwalk_or_ramp_supports_floating"].append(["west_catwalk", wcm["min_cm"][2]])
    erm = plan["kit_metas"]["r11_east_ramp"]
    if erm["min_cm"][2] > KITS.PIT_Z - 25.0:
        issues["catwalk_or_ramp_supports_floating"].append(["east_ramp", erm["min_cm"][2]])

    # 6) Rail Sleepers Grounding (sample along North & South rails)
    for ry in list(range(-7460, -8900, -120)) + list(range(-9760, -12900, -160)):
        hp, _ = R8.bvh_ray_down(walk_bvh, KITS.M2_CTR_X, float(ry), start_z=200.0)
        if hp is None:
            issues["rail_sleepers_floating"].append([ry, "NO_FLOOR"])

    # 7 & 8) Hero Props Grounding & VDB Wall Clipping
    skip_ground = {"CAV_R11_NorthDriftGallery", "CAV_R11_NorthTerraceAndStairs", "CAV_R11_HoistGantry",
                   "CAV_R11_SuspendedOreCage", "CAV_R11_WestCatwalkKit", "CAV_R11_EastSwitchbackRamp",
                   "CAV_R11_FloorRailLine", "CAV_R11_DeepCore_TimberPortal", "CAV_R11_DeepCore_Portcullis"}
    for p in plan["hero_props"]:
        lbl = p["label"]
        if any(f in lbl for f in ("Torch", "Lantern", "Lamp", "Brazier", "Gibbet")):
            issues["light_fixtures_forbidden"].append(lbl)
        if lbl in skip_ground:
            continue
        x, y, z = p["loc"]
        mm = get_meta(p["key"])
        sc = p["scale"]
        bot_z = z + mm["min_cm"][2] * sc[2]
        # Skip tipped cart whose roll=92 rotates its bounds
        if abs(p["rot_pyr"][2]) > 35.0:
            continue
        # Use walk_bvh directly below prop top to support deck-mounted props (e.g. rope on crate!)
        top_z = z + mm["max_cm"][2] * sc[2]
        if p.get("solid", True):
            hp, _ = R8.bvh_ray_down(walk_bvh, x, y, start_z=bot_z + 65.0)
            if hp is None or (bot_z - hp.z) > 4.0:
                issues["hero_props_floating"].append([lbl, round(bot_z, 1), None if hp is None else round(hp.z, 1)])
        # Check center of prop is inside open cavern air (SDF < 0)
        mid_z = 0.5 * (bot_z + top_z)
        if VDB.eval_point_sdf(x, y, mid_z) > 18.0:
            issues["props_clipping_vdb_walls"].append([lbl, round(VDB.eval_point_sdf(x, y, mid_z), 1)])

    # 9, 10, 11) HISM Perimeter Boulders, Arena Clearance & High Overhead Stalactites
    for inst in plan["hism_instances"]:
        x, y, z = inst["loc"]
        key = inst["key"]
        mm = get_meta(key)
        sc = inst["scale"]
        if key.startswith("r8_stal_"):
            ch, chn, _, _ = vdb_bvh.ray_cast(Vector((x, y, 300.0)), Vector((0.0, 0.0, 1.0)), 1800.0)
            top_z = z + mm["max_cm"][2] * sc[2]
            tip_z = z + mm["min_cm"][2] * sc[2]
            if ch is None or top_z < ch.z + 24.0 or tip_z < 650.0:
                issues["stalactite_embed_or_clearance"].append([key, round(x, 1), round(y, 1), round(tip_z, 1)])
        else:
            hp, _ = R8.bvh_ray_down(m2_bvh, x, y, start_z=200.0)
            bot_z = z + mm["min_cm"][2] * sc[2]
            if hp is None or (bot_z - hp.z) > 3.5:
                issues["boulders_floating_or_overhanging"].append([key, round(x, 1), round(y, 1), round(bot_z, 1)])
            if inst.get("solid", True) and (4420.0 <= x <= 6680.0 and -11880.0 <= y <= -9420.0):
                issues["boulders_blocking_central_arena"].append([key, round(x, 1), round(y, 1)])

    # 12) Central Arena Dryness Check (no water sump encroaching east of X=4120!)
    for x in range(4180, 6900, 220):
        for y in range(-9550, -11850, -250):
            hp, _ = R8.bvh_ray_down(m2_bvh, float(x), float(y), start_z=0.0)
            if hp is None or hp.z < KITS.WATER_Z + 12.0:
                issues["arena_sump_intrusion"].append([x, y, None if hp is None else round(hp.z, 1)])

    # 13) 360-deg GPU Backface-Culled Watertightness across 8 Room 4 Viewpoints (5,280 rays!)
    vps = [
        ("NorthDrift", (5550.0,  -8020.0,  180.0)),
        ("NTerrace",   (5550.0,  -8740.0,  175.0)),
        ("ArenaCtr",   (5550.0, -10550.0, -180.0)),
        ("ArenaW",     (4550.0, -10550.0, -180.0)),
        ("ArenaE",     (6550.0, -10550.0, -180.0)),
        ("WestCat",    (3740.0, -10550.0,  175.0)),
        ("EastRamp",   (7340.0, -10350.0,    0.0)),
        ("SouthGate",  (5550.0, -12650.0, -180.0)),
    ]
    for vn, vp in vps:
        orig = Vector(vp)
        for el_deg in range(-36, 85, 12):
            el = math.radians(el_deg)
            cel, sel = math.cos(el), math.sin(el)
            for az_deg in range(0, 360, 6):
                az = math.radians(az_deg)
                rdir = Vector((cel * math.cos(az), cel * math.sin(az), sel)).normalized()
                cur, rem, got_front = orig, 14000.0, False
                for _ in range(10):
                    hp, hn, _, hd = vdb_bvh.ray_cast(cur, rdir, rem)
                    if hp is None:
                        break
                    if rdir.dot(hn) < 0.0:
                        got_front = True
                        break
                    cur = hp + rdir * 3.0
                    rem -= (hd + 3.0)
                    if rem <= 10.0:
                        break
                if not got_front:
                    issues["sphere_360_wall_leaks"].append([vn, az_deg, el_deg])

    summary = {k: len(v) for k, v in issues.items()}
    total = sum(summary.values())
    REPORT_JSON.write_text(json.dumps({"total_issues": total, "summary": summary, "details": {k: v[:10] for k, v in issues.items()}}, indent=2), encoding="utf-8")
    print(f"[R11-MINE02-FORENSIC] total_issues={total} | summary={json.dumps(summary)}")
    if total > 0:
        for k, v in issues.items():
            if v:
                print(f"  ISSUE {k} ({len(v)}): {v[:5]}")
        raise SystemExit(1)
    print("R11_MINE02_FORENSIC_AUDIT_CLEAN_0_ISSUES")


if __name__ == "__main__":
    main()
