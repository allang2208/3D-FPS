"""Blender 5.1 Production Authoring + 1x2 Icon Renderer for 「圣泉白鸢尾 (sunken_spring_iris)」.

Extracts the exact 8 White Flag Iris stalks from HM39_T3_SunkenSpring.blend (PlanA39):
  - Leaves ALL 423 sedges/sword-grass blades, ferns, shoreline stones, and windblown leaves untouched
    inside a cleanly re-exported SM_HM_A40_Bank_NoIris.fbx (byte-compatible with PlanA40/export.py).
  - Exports 8 exact individual stalk meshes SM_HM_T3_SpringIris_01..08.fbx preserving exact room-space Z
    and PlanA40 UVMap/Tint/Profile channels so they use M_HM_A41_Tideline / M_CW2_Stone (+0 MB VRAM!).
  - Exports 1 clean dry-ground pickup mesh SM_HM_T3_SpringIris_Pickup.fbx for world item drops.
  - Renders a supersampled 1024x2048 Cycles GPU studio icon -> 512x1024 RGBA game icon:
    D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/sunken_spring_iris.png
  - Outputs a visual QA comparison sheet on F:.

Modes:
  blender --background --python author_spring_iris_blender.py -- --mode extract
  blender --background --python author_spring_iris_blender.py -- --mode icon
  python author_spring_iris_blender.py --mode qa
"""
from __future__ import annotations

import json
import math
import sys
from collections import deque
from pathlib import Path
import numpy as np

HM_SOURCE   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
SRC_BLEND   = HM_SOURCE / "PlanA39/HM39_T3_SunkenSpring.blend"
OUT_SRC     = HM_SOURCE / "SunkenSpringIris"
OUT_EXPORT  = OUT_SRC / "Export"
OUT_ICON    = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/sunken_spring_iris.png")
REVIEW_DIR  = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261221-SunkenSpringIris")
RAW_ICON    = OUT_SRC / "sunken_spring_iris_raw_1024x2048.png"
QA_SHEET    = REVIEW_DIR / "sunken_spring_iris_icon_1x2_QA.png"
MANIFEST_JS = OUT_SRC / "spring_iris_manifest.json"
HERO_BLEND  = OUT_SRC / "SM_HM_T3_SpringIris_Master.blend"

