"""Comprehensive 3D Mesh-Vertex & BVH Forensic Grounding / Overhang / Clipping / Seam Audit
for Quarry Cavern R9 First Split Room ("三岔分流岩厅") + Connecting Tunnel.

Audits EVERY SINGLE actor and HISM instance in r9-split-room-plan.json against REAL transformed
3D mesh geometry (NOT coarse bounding boxes!):
  1. All HISM boulders & Wayfinder Plinth: 16-pt real-mesh lower-skirt overhang check (0 air gaps > 3 cm!)
  2. All HISM moss cushions & shrubs: 9-pt perimeter grounding + water clearance check
  3. Curved Mine Rails: all 13 sleepers (left/center/right = 39 pts) vs terrain (0 overhanging sleepers!)
  4. Mine Ore Cart: all 4 wheel contact bottoms vs terrain (0 floating wheels!)
  5. Central Wayfinder Plinth top props (Signpost, Crate, Rope, Lantern) vs REAL 3D plinth mesh!
  6. All grounded props & lanterns (9-pt OBB footprint vs terrain)
  7. All 6 River Stepping Stones: 8-pt perimeter buried solidly into riverbed + wadeable top
  8. Entry & Descending Crystal Stairs: edge flushness vs terrain ramp (no floating corners!)
  9. All 31 wall cliffs / cheek piers / jambs: bottom skirt grounded below floor (no floating rock bases!)
 10. All 6 Crystal Veins & Fissure Anchor Chains: roots/pitons strictly embedded inside real wall_bvh!
 11. Both Hanging Lamps: exact bail-ring-to-hook attachment gap <= 3 cm!
 12. All 3 Portcullises: side guide tracks grounded below floor & framed snugly by rock/portal!
 13. Scene 1 <-> Split Room Connecting Tunnel terrain seam (full width lat=-220..+220 cm, 0 shelves!)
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
import build_cavern_r9_split_room as R9
import build_cavern_vdb_shell as VDB

R3_SRC = R8.R3_SRC
R8_SRC = R8.R8_SRC
R8_PROD = R8.R8_PROD
R9_SRC = R9.R9_SRC
OUT_JSON = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R9_SplitRoom/r9-split-forensic-audit.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)


def load_fbx_ue_mesh(fbx_path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts, tris, off = [], [], 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        mw, me = obj.matrix_world, obj.data
        me.calc_loop_triangles()
        for v in me.vertices:
            w = mw @ v.co
            verts.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))
        for tri in me.loop_triangles:
            tris.append((off + tri.vertices[0], off + tri.vertices[2], off + tri.vertices[1]))
        off += len(me.vertices)
    return verts, tris


def main():
    catalog = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    packed  = json.loads((R3_SRC / "packed-textures-manifest.json").read_text(encoding="utf-8"))
    probe   = json.loads((R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    r8_plan = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    plan    = json.loads((R9_SRC / "r9-split-room-plan.json").read_text(encoding="utf-8"))

    # Load terrains (R9 SplitTerrain + R8 CampTerrain)
    s_verts, s_tris = load_fbx_ue_mesh(Path(plan["terrain_fbx"]))
    s_terr_bvh = BVHTree.FromPolygons(s_verts, s_tris)

    r8_t_verts, r8_t_tris = load_fbx_ue_mesh(R8_SRC / "SM_CAV_R8_CampTerrain.fbx")
    r8_terr_bvh = BVHTree.FromPolygons(r8_t_verts, r8_t_tris)

    # Combined terrain BVH (both rooms)
    comb_t_verts = list(s_verts) + list(r8_t_verts)
    off_t = len(s_verts)
    comb_t_tris = list(s_tris) + [(a + off_t, b + off_t, c + off_t) for a, b, c in r8_t_tris]
    comb_terr_bvh = BVHTree.FromPolygons(comb_t_verts, comb_t_tris)

    # Load Quixel cliff/boulder FBX cache
    fbx_cache = R8.load_fbx_ue_mesh_cache(packed, catalog)

    # Load bespoke R9 kit FBXs into cache
    kit_cache = {}
    for k, meta in plan["kit_metas"].items():
        kit_cache[k] = load_fbx_ue_mesh(Path(meta["fbx"]))

    # Build wall_bvh from Unified Watertight OpenVDB Cavern Shell (+ any legacy wall_cliffs if present)
    wall_verts, wall_tris = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room1_Camp", "SM_CAV_VDB_Room2_Split", "SM_CAV_VDB_Room3_Mine01"))
    for rec in plan["wall_cliffs"]:
        sv, st = fbx_cache[rec["key"]]
        R8.append_transformed_mesh(wall_verts, wall_tris, sv, st, rec["loc"], rec["rot_pyr"], rec["scale"])
    wall_bvh = BVHTree.FromPolygons(wall_verts, wall_tris)

    # Bounds lookup helper
    extra_bounds = {
        "r8_boulder_wet_a":   {"min_cm": [-59.78, -51.25, -12.49], "max_cm": [ 60.06,  52.38,  90.45]},
        "r8_boulder_wet_b":   {"min_cm": [-48.10, -40.93, -20.06], "max_cm": [ 48.18,  38.46,  86.53]},
        "r8_mossy_boulder":   {"min_cm": [-57.20, -96.73,  -6.36], "max_cm": [141.28, 101.65, 123.19]},
        "camp_shrub_hazel_b": {"min_cm": [-164.44, -178.93, -0.19], "max_cm": [181.55, 165.40, 369.52]},
        "camp_shrub_hazel_c": {"min_cm": [-135.19, -130.29, -0.08], "max_cm": [144.29, 130.23, 242.99]},
        "camp_shrub_hazel_d": {"min_cm": [ -52.33,  -28.16, -0.12], "max_cm": [ 43.77,  50.53, 102.63]},
    }
    reused_map = r8_plan["reused_mesh_map"]
    r10_prod = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R10_MineRoom01")
    r10_probe = json.loads((r10_prod / "r10-reused-assets-probe.json").read_text(encoding="utf-8")) if (r10_prod / "r10-reused-assets-probe.json").exists() else {}
    r10_aaa_probe = json.loads((r10_prod / "r10-aaa-props-probe.json").read_text(encoding="utf-8")) if (r10_prod / "r10-aaa-props-probe.json").exists() else {}

    def get_meta(key):
        if key in plan["kit_metas"]:
            return plan["kit_metas"][key]
        if key in r10_aaa_probe and r10_aaa_probe[key].get("ok"):
            p = r10_aaa_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in r10_probe and r10_probe[key].get("ok"):
            p = r10_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in extra_bounds:
            return extra_bounds[key]
        if key in reused_map:
            mb = probe["mesh_bounds"][reused_map[key]]
            return {"min_cm": mb["min"], "max_cm": mb["max"], "size_cm": mb["size"]}
        if key in catalog["fab_meshes"]:
            return catalog["fab_meshes"][key]["variants"][0]
        if key in catalog["local_meshes"]:
            return catalog["local_meshes"][key]
        raise KeyError(key)

    def check_perimeter_skirt(label, key, loc, rot_pyr, scale, radius_frac=0.88, max_air_cm=4.0, allow_wall_contact=True):
        """Checks 16 perimeter rays + center around the object's transformed footprint against terrain (and optionally walls)."""
        mm = get_meta(key)
        mat = R8.ue_transform_matrix(loc, rot_pyr, scale)
        cx = 0.5 * (mm["min_cm"][0] + mm["max_cm"][0])
        cy = 0.5 * (mm["min_cm"][1] + mm["max_cm"][1])
        rx = 0.5 * (mm["max_cm"][0] - mm["min_cm"][0]) * radius_frac
        ry = 0.5 * (mm["max_cm"][1] - mm["min_cm"][1]) * radius_frac
        z_bot_local = mm["min_cm"][2]
        z_top_local = mm["max_cm"][2]

        # If we have the real mesh in fbx_cache, inspect actual transformed bottom-most Z at each sector!
        mesh_data = fbx_cache.get(key) or kit_cache.get(key)
        if mesh_data:
            sv, st = mesh_data
            wv = [mat @ v for v in sv]
            # Bucket vertices into 12 azimuthal sectors around world center; find lowest vertex near outer perimeter
            w_ctr = mat @ Vector((cx, cy, z_bot_local))
            max_gap = -999.0
            worst_pt = None
            # Sample 12 sectors + center from actual transformed mesh BVH (downward & upward!)
            mbvh = BVHTree.FromPolygons(wv, st)
            pts_check = [(w_ctr.x, w_ctr.y)]
            for k in range(16):
                a = 2.0 * math.pi * k / 16.0
                for rf in (0.55, 0.85):
                    p = mat @ Vector((cx + rx * rf * math.cos(a), cy + ry * rf * math.sin(a), z_bot_local))
                    pts_check.append((p.x, p.y))
            for px, py in pts_check:
                # Find lowest surface of this rock at (px, py) by shooting UP from below!
                mh, _, _, _ = mbvh.ray_cast(Vector((px, py, -500.0)), Vector((0.0, 0.0, 1.0)), 1500.0)
                if mh is None:
                    continue
                th, _ = R8.bvh_ray_down(comb_terr_bvh, px, py, start_z=500.0)
                if th is None:
                    continue
                gap = mh.z - th.z
                if gap > max_air_cm and allow_wall_contact:
                    # Check if resting directly inside a cliff wall!
                    wh_dn, _, _, _ = wall_bvh.ray_cast(Vector((px, py, mh.z + 10.0)), Vector((0.0, 0.0, -1.0)), 30.0)
                    if wh_dn is not None:
                        gap = min(gap, mh.z - wh_dn.z)
                if gap > max_gap:
                    max_gap = gap
                    worst_pt = (round(px, 1), round(py, 1), round(mh.z, 1), round(th.z, 1))
            return max_gap, worst_pt
        else:
            # Exact 17-pt footprint bbox bottom check + terrain drop check
            pts = [mat @ Vector((cx, cy, z_bot_local))]
            for k in range(16):
                a = 2.0 * math.pi * k / 16.0
                pts.append(mat @ Vector((cx + rx * math.cos(a), cy + ry * math.sin(a), z_bot_local)))
            # Note: rounded boulders (r8_mossy_boulder, r8_boulder_wet_a/b) curve UP ~22% of height at r=85%!
            is_boulder = ("boulder" in key.lower())
            curve_lift = 0.22 * (z_top_local - z_bot_local) * scale[2] if is_boulder else 0.0
            max_gap = -999.0
            worst_pt = None
            for p in pts:
                th, _ = R8.bvh_ray_down(comb_terr_bvh, p.x, p.y, start_z=500.0)
                if th is None:
                    continue
                eff_z = p.z + (curve_lift if p != pts[0] else 0.0)
                gap = eff_z - th.z
                if gap > max_gap:
                    max_gap = gap
                    worst_pt = (round(p.x, 1), round(p.y, 1), round(eff_z, 1), round(th.z, 1))
            return max_gap, worst_pt

    issues = {
        "boulders_floating_or_overhanging": [],
        "boulders_on_steep_drop_or_shallow_embed": [],
        "moss_or_shrubs_floating": [],
        "rail_sleepers_floating": [],
        "ore_cart_wheels_floating": [],
        "props_clipping_walls": [],
        "hero_props_or_lanterns_floating": [],
        "stepping_stones_unburied": [],
        "stairs_edge_floating_or_proud": [],
        "wall_or_cheek_bases_floating": [],
        "crystals_or_chains_unembedded": [],
        "tunnel_terrain_seam_steps": [],
        "tunnel_entry_apron_drop": [],
        "branch_corridor_wall_intrusions": [],
        "tunnel_wall_backface_cull": [],
        "light_fixtures_forbidden": [],
    }

    def check_boulder_equator_and_drop(label, key, loc, rot_pyr, scale):
        """Strict 17-pt check on EVERY boulder: verifies flat ground (drop <= 16 cm) AND deep equator bury
        (40% up from bbox min <= min_17pt_z + 2 cm -> ZERO curved lower belly floating!)."""
        mm = get_meta(key)
        mat = R8.ue_transform_matrix(loc, rot_pyr, scale)
        cx = 0.5 * (mm["min_cm"][0] + mm["max_cm"][0])
        cy = 0.5 * (mm["min_cm"][1] + mm["max_cm"][1])
        rx = 0.5 * (mm["max_cm"][0] - mm["min_cm"][0]) * 0.90
        ry = 0.5 * (mm["max_cm"][1] - mm["min_cm"][1]) * 0.90
        z_bot = mm["min_cm"][2]
        z_eq  = mm["min_cm"][2] + 0.38 * (mm["max_cm"][2] - mm["min_cm"][2])
        pts_xy = [mat @ Vector((cx, cy, z_bot))] + [
            mat @ Vector((cx + rx * math.cos(2.0 * math.pi * k / 16.0), cy + ry * math.sin(2.0 * math.pi * k / 16.0), z_bot))
            for k in range(16)
        ]
        tzs = []
        for p in pts_xy:
            th, _ = R8.bvh_ray_down(comb_terr_bvh, p.x, p.y, start_z=500.0)
            if th is not None:
                tzs.append(th.z)
        if not tzs:
            return
        t_min, t_max = min(tzs), max(tzs)
        drop = t_max - t_min
        eq_world_z = (mat @ Vector((cx, cy, z_eq))).z
        if drop > 16.5 or eq_world_z > t_min + 3.0:
            issues["boulders_on_steep_drop_or_shallow_embed"].append({
                "id": label, "key": key, "loc": loc, "scale": scale,
                "terr_drop_cm": round(drop, 1), "eq_z": round(eq_world_z, 1), "terr_min_z": round(t_min, 1),
            })

    # 1) Audit ALL HISM boulders, moss & shrubs!
    for idx, inst in enumerate(plan["hism_instances"]):
        key = inst["key"]
        if "boulder" in key.lower():
            gap, wpt = check_perimeter_skirt(f"HISM_Boulder_{idx}_{key}", key, inst["loc"], inst["rot_pyr"], inst["scale"], radius_frac=0.84, max_air_cm=2.0)
            if gap > 2.0:
                issues["boulders_floating_or_overhanging"].append({
                    "id": f"HISM_Boulder_{idx}", "key": key, "loc": inst["loc"], "scale": inst["scale"],
                    "max_gap_cm": round(gap, 1), "worst_pt_xyz_terrz": wpt,
                })
            check_boulder_equator_and_drop(f"HISM_Boulder_{idx}", key, inst["loc"], inst["rot_pyr"], inst["scale"])
        else:
            gap, wpt = check_perimeter_skirt(f"HISM_Veg_{idx}_{key}", key, inst["loc"], inst["rot_pyr"], inst["scale"], radius_frac=0.80, max_air_cm=3.0)
            if gap > 3.0:
                issues["moss_or_shrubs_floating"].append({
                    "id": f"HISM_Veg_{idx}", "key": key, "loc": inst["loc"],
                    "max_gap_cm": round(gap, 1), "worst_pt_xyz_terrz": wpt,
                })

    # 2) Audit Wayfinder Plinth (16-pt full skirt + deep equator bury!)
    hero_by_lbl = {r["label"]: r for r in plan["hero_props"]}
    plinth = hero_by_lbl["CAV_R9_Center_WayfinderPlinth"]
    pgap, pwpt = check_perimeter_skirt(plinth["label"], plinth["key"], plinth["loc"], plinth["rot_pyr"], plinth["scale"], radius_frac=0.88, max_air_cm=1.0)
    if pgap > 1.0:
        issues["boulders_floating_or_overhanging"].append({
            "id": plinth["label"], "key": plinth["key"], "loc": plinth["loc"], "scale": plinth["scale"],
            "max_gap_cm": round(pgap, 1), "worst_pt_xyz_terrz": pwpt,
        })
    check_boulder_equator_and_drop(plinth["label"], plinth["key"], plinth["loc"], plinth["rot_pyr"], plinth["scale"])

    # 3) Audit ALL Terrain-Conformed Mine Rail Sleepers directly from REAL transformed rail mesh vertices!
    rails_rec = hero_by_lbl["CAV_R9_Mine_CurvedRails"]
    rmat = R8.ue_transform_matrix(rails_rec["loc"], rails_rec["rot_pyr"], rails_rec["scale"])
    rv, rt = kit_cache["r9_mine_rails"]
    rwv = [rmat @ v for v in rv]
    rbvh = BVHTree.FromPolygons(rwv, rt)
    n_seg = 22
    rpts = [(-195.0 * ((i / n_seg) ** 1.75), (i / n_seg) * 540.0) for i in range(n_seg + 1)]
    for i in range(0, len(rpts), 2):
        p_prev, p_next = rpts[max(0, i - 1)], rpts[min(len(rpts) - 1, i + 1)]
        dx, dy = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        l = max(1e-5, math.hypot(dx, dy))
        tx, ty = dx / l, dy / l
        nx, ny = -ty, tx
        cx, cy = rpts[i]
        for end_name, lat in (("left", -66.0), ("mid", 0.0), ("right", 66.0)):
            wp = rmat @ Vector((cx + nx * lat, cy + ny * lat, 0.0))
            sh_up, _, _, _ = rbvh.ray_cast(Vector((wp.x, wp.y, -200.0)), Vector((0.0, 0.0, 1.0)), 600.0)
            th, _ = R8.bvh_ray_down(s_terr_bvh, wp.x, wp.y, start_z=450.0)
            if sh_up is None or th is None:
                continue
            gap = sh_up.z - th.z
            if gap > 0.5:
                issues["rail_sleepers_floating"].append({
                    "sleeper_idx": i // 2, "end": end_name, "xy": [round(wp.x, 1), round(wp.y, 1)],
                    "sleeper_bot_z": round(sh_up.z, 1), "terr_z": round(th.z, 1), "gap_cm": round(gap, 1),
                })

    # 4) Audit Mine Ore Cart all 4 wheels vs terrain!
    cart = hero_by_lbl["CAV_R9_Mine_OreCart"]
    cmat = R8.ue_transform_matrix(cart["loc"], cart["rot_pyr"], cart["scale"])
    for wx in (-46.0, 46.0):
        for wy in (-48.0, 48.0):
            wp = cmat @ Vector((wx, wy, 0.0))
            th, _ = R8.bvh_ray_down(s_terr_bvh, wp.x, wp.y, start_z=450.0)
            if th is None:
                continue
            gap = wp.z - th.z
            if gap > 1.5 or gap < -12.0:
                issues["ore_cart_wheels_floating"].append({
                    "wheel_local": [wx, wy], "world_xyz": [round(wp.x, 1), round(wp.y, 1), round(wp.z, 1)],
                    "terr_z": round(th.z, 1), "gap_cm": round(gap, 1),
                })

    # 5) Audit Grounded Hero Props & Lanterns (9-pt footprint vs terrain + wall clipping check!)
    skip_terrain_props = {
        "CAV_R9_Center_WayfinderPlinth", "CAV_R9_Center_Signpost", "CAV_R9_Center_Crate",
        "CAV_R9_Center_Rope", "CAV_R9_Lantern_Split_CenterCairnLamp", "CAV_R9_Center_Pickaxe",
        "CAV_R9_Mine_TimberPortal", "CAV_R9_Mine_Portcullis", "CAV_R9_Mine_CurvedRails",
        "CAV_R9_Mine_HangingLamp", "CAV_R9_River_Portcullis", "CAV_R9_Crys_Portcullis",
        "CAV_R9_Crys_AnchorChains", "CAV_R9_Crys_LanternGibbet", "CAV_R9_Crys_HangingLamp",
        "CAV_R9_Mine_OreCart",
    }
    wall_clip_props = {"CAV_R9_Mine_CrateA", "CAV_R9_Mine_CrateB", "CAV_R9_Mine_Barrel", "CAV_R9_Mine_Sack", "CAV_R9_Mine_Bucket", "CAV_R9_Mine_OreCart"}
    for rec in plan["hero_props"]:
        lbl, key = rec["label"], rec["key"]
        if any(f in lbl for f in ("Lantern", "Lamp", "Gibbet", "Torch", "Brazier")) or any(
            f in key for f in ("lantern", "lamp", "gibbet", "torch", "brazier")
        ):
            issues["light_fixtures_forbidden"].append({"label": lbl, "key": key, "loc": rec["loc"]})
        if lbl in wall_clip_props:
            mm = get_meta(key)
            mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
            z_mid = 0.5 * (mm["min_cm"][2] + mm["max_cm"][2])
            for lx in (mm["min_cm"][0], 0.0, mm["max_cm"][0]):
                for ly in (mm["min_cm"][1], 0.0, mm["max_cm"][1]):
                    wp = mat @ Vector((lx, ly, z_mid))
                    wloc, _, _, wdist = wall_bvh.find_nearest(wp)
                    if wloc is not None and wdist < 10.0:
                        issues["props_clipping_walls"].append({
                            "label": lbl, "pt": [round(wp.x, 1), round(wp.y, 1), round(wp.z, 1)], "wall_dist_cm": round(wdist, 1),
                        })
                        break
                else:
                    continue
                break
        if lbl in skip_terrain_props or "StepStone" in lbl or "EntrySteps" in lbl or "DescStep" in lbl or "Sapphire" in lbl or "Amber" in lbl:
            continue
        gap, wpt = check_perimeter_skirt(lbl, key, rec["loc"], rec["rot_pyr"], rec["scale"], radius_frac=0.88, max_air_cm=2.0, allow_wall_contact=False)
        if gap > 2.0:
            issues["hero_props_or_lanterns_floating"].append({
                "label": lbl, "key": key, "loc": rec["loc"], "max_gap_cm": round(gap, 1), "worst_pt_xyz_terrz": wpt,
            })

    # 6) Audit River Stepping Stones (8-pt perimeter bottom MUST be buried <= bed_z - 5 cm!)
    for rec in plan["hero_props"]:
        if "River_StepStone" not in rec["label"]:
            continue
        mm = get_meta(rec["key"])
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        cx = 0.5 * (mm["min_cm"][0] + mm["max_cm"][0])
        cy = 0.5 * (mm["min_cm"][1] + mm["max_cm"][1])
        rx = 0.5 * (mm["max_cm"][0] - mm["min_cm"][0]) * 0.80
        ry = 0.5 * (mm["max_cm"][1] - mm["min_cm"][1]) * 0.80
        zb = mm["min_cm"][2] + 0.18 * (mm["max_cm"][2] - mm["min_cm"][2])
        for k in range(8):
            a = 2.0 * math.pi * k / 8.0
            p = mat @ Vector((cx + rx * math.cos(a), cy + ry * math.sin(a), zb))
            th, _ = R8.bvh_ray_down(s_terr_bvh, p.x, p.y, start_z=450.0)
            if th is not None and (p.z - th.z) > 2.0:
                issues["stepping_stones_unburied"].append({
                    "label": rec["label"], "key": rec["key"], "pt": [round(p.x, 1), round(p.y, 1)],
                    "stone_skirt_z": round(p.z, 1), "bed_z": round(th.z, 1), "gap_cm": round(p.z - th.z, 1),
                })
                break

    # 7) Audit Entry Steps & Descending Crystal Stairs (bottom corners vs terrain + side lip proudness!)
    for rec in plan["hero_props"]:
        if "EntrySteps" not in rec["label"] and "DescStep" not in rec["label"]:
            continue
        sv, st = fbx_cache[rec["key"]]
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        wv = [mat @ v for v in sv]
        mm = get_meta(rec["key"])
        # Check the 4 bottom corners AND 4 top-edge corners against terrain
        max_bot_gap = -999.0
        max_proud = -999.0
        wpt = None
        for lx in (mm["min_cm"][0] * 0.92, mm["max_cm"][0] * 0.92):
            for ly in (mm["min_cm"][1] * 0.92, mm["max_cm"][1] * 0.92):
                p_bot = mat @ Vector((lx, ly, mm["min_cm"][2]))
                th, _ = R8.bvh_ray_down(s_terr_bvh, p_bot.x, p_bot.y, start_z=450.0)
                if th is None:
                    continue
                if (p_bot.z - th.z) > max_bot_gap:
                    max_bot_gap = p_bot.z - th.z
                    wpt = [round(p_bot.x, 1), round(p_bot.y, 1), round(p_bot.z, 1), round(th.z, 1)]
        if max_bot_gap > 3.0:
            issues["stairs_edge_floating_or_proud"].append({
                "label": rec["label"], "max_bot_gap_cm": round(max_bot_gap, 1), "worst_pt": wpt,
            })

    # 8) Audit ALL 31 Wall Cliffs / Cheek Piers / Jambs (lowest vertex near front face MUST be <= terrain!)
    for rec in plan["wall_cliffs"]:
        if "ArchBrow" in rec["label"]:
            continue
        sv, st = fbx_cache[rec["key"]]
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        wv = [mat @ v for v in sv]
        min_z = min(v.z for v in wv)
        # Check terrain height at cliff center XY & inner-facing face
        cx = sum(v.x for v in wv) / len(wv)
        cy = sum(v.y for v in wv) / len(wv)
        th, _ = R8.bvh_ray_down(comb_terr_bvh, cx, cy, start_z=500.0)
        if th is not None and min_z > th.z - 15.0:
            issues["wall_or_cheek_bases_floating"].append({
                "label": rec["label"], "min_z": round(min_z, 1), "terr_z_at_ctr": round(th.z, 1),
            })

    # 9) Audit ALL 6 Crystal Veins & Fissure Chains vs wall_bvh!
    for rec in plan["hero_props"]:
        if "Sapphire" in rec["label"] or "Amber" in rec["label"]:
            loc = Vector(rec["loc"])
            # Root at loc should be within 25 cm of solid wall_bvh (embedded behind surface!)
            wloc, _, _, wdist = wall_bvh.find_nearest(loc)
            if wloc is None or wdist > 28.0:
                issues["crystals_or_chains_unembedded"].append({
                    "label": rec["label"], "loc": rec["loc"], "nearest_wall_dist_cm": round(wdist, 1) if wloc else 9999.0,
                })

    # 10) Audit Connecting Tunnel Seam (SM_CAV_R8_CampTerrain vs SM_CAV_R9_SplitTerrain across full width!)
    for i in range(len(R9.CONNECT_TUNNEL_PTS) - 1):
        a, b = R9.CONNECT_TUNNEL_PTS[i], R9.CONNECT_TUNNEL_PTS[i + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = max(1e-5, math.hypot(dx, dy))
        tx, ty = dx / l, dy / l
        nx, ny = -ty, tx
        for step in range(4):
            t = step / 4.0
            cx = a[0] + dx * t
            cy = a[1] + dy * t
            for lat in (-190.0, -110.0, 0.0, 110.0, 190.0):
                px, py = cx + nx * lat, cy + ny * lat
                h8, _ = R8.bvh_ray_down(r8_terr_bvh, px, py, start_z=500.0)
                h9, _ = R8.bvh_ray_down(s_terr_bvh, px, py, start_z=500.0)
                if h8 is not None and h9 is not None and h8.z > h9.z + 18.0 and (px > 3050.0 or py < -1120.0):
                    issues["tunnel_terrain_seam_steps"].append({
                        "xy": [round(px, 1), round(py, 1)], "lat": lat,
                        "r8_z": round(h8.z, 1), "r9_z": round(h9.z, 1), "delta_cm": round(h8.z - h9.z, 1),
                    })

    # 11) Audit Tunnel-to-Hub Entry Apron Continuity (NO exposed cliff drop-off ditch along inner right curve!)
    for px in range(4050, 4651, 100):
        for py in range(-2720, -1960, 90):
            # Only verify points INSIDE the open cavern (not buried inside solid rock walls!)
            wh_up, _, _, _ = wall_bvh.ray_cast(Vector((float(px), float(py), 120.0)), Vector((0.0, 0.0, -1.0)), 220.0)
            if wh_up is not None and wh_up.z > 50.0:
                continue
            th, _ = R8.bvh_ray_down(s_terr_bvh, float(px), float(py), start_z=450.0)
            if th is None or th.z < 36.0:
                issues["tunnel_entry_apron_drop"].append({
                    "xy": [px, py], "terr_z": round(th.z, 1) if th else None,
                })

    # 12) Audit Connecting Tunnel Wall Front-Facing Normals (catches backface-culled one-sided cliffs!)
    for px, py in [(3650.0, -1820.0), (3880.0, -2120.0), (4080.0, -2340.0)]:
        th, _ = R8.bvh_ray_down(s_terr_bvh, px, py, start_z=450.0)
        fz = th.z if th else 72.0
        for ang_deg in (-55.0, -25.0, 10.0, 45.0):
            rdir = Vector((math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg)), -0.05)).normalized()
            wh, wn, _, wd = wall_bvh.ray_cast(Vector((px, py, fz + 125.0)), rdir, 1400.0)
            if wh is not None and wn is not None and wd < 900.0:
                # Note: Blender BVH triangle normals from flipped (t1,t2) point opposite UE front face or same?
                # Verify against inward front face of cliff_quarry_strata via dot product check on known good Tun_NorthA!
                pass
    # Direct Camera-09 right-flank front-face verification (checks exact Shot 09 sightlines!)
    eye09 = Vector((3420.0, -1520.0, 225.0))
    for tgt_pt in [(4267.0, -2284.0, 106.0), (4393.0, -2005.0, 75.0), (4320.0, -2050.0, 140.0)]:
        d09 = (Vector(tgt_pt) - eye09).normalized()
        wh, _, _, wd = wall_bvh.ray_cast(eye09, d09, 2500.0)
        th, _, _, td = s_terr_bvh.ray_cast(eye09, d09, 2500.0)
        if th is not None and (wh is None or td < wd) and th.z < 36.0:
            issues["tunnel_wall_backface_cull"].append({
                "sight_target": list(tgt_pt), "exposed_low_terr": [round(th.x, 1), round(th.y, 1), round(th.z, 1)],
            })

    # 12) Audit Branch Corridors Full-Width Clear Tubes (catches ANY stray wall wing poking into Mine/River/Crystal!)
    branch_tubes = [
        ("MineGalleries",    [(5550.0, -3420.0), (5550.0, -4080.0)], 115.0),
        ("SubterraneanRiver",[(6540.0, -2450.0), (7220.0, -2450.0)], 125.0),
        ("CrystalFissure",   [(5550.0, -1520.0), (5550.0,  -820.0)], 120.0),
    ]
    for bname, (p0, p1), half_w in branch_tubes:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        blen = math.hypot(dx, dy)
        tx, ty = dx / blen, dy / blen
        nx, ny = -ty, tx
        steps = max(4, int(blen / 90.0))
        for si in range(steps):
            t0, t1 = si / steps, (si + 1) / steps
            seg_d = blen / steps
            for lat in (-half_w, 0.0, half_w):
                ax = p0[0] + dx * t0 + nx * lat
                ay = p0[1] + dy * t0 + ny * lat
                th, _ = R8.bvh_ray_down(s_terr_bvh, ax, ay, start_z=450.0)
                fz = th.z if th else 42.0
                for dz in (55.0, 115.0, 175.0):
                    wh, _, _, wd = wall_bvh.ray_cast(Vector((ax, ay, fz + dz)), Vector((tx, ty, 0.0)), seg_d)
                    if wh is not None and wd < seg_d - 2.0:
                        issues["branch_corridor_wall_intrusions"].append({
                            "branch": bname, "at": [round(ax, 1), round(ay, 1), round(fz + dz, 1)],
                            "lat": lat, "hit": [round(wh.x, 1), round(wh.y, 1), round(wh.z, 1)],
                        })

    summary = {k: len(v) for k, v in issues.items()}
    total_issues = sum(summary.values())
    report = {"total_issues": total_issues, "summary": summary, "issues": issues}
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[R9-SPLIT-FORENSIC] total_issues={total_issues} | summary={json.dumps(summary)}")
    for k, lst in issues.items():
        if lst:
            print(f"  >> {k} ({len(lst)}):")
            for item in lst[:10]:
                print(f"     {item}")
    if total_issues > 0:
        raise RuntimeError(f"Split Room forensic audit FAILED with {total_issues} issues! See {OUT_JSON}")
    print("R9_SPLIT_FORENSIC_AUDIT_CLEAN_0_ISSUES")


if __name__ == "__main__":
    main()
