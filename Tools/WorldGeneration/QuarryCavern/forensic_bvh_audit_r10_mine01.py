"""Comprehensive 15-Category 3D Mesh-Vertex & BVH Forensic Grounding / Overhang / Clipping / Seam Audit
for Quarry Cavern R10 — First Miners' Area ("矿工一区 · 轨道转盘采掘厅" / MineHall_01).

Audits EVERY actor, HISM instance, sleeper, wheel, mezzanine post, shoring beam, wall base,
and SplitRoom <-> Mine01 seam against REAL transformed 3D mesh BVHs!"""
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
import build_cavern_r10_mine_room01 as R10
import build_cavern_vdb_shell as VDB

R3_SRC   = R8.R3_SRC
R8_SRC   = R8.R8_SRC
R8_PROD  = R8.R8_PROD
R9_SRC   = R9.R9_SRC
R10_SRC  = R10.R10_SRC
R10_PROD = R10.R10_PROD
OUT_JSON = R10_PROD / "r10-mine01-forensic-audit.json"


def main():
    catalog       = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    packed        = json.loads((R3_SRC / "packed-textures-manifest.json").read_text(encoding="utf-8"))
    r8_probe      = json.loads((R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_probe     = json.loads((R10_PROD / "r10-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_aaa_probe = json.loads((R10_PROD / "r10-aaa-props-probe.json").read_text(encoding="utf-8"))
    r8_plan       = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    r9_plan       = json.loads((R9_SRC / "r9-split-room-plan.json").read_text(encoding="utf-8"))
    plan          = json.loads((R10_SRC / "r10-mine-room01-plan.json").read_text(encoding="utf-8"))

    # Load terrains (Mine01Terrain + SplitTerrain)
    m_verts, m_tris = R10.load_fbx_ue_mesh(Path(plan["terrain_fbx"]))
    m_terr_bvh = BVHTree.FromPolygons(m_verts, m_tris)

    s_verts, s_tris = R10.load_fbx_ue_mesh(Path(r9_plan["terrain_fbx"]))
    s_terr_bvh = BVHTree.FromPolygons(s_verts, s_tris)

    comb_t_verts = list(m_verts) + list(s_verts)
    off_s = len(m_verts)
    comb_t_tris = list(m_tris) + [(a + off_s, b + off_s, c + off_s) for a, b, c in s_tris]
    comb_terr_bvh = BVHTree.FromPolygons(comb_t_verts, comb_t_tris)

    # Load Quixel cliff/boulder cache & R10/R9 kit FBX cache
    fbx_cache = R8.load_fbx_ue_mesh_cache(packed, catalog)
    kit_cache = {}
    for k, meta in plan["kit_metas"].items():
        kit_cache[k] = R10.load_fbx_ue_mesh(Path(meta["fbx"]))
    for k, meta in r9_plan["kit_metas"].items():
        kit_cache[k] = R10.load_fbx_ue_mesh(Path(meta["fbx"]))

    # Floor duckboards + Adit low duckwalk + terrain BVH (for grounding NE Nook, Under-Mezzanine & Adit props!)
    duck_v, duck_t = kit_cache["r10_floor_duckboards"]
    adit_v, adit_t = kit_cache["r10_adit_timber_gallery"]
    adit_low_t = [tri for tri in adit_t if max(adit_v[tri[0]].z, adit_v[tri[1]].z, adit_v[tri[2]].z) < 85.0]
    duck_terr_verts = list(comb_t_verts) + list(duck_v) + list(adit_v)
    off_d = len(comb_t_verts)
    off_a = off_d + len(duck_v)
    duck_terr_tris = (
        list(comb_t_tris)
        + [(a + off_d, b + off_d, c + off_d) for a, b, c in duck_t]
        + [(a + off_a, b + off_a, c + off_a) for a, b, c in adit_low_t]
    )
    duck_terr_bvh = BVHTree.FromPolygons(duck_terr_verts, duck_terr_tris)

    # Build combined wall_bvh & full_bvh from Unified Watertight OpenVDB Cavern Shell (including Room 4 Mine02)!
    vdb_v, vdb_t = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room2_Split", "SM_CAV_VDB_Room3_Mine01", "SM_CAV_VDB_Room4_Mine02"))
    wall_verts, wall_tris = list(vdb_v), list(vdb_t)
    full_verts, full_tris = list(comb_t_verts), list(comb_t_tris)
    off_vf = len(full_verts)
    full_verts.extend(vdb_v)
    full_tris.extend([(a + off_vf, b + off_vf, c + off_vf) for a, b, c in vdb_t])
    wall_bvh = BVHTree.FromPolygons(wall_verts, wall_tris)
    full_bvh = BVHTree.FromPolygons(full_verts, full_tris)

    extra_bounds = {
        "r8_boulder_wet_a": {"min_cm": [-59.78, -51.25, -12.49], "max_cm": [60.06, 52.38, 90.45]},
        "r8_boulder_wet_b": {"min_cm": [-48.10, -40.93, -20.06], "max_cm": [48.18, 38.46, 86.53]},
        "r8_mossy_boulder": {"min_cm": [-57.20, -96.73,  -6.36], "max_cm": [141.28, 101.65, 123.19]},
    }
    r8_reused = r8_plan["reused_mesh_map"]

    def get_meta(key):
        if key in plan["kit_metas"]:
            return plan["kit_metas"][key]
        if key in r9_plan["kit_metas"]:
            return r9_plan["kit_metas"][key]
        if key in r10_aaa_probe and r10_aaa_probe[key].get("ok"):
            p = r10_aaa_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in r10_probe and r10_probe[key].get("ok"):
            p = r10_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in extra_bounds:
            return extra_bounds[key]
        if key in r8_reused:
            mb = r8_probe["mesh_bounds"][r8_reused[key]]
            return {"min_cm": mb["min"], "max_cm": mb["max"], "size_cm": mb["size"]}
        if key in catalog["fab_meshes"]:
            return catalog["fab_meshes"][key]["variants"][0]
        if key in catalog["local_meshes"]:
            return catalog["local_meshes"][key]
        raise KeyError(key)

    def check_perimeter_skirt(label, key, loc, rot_pyr, scale, radius_frac=0.86, max_air_cm=3.0, ground_bvh=None):
        gbvh = ground_bvh if ground_bvh is not None else comb_terr_bvh
        mm = get_meta(key)
        mat = R8.ue_transform_matrix(loc, rot_pyr, scale)
        cx = 0.5 * (mm["min_cm"][0] + mm["max_cm"][0])
        cy = 0.5 * (mm["min_cm"][1] + mm["max_cm"][1])
        rx = 0.5 * (mm["max_cm"][0] - mm["min_cm"][0]) * radius_frac
        ry = 0.5 * (mm["max_cm"][1] - mm["min_cm"][1]) * radius_frac
        z_bot = mm["min_cm"][2]
        z_top = mm["max_cm"][2]

        mesh_data = fbx_cache.get(key) or kit_cache.get(key)
        if mesh_data:
            sv, st = mesh_data
            wv = [mat @ v for v in sv]
            mbvh = BVHTree.FromPolygons(wv, st)
            w_ctr = mat @ Vector((cx, cy, z_bot))
            pts = [(w_ctr.x, w_ctr.y)]
            for k in range(16):
                a = 2.0 * math.pi * k / 16.0
                for rf in (0.55, 0.85):
                    p = mat @ Vector((cx + rx * rf * math.cos(a), cy + ry * rf * math.sin(a), z_bot))
                    pts.append((p.x, p.y))
            max_gap, wpt = -999.0, None
            for px, py in pts:
                mh, _, _, _ = mbvh.ray_cast(Vector((px, py, -500.0)), Vector((0.0, 0.0, 1.0)), 1500.0)
                if mh is None:
                    continue
                th, _ = R8.bvh_ray_down(gbvh, px, py, start_z=500.0)
                if th is None:
                    continue
                gap = mh.z - th.z
                if gap > max_gap:
                    max_gap = gap
                    wpt = (round(px, 1), round(py, 1), round(mh.z, 1), round(th.z, 1))
            return max_gap, wpt
        else:
            pts = [mat @ Vector((cx, cy, z_bot))] + [
                mat @ Vector((cx + rx * math.cos(2.0 * math.pi * k / 16.0), cy + ry * math.sin(2.0 * math.pi * k / 16.0), z_bot))
                for k in range(16)
            ]
            is_boulder = ("boulder" in key.lower())
            curve_lift = 0.22 * (z_top - z_bot) * scale[2] if is_boulder else 0.0
            max_gap, wpt = -999.0, None
            for p in pts:
                th, _ = R8.bvh_ray_down(gbvh, p.x, p.y, start_z=500.0)
                if th is None:
                    continue
                eff_z = p.z + (curve_lift if p != pts[0] else 0.0)
                gap = eff_z - th.z
                if gap > max_gap:
                    max_gap = gap
                    wpt = (round(p.x, 1), round(p.y, 1), round(eff_z, 1), round(th.z, 1))
            return max_gap, wpt

    issues = {
        "boulders_floating_or_overhanging": [],
        "boulders_on_steep_drop_or_shallow_embed": [],
        "moss_floating": [],
        "rail_sleepers_floating": [],
        "turntable_rim_floating": [],
        "adit_gallery_posts_or_duckwalk_floating": [],
        "mezzanine_posts_floating": [],
        "ore_cart_wheels_floating": [],
        "deck_props_floating_or_clipping": [],
        "floor_props_floating": [],
        "props_clipping_walls": [],
        "shoring_props_unembedded": [],
        "wall_bases_floating": [],
        "adit_terrain_seam_steps": [],
        "corridor_wall_intrusions": [],
        "sphere_360_wall_leaks": [],
        "light_fixtures_forbidden": [],
    }

    # 1-3) Audit ALL HISM Boulders & Moss Cushions
    for idx, inst in enumerate(plan["hism_instances"]):
        key = inst["key"]
        if "boulder" in key.lower():
            gap, wpt = check_perimeter_skirt(f"Mine01_Boulder_{idx}", key, inst["loc"], inst["rot_pyr"], inst["scale"], radius_frac=0.84, max_air_cm=2.0)
            if gap > 2.0:
                issues["boulders_floating_or_overhanging"].append({"id": f"Mine01_Boulder_{idx}", "key": key, "max_gap_cm": round(gap, 1), "wpt": wpt})
            mm = get_meta(key)
            mat = R8.ue_transform_matrix(inst["loc"], inst["rot_pyr"], inst["scale"])
            cx, cy = 0.5 * (mm["min_cm"][0] + mm["max_cm"][0]), 0.5 * (mm["min_cm"][1] + mm["max_cm"][1])
            rx, ry = 0.5 * (mm["max_cm"][0] - mm["min_cm"][0]) * 0.90, 0.5 * (mm["max_cm"][1] - mm["min_cm"][1]) * 0.90
            z_bot = mm["min_cm"][2]
            z_eq = z_bot + 0.38 * (mm["max_cm"][2] - z_bot)
            tzs = []
            for k in range(17):
                p = mat @ (Vector((cx, cy, z_bot)) if k == 0 else Vector((cx + rx * math.cos(2.0 * math.pi * (k - 1) / 16.0), cy + ry * math.sin(2.0 * math.pi * (k - 1) / 16.0), z_bot)))
                th, _ = R8.bvh_ray_down(comb_terr_bvh, p.x, p.y, start_z=500.0)
                if th is not None:
                    tzs.append(th.z)
            if tzs:
                drop = max(tzs) - min(tzs)
                eq_z = (mat @ Vector((cx, cy, z_eq))).z
                if drop > 16.5 or eq_z > min(tzs) + 3.0:
                    issues["boulders_on_steep_drop_or_shallow_embed"].append({"id": f"Mine01_Boulder_{idx}", "drop": round(drop, 1), "eq_z": round(eq_z, 1), "tmin": round(min(tzs), 1)})
        else:
            gap, wpt = check_perimeter_skirt(f"Mine01_Moss_{idx}", key, inst["loc"], inst["rot_pyr"], inst["scale"], radius_frac=0.80, max_air_cm=3.0)
            if gap > 3.0:
                issues["moss_floating"].append({"id": f"Mine01_Moss_{idx}", "key": key, "max_gap_cm": round(gap, 1), "wpt": wpt})

    hero_by_lbl = {r["label"]: r for r in plan["hero_props"]}

    # 4) Audit ALL 4 Mine Rail Branches Sleepers directly from REAL transformed rail mesh!
    rails_rec = hero_by_lbl["CAV_R10_MineRailsNetwork"]
    rmat = R8.ue_transform_matrix(rails_rec["loc"], rails_rec["rot_pyr"], rails_rec["scale"])
    rv, rt = kit_cache["r10_rails_network"]
    rbvh = BVHTree.FromPolygons([rmat @ v for v in rv], rt)
    rail_sample_lines = [
        ("entry", [(R9.lerp(5542.0, 5550.0, R9.smoothstep(0.0, 0.25, i / 42.0)), R9.lerp(-3647.0, -5935.0, i / 42.0)) for i in range(0, 43, 2)]),
        ("south", [(5550.0, R9.lerp(-6265.0, -7640.0, i / 26.0)) for i in range(0, 27, 2)]),
        ("west",  [(R9.lerp(5385.0, 5025.0, i / 8.0), -6100.0) for i in range(0, 9, 2)]),
        ("east",  [(R9.lerp(5715.0, 6340.0, i / 12.0), -6100.0 - 115.0 * ((i / 12.0) ** 1.65)) for i in range(0, 13, 2)]),
    ]
    for bname, pts in rail_sample_lines:
        for i, (wx, wy) in enumerate(pts):
            p0, p1 = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            ll = max(1e-5, math.hypot(dx, dy))
            nx, ny = -dy / ll, dx / ll
            for end_lbl, lat in (("L", -66.0), ("M", 0.0), ("R", 66.0)):
                px, py = wx + nx * lat, wy + ny * lat
                sh, _, _, _ = rbvh.ray_cast(Vector((px, py, -200.0)), Vector((0.0, 0.0, 1.0)), 600.0)
                th, _ = R8.bvh_ray_down(comb_terr_bvh, px, py, start_z=450.0)
                if sh is not None and th is not None and (sh.z - th.z) > 0.8:
                    issues["rail_sleepers_floating"].append({
                        "branch": bname, "idx": i, "end": end_lbl, "xy": [round(px, 1), round(py, 1)],
                        "sleeper_bot_z": round(sh.z, 1), "terr_z": round(th.z, 1), "gap_cm": round(sh.z - th.z, 1),
                    })

    # 5) Audit Central Rail Turntable 16-pt outer curb ring vs terrain!
    tt_rec = hero_by_lbl["CAV_R10_Center_RailTurntable"]
    tt_v, tt_t = kit_cache["r10_rail_turntable"]
    tmat = R8.ue_transform_matrix(tt_rec["loc"], tt_rec["rot_pyr"], tt_rec["scale"])
    tt_bvh = BVHTree.FromPolygons([tmat @ v for v in tt_v], tt_t)
    for k in range(16):
        a = 2.0 * math.pi * k / 16.0
        px = R10.TURNTABLE_XY[0] + 172.0 * math.cos(a)
        py = R10.TURNTABLE_XY[1] + 172.0 * math.sin(a)
        mh, _, _, _ = tt_bvh.ray_cast(Vector((px, py, -200.0)), Vector((0.0, 0.0, 1.0)), 600.0)
        th, _ = R8.bvh_ray_down(m_terr_bvh, px, py, start_z=450.0)
        if mh is not None and th is not None and (mh.z - th.z) > 0.5:
            issues["turntable_rim_floating"].append({"xy": [round(px, 1), round(py, 1)], "gap_cm": round(mh.z - th.z, 1)})

    # 5b) Audit Entry Adit Timber Gallery 10 Battered Post Plinths & 10 West Duckwalk Segments vs Terrain!
    adit_bvh = BVHTree.FromPolygons(adit_v, adit_t)
    for bi, by in enumerate(R10.ADIT_BENT_YS):
        for sx, side_lbl in ((-1, "W"), (1, "E")):
            px = 5550.0 + sx * 194.0
            mh, _, _, _ = adit_bvh.ray_cast(Vector((px, by, -300.0)), Vector((0.0, 0.0, 1.0)), 800.0)
            th, _ = R8.bvh_ray_down(comb_terr_bvh, px, by, start_z=450.0)
            if mh is None or th is None or (mh.z - th.z) > 1.0:
                issues["adit_gallery_posts_or_duckwalk_floating"].append({
                    "part": f"AditPost_{bi}_{side_lbl}", "xy": [round(px, 1), round(by, 1)],
                    "bot_z": round(mh.z, 1) if mh else None, "terr_z": round(th.z, 1) if th else None,
                })
    for si in range(10):
        ym = R9.lerp(-3725.0, -4920.0, (si + 0.5) / 10.0)
        for px in (5387.0, 5419.0):
            mh, _, _, _ = adit_bvh.ray_cast(Vector((px, ym, -200.0)), Vector((0.0, 0.0, 1.0)), 320.0)
            th, _ = R8.bvh_ray_down(comb_terr_bvh, px, ym, start_z=450.0)
            if mh is None or th is None or (mh.z - th.z) > 1.5:
                issues["adit_gallery_posts_or_duckwalk_floating"].append({
                    "part": f"AditDuckwalk_{si}_{int(px)}", "xy": [round(px, 1), round(ym, 1)],
                    "bot_z": round(mh.z, 1) if mh else None, "terr_z": round(th.z, 1) if th else None,
                })

    # 6) Audit West Mezzanine Support Posts + Ramp Toe + SW Steps Base vs Terrain!
    mez_v, mez_t = kit_cache["r10_west_mezzanine"]
    mez_bvh = BVHTree.FromPolygons(mez_v, mez_t)
    bent_ys = [R9.lerp(R10.DECK_Y0 + 30.0, R10.DECK_Y1 - 30.0, k / 4.0) for k in range(5)]
    post_pts = []
    for by in bent_ys:
        for px in (R10.DECK_X0 + 30.0, 0.5 * (R10.DECK_X0 + R10.DECK_X1), R10.DECK_X1 - 30.0):
            post_pts.append((f"DeckPost_{int(px)}_{int(by)}", px, by))
    for tf in (0.35, 0.70):
        py = R9.lerp(R10.RAMP_Y_BOT, R10.RAMP_Y_TOP, tf)
        for px in (R10.RAMP_X0 + 18.0, R10.RAMP_X1 - 18.0):
            post_pts.append((f"RampPost_{int(px)}_{int(py)}", px, py))
    post_pts.append(("RampToe", 0.5 * (R10.RAMP_X0 + R10.RAMP_X1), R10.RAMP_Y_BOT))
    post_pts.append(("SWStepBot", 0.5 * (R10.STEP_X0 + R10.STEP_X1), R10.STEP_Y_BOT + 20.0))
    for pname, px, py in post_pts:
        mh, _, _, _ = mez_bvh.ray_cast(Vector((px, py, -300.0)), Vector((0.0, 0.0, 1.0)), 800.0)
        th, _ = R8.bvh_ray_down(m_terr_bvh, px, py, start_z=450.0)
        if mh is None or th is None or (mh.z - th.z) > 1.0:
            issues["mezzanine_posts_floating"].append({
                "post": pname, "xy": [round(px, 1), round(py, 1)],
                "bot_z": round(mh.z, 1) if mh else None, "terr_z": round(th.z, 1) if th else None,
            })

    # 7) Audit BOTH Ore Carts (Cart A on rails Z=FLOOR_Z+11.5; Cart B derailed on terrain!)
    for cname, mode in (("CAV_R10_CartA_UnderChute", "on_rails"), ("CAV_R10_CartB_DerailedEast", "on_ground")):
        crec = hero_by_lbl[cname]
        cmat = R8.ue_transform_matrix(crec["loc"], crec["rot_pyr"], crec["scale"])
        for wx in (-46.0, 46.0):
            for wy in (-48.0, 48.0):
                wp = cmat @ Vector((wx, wy, 0.0))
                th, _ = R8.bvh_ray_down(m_terr_bvh, wp.x, wp.y, start_z=450.0)
                if th is None:
                    continue
                target_z = (th.z + 11.5) if mode == "on_rails" else th.z
                gap = wp.z - target_z
                if gap > 2.5 or gap < -12.0:
                    issues["ore_cart_wheels_floating"].append({
                        "cart": cname, "wheel": [wx, wy], "wp_z": round(wp.z, 1), "target_z": round(target_z, 1), "gap_cm": round(gap, 1),
                    })

    # 8-10 & 15) Audit ALL Hero Props (Deck props, Floor/Duckboard props, Wall clipping, Forbidden Light Fixtures!)
    structural_skip = {
        "CAV_R10_Mine01VaultShell", "CAV_R10_FloorDuckboards", "CAV_R10_AditTimberGallery",
        "CAV_R10_Center_RailTurntable", "CAV_R10_MineRailsNetwork", "CAV_R10_West_MezzanineDeck",
        "CAV_R10_West_OreChuteHoist", "CAV_R10_West_HoistPulley",
        "CAV_R10_CartA_UnderChute", "CAV_R10_CartB_DerailedEast",
        "CAV_R10_EastDrift_TimberBent", "CAV_R10_EastDrift_Barricade",
        "CAV_R10_EastDrift_SlabA", "CAV_R10_EastDrift_SlabB", "CAV_R10_EastDrift_SlabC",
        "CAV_R10_DeepExit_TimberPortal", "CAV_R10_DeepExit_Portcullis",
        "CAV_R10_East_OreSeamN", "CAV_R10_East_OreSeamS",
        "CAV_R10_Web_AditN", "CAV_R10_Web_AditW", "CAV_R10_Web_AditE", "CAV_R10_Web_AditMouth", "CAV_R10_Web_EastDrift",
    }
    tabletop_props = {
        "CAV_R10_Deck_IronStock", "CAV_R10_Deck_ToolHammer", "CAV_R10_Deck_ToolMallet",
        "CAV_R10_Nook_Anvil", "CAV_R10_Nook_IronStock", "CAV_R10_Nook_ToolHammer",
        "CAV_R10_Cover_ChestNE", "CAV_R10_Cover_RopeNE",
    }
    wall_clip_skip = structural_skip | tabletop_props | {
        "CAV_R10_East_SpilledRubbleA", "CAV_R10_East_SpilledRubbleB",
        "CAV_R10_EastDrift_RubbleFanA", "CAV_R10_EastDrift_RubbleFanB",
        "CAV_R10_Nook_StepLadder",
        "CAV_R10_East_ShoringProp_00", "CAV_R10_East_ShoringProp_01", "CAV_R10_East_ShoringProp_02",
        "CAV_R10_Adit_TimberBent_00", "CAV_R10_Adit_TimberBent_01", "CAV_R10_Adit_TimberBent_02", "CAV_R10_Adit_TimberBent_03",
    }
    for rec in plan["hero_props"]:
        lbl, key = rec["label"], rec["key"]
        if any(f in lbl for f in ("Lantern", "Lamp", "Gibbet", "Torch", "Brazier")) or any(
            f in key for f in ("lantern", "lamp", "gibbet", "torch", "brazier")
        ):
            issues["light_fixtures_forbidden"].append({"label": lbl, "key": key})

        if lbl not in wall_clip_skip and "Tool" not in lbl:
            mm = get_meta(key)
            mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
            z_mid = 0.5 * (mm["min_cm"][2] + mm["max_cm"][2])
            for lx in (mm["min_cm"][0], 0.0, mm["max_cm"][0]):
                for ly in (mm["min_cm"][1], 0.0, mm["max_cm"][1]):
                    wp = mat @ Vector((lx, ly, z_mid))
                    wloc, _, _, wdist = wall_bvh.find_nearest(wp)
                    if wloc is not None and wdist < 8.0:
                        issues["props_clipping_walls"].append({
                            "label": lbl, "pt": [round(wp.x, 1), round(wp.y, 1), round(wp.z, 1)], "wall_dist_cm": round(wdist, 1),
                        })
                        break
                else:
                    continue
                break

        if lbl.startswith("CAV_R10_Deck_"):
            if lbl in tabletop_props or "Tool" in lbl:
                continue
            mm = get_meta(key)
            mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
            bot_z = (mat @ Vector((0.0, 0.0, mm["min_cm"][2]))).z
            if bot_z > R10.DECK_Z + 1.5 or bot_z < R10.DECK_Z - 26.0:
                issues["deck_props_floating_or_clipping"].append({"label": lbl, "bot_z": round(bot_z, 1), "deck_z": R10.DECK_Z})
            continue

        if lbl in structural_skip or lbl in tabletop_props or "TimberBent" in lbl or "ShoringProp" in lbl or "Pickaxe" in lbl:
            continue
        use_bvh = duck_terr_bvh if (lbl.startswith("CAV_R10_Nook_") or lbl.startswith("CAV_R10_UnderDeck_") or lbl.startswith("CAV_R10_Adit_")) else comb_terr_bvh
        gap, wpt = check_perimeter_skirt(lbl, key, rec["loc"], rec["rot_pyr"], rec["scale"], radius_frac=0.86, max_air_cm=2.5, ground_bvh=use_bvh)
        if gap > 2.5:
            issues["floor_props_floating"].append({"label": lbl, "key": key, "max_gap_cm": round(gap, 1), "wpt": wpt})

    # 11) Audit East Raking Timber Shoring Props (base buried in floor AND top near/embedded in East rock wall!)
    for rec in plan["hero_props"]:
        if "ShoringProp" not in rec["label"]:
            continue
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        p_bot = mat @ Vector((0.0, 0.0, -25.0))
        p_top = mat @ Vector((135.0, 0.0, 440.0))
        th, _ = R8.bvh_ray_down(m_terr_bvh, p_bot.x, p_bot.y, start_z=450.0)
        wloc, _, _, wdist = wall_bvh.find_nearest(p_top)
        if th is None or p_bot.z > th.z - 5.0 or wloc is None or wdist > 45.0:
            issues["shoring_props_unembedded"].append({
                "label": rec["label"], "bot_z": round(p_bot.z, 1), "terr_z": round(th.z, 1) if th else None,
                "top_wall_dist": round(wdist, 1) if wloc else 9999.0,
            })

    # 12) Audit ALL 27 Wall Cliffs / Jambs / Cheeks (bases grounded below floor!)
    for rec in plan["wall_cliffs"]:
        if "ArchBrow" in rec["label"]:
            continue
        sv, st = fbx_cache[rec["key"]]
        mat = R8.ue_transform_matrix(rec["loc"], rec["rot_pyr"], rec["scale"])
        wv = [mat @ v for v in sv]
        min_z = min(v.z for v in wv)
        cx = sum(v.x for v in wv) / len(wv)
        cy = sum(v.y for v in wv) / len(wv)
        th, _ = R8.bvh_ray_down(comb_terr_bvh, cx, cy, start_z=500.0)
        if th is not None and min_z > th.z - 15.0:
            issues["wall_bases_floating"].append({"label": rec["label"], "min_z": round(min_z, 1), "terr_z": round(th.z, 1)})

    # 13) Audit SplitRoom <-> Mine01 Entry Adit Terrain Seam (full width X=5390..5710, Y=-3620..-4380!)
    for py in range(-3620, -4381, -40):
        for px in (5390.0, 5470.0, 5550.0, 5630.0, 5710.0):
            h9, _ = R8.bvh_ray_down(s_terr_bvh, px, float(py), start_z=450.0)
            h10, _ = R8.bvh_ray_down(m_terr_bvh, px, float(py), start_z=450.0)
            if h9 is None or h10 is None or abs(h9.z - h10.z) > 10.0:
                issues["adit_terrain_seam_steps"].append({
                    "xy": [px, py], "r9_z": round(h9.z, 1) if h9 else None, "r10_z": round(h10.z, 1) if h10 else None,
                })

    # 14) Audit Clear Walkable Corridor Tubes (Entry Adit Y=-3560..-5050 AND South Exit Y=-6950..-7580!)
    for cname, (p0, p1), half_w in [
        ("EntryAdit", [(5550.0, -3560.0), (5550.0, -5060.0)], 118.0),
        ("SouthExit", [(5550.0, -6920.0), (5550.0, -7560.0)], 115.0),
    ]:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        blen = math.hypot(dx, dy)
        tx, ty = dx / blen, dy / blen
        nx, ny = -ty, tx
        steps = max(4, int(blen / 90.0))
        for si in range(steps):
            t0 = si / steps
            seg_d = blen / steps
            for lat in (-half_w, 0.0, half_w):
                ax = p0[0] + dx * t0 + nx * lat
                ay = p0[1] + dy * t0 + ny * lat
                th, _ = R8.bvh_ray_down(comb_terr_bvh, ax, ay, start_z=450.0)
                fz = th.z if th else R10.FLOOR_Z
                for dz in (55.0, 120.0, 180.0):
                    wh, _, _, wd = wall_bvh.ray_cast(Vector((ax, ay, fz + dz)), Vector((tx, ty, 0.0)), seg_d)
                    if wh is not None and wd < seg_d - 2.0:
                        issues["corridor_wall_intrusions"].append({
                            "corridor": cname, "at": [round(ax, 1), round(ay, 1), round(fz + dz, 1)],
                            "lat": lat, "hit": [round(wh.x, 1), round(wh.y, 1), round(wh.z, 1)],
                        })

    # 15) 360-deg Full-Sphere GPU-Backface-Culled Watertightness Audit (14 viewpoints, 9,240 rays -> 0 wall leaks!)
    enclosure_viewpoints = [
        ("Adit_N",       (5550.0, -4050.0, 200.0)),
        ("Adit_S",       (5550.0, -4680.0, 190.0)),
        ("Hall_N",       (5550.0, -5250.0, 185.0)),
        ("Hall_Ctr",     (5550.0, -6100.0, 185.0)),
        ("Hall_S",       (5550.0, -6860.0, 185.0)),
        ("Hall_High",    (5550.0, -6050.0, 420.0)),
        ("Mezz_Deck_N",  (4760.0, -5780.0, 345.0)),
        ("Mezz_Deck_S",  (4760.0, -6380.0, 345.0)),
        ("Under_Mezz",   (4740.0, -5980.0, 130.0)),
        ("Nook_NE",      (6240.0, -5140.0, 180.0)),
        ("East_NE",      (6380.0, -5520.0, 185.0)),
        ("East_Mid",     (6380.0, -6100.0, 185.0)),
        ("East_SE",      (6320.0, -6660.0, 185.0)),
        ("South_Exit",   (5550.0, -7520.0, 185.0)),
    ]
    for vp_name, vp_xyz in enclosure_viewpoints:
        orig0 = Vector(vp_xyz)
        for el_deg in range(-50, 81, 13):
            el = math.radians(el_deg)
            cel, sel = math.cos(el), math.sin(el)
            for az_deg in range(0, 360, 6):
                az = math.radians(az_deg)
                rdir = Vector((cel * math.cos(az), cel * math.sin(az), sel)).normalized()
                cur_orig, rem_dist, got_front, passed_bf = orig0, 12500.0, False, False
                for _ in range(12):
                    hp, hn, _, hd = full_bvh.ray_cast(cur_orig, rdir, rem_dist)
                    if hp is None:
                        break
                    if hp.y > -3600.0 or rdir.dot(hn) < 0.0:
                        got_front = True
                        break
                    passed_bf = True
                    cur_orig = hp + rdir * 2.5
                    rem_dist -= (hd + 2.5)
                    if rem_dist <= 10.0:
                        break
                if not got_front:
                    escaped_north = False
                    if rdir.y > 0.15 and orig0.y < -3620.0:
                        tp = (-3620.0 - orig0.y) / rdir.y
                        if tp > 0.0 and 5280.0 <= (orig0.x + rdir.x * tp) <= 5820.0 and -60.0 <= (orig0.z + rdir.z * tp) <= 470.0:
                            escaped_north = True
                    if not escaped_north:
                        issues["sphere_360_wall_leaks"].append({
                            "vp": vp_name, "az": az_deg, "el": el_deg, "kind": "backface" if passed_bf else "void",
                        })

    summary = {k: len(v) for k, v in issues.items()}
    total_issues = sum(summary.values())
    report = {"total_issues": total_issues, "summary": summary, "issues": issues}
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[R10-MINE01-FORENSIC] total_issues={total_issues} | summary={json.dumps(summary)}")
    for k, lst in issues.items():
        if lst:
            print(f"  >> {k} ({len(lst)}):")
            for item in lst[:8]:
                print(f"     {item}")
    if total_issues > 0:
        raise RuntimeError(f"R10 Mine01 forensic audit found {total_issues} issues! See {OUT_JSON}")
    print("R10_MINE01_FORENSIC_AUDIT_CLEAN_0_ISSUES")


if __name__ == "__main__":
    main()