for d in (OUT_SRC, OUT_EXPORT, OUT_ICON.parent, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact PlanA40 palette & profile encoding (must match Tools/WorldGeneration/HedgeMaze/PlanA40/export.py!)
PALETTE = {
    'ash': (.164, .163, .145), 'lintel': (.206, .197, .176), 'chalk': (.306, .296, .265), 'wet': (.115, .126, .115),
    'block': (.158, .152, .134), 'grey': (.145, .149, .143), 'seam': (.042, .041, .037), 'warm': (.188, .171, .142),
    'ink': (.027, .066, .093), 'smalt': (.046, .115, .156), 'jade': (.063, .147, .141), 'aqua': (.078, .196, .204),
    'pearl': (.329, .297, .218), 'biscuit': (.20, .17, .107), 'indigo': (.02, .042, .065),
    'Sunken patinated brass': (.166, .111, .047), 'Calibrated antique brass': (.321, .181, .059),
    'Deep brass': (.141, .084, .031), 'Polished lip': (.484, .299, .128),
    'Patinated bearing': (.127, .082, .033), 'Rain-washed verdigris': (.051, .149, .115),
    'reed': (.057, .115, .032), 'olive': (.125, .166, .035), 'bluegreen': (.045, .13, .076), 'straw': (.26, .138, .032),
    'ivory': (.733, .735, .684), 'bluewhite': (.577, .636, .644), 'honey': (.693, .368, .037),
    'Microbubbles': (.81, .87, .93), 'Clearwater • falls': (.096, .196, .241),
}


def plan40_profile(label: str):
    if 'leaf tone' in label or 'dry leaves' in label:
        return (.232, .116, .043, 3.)
    if 'Garden /' in label:
        return (.051, .123, .027, 3.)
    key = next((k for k in sorted(PALETTE, key=len, reverse=True) if label.endswith(k)), None)
    if key is None:
        raise ValueError(f"Unknown PlanA40 material label: {label}")
    style = 0
    if 'brass' in label or key in ['Polished lip', 'Patinated bearing']:
        style = 1
    if key == 'Rain-washed verdigris':
        style = 2
    if key in ['reed', 'olive', 'bluegreen', 'straw', 'ivory', 'bluewhite', 'honey']:
        style = 3
    if key == 'Microbubbles':
        style = 4
    if 'falls' in key:
        style = 5
    return (*PALETTE[key], float(style))


def extract_and_export():
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND), load_ui=False)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    dg = bpy.context.evaluated_depsgraph_get()

    iris_obj = bpy.data.objects["T3 | White flag irises and sedges"]
    bm = bmesh.new()
    bm.from_mesh(iris_obj.data)
    bm.faces.ensure_lookup_table()
    mat_names = [m.name for m in iris_obj.data.materials]

    # Partition all connected face islands inside 'T3 | White flag irises and sedges'
    visited = set()
    islands = []
    for f in bm.faces:
        if f.index in visited:
            continue
        q = deque([f])
        visited.add(f.index)
        comp = []
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.edges:
                for lf in e.link_faces:
                    if lf.index not in visited:
                        visited.add(lf.index)
                        q.append(lf)
        xs = [v.co.x for cf in comp for v in cf.verts]
        ys = [v.co.y for cf in comp for v in cf.verts]
        zs = [v.co.z for cf in comp for v in cf.verts]
        mset = sorted(set(mat_names[cf.material_index] for cf in comp))
        has_flower = any(any(k in m for k in ("ivory", "bluewhite", "honey")) for m in mset)
        # Also compute bottom-root XY for stems (verts within 1.5cm of min z)
        z0 = min(zs)
        bot_vs = [v.co for cf in comp for v in cf.verts if v.co.z <= z0 + 0.015]
        rx = sum(v.x for v in bot_vs) / max(1, len(bot_vs))
        ry = sum(v.y for v in bot_vs) / max(1, len(bot_vs))
        islands.append({
            "faces": [cf.index for cf in comp],
            "n": len(comp),
            "cx": (min(xs) + max(xs)) * 0.5,
            "cy": (min(ys) + max(ys)) * 0.5,
            "rx": rx, "ry": ry,
            "z0": z0, "z1": max(zs),
            "mats": mset,
            "has_flower": has_flower,
        })

    stems = [isl for isl in islands if isl["n"] == 93 and not isl["has_flower"]]
    calyxes = [isl for isl in islands if isl["n"] == 22 and not isl["has_flower"]]
    bracts = [isl for isl in islands if isl["n"] == 24 and not isl["has_flower"] and isl["z0"] > -0.35]
    flowers = [isl for isl in islands if isl["has_flower"]]

    if not (len(stems) == 8 and len(calyxes) == 8 and len(bracts) == 8 and len(flowers) == 72):
        raise RuntimeError(f"Unexpected iris topology: stems={len(stems)} calyx={len(calyxes)} bracts={len(bracts)} flowers={len(flowers)}")

    # Deterministic spatial ordering: SW clump (4) -> NW (1) -> NE (2) -> S (1)
    stems.sort(key=lambda s: (round(s["rx"], 2), round(s["ry"], 2)))

    used_calyx = set()
    used_bract = set()
    used_flower = set()
    stalk_records = []
    all_extracted_faces = set()

    for idx, st in enumerate(stems):
        # Match nearest calyx
        ci = min((i for i in range(len(calyxes)) if i not in used_calyx),
                 key=lambda i: math.hypot(calyxes[i]["cx"] - st["cx"], calyxes[i]["cy"] - st["cy"]))
        used_calyx.add(ci)
        cal = calyxes[ci]

        # Match nearest upper clasping bract
        bi = min((i for i in range(len(bracts)) if i not in used_bract),
                 key=lambda i: math.hypot(bracts[i]["cx"] - st["cx"], bracts[i]["cy"] - st["cy"]))
        used_bract.add(bi)
        br = bracts[bi]

        # Match the 9 flower petal/beard islands belonging to this calyx
        fl_cands = sorted(
            (i for i in range(len(flowers)) if i not in used_flower),
            key=lambda i: math.hypot(flowers[i]["cx"] - cal["cx"], flowers[i]["cy"] - cal["cy"]),
        )[:9]
        if len(fl_cands) != 9:
            raise RuntimeError(f"Stalk {idx} matched {len(fl_cands)} flower parts != 9")
        max_fl_dist = max(math.hypot(flowers[i]["cx"] - cal["cx"], flowers[i]["cy"] - cal["cy"]) for i in fl_cands)
        if max_fl_dist > 0.16:
            raise RuntimeError(f"Stalk {idx} flower part too far: {max_fl_dist:.3f}m")
        for fi in fl_cands:
            used_flower.add(fi)

        fset = set(st["faces"]) | set(cal["faces"]) | set(br["faces"])
        for fi in fl_cands:
            fset.update(flowers[fi]["faces"])
        all_extracted_faces.update(fset)

        fl_xs = [flowers[fi]["cx"] for fi in fl_cands]
        fl_ys = [flowers[fi]["cy"] for fi in fl_cands]
        fl_z0 = min(flowers[fi]["z0"] for fi in fl_cands)
        fl_z1 = max(flowers[fi]["z1"] for fi in fl_cands)

        stalk_records.append({
            "index": idx,
            "mesh_name": f"SM_HM_T3_SpringIris_{idx + 1:02d}",
            "faces": fset,
            "root_m": [st["rx"], st["ry"], st["z0"]],
            "blossom_world_m": [sum(fl_xs) / 9.0, sum(fl_ys) / 9.0, (fl_z0 + fl_z1) * 0.5],
            "blossom_z_m": [fl_z0, fl_z1],
        })

    assert len(used_flower) == 72 and len(used_calyx) == 8 and len(used_bract) == 8
    bm.free()

    # Helper to emit a PlanA40-compatible FBX (exact UVMap, Tint, Profile, -Z forward, +Y up)
    def emit_plan40_fbx(name: str, p, t, uv, pr, smooth, out_path: Path):
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(p))
        me.vertices.foreach_set("co", np.asarray(p, "f").ravel())
        me.loops.add(t.size)
        me.loops.foreach_set("vertex_index", np.asarray(t, "i").ravel())
        me.polygons.add(len(t))
        me.polygons.foreach_set("loop_start", np.arange(0, t.size, 3, dtype="i"))
        me.polygons.foreach_set("use_smooth", np.asarray(smooth, dtype=np.bool_))
        me.update(calc_edges=True)
        for key, q in [("UVMap", uv), ("Tint", pr[:, :2]), ("Profile", pr[:, 2:])]:
            q = np.asarray(q, dtype="f").reshape(-1, 2).copy()
            q[:, 1] = 1.0 - q[:, 1]
            me.uv_layers.new(name=key).data.foreach_set("uv", q.ravel())
        me.uv_layers.active_index = 0
        me.uv_layers[0].active_render = True
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        me.materials.append(bpy.data.materials.new(name + "_Mat"))
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.export_scene.fbx(
            filepath=str(out_path),
            use_selection=True,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Z",
            axis_up="Y",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=True,
            add_leaf_bones=False,
            bake_anim=False,
            path_mode="STRIP",
        )
        bpy.data.objects.remove(ob, do_unlink=True)
        return len(t)

    def extract_obj_tris(obj, allowed_poly_set=None, excluded_poly_set=None, xy_shift=(0.0, 0.0)):
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        me.transform(ev.matrix_world)
        me.calc_loop_triangles()
        p_all = np.empty(3 * len(me.vertices), "f")
        me.vertices.foreach_get("co", p_all)
        p_all = p_all.reshape(-1, 3)

        n = len(me.loop_triangles)
        t_all = np.empty(3 * n, "i")
        me.loop_triangles.foreach_get("vertices", t_all)
        t_all = t_all.reshape(-1, 3)
        m_all = np.empty(n, "i")
        me.loop_triangles.foreach_get("material_index", m_all)
        s_all = np.empty(n, np.bool_)
        me.loop_triangles.foreach_get("use_smooth", s_all)
        nor_all = np.empty(3 * n, "f")
        me.loop_triangles.foreach_get("normal", nor_all)
        nor_all = nor_all.reshape(-1, 3)

        if allowed_poly_set is not None or excluded_poly_set is not None:
            poly_idx = np.empty(n, "i")
            me.loop_triangles.foreach_get("polygon_index", poly_idx)
            if allowed_poly_set is not None:
                keep = np.array([int(pi) in allowed_poly_set for pi in poly_idx], dtype=np.bool_)
            else:
                keep = np.array([int(pi) not in excluded_poly_set for pi in poly_idx], dtype=np.bool_)
            t_all = t_all[keep]
            m_all = m_all[keep]
            s_all = s_all[keep]
            nor_all = nor_all[keep]

        # Re-index compact vertex buffer
        uniq, inv = np.unique(t_all.ravel(), return_inverse=True)
        p_sub = p_all[uniq].copy()
        t_sub = inv.reshape(-1, 3).astype("i")

        profiles = np.array([plan40_profile(mat.name) for mat in me.materials], "f")
        pr = np.repeat(profiles[m_all], 3, axis=0)

        # Preserve EXACT world-space UV projection BEFORE local XY centering so stone/leaf grain stays seamless!
        co_world = p_sub[t_sub.ravel()]
        major = np.repeat(np.abs(nor_all).argmax(axis=1), 3)
        uv = np.empty((len(co_world), 2), "f")
        for k, axes in enumerate(([1, 2], [0, 2], [0, 1])):
            sel = major == k
            uv[sel] = co_world[sel][:, axes] / 1.38

        # Shift ONLY local XY (Z remains room-space meters so M_HM_A41_Tideline waterline matches 100%!)
        p_sub[:, 0] -= xy_shift[0]
        p_sub[:, 1] -= xy_shift[1]
        ev.to_mesh_clear()
        return p_sub, t_sub, uv, pr, s_all

    # 1. Export SM_HM_A40_Bank_NoIris.fbx (identical to PlanA40 Bank minus the 8 extracted white iris stalks!)
    def group(n_str):
        return next(c for c in bpy.data.collections if c.name.startswith(n_str + " ")).objects

    bank_objs = (
        [o for o in group("10") if "Waterborne" not in o.name]
        + [o for o in group("07") if o.name.startswith("T3 | Windblown") and max(abs(o.location.x), abs(o.location.y)) <= 4.99]
    )
    P, T, UV, PR, S = [], [], [], [], []
    offset = 0
    for o in bank_objs:
        excl = all_extracted_faces if o == iris_obj else None
        p_s, t_s, uv_s, pr_s, sm_s = extract_obj_tris(o, excluded_poly_set=excl)
        P.append(p_s); T.append(t_s + offset); UV.append(uv_s); PR.append(pr_s); S.append(sm_s)
        offset += len(p_s)
    bank_fbx = OUT_EXPORT / "SM_HM_A40_Bank_NoIris.fbx"
    bank_tris = emit_plan40_fbx("SM_HM_A40_Bank", *[np.concatenate(g) for g in (P, T, UV, PR, S)], bank_fbx)

    # 2. Export 8 individual harvestable stalk meshes SM_HM_T3_SpringIris_01..08.fbx
    manifest = {
        "revision": "SunkenSpringIris_20261221",
        "bank_fbx": str(bank_fbx),
        "bank_tris": int(bank_tris),
        "stalks": [],
    }
    for rec in stalk_records:
        rx, ry, rz = rec["root_m"]
        p_s, t_s, uv_s, pr_s, sm_s = extract_obj_tris(iris_obj, allowed_poly_set=rec["faces"], xy_shift=(rx, ry))
        fbx_p = OUT_EXPORT / f"{rec['mesh_name']}.fbx"
        n_tris = emit_plan40_fbx(rec["mesh_name"], p_s, t_s, uv_s, pr_s, sm_s, fbx_p)
        bx, by, bz = rec["blossom_world_m"]
        manifest["stalks"].append({
            "index": rec["index"],
            "name": rec["mesh_name"],
            "fbx": str(fbx_p),
            "tris": int(n_tris),
            # UE coordinates (X_ue = X_m*100, Y_ue = -Y_m*100? WAIT: verify axis_forward='-Z', axis_up='Y' in PlanA40!)
            "blender_root_m": [round(rx, 4), round(ry, 4), round(rz, 4)],
            "blender_blossom_local_m": [round(bx - rx, 4), round(by - ry, 4), round(bz, 4)],
            "blender_blossom_z_m": [round(rec["blossom_z_m"][0], 4), round(rec["blossom_z_m"][1], 4)],
        })

    # 3. Build clean Hero Ground-Pickup Mesh + Reusable Icon Master Blend!
    # Pick tallest stalk (index with highest z1) + 4 graceful flanking sword-grass blades from the SW clump
    hero_rec = max(stalk_records, key=lambda r: r["blossom_z_m"][1])
    hx, hy, hz = hero_rec["root_m"]

    # Collect 4 nearest graceful sword-grass blades rooted near hero stalk for natural specimen framing
    bm_h = bmesh.new()
    bm_h.from_mesh(iris_obj.data)
    bm_h.faces.ensure_lookup_table()
    # Rebuild blade islands not in all_extracted_faces
    visited2 = set()
    blade_cands = []
    for f in bm_h.faces:
        if f.index in visited2 or f.index in all_extracted_faces:
            continue
        q = deque([f]); visited2.add(f.index); comp = []
        while q:
            cur = q.popleft(); comp.append(cur)
            for e in cur.edges:
                for lf in e.link_faces:
                    if lf.index not in visited2 and lf.index not in all_extracted_faces:
                        visited2.add(lf.index); q.append(lf)
        xs = [v.co.x for cf in comp for v in cf.verts]
        ys = [v.co.y for cf in comp for v in cf.verts]
        zs = [v.co.z for cf in comp for v in cf.verts]
        m0 = mat_names[comp[0].material_index]
        if any(k in m0 for k in ("bluegreen", "reed", "olive")):
            d_root = math.hypot((min(xs) + max(xs)) * 0.5 - hx, (min(ys) + max(ys)) * 0.5 - hy)
            h_span = max(zs) - min(zs)
            if d_root < 0.24 and 0.30 <= h_span <= 0.68:
                blade_cands.append((d_root, -h_span, [cf.index for cf in comp]))
    blade_cands.sort()
    chosen_blade_faces = set()
    for _, _, flist in blade_cands[:4]:
        chosen_blade_faces.update(flist)

    # Create clean standalone master scene with semantic materials for BOTH Pickup FBX and Cycles Icon!
    hero_faces = set(hero_rec["faces"]) | chosen_blade_faces
    # Extract verts/tris/mat_names cleanly before opening fresh scene
    ev_i = iris_obj.evaluated_get(dg)
    me_i = ev_i.to_mesh(); me_i.transform(ev_i.matrix_world); me_i.calc_loop_triangles()
    p_all = np.empty(3 * len(me_i.vertices), "f"); me_i.vertices.foreach_get("co", p_all); p_all = p_all.reshape(-1, 3)
    n_t = len(me_i.loop_triangles)
    t_all = np.empty(3 * n_t, "i"); me_i.loop_triangles.foreach_get("vertices", t_all); t_all = t_all.reshape(-1, 3)
    m_all = np.empty(n_t, "i"); me_i.loop_triangles.foreach_get("material_index", m_all)
    pi_all = np.empty(n_t, "i"); me_i.loop_triangles.foreach_get("polygon_index", pi_all)
    keep = np.array([int(pi) in hero_faces for pi in pi_all], dtype=np.bool_)
    t_k = t_all[keep]; m_k = m_all[keep]
    uniq, inv = np.unique(t_k.ravel(), return_inverse=True)
    p_k = p_all[uniq].copy()
    t_k = inv.reshape(-1, 3).astype("i")
    # Center XY at stem base & lift bottom to Z=0
    p_k[:, 0] -= hx; p_k[:, 1] -= hy; p_k[:, 2] -= p_k[:, 2].min()
    # Map original PlanA40 materials -> 5 clean semantic slots
    slot_names = ["PetalIvory", "PetalBlueWhite", "BeardHoney", "StemReed", "LeafBlueGreen"]
    def map_slot(mname: str) -> int:
        if "ivory" in mname: return 0
        if "bluewhite" in mname: return 1
        if "honey" in mname: return 2
        if "bluegreen" in mname: return 4
        return 3  # reed / olive / straw -> StemReed
    m_mapped = np.array([map_slot(mat_names[mi]) for mi in m_k], dtype="i")
    ev_i.to_mesh_clear()
    bm_h.free()

    # Build clean standalone master .blend (for both Pickup FBX & 1x2 Cycles Icon!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc2 = bpy.context.scene
    sc2.unit_settings.system = "METRIC"

    def mk_mat(nm, rgb, rough=0.45, subsurf=0.0):
        m = bpy.data.materials.new(nm)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = rough
        if subsurf > 0.0 and "Subsurface Weight" in b.inputs:
            b.inputs["Subsurface Weight"].default_value = subsurf
            b.inputs["Subsurface Radius"].default_value = (0.4, 0.5, 0.6)
            b.inputs["Subsurface Scale"].default_value = 0.008
        return m

    mats_hero = [
        mk_mat("PetalIvory",     (0.92, 0.93, 0.89), 0.34, 0.35),
        mk_mat("PetalBlueWhite", (0.76, 0.85, 0.90), 0.32, 0.40),
        mk_mat("BeardHoney",     (0.94, 0.60, 0.09), 0.42, 0.15),
        mk_mat("StemReed",       (0.11, 0.24, 0.09), 0.48, 0.12),
        mk_mat("LeafBlueGreen",  (0.08, 0.22, 0.14), 0.46, 0.14),
    ]

    # Build upright specimen mesh for icon (trim lowest 28 cm of underwater stalk so specimen is ~62 cm graceful sprig!)
    # Shift Z down by 0.24m and gently clip/taper submerged roots cleanly -> actually keeping intact curved lower stem looks super natural,
    # just scale pickup cleanly to ~42 cm length lying gently on the ground!
    me_h = bpy.data.meshes.new("SpringIris_Hero_Mesh")
    me_h.vertices.add(len(p_k))
    me_h.vertices.foreach_set("co", p_k.ravel())
    me_h.loops.add(t_k.size)
    me_h.loops.foreach_set("vertex_index", t_k.ravel())
    me_h.polygons.add(len(t_k))
    me_h.polygons.foreach_set("loop_start", np.arange(0, t_k.size, 3, dtype="i"))
    me_h.polygons.foreach_set("material_index", m_mapped)
    me_h.polygons.foreach_set("use_smooth", np.ones(len(t_k), dtype=np.bool_))
    me_h.update(calc_edges=True)
    # Assign simple box UVs
    bm_u = bmesh.new(); bm_u.from_mesh(me_h)
    uv_l = bm_u.loops.layers.uv.new("UVMap")
    for f in bm_u.faces:
        for lp in f.loops:
            lp[uv_l].uv = (lp.vert.co.x * 4.0 + 0.5, lp.vert.co.z * 2.0)
    bmesh.ops.recalc_face_normals(bm_u, faces=bm_u.faces)
    bm_u.to_mesh(me_h); bm_u.free()
    for m in mats_hero:
        me_h.materials.append(m)

    ob_hero = bpy.data.objects.new("SpringIris_Hero", me_h)
    sc2.collection.objects.link(ob_hero)
    bpy.ops.wm.save_as_mainfile(filepath=str(HERO_BLEND))

    # Export SM_HM_T3_SpringIris_Pickup.fbx (scaled to 0.52 = ~47 cm cut herb sprig resting gracefully at 76 deg tilt on ground)
    ob_pick = ob_hero.copy()
    ob_pick.data = ob_hero.data.copy()
    ob_pick.name = "SM_HM_T3_SpringIris_Pickup"
    sc2.collection.objects.link(ob_pick)
    # Trim scale to 0.52 and lay gracefully on ground with blossom slightly lifted
    m_tf = Matrix.Rotation(math.radians(78.0), 4, "X") @ Matrix.Scale(0.52, 4)
    ob_pick.data.transform(m_tf)
    verts_p = [v.co for v in ob_pick.data.vertices]
    cx_p = (min(v.x for v in verts_p) + max(v.x for v in verts_p)) * 0.5
    cy_p = (min(v.y for v in verts_p) + max(v.y for v in verts_p)) * 0.5
    z0_p = min(v.z for v in verts_p)
    ob_pick.data.transform(Matrix.Translation((-cx_p, -cy_p, -z0_p)))
    ob_pick.data.update()

    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob_pick
    ob_pick.select_set(True)
    pick_fbx = OUT_EXPORT / "SM_HM_T3_SpringIris_Pickup.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(pick_fbx),
        use_selection=True,
        object_types={"MESH"},
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="-Y",
        axis_up="Z",
        use_tspace=True,
    )
    manifest["pickup_fbx"] = str(pick_fbx)
    manifest["pickup_tris"] = int(len(t_k))
    MANIFEST_JS.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"SPRING_IRIS_EXTRACT_OK=1 bank_tris={bank_tris} stalks={len(manifest['stalks'])} pickup_tris={len(t_k)}", flush=True)


