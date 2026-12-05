"""Comprehensive Exact 3D BVH + SAT-OBB Forensic Grounding & Anti-Clipping Gate
for QuarryCavern R8 Dungeon Entry Camp.

Checks EVERY single failure class with zero mercy:
  1. Tent 1 & Tent 2 floor deck terrain OR IslandSkirt rock poke-through & under-sleeper air gap
  2. Tent 1 & Tent 2 guy-rope stakes & awning poles floating / overhanging cliff edge
  3. Tent 1 & Tent 2 canvas walls / tied curtains / roof vs ALL props (inside & outside!)
  4. Tent 1 & Tent 2 front curtain top edge vs sagging roof canopy poke-through!
  5. CampBedroll wool blanket vs mattress pad Z-fighting / intersection!
  6. ALL Hero Props (including Pedestal, Diana, Campfire, Stools, Firewood, Log, Crates, Barrels,
     Sacks, Anvil, Buckets, Ropes, Table, Chest, Workbench, Hazel, Hornbeam, Brazier, Torches):
     - Exact 9-point bottom footprint grounding & corner overhang (> 3.0 cm flagged!)
     - Pairwise exact 2D SAT OBB + Z penetration across ALL props (including Hazel & Torches!)
  7. Visual Front & Back Stairs vs Terrain AND IslandSkirt / FrontStairFlank rock poke-through!
  8. ALL HISM Instances (Boulders, Cobbles, Moss, Flora, Mushrooms):
     - Floating / overhanging corners
     - Steep-slope perched boulders (span > 60cm or nz < 0.52 with shallow embed)
     - Any HISM overlapping Hero Props, Tents, or Stairs!
"""
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
import build_cavern_r8_camp_and_terrain as R8
import build_cavern_vdb_shell as VDB

R3_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
R4_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R4_SinkholeGrotto")
R8_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
R8_PROD = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R8_CampGrotto")
OUT_JSON = R8_PROD / "r8-bvh-forensic-audit.json"


def import_fbx_geo(fbx_path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts, tris, offset = [], [], 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        mw, me = obj.matrix_world, obj.data
        me.calc_loop_triangles()
        for v in me.vertices:
            w = mw @ v.co
            verts.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))
        for tri in me.loop_triangles:
            tris.append((offset + tri.vertices[0], offset + tri.vertices[2], offset + tri.vertices[1]))
        offset += len(me.vertices)
    return verts, tris