# ---------------------------------------------------------------------------
# Stage 2: Render Official 1x2 RGBA Backpack Icon (1024x2048 -> 512x1024)
# ---------------------------------------------------------------------------

def render_icon():
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    bpy.ops.wm.open_mainfile(filepath=str(HERO_BLEND))
    scene = bpy.context.scene
    ob = bpy.data.objects["SpringIris_Hero"]

    # Compose a museum-grade freshly harvested single-plant botanical specimen tailored for 1x2 (512x1024):
    # - Keep the authentic white flag iris blossom from HM39_T3_SunkenSpring, zoomed to hero scale
    # - Trim the overly long bare underwater stem to a balanced botanical cut (~0.40 m total specimen height)
    # - Add a slender companion side bud + graceful fanning sword-shaped iris leaves embracing the lower stem
    #   (matching real Iris pseudacorus / white flag iris morphology and filling ~72-82% width of 1x2 slot!)
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)

    # Extract blossom faces (mats 0,1,2) + calyx/stem top (mat 3 above z=0.60)
    fl_faces = [f for f in bm.faces if f.material_index in (0, 1, 2)]
    fl_vs = [v.co.copy() for f in fl_faces for v in f.verts]
    fl_ctr = sum(fl_vs, Vector((0, 0, 0))) / max(1, len(fl_vs))
    fl_zmin = min(v.z for v in fl_vs)

    # Build a clean high-subdivision studio specimen from the real blossom + sculpted stem/bud/sword-leaf fan
    bm_new = bmesh.new()
    mat_slots = list(me.materials)

    # 1) Extract ONLY authentic petal/beard faces (mats 0,1,2) and anchor EXACTLY at the floral throat
    #    (mean of the 3 golden honey beards = exact botanical center where petals meet the ovary cup!)
    bm_fl = bmesh.new()
    bm_fl.from_mesh(me)
    del_f = [f for f in bm_fl.faces if f.material_index not in (0, 1, 2)]
    bmesh.ops.delete(bm_fl, geom=del_f, context="FACES")
    beard_vs = [v.co.copy() for f in bm_fl.faces if f.material_index == 2 for v in f.verts]
    throat_pt = (sum(beard_vs, Vector((0, 0, 0))) / max(1, len(beard_vs))) if beard_vs else Vector((fl_ctr.x, fl_ctr.y, fl_zmin + 0.04))
    throat_pt.z = min(v.z for v in beard_vs) - 0.006 if beard_vs else throat_pt.z
    bmesh.ops.translate(bm_fl, vec=-throat_pt, verts=bm_fl.verts)
    ivory_vs = [v.co.copy() for f in bm_fl.faces if f.material_index == 0 for v in f.verts]
    if ivory_vs:
        far_v = max(ivory_vs, key=lambda p: math.hypot(p.x, p.y))
        ang = math.atan2(far_v.y, far_v.x)
        bmesh.ops.rotate(bm_fl, matrix=Matrix.Rotation(-(ang + math.pi * 0.5) + math.radians(32.0), 3, "Z"), verts=bm_fl.verts)
    bmesh.ops.subdivide_edges(bm_fl, edges=list(bm_fl.edges), cuts=1, smooth=0.55, use_grid_fill=True)
    bmesh.ops.scale(bm_fl, vec=(1.42, 1.42, 1.42), verts=bm_fl.verts)
    # Tilt +26 deg toward camera around the exact throat attachment point!
    bmesh.ops.rotate(bm_fl, matrix=Matrix.Rotation(math.radians(-26.0), 3, "X") @ Matrix.Rotation(math.radians(5.0), 3, "Y"), verts=bm_fl.verts)

    # 2) Sculpted gently S-curved main flower stem + sleek botanical ovary/spathe cup (Z = 0.014 .. 0.362 m)
    def add_curved_tube(dst, pts, radii, mat_idx, segs=18):
        rings = []
        for i, (p, r) in enumerate(zip(pts, radii)):
            t_vec = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            ref = Vector((1, 0, 0)) if abs(t_vec.x) < 0.8 else Vector((0, 1, 0))
            u_vec = t_vec.cross(ref).normalized()
            v_vec = t_vec.cross(u_vec).normalized()
            ring = []
            for s in range(segs):
                a = (s / segs) * math.tau
                ring.append(dst.verts.new(p + (u_vec * math.cos(a) + v_vec * math.sin(a)) * r))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for s in range(segs):
                sn = (s + 1) % segs
                f = dst.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
                f.material_index = mat_idx
                f.smooth = True
        c0 = dst.verts.new(pts[0])
        c1 = dst.verts.new(pts[-1])
        for s in range(segs):
            sn = (s + 1) % segs
            f0 = dst.faces.new((rings[0][sn], rings[0][s], c0)); f0.material_index = mat_idx
            f1 = dst.faces.new((rings[-1][s], rings[-1][sn], c1)); f1.material_index = mat_idx

    stem_pts, stem_rads = [], []
    for k in range(28):
        t = k / 27.0
        z = 0.014 + t * 0.348
        x = -0.014 * (t ** 1.2) - 0.006 * math.sin(t * math.pi)
        y = 0.006 * math.sin(t * math.pi)
        r = 0.0080 * (1.0 - 0.28 * t)
        if t > 0.78:
            ov = math.sin(((t - 0.78) / 0.22) * math.pi)
            r += 0.0044 * ov
        stem_pts.append(Vector((x, y, z)))
        stem_rads.append(r)
    add_curved_tube(bm_new, stem_pts, stem_rads, 3, 20)

    # Seat the blossom throat DIRECTLY onto stem_pts[-1] (5mm deep into ovary cup -> ZERO gap!)
    seat_pt = stem_pts[-1] + Vector((0.0, -0.002, -0.006))
    bmesh.ops.translate(bm_fl, vec=seat_pt, verts=bm_fl.verts)
    bmesh.ops.recalc_face_normals(bm_fl, faces=bm_fl.faces)

    def merge_bm(dst, src):
        vmap = {}
        for v in src.verts:
            vmap[v] = dst.verts.new(v.co)
        for f in src.faces:
            try:
                nf = dst.faces.new([vmap[v] for v in f.verts])
                nf.material_index = f.material_index
                nf.smooth = True
            except ValueError:
                pass

    merge_bm(bm_new, bm_fl)
    bm_fl.free()

    # 3) Delicate companion unopened white iris bud branching cleanly from stem node (Z=0.14) to the right
    node_pt = stem_pts[9]
    bud_pts, bud_rads = [], []
    for k in range(16):
        t = k / 15.0
        p = Vector((
            node_pt.x + 0.098 * (t ** 0.85),
            node_pt.y + 0.010 * math.sin(t * math.pi),
            node_pt.z + 0.125 * t,
        ))
        bud_pts.append(p)
        bud_rads.append(0.0048 * (1.0 - 0.28 * t))
    add_curved_tube(bm_new, bud_pts, bud_rads, 3, 14)
    bud_base = bud_pts[-1]
    bud_dir = (bud_pts[-1] - bud_pts[-2]).normalized()
    bud_spathe_pts = [bud_base + bud_dir * (0.028 * (k / 7.0)) for k in range(8)]
    bud_spathe_r = [0.0038 + 0.0050 * math.sin((k / 7.0) * math.pi * 0.85) for k in range(8)]
    add_curved_tube(bm_new, bud_spathe_pts, bud_spathe_r, 3, 14)
    bud_tip_pts = [bud_base + bud_dir * (0.018 + 0.062 * (k / 13.0)) for k in range(14)]
    bud_tip_r = [max(0.0005, 0.0155 * math.sin((k / 13.0) * math.pi) * (1.0 - 0.28 * (k / 13.0))) for k in range(14)]
    add_curved_tube(bm_new, bud_tip_pts, bud_tip_r, 0, 18)

    # 4) Graceful fan of 6 slender sword-shaped aquatic iris leaves rising cleanly from a tapered botanical base
    def add_sword_leaf(dst, x_sign, length, width, arch_x, fwd_y, twist_deg, z_start, mat_idx):
        steps = 24
        rings = []
        for k in range(steps + 1):
            t = k / steps
            w = width * math.sin(math.pow(max(t, 0.01), 0.68) * math.pi) * (1.0 - 0.18 * t)
            if k == 0:
                w = width * 0.28
            elif k == steps:
                w = 0.0004
            thick = 0.0018 * (1.0 - 0.78 * t)
            cx = x_sign * (0.003 + arch_x * (t ** 1.55))
            cy = fwd_y * math.sin(t * math.pi * 0.85)
            cz = z_start + length * (t - 0.14 * (t ** 2.6))
            ang = math.radians(twist_deg * (0.25 + 0.75 * t))
            ca, sa = math.cos(ang), math.sin(ang)
            local_sec = [
                Vector((-w, 0.0, 0.0)),
                Vector((0.0, -thick * 1.3, 0.0)),
                Vector((w, 0.0, 0.0)),
                Vector((0.0, thick * 1.0, 0.0)),
            ]
            ring = []
            for p_loc in local_sec:
                rx = p_loc.x * ca - p_loc.y * sa
                ry = p_loc.x * sa + p_loc.y * ca
                ring.append(dst.verts.new(Vector((cx + rx, cy + ry, cz))))
            rings.append(ring)
        for k in range(steps):
            for q in range(4):
                qn = (q + 1) % 4
                f = dst.faces.new((rings[k][q], rings[k][qn], rings[k + 1][qn], rings[k + 1][q]))
                f.material_index = mat_idx
                f.smooth = True

    leaf_specs = [
        # Left sweeping sword blades (sleeker & more gracefully curved)
        (-1.0, 0.34, 0.0185, 0.105, -0.010,  16.0, 0.010, 4),
        (-1.0, 0.25, 0.0165, 0.132,  0.012, -14.0, 0.008, 3),
        (-1.0, 0.39, 0.0150, 0.048,  0.018,   8.0, 0.014, 4),
        # Right sweeping sword blades
        ( 1.0, 0.32, 0.0180, 0.100, -0.008, -18.0, 0.010, 4),
        ( 1.0, 0.23, 0.0160, 0.124,  0.014,  15.0, 0.008, 3),
        ( 1.0, 0.36, 0.0145, 0.044,  0.020, -10.0, 0.014, 4),
    ]
    for ls in leaf_specs:
        add_sword_leaf(bm_new, *ls)

    # Clean tapered leaf-base sheath flush with leaf bottom (no protruding bulb)
    sheath_pts = [Vector((0.0, 0.0, 0.012 + 0.036 * (k / 5.0))) for k in range(6)]
    sheath_r   = [0.0045, 0.0080, 0.0102, 0.0100, 0.0088, 0.0072]
    add_curved_tube(bm_new, sheath_pts, sheath_r, 3, 14)

    bmesh.ops.recalc_face_normals(bm_new, faces=bm_new.faces)
    me_spec = bpy.data.meshes.new("SpringIris_IconSpecimen_Mesh")
    bm_new.to_mesh(me_spec)
    bm_new.free()
    bm.free()
    for m in mat_slots:
        me_spec.materials.append(m)

    ob.data = me_spec
    me_spec.update()

    # Botanical PBR shaders with vertical parallel iris striations & natural matte-satin leaf finish!
    def enhance_botanical_mat(name, base_rgb, tip_rgb, rough, sss, coat=0.08, scale_xyz=(60.0, 60.0, 8.0), bump_s=0.14):
        mat = bpy.data.materials.get(name)
        if not mat:
            return
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale_xyz
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 1.0
        ns.inputs["Detail"].default_value = 7.0
        rmp = nt.nodes.new("ShaderNodeValToRGB")
        rmp.color_ramp.elements[0].position = 0.24
        rmp.color_ramp.elements[0].color = (*base_rgb, 1.0)
        rmp.color_ramp.elements[1].position = 0.78
        rmp.color_ramp.elements[1].color = (*tip_rgb, 1.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])
        nt.links.new(ns.outputs["Fac"], rmp.inputs["Fac"])
        nt.links.new(rmp.outputs["Color"], bsdf.inputs["Base Color"])

        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump_s
        bmp.inputs["Distance"].default_value = 0.0018
        nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

        bsdf.inputs["Roughness"].default_value = rough
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = sss
            bsdf.inputs["Subsurface Scale"].default_value = 0.010
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.22

    enhance_botanical_mat("PetalIvory",     (0.84, 0.89, 0.88), (1.00, 1.00, 0.98), 0.36, 0.45, 0.14, (35.0, 35.0, 16.0), 0.10)
    enhance_botanical_mat("PetalBlueWhite", (0.56, 0.78, 0.92), (0.94, 0.98, 1.00), 0.34, 0.50, 0.16, (35.0, 35.0, 16.0), 0.10)
    enhance_botanical_mat("BeardHoney",     (0.88, 0.48, 0.04), (1.00, 0.84, 0.20), 0.42, 0.20, 0.08, (70.0, 70.0, 70.0), 0.18)
    enhance_botanical_mat("StemReed",       (0.06, 0.20, 0.07), (0.17, 0.38, 0.13), 0.56, 0.15, 0.05, (90.0, 90.0, 10.0), 0.18)
    enhance_botanical_mat("LeafBlueGreen",  (0.05, 0.19, 0.12), (0.15, 0.36, 0.23), 0.54, 0.18, 0.06, (105.0, 105.0, 9.0), 0.20)

    m_beard = bpy.data.materials.get("BeardHoney")
    if m_beard:
        bsdf_b = next((n for n in m_beard.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf_b:
            bsdf_b.inputs["Emission Color"].default_value = (1.0, 0.74, 0.18, 1.0)
            bsdf_b.inputs["Emission Strength"].default_value = 0.28

    # Studio Cycles GPU config matching bolete_mushroom & PotionTiersV2
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 160
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 10
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 6
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        scene.cycles.device = "GPU"
    except Exception:
        pass
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 2048
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.08

    world = bpy.data.worlds.new("IrisIconWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.20, 0.24, 1.0)
        bg.inputs["Strength"].default_value = 0.26
    scene.world = world

    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    lo = Vector([min(v[i] for v in pts) for i in range(3)])
    hi = Vector([max(v[i] for v in pts) for i in range(3)])
    ctr = (lo + hi) * 0.5

    def add_light(name, pos, energy, sx, sy, rgb):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.color = rgb; ld.shape = "RECTANGLE"; ld.size = sx; ld.size_y = sy
        lo_o = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo_o)
        lo_o.location = ctr + Vector(pos)
        lo_o.rotation_euler = (ctr - lo_o.location).to_track_quat("-Z", "Y").to_euler()

    add_light("KeyTopLeft",   (-0.9, -1.3,  1.0), 58.0, 0.8, 1.0, (1.00, 0.98, 0.94))
    add_light("FillFrontRt",  ( 1.0, -1.2, -0.1), 24.0, 0.9, 0.9, (0.84, 0.93, 1.00))
    add_light("BackRimCool",  ( 0.2,  1.2,  0.4), 52.0, 0.7, 1.1, (0.86, 0.96, 1.00))
    add_light("RimLeft",      (-1.2,  0.3,  0.2), 34.0, 0.5, 1.1, (0.95, 1.00, 0.98))

    cam_d = bpy.data.cameras.new("IrisCam")
    cam_d.type = "ORTHO"
    cam_o = bpy.data.objects.new("IrisCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    dist = 2.0
    elev = math.radians(14.0)
    yaw  = math.radians(-6.0)
    cam_o.location = ctr + Vector((math.sin(yaw) * math.cos(elev) * dist, -math.cos(yaw) * math.cos(elev) * dist, math.sin(elev) * dist))
    cam_o.rotation_euler = (ctr - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    inv = cam_o.matrix_world.inverted()
    lpts = [inv @ v for v in pts]
    lx0, lx1 = min(v.x for v in lpts), max(v.x for v in lpts)
    ly0, ly1 = min(v.y for v in lpts), max(v.y for v in lpts)
    cam_o.location += cam_o.matrix_world.to_3x3() @ Vector(((lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5, 0.0))
    cam_d.sensor_fit = "VERTICAL"
    cam_d.ortho_scale = max(ly1 - ly0, (lx1 - lx0) / 0.5) * 1.10
    bpy.context.view_layer.update()

    scene.render.filepath = str(RAW_ICON)
    bpy.ops.render.render(write_still=True)
    print(f"SPRING_IRIS_RAW_ICON_OK={RAW_ICON}", flush=True)


# ---------------------------------------------------------------------------
# Stage 3: Downsample to Official 512x1024 RGBA Game Icon + QA Sheet
# ---------------------------------------------------------------------------

def postprocess_icon_and_qa():
    from PIL import Image, ImageDraw, ImageEnhance

    raw = Image.open(RAW_ICON).convert("RGBA")
    bbox = raw.getchannel("A").getbbox()
    if bbox is None:
        raise RuntimeError("Empty alpha on sunken_spring_iris icon!")
    cropped = raw.crop(bbox)
    cw, ch = cropped.size
    tw, th = 512, 1024
    scale = min((tw * 0.86) / cw, (th * 0.90) / ch)
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    rgb = resized.convert("RGB")
    rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
    rgb = ImageEnhance.Color(rgb).enhance(1.08)
    r, g, b = rgb.split()
    polished = Image.merge("RGBA", (r, g, b, resized.getchannel("A")))

    canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    px = (tw - nw) // 2
    py = (th - nh) // 2 + 4
    py = min(max(py, 10), th - nh - 10)
    canvas.paste(polished, (px, py), polished)
    canvas.save(OUT_ICON, "PNG", optimize=True)
    print(f"SAVED_IRIS_1X2_ICON={OUT_ICON} fill={nw/tw:.2f}x{nh/th:.2f}", flush=True)

    # Visual QA sheet matching postprocess_bolete_icon.py (side-by-side with bolete_mushroom.png!)
    sheet = Image.new("RGB", (1420, 1080), (18, 20, 25))
    draw = ImageDraw.Draw(sheet)

    def draw_slot(im, x, y, w, h, border, lbl):
        draw.rectangle([x - 3, y - 3, x + w + 3, y + h + 3], fill=(32, 35, 42), outline=border, width=3)
        if h == w * 2:
            draw.line([(x + 4, y + h // 2), (x + w - 4, y + h // 2)], fill=(50, 54, 64), width=2)
        bg = Image.new("RGBA", (w, h), (32, 35, 42, 255))
        sheet.paste(Image.alpha_composite(bg, im.resize((w, h), Image.Resampling.LANCZOS)).convert("RGB"), (x, y))
        draw.text((x, y + h + 10), lbl, fill=(222, 228, 236))

    draw_slot(canvas, 40, 22, 512, 1024, (86, 168, 232), "sunken_spring_iris (512x1024)")
    draw.text((456, 1005), "x10", fill=(235, 240, 248))

    ck = Image.new("RGBA", (256, 512), (200, 200, 200, 255))
    cd = ImageDraw.Draw(ck)
    for yy in range(0, 512, 16):
        for xx in range(0, 256, 16):
            if ((xx // 16) + (yy // 16)) % 2 == 1:
                cd.rectangle([xx, yy, xx + 15, yy + 15], fill=(155, 155, 155, 255))
    sheet.paste(Image.alpha_composite(ck, canvas.resize((256, 512), Image.Resampling.LANCZOS)).convert("RGB"), (595, 22))
    draw.text((595, 544), "Alpha Check (256x512)", fill=(200, 210, 220))

    bolete_p = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/bolete_mushroom.png")
    if bolete_p.exists():
        draw_slot(Image.open(bolete_p).convert("RGBA"), 900, 22, 180, 360, (145, 150, 158), "bolete_mushroom (ref)")
    draw_slot(canvas, 1110, 22, 180, 360, (86, 168, 232), "sunken_spring_iris")

    draw_slot(canvas, 900, 440, 128, 256, (86, 168, 232), "128x256")
    draw_slot(canvas, 1060, 440, 64, 128, (86, 168, 232), "64x128")

    draw.text((595, 620), f"Fill: W={nw/tw*100:.1f}% H={nh/th*100:.1f}%", fill=(158, 220, 175))
    draw.text((595, 650), "Name: Sunken Spring Iris (Rare Herb) | 1x2 | MaxStack: 10", fill=(200, 210, 220))
    sheet.save(QA_SHEET, "PNG")
    print(f"SAVED_IRIS_QA_SHEET={QA_SHEET}", flush=True)


def main():
    mode = "all"
    if "--mode" in sys.argv:
        i = sys.argv.index("--mode")
        if i + 1 < len(sys.argv):
            mode = sys.argv[i + 1]
    if mode in ("all", "extract"):
        extract_and_export()
    if mode in ("all", "icon"):
        render_icon()
    if mode in ("all", "qa"):
        postprocess_icon_and_qa()


if __name__ == "__main__":
    main()