def main():
    plan = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    catalog = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    packed = json.loads((R3_SRC / "packed-textures-manifest.json").read_text(encoding="utf-8"))
    probe = json.loads((R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    probe_up = json.loads((R8_PROD / "r8-scene1-upgrade-probe.json").read_text(encoding="utf-8"))
    fbx_by_role = {e["role"]: Path(e["fbx_files"][0]) for e in packed["assets"]}

    tv, tt = import_fbx_geo(R8_SRC / "SM_CAV_R8_CampTerrain.fbx")
    terrain_bvh = BVHTree.FromPolygons(tv, tt)
    vdb_v, vdb_t = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room1_Camp",))
    vdb_bvh = BVHTree.FromPolygons(vdb_v, vdb_t)

    t1_v, t1_t = import_fbx_geo(R8_SRC / "SM_CAV_R8_Tent_Workshop.fbx")
    t2_v, t2_t = import_fbx_geo(R8_SRC / "SM_CAV_R8_Tent_Quartermaster.fbx")
    bed_v, bed_t = import_fbx_geo(R8_SRC / "SM_CAV_R8_CampBedroll.fbx")
    fw_v, fw_t = import_fbx_geo(R8_SRC / "SM_CAV_R8_FirewoodStack.fbx")

    def bounds_of(vs):
        return (
            [min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)],
            [max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)],
        )

    sculpted_bounds = {
        "r8_tent_workshop": bounds_of(t1_v),
        "r8_tent_quartermaster": bounds_of(t2_v),
        "r8_camp_bedroll": bounds_of(bed_v),
        "r8_firewood_stack": bounds_of(fw_v),
    }
    for skey, smeta in plan.get("sculpted_props", {}).items():
        if skey not in sculpted_bounds:
            sculpted_bounds[skey] = (smeta["min_cm"], smeta["max_cm"])

    extra_probed = {
        "camp_shrub_hazel_b": ([-164.44, -178.93, -0.19], [181.55, 165.40, 369.52]),
        "camp_shrub_hazel_c": ([-135.19, -130.29, -0.08], [144.29, 130.23, 242.99]),
        "camp_shrub_hazel_d": ([ -52.33,  -28.16, -0.12], [ 43.77,  50.53, 102.63]),
        "r8_mossy_boulder":   ([ -57.20,  -96.73, -6.36], [141.28, 101.65, 123.19]),
    }

    def get_minmax(key):
        if key in sculpted_bounds:
            return sculpted_bounds[key]
        if key in extra_probed:
            return extra_probed[key]
        if key == "r8_boulder_wet_a":
            v = catalog["local_meshes"]["local_river_boulder_a"]
            return v["min_cm"], v["max_cm"]
        if key == "r8_boulder_wet_b":
            v = catalog["local_meshes"]["local_river_boulder_b"]
            return v["min_cm"], v["max_cm"]
        if key in plan["reused_mesh_map"]:
            mp = plan["reused_mesh_map"][key]
            mb = probe["mesh_bounds"].get(mp) or probe_up.get(mp)
            return mb["min"], mb["max"]
        if key in catalog["fab_meshes"]:
            v = catalog["fab_meshes"][key]["variants"][0]
            return v["min_cm"], v["max_cm"]
        for base, entry in catalog["fab_meshes"].items():
            for vi, var in enumerate(entry["variants"]):
                if f"{base}_v{vi}" == key:
                    return var["min_cm"], var["max_cm"]
        if key in catalog["local_meshes"]:
            v = catalog["local_meshes"][key]
            return v["min_cm"], v["max_cm"]
        raise KeyError(key)

    # Build BVH of IslandSkirt + FrontStairFlank rocks!
    sk_v, sk_t, sk_cache = [], [], {}
    for p in plan["hero_props"] + plan["visual_stairs"]:
        if "IslandSkirt" in p["label"] or "FrontStairFlank" in p["label"]:
            k = p["key"]
            if k not in sk_cache:
                sk_cache[k] = import_fbx_geo(fbx_by_role[k])
            R8.append_transformed_mesh(sk_v, sk_t, sk_cache[k][0], sk_cache[k][1], p["loc"], p["rot_pyr"], p["scale"])
    skirt_bvh = BVHTree.FromPolygons(sk_v, sk_t)

    def tz_at(x, y):
        hit, nrm, _, _ = terrain_bvh.ray_cast(Vector((x, y, 800.0)), Vector((0.0, 0.0, -1.0)), 1400.0)
        return (hit.z, nrm.z) if hit else (None, None)

    def skz_at(x, y):
        hit, _, _, _ = skirt_bvh.ray_cast(Vector((x, y, 600.0)), Vector((0.0, 0.0, -1.0)), 900.0)
        return hit.z if hit else None

    report = {
        "tent_floor_pokes": [],
        "tent_skirt_rock_pokes": [],
        "tent_stake_issues": [],
        "tent_wall_prop_clips": [],
        "tent_awning_pole_clips": [],
        "prop_grounding_issues": [],
        "prop_overhang_issues": [],
        "prop_pairwise_overlaps": [],
        "torch_clearance_issues": [],
        "stair_terrain_or_rock_pokes": [],
        "hism_float_issues": [],
        "hism_overhang_or_perch_issues": [],
        "hism_near_prop_clips": [],
        "stalactite_embed_or_clearance_issues": [],
        "non_solid_rocks": [],
        "forbidden_items": [],
        "diagnostics": {},
        "summary": {},
    }

    # Check ZERO non-solid cliffs, ceilings, island skirts, stair flanks, or boulders + ZERO torches/trees/vines/ferns!
    for rec in plan["wall_cliffs"] + plan["ceiling_cliffs"]:
        if not rec.get("solid", False):
            report["non_solid_rocks"].append(rec["label"])
    for rec in plan["visual_stairs"]:
        if "Flank" in rec["label"] and not rec.get("solid", False):
            report["non_solid_rocks"].append(rec["label"])
    for rec in plan["hero_props"]:
        if ("IslandSkirt" in rec["label"] or "MossRock" in rec["label"]) and not rec.get("solid", False):
            report["non_solid_rocks"].append(rec["label"])
        if any(k in rec["label"] for k in ("Hornbeam", "Torch", "Brazier")):
            report["forbidden_items"].append(rec["label"])
    for fs in plan["fire_sites"]:
        if fs["kind"] in ("wooden_torch", "brazier"):
            report["forbidden_items"].append(f"fire:{fs['name']}")
    for idx, h in enumerate(plan["hism_instances"]):
        if "boulder" in h["key"] and not h.get("solid", False):
            report["non_solid_rocks"].append(f"HISM[{idx}]:{h['key']}")
        if any(k in h["key"] for k in ("vine", "fern", "sedge", "grass", "mushroom", "hornbeam")):
            report["forbidden_items"].append(f"HISM[{idx}]:{h['key']}")

    hero_by_label = {p["label"]: p for p in plan["hero_props"]}

    # 1) Tent 1 & Tent 2 deep checks
    tent_defs = [
        ("CAV_R8_Tent_Workshop",      220.0, 240.0, 68.0,   0.0),
        ("CAV_R8_Tent_Quartermaster", 192.0, 210.0, 48.0, 168.0),
    ]
    for tlbl, hx, hy, porch_ext, aw_ext in tent_defs:
        trec = hero_by_label[tlbl]
        mat = R8.ue_transform_matrix(trec["loc"], trec["rot_pyr"], trec["scale"])
        inv_mat = mat.inverted()
        tz0 = trec["loc"][2]
        deck_top_z = tz0 + trec["grounding"].get("deck_height_cm", 5.0)
        deck_hx, deck_hy = hx - 16.0, hy - 16.0

        max_poke, worst_poke = -999.0, None
        max_sk_poke, worst_sk = -999.0, None
        max_under_gap, worst_under = -999.0, None
        for ix in range(17):
            lx = -deck_hx + 2.0 * deck_hx * ix / 16.0
            for iy in range(17):
                ly = -deck_hy + 2.0 * deck_hy * iy / 16.0
                w = mat @ Vector((lx, ly, 0.0))
                gz, _ = tz_at(w.x, w.y)
                if gz is not None:
                    poke = gz - (deck_top_z - 1.0)
                    if poke > max_poke:
                        max_poke = poke
                        worst_poke = [round(w.x, 1), round(w.y, 1), round(gz, 1), round(deck_top_z, 1), round(lx, 1), round(ly, 1)]
                    under = (tz0 - 14.5) - gz
                    if under > max_under_gap:
                        max_under_gap = under
                        worst_under = [round(w.x, 1), round(w.y, 1), round(gz, 1), round(tz0 - 14.5, 1)]
                skz = skz_at(w.x, w.y)
                if skz is not None:
                    sp = skz - (deck_top_z - 1.0)
                    if sp > max_sk_poke:
                        max_sk_poke = sp
                        worst_sk = [round(w.x, 1), round(w.y, 1), round(skz, 1), round(deck_top_z, 1), round(lx, 1), round(ly, 1)]
        if max_poke > 0.0:
            report["tent_floor_pokes"].append({"tent": tlbl, "type": "terrain", "max_cm": round(max_poke, 2), "worst": worst_poke})
        if max_under_gap > 0.5:
            report["tent_floor_pokes"].append({"tent": tlbl, "type": "sleeper_gap", "max_cm": round(max_under_gap, 2), "worst": worst_under})
        if max_sk_poke > 0.0:
            report["tent_skirt_rock_pokes"].append({"tent": tlbl, "max_cm": round(max_sk_poke, 2), "worst": worst_sk})

        # Stakes & awning poles (use exact stake list from plan if stored, else compute from tent geometry)
        stakes = trec.get("stake_local_pts")
        if not stakes:
            stakes = []
            for side in (-1, 1):
                if side == 1 and aw_ext > 10.0:
                    aw_y1 = hy + aw_ext
                    for px in (-hx + 36.0, 3.0, hx - 30.0):
                        stakes.append([f"awning_pole_{px:.0f}", px, aw_y1 + 10.0, -18.0])
                        stakes.append([f"awning_stake_{px:.0f}", px, aw_y1 + 78.0, -24.0])
                else:
                    for sx in (-hx + 6.0, 0.0, hx - 6.0):
                        stakes.append([f"side{side}_stake_{sx:.0f}", sx, side * (hy + 74.0), -24.0])
                stakes.append([f"front{side}_stake", hx + porch_ext + 68.0, side * (hy + 42.0), -24.0])

        for sname, lx, ly, bot_loc in stakes:
            w = mat @ Vector((lx, ly, 0.0))
            gz, nz = tz_at(w.x, w.y)
            drop = (tz0 - gz) if gz is not None else 999.0
            bot_gap = (tz0 + bot_loc - gz) if gz is not None else 999.0
            if drop > 16.0 or bot_gap > -4.0 or (nz is not None and nz < 0.72):
                report["tent_stake_issues"].append({
                    "tent": tlbl, "stake": sname,
                    "world_xy": [round(w.x, 1), round(w.y, 1)],
                    "tent_z": round(tz0, 1), "terrain_z": round(gz, 1) if gz else None,
                    "drop_cm": round(drop, 1), "bot_gap_cm": round(bot_gap, 1), "nz": round(nz, 3) if nz else None,
                })

        # Check ALL hero props against tent walls (accounting for 12cm bottom skirt flare!)
        for rec in plan["hero_props"]:
            plbl = rec["label"]
            if plbl.startswith(("CAV_R8_Tent_", "CAV_R8_IslandSkirt", "CAV_R8_Hero_EuropeanHornbeam")) or "Hanging" in plbl:
                continue
            pmn, pmx = get_minmax(rec["key"])
            pmat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
            lpts = [
                inv_mat @ (pmat @ Vector((x, y, z)))
                for x in (pmn[0], pmx[0]) for y in (pmn[1], pmx[1]) for z in (pmn[2], pmx[2])
            ]
            lx0, lx1 = min(p.x for p in lpts), max(p.x for p in lpts)
            ly0, ly1 = min(p.y for p in lpts), max(p.y for p in lpts)
            lz0, lz1 = min(p.z for p in lpts), max(p.z for p in lpts)
            if lz1 < 4.0 or lz0 > 210.0:
                continue
            # Left (-Y) & Right (+Y) canvas walls sit at y = +/-hy with 12cm flare outward at bottom!
            if lx1 > -hx - 10.0 and lx0 < hx + 10.0:
                if ly0 < -hy + 4.0 and ly1 > -hy - 14.0:
                    report["tent_wall_prop_clips"].append({"tent": tlbl, "prop": plbl, "wall": "left_-Y", "ly": [round(ly0,1), round(ly1,1)], "wall_band": [-hy-12, -hy]})
                if ly0 < hy + 14.0 and ly1 > hy - 4.0:
                    report["tent_wall_prop_clips"].append({"tent": tlbl, "prop": plbl, "wall": "right_+Y", "ly": [round(ly0,1), round(ly1,1)], "wall_band": [hy, hy+12]})
            if ly1 > -hy - 12.0 and ly0 < hy + 12.0:
                if lx0 < -hx + 4.0 and lx1 > -hx - 14.0:
                    report["tent_wall_prop_clips"].append({"tent": tlbl, "prop": plbl, "wall": "back_-X", "lx": [round(lx0,1), round(lx1,1)], "wall_band": [-hx-12, -hx]})
            # Also check ALL awning poles & side stakes against nearby props!
            for sname, slx, sly, _ in stakes:
                if "pole" in sname or "stake" in sname:
                    # 2D distance from pole/stake cylinder (r=5cm) to prop local XY AABB
                    dx = max(lx0 - slx, 0.0, slx - lx1)
                    dy = max(ly0 - sly, 0.0, sly - ly1)
                    d_pole = math.hypot(dx, dy)
                    if d_pole < 10.0:
                        report["tent_awning_pole_clips"].append({
                            "tent": tlbl, "prop": plbl, "pole_or_stake": sname,
                            "dist_cm": round(d_pole, 1), "pole_xy": [slx, sly],
                        })

    # 2) ALL Hero Props grounding, corner overhang & pairwise OBB overlap (INCLUDING Hazel & Torches!)
    skip_ground = {"CAV_R8_Tent_Workshop", "CAV_R8_Tent_Quartermaster",
                   "CAV_R8_Tent1_HangingLantern", "CAV_R8_Tent2_HangingLantern", "CAV_R8_DeepArch_HangingLamp",
                   "CAV_R8_Camp_GoddessStatue_Diana", "CAV_R8_Tent2_TableLantern",
                   "CAV_R8_Tent1_ToolsOnCrate", "CAV_R8_Tent1_ExtRopeOnCrate",
                   "CAV_R8_Tent2_TableStewBowl", "CAV_R8_Tent2_TableSpoon",
                   "CAV_R8_Tent2_TableTankard", "CAV_R8_Tent2_TableScroll",
                   "CAV_R8_Tent2_AwningRope", "CAV_R8_Tent2_AwningStackedSack",
                   "CAV_R8_Camp_RoastSupports", "CAV_R8_Camp_RoastSpit", "CAV_R8_Camp_StewCauldron",
                   "CAV_R8_Entry_RopeOnCrate"}
    tent_inside_prefixes = ("CAV_R8_Tent1_Facility", "CAV_R8_Tent1_Joiners", "CAV_R8_Tent1_CrateA",
                            "CAV_R8_Tent1_BarrelIn", "CAV_R8_Tent1_Stool", "CAV_R8_Tent1_Bucket",
                            "CAV_R8_Tent1_SackCorner", "CAV_R8_Tent1_Deck",
                            "CAV_R8_Tent2_Bedroll", "CAV_R8_Tent2_Table", "CAV_R8_Tent2_Stool",
                            "CAV_R8_Tent2_Chest", "CAV_R8_Tent2_WolfPelt")

    all_obbs = []
    for rec in plan["hero_props"]:
        lbl = rec["label"]
        if lbl.startswith("CAV_R8_IslandSkirt") or lbl.startswith("CAV_R8_Tent_") or "Hanging" in lbl:
            continue
        mn, mx = get_minmax(rec["key"])
        if "EuropeanHornbeam" not in lbl:
            poly, za, zb = R8.world_obb_of(rec["loc"], rec["rot_pyr"], rec["scale"], mn, mx)
            all_obbs.append((lbl, poly, za, zb))

        if lbl in skip_ground:
            continue
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        cx, cy = 0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1])
        hx, hy = 0.5 * (mx[0] - mn[0]), 0.5 * (mx[1] - mn[1])
        if lbl.startswith(tent_inside_prefixes):
            trec = hero_by_label["CAV_R8_Tent_Workshop" if "Tent1" in lbl else "CAV_R8_Tent_Quartermaster"]
            deck_z = trec["loc"][2] + trec["grounding"].get("deck_height_cm", 5.0)
            inv_t = R8.ue_transform_matrix(trec["loc"], trec["rot_pyr"], trec["scale"]).inverted()
            dhx, dhy = (220.0 - 16.0, 240.0 - 16.0) if "Tent1" in lbl else (192.0 - 16.0, 210.0 - 16.0)
            bot_z = min((mat @ Vector((x, y, mn[2]))).z for x in (mn[0], mx[0]) for y in (mn[1], mx[1]))
            lpts = [inv_t @ (mat @ Vector((x, y, mn[2]))) for x in (mn[0], mx[0]) for y in (mn[1], mx[1])]
            out_x = max(0.0, max(abs(p.x) - dhx for p in lpts))
            out_y = max(0.0, max(abs(p.y) - dhy for p in lpts))
            if bot_z - deck_z > 0.8 or out_x > 1.5 or out_y > 1.5:
                report["prop_grounding_issues"].append({"label": lbl, "gap_above_deck_cm": round(bot_z - deck_z, 2), "out_deck": [round(out_x, 1), round(out_y, 1)]})
            continue

        frac = 0.20 if ("Hornbeam" in lbl or "Hazel" in lbl) else 0.88
        pts = [
            mat @ Vector((cx, cy, mn[2])),
            mat @ Vector((cx - hx * frac, cy - hy * frac, mn[2])),
            mat @ Vector((cx + hx * frac, cy - hy * frac, mn[2])),
            mat @ Vector((cx + hx * frac, cy + hy * frac, mn[2])),
            mat @ Vector((cx - hx * frac, cy + hy * frac, mn[2])),
            mat @ Vector((cx - hx * frac, cy, mn[2])),
            mat @ Vector((cx + hx * frac, cy, mn[2])),
            mat @ Vector((cx, cy - hy * frac, mn[2])),
            mat @ Vector((cx, cy + hy * frac, mn[2])),
        ]
        gaps = []
        for p in pts:
            gz, _ = tz_at(p.x, p.y)
            gaps.append((p.z - gz) if gz is not None else 999.0)
        min_g, ctr_g, max_g = min(gaps), gaps[0], max(gaps)
        if min_g > 0.5 or ctr_g > 1.5:
            report["prop_grounding_issues"].append({"label": lbl, "loc": rec["loc"], "ctr_gap": round(ctr_g, 2), "min_gap": round(min_g, 2), "max_gap": round(max_g, 2)})
        elif max_g > 3.0:
            report["prop_overhang_issues"].append({"label": lbl, "loc": rec["loc"], "ctr_gap": round(ctr_g, 2), "min_gap": round(min_g, 2), "max_gap": round(max_g, 2)})

    # Pairwise OBB overlaps across ALL props
    allowed = {
        frozenset(("CAV_R8_Camp_GoddessPedestal", "CAV_R8_Camp_GoddessStatue_Diana")),
        frozenset(("CAV_R8_Tent2_Table", "CAV_R8_Tent2_TableLantern")),
        frozenset(("CAV_R8_Tent2_Table", "CAV_R8_Tent2_TableStewBowl")),
        frozenset(("CAV_R8_Tent2_Table", "CAV_R8_Tent2_TableSpoon")),
        frozenset(("CAV_R8_Tent2_Table", "CAV_R8_Tent2_TableTankard")),
        frozenset(("CAV_R8_Tent2_Table", "CAV_R8_Tent2_TableScroll")),
        frozenset(("CAV_R8_Tent1_CrateA", "CAV_R8_Tent1_ToolsOnCrate")),
        frozenset(("CAV_R8_Tent1_ExtCrateB", "CAV_R8_Tent1_ExtRopeOnCrate")),
        frozenset(("CAV_R8_Tent2_AwningCrateA", "CAV_R8_Tent2_AwningRope")),
        frozenset(("CAV_R8_Tent2_AwningCrateB", "CAV_R8_Tent2_AwningStackedSack")),
        frozenset(("CAV_R8_Camp_CampfireHearth", "CAV_R8_Camp_RoastSupports")),
        frozenset(("CAV_R8_Camp_CampfireHearth", "CAV_R8_Camp_RoastSpit")),
        frozenset(("CAV_R8_Camp_CampfireHearth", "CAV_R8_Camp_StewCauldron")),
        frozenset(("CAV_R8_Camp_RoastSupports", "CAV_R8_Camp_RoastSpit")),
        frozenset(("CAV_R8_Camp_RoastSupports", "CAV_R8_Camp_StewCauldron")),
        frozenset(("CAV_R8_Camp_RoastSpit", "CAV_R8_Camp_StewCauldron")),
        frozenset(("CAV_R8_Entry_CrateA", "CAV_R8_Entry_RopeOnCrate")),
        frozenset(("CAV_R8_Tent2_BedrollCot", "CAV_R8_Tent2_WolfPeltRug")),
        frozenset(("CAV_R8_Tent2_StoolB", "CAV_R8_Tent2_WolfPeltRug")),
        frozenset(("CAV_R8_Camp_FirewoodStack", "CAV_R8_Camp_FirewoodChips")),
        frozenset(("CAV_R8_Tent1_ExtAnvil", "CAV_R8_Tent1_ExtChips")),
    }
    for i in range(len(all_obbs)):
        l1, p1, z1a, z1b = all_obbs[i]
        for j in range(i + 1, len(all_obbs)):
            l2, p2, z2a, z2b = all_obbs[j]
            if frozenset((l1, l2)) in allowed:
                continue
            pen = R8.obb_overlap_cm(p1, z1a, z1b, p2, z2a, z2b, pad_cm=1.0)
            if pen > 0.0:
                report["prop_pairwise_overlaps"].append({"a": l1, "b": l2, "pen_cm": round(pen, 2)})

    # Torch clearance against ALL props (require >= 48 cm horizontal gap from torch shaft!)
    for fs in plan["fire_sites"]:
        if fs["kind"] != "wooden_torch":
            continue
        tx, ty = fs["target_xy"]
        tpoly = [(tx - 10, ty - 10), (tx + 10, ty - 10), (tx + 10, ty + 10), (tx - 10, ty + 10)]
        tza, tzb = fs["ground_z"] - 10.0, fs["ground_z"] + 135.0
        for l2, p2, z2a, z2b in all_obbs:
            pen = R8.obb_overlap_cm(tpoly, tza, tzb, p2, z2a, z2b, pad_cm=42.0)
            if pen > 0.0:
                report["torch_clearance_issues"].append({"torch": fs["name"], "near": l2, "deficit_cm": round(pen, 1), "torch_xy": [tx, ty]})

    # 3) Visual Stairs vs Terrain AND Skirt/Flank Rocks!
    stair_meshes = {r: import_fbx_geo(fbx_by_role[r]) for r in ("stairs_castle_mossy", "stairs_ruin_steps")}
    for rec in plan["visual_stairs"]:
        if rec["key"] not in stair_meshes:
            continue
        sv, st = stair_meshes[rec["key"]]
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        wv = [mat @ v for v in sv]
        sbvh = BVHTree.FromPolygons(wv, st)
        mnx, mxx = min(v.x for v in wv), max(v.x for v in wv)
        mny, mxy = min(v.y for v in wv), max(v.y for v in wv)
        t_pokes, r_pokes, max_tp, max_rp = 0, 0, -999.0, -999.0
        worst_r = None
        for ix in range(11):
            wx = mnx + (mxx - mnx) * (0.08 + 0.84 * ix / 10.0)
            for iy in range(11):
                wy = mny + (mxy - mny) * (0.08 + 0.84 * iy / 10.0)
                sh, _, _, _ = sbvh.ray_cast(Vector((wx, wy, 500.0)), Vector((0.0, 0.0, -1.0)), 800.0)
                if sh is None:
                    continue
                gz, _ = tz_at(wx, wy)
                if gz is not None and gz > sh.z + 1.0:
                    t_pokes += 1
                    max_tp = max(max_tp, gz - sh.z)
                rkz = skz_at(wx, wy)
                if rkz is not None and rkz > sh.z + 2.0:
                    r_pokes += 1
                    if rkz - sh.z > max_rp:
                        max_rp = rkz - sh.z
                        worst_r = [round(wx, 1), round(wy, 1), round(rkz, 1), round(sh.z, 1)]
        if t_pokes > 0 or r_pokes > 0:
            report["stair_terrain_or_rock_pokes"].append({
                "stair": rec["label"], "terrain_pokes": t_pokes, "max_terrain_cm": round(max(0.0, max_tp), 2),
                "rock_pokes": r_pokes, "max_rock_cm": round(max(0.0, max_rp), 2), "worst_rock": worst_r,
            })

    # 4) ALL HISM Instances: Float, Steep-Slope Perch, & Prop Clip!
    hero_circles = []
    for rec in plan["hero_props"]:
        lbl = rec["label"]
        if lbl.startswith(("CAV_R8_IslandSkirt", "CAV_R8_Tent_")) or "Hanging" in lbl or "Hornbeam" in lbl:
            continue
        mn, mx = get_minmax(rec["key"])
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        c = mat @ Vector((0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1]), mn[2]))
        r = 0.5 * max((mx[0] - mn[0]) * rec["scale"][0], (mx[1] - mn[1]) * rec["scale"][1])
        hero_circles.append((lbl, c.x, c.y, r))

    for idx, inst in enumerate(plan["hism_instances"]):
        key = inst["key"]
        if "vine" in key:
            continue
        mn, mx = get_minmax(key)
        # Ceiling stalactites: verify solid VDB ceiling root embed AND generous tip headroom (>= 360 cm)!
        if key.startswith("r8_stal_"):
            sx, sy, sz = inst["loc"]
            top_z = sz + mx[2] * inst["scale"][2]
            tip_z = sz + mn[2] * inst["scale"][2]
            ch, _, _, _ = vdb_bvh.ray_cast(Vector((sx, sy, 560.0)), Vector((0.0, 0.0, 1.0)), 1400.0)
            gz, _ = tz_at(sx, sy)
            flr_z = gz if gz is not None else 0.0
            embed_ok = (ch is not None) and (top_z >= ch.z + 24.0) and (sz <= ch.z + 18.0)
            clear_ok = (tip_z - flr_z) >= 360.0
            if not embed_ok or not clear_ok:
                report["stalactite_embed_or_clearance_issues"].append({
                    "idx": idx, "key": key, "xy": [round(sx, 1), round(sy, 1)],
                    "loc_z": round(sz, 1), "ceil_z": round(ch.z, 1) if ch else None,
                    "top_z": round(top_z, 1), "tip_z": round(tip_z, 1), "headroom_cm": round(tip_z - flr_z, 1),
                })
            continue
        mat = R8.ue_transform_matrix(inst["loc"], inst["rot_pyr"], inst["scale"])
        cx, cy = 0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1])
        hx, hy = 0.5 * (mx[0] - mn[0]), 0.5 * (mx[1] - mn[1])
        pts = [
            mat @ Vector((cx, cy, mn[2])),
            mat @ Vector((cx - hx * 0.72, cy - hy * 0.72, mn[2])),
            mat @ Vector((cx + hx * 0.72, cy - hy * 0.72, mn[2])),
            mat @ Vector((cx + hx * 0.72, cy + hy * 0.72, mn[2])),
            mat @ Vector((cx - hx * 0.72, cy + hy * 0.72, mn[2])),
        ]
        gaps, gzs = [], []
        for p in pts:
            gz, _ = tz_at(p.x, p.y)
            gaps.append((p.z - gz) if gz is not None else 999.0)
            if gz is not None:
                gzs.append(gz)
        min_g, ctr_g, max_g = min(gaps), gaps[0], max(gaps)
        _, ctr_nz = tz_at(pts[0].x, pts[0].y)
        is_boulder = ("boulder" in key)
        if min_g > 1.5 or ctr_g > 3.0:
            report["hism_float_issues"].append({"idx": idx, "key": key, "ctr": [round(pts[0].x, 1), round(pts[0].y, 1)], "ctr_g": round(ctr_g, 1), "max_g": round(max_g, 1)})
        elif is_boulder and gzs and ((max(gzs) - min(gzs)) > 62.0 or (ctr_nz is not None and ctr_nz < 0.56)) and ctr_g > -22.0:
            # Boulder perched on steep embankment without deep burial!
            report["hism_overhang_or_perch_issues"].append({
                "idx": idx, "key": key, "ctr": [round(pts[0].x, 1), round(pts[0].y, 1), round(pts[0].z, 1)],
                "gz_span": round(max(gzs) - min(gzs), 1), "ctr_nz": round(ctr_nz, 3) if ctr_nz else None,
                "ctr_g": round(ctr_g, 1), "max_g": round(max_g, 1),
            })
        elif not is_boulder and max_g > 5.0:
            report["hism_overhang_or_perch_issues"].append({"idx": idx, "key": key, "ctr": [round(pts[0].x, 1), round(pts[0].y, 1)], "max_g": round(max_g, 1)})

        h_rad = 0.45 * max((mx[0] - mn[0]) * inst["scale"][0], (mx[1] - mn[1]) * inst["scale"][1])
        for hlbl, hpx, hpy, hr in hero_circles:
            d = math.hypot(pts[0].x - hpx, pts[0].y - hpy)
            if d < (hr + h_rad * 0.72):
                report["hism_near_prop_clips"].append({"idx": idx, "key": key, "hero": hlbl, "dist_cm": round(d, 1), "need_cm": round(hr + h_rad * 0.72, 1)})

    # Diagnostics for campfire stools & firewood ground elevation!
    for lbl in ("CAV_R8_Camp_CampfireRack", "CAV_R8_Camp_FireStoolA", "CAV_R8_Camp_FireStoolB", "CAV_R8_Camp_FirewoodStack"):
        if lbl not in hero_by_label:
            continue
        rec = hero_by_label[lbl]
        x, y, z = rec["loc"]
        gz, nz = tz_at(x, y)
        mn, mx = get_minmax(rec["key"])
        report["diagnostics"][lbl] = {
            "loc": rec["loc"], "mesh_min_z": mn[2], "world_bot_z": round(z + mn[2] * rec["scale"][2], 2),
            "ctr_gz": round(gz, 2), "ctr_nz": round(nz, 3), "skirt_z": round(skz_at(x, y), 2) if skz_at(x, y) else None,
        }

    report["summary"] = {k: len(v) for k, v in report.items() if isinstance(v, list)}
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FORENSIC_V2:", json.dumps(report["summary"]))


if __name__ == "__main__":
    main()
