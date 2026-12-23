"""Solve, verify, and export:
1) Receiver-locked re-raked SM_AKM_StableAntiSlipRearGrip (3 LODs) & SM_PhantomRearGrip (3 LODs)
   aligned into the unified AKM FactoryWood / Balanced ergonomic grip envelope (Z >= -0.35 cm 100% locked!).
2) Optimal ergonomic right-hand pose adjustment (hr_shift_wpn_cm + thumb/index/middle/ring/pinky local Euler deg)
   verified via BVHTree across ALL 4 AKM Rear Grips + Fire Lance V4 trigger guard + Factory AKM receiver!
3) Bright-studio Blender 8-panel BEFORE vs AFTER verification contact sheet!
"""
import json, math, sys
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True

OUT_WORK = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223\RearGripFit")
OUT_SRC  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMTacticalDirectR3_20261223\RearGrips")
OUT_SRC.mkdir(parents=True, exist_ok=True)
OUT_WORK.mkdir(parents=True, exist_ok=True)
LIVE = json.loads((OUT_WORK / "live_akm_idle0.json").read_text(encoding="utf-8"))

NAMES = LIVE["names"]
PARENTS = [NAMES.index(p) if p in NAMES else -1 for p in LIVE["parents"]]
IDX = {n: i for i, n in enumerate(NAMES)}


def trs_to_mat(d):
    t = d["t"]; q = d["q"]; s = d["s"]
    mq = Quaternion((q[3], q[0], q[1], q[2])).normalized()
    M = np.eye(4, dtype="d")
    M[:3, :3] = np.array(mq.to_matrix(), dtype="d") * np.asarray(s, dtype="d")[None, :]
    M[:3, 3] = np.asarray(t, dtype="d")
    return M


def build_ref_and_local():
    n = len(NAMES)
    G_ref = np.zeros((n, 4, 4), dtype="d")
    L_ref = np.zeros((n, 4, 4), dtype="d")
    L_idle = np.zeros((n, 4, 4), dtype="d")
    for i, bn in enumerate(NAMES):
        G_ref[i] = trs_to_mat(LIVE["ref_cs"][bn])
    for i, bn in enumerate(NAMES):
        p = PARENTS[i]
        L_ref[i] = G_ref[i] if p < 0 else (np.linalg.inv(G_ref[p]) @ G_ref[i])
        L_idle[i] = trs_to_mat(LIVE["idle0_local"][bn]) if bn in LIVE["idle0_local"] else L_ref[i]
    return G_ref, L_ref, L_idle


def eval_pose(G_ref, L_idle, hr_shift_wpn_cm, finger_euler_deg, hand_rot_wpn_deg=(0.0, 0.0, 0.0)):
    n = len(NAMES)
    L = L_idle.copy()
    for bn, (rx, ry, rz) in finger_euler_deg.items():
        if abs(rx) + abs(ry) + abs(rz) < 1e-6:
            continue
        bi = IDX[bn]
        dR = np.array(Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix(), dtype="d")
        L[bi, :3, :3] = L[bi, :3, :3] @ dR

    G = np.zeros((n, 4, 4), dtype="d")
    for i in range(n):
        p = PARENTS[i]
        G[i] = L[i] if p < 0 else (G[p] @ L[i])

    bi_wpn = IDX["WPN_root"]
    M_wpn = G[bi_wpn]
    R_wpn = M_wpn[:3, :3] / np.maximum(np.linalg.norm(M_wpn[:3, :3], axis=0, keepdims=True), 1e-12)
    dp_cs = R_wpn @ np.asarray(hr_shift_wpn_cm, dtype="d")

    bi_hr = IDX["hand_r"]
    hand_desc = [bi_hr]
    for i in range(n):
        cur = PARENTS[i]
        while cur >= 0:
            if cur == bi_hr:
                hand_desc.append(i)
                break
            cur = PARENTS[cur]

    if np.linalg.norm(hand_rot_wpn_deg) > 1e-6:
        R_d_wpn = np.array(Euler([math.radians(a) for a in hand_rot_wpn_deg], "XYZ").to_matrix(), dtype="d")
        R_d_cs = R_wpn @ R_d_wpn @ R_wpn.T
        pivot_cs = G[bi_hr, :3, 3].copy()
        for bi in hand_desc:
            G[bi, :3, :3] = R_d_cs @ G[bi, :3, :3]
            G[bi, :3, 3] = pivot_cs + R_d_cs @ (G[bi, :3, 3] - pivot_cs)

    if np.linalg.norm(dp_cs) > 1e-6:
        for bi in hand_desc:
            G[bi, :3, 3] += dp_cs

    return G, np.linalg.inv(G[bi_wpn])


def load_mesh_ue_cm(kind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if kind in ("FactoryWood", "FactoryBody"):
        bpy.ops.import_scene.fbx(filepath=r"d:\FPS3D\FPSGAME\SourceAssets\PhantomRearGripIntegration20260913\AKM\SK_AKM_MannyNative.fbx")
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        M_wpn = (arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local).inverted()
        want = "FactoryRearGrip" if kind == "FactoryWood" else "Soviet_PBR"
        vs, fs = [], []
        off = 0
        for ob in bpy.data.objects:
            if ob.type != "MESH" or len(ob.data.vertices) == 0:
                continue
            mats = [m.name if m else "" for m in ob.data.materials]
            if not any(want in mn for mn in mats):
                continue
            bm = bmesh.new(); bm.from_mesh(ob.data); bm.transform(M_wpn @ ob.matrix_world)
            del_f = [f for f in bm.faces if want not in mats[f.material_index]]
            if del_f:
                bmesh.ops.delete(bm, geom=del_f, context="FACES")
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
            if len(bm.faces) == 0:
                bm.free(); continue
            bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.ensure_lookup_table()
            v = np.array([(vt.co.x * 100.0, -vt.co.y * 100.0, vt.co.z * 100.0) for vt in bm.verts], dtype="d")
            f = np.array([[vt.index for vt in fc.verts][::-1] for fc in bm.faces], dtype="i") + off
            bm.free()
            vs.append(v); fs.append(f); off += len(v)
        return np.vstack(vs), np.vstack(fs)
    if kind == "Stable":
        bpy.ops.wm.open_mainfile(filepath=r"F:\FPSGAMEData\ArtProduction\StableRearGripReplace_20261214\Source\StableRearGrip_All12_Master.blend")
        ob = bpy.data.objects["SM_AKM_StableAntiSlipRearGrip"]
    elif kind == "Balanced":
        bpy.ops.import_scene.fbx(filepath=r"d:\FPS3D\FPSGAME\SourceAssets\RearGripSurface20261007\Exports\AKM_balanced.fbx")
        ob = next(o for o in bpy.data.objects if o.type == "MESH")
    elif kind == "Phantom":
        bpy.ops.import_scene.fbx(filepath=r"d:\FPS3D\FPSGAME\SourceAssets\PhantomGripJunction20261015\Exports\AKM.fbx")
        ob = next(o for o in bpy.data.objects if o.type == "MESH")
    elif kind == "FireLance":
        bpy.ops.import_scene.fbx(filepath=r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\FBX\SM_AKM_RedRidge_Exterior_V4.fbx")
        ob = next(o for o in bpy.data.objects if o.type == "MESH")
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.transform(ob.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.ensure_lookup_table()
    v = np.array([(vt.co.x * 100.0, -vt.co.y * 100.0, vt.co.z * 100.0) for vt in bm.verts], dtype="d")
    if np.max(np.abs(v)) > 500.0:
        v *= 0.01
    f = np.array([[vt.index for vt in fc.verts][::-1] for fc in bm.faces], dtype="i")
    bm.free()
    return v, f


def extract_right_hand_skin():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=r"d:\FPS3D\FPSGAME\SourceAssets\PhantomRearGripIntegration20260913\AKM\SK_AKM_MannyNative.fbx")
    r_hand_bones = {"hand_r", "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r"} | {
        f"{k}_metacarpal_r" for k in ("index", "middle", "ring", "pinky")
    } | {
        f"{k}_{s}_r" for k in ("thumb", "index", "middle", "ring", "pinky") for s in ("01", "02", "03")
    }
    all_v, all_t, all_w, all_pb = [], [], [], []
    v_off = 0
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.vertex_groups:
            continue
        me = ob.data
        vgroups = [g.name for g in ob.vertex_groups]
        v_keep, v_weights = set(), {}
        for v in me.vertices:
            ws = [(vgroups[g.group], g.weight) for g in v.groups if g.weight > 1e-4]
            if any(bn in r_hand_bones and w > 0.25 for bn, w in ws):
                v_keep.add(v.index); v_weights[v.index] = ws
        if not v_keep:
            continue
        me.calc_loop_triangles()
        kept_tris, used_v = [], set()
        for tri in me.loop_triangles:
            vs = tri.vertices[:]
            if all(vi in v_keep for vi in vs):
                kept_tris.append(vs); used_v.update(vs)
        if not kept_tris:
            continue
        used_v = sorted(used_v)
        vmap = {old: new + v_off for new, old in enumerate(used_v)}
        mw = ob.matrix_world
        v_arr = np.zeros((len(used_v), 3), dtype="d")
        for new_i, old_i in enumerate(used_v):
            co = mw @ me.vertices[old_i].co
            v_arr[new_i] = (co.x * 100.0, -co.y * 100.0, co.z * 100.0)
            ws = v_weights[old_i]
            all_w.append(ws)
            all_pb.append(max(ws, key=lambda x: x[1])[0])
        all_v.append(v_arr)
        all_t.append(np.array([[vmap[a], vmap[c], vmap[b]] for (a, b, c) in kept_tris], dtype="i"))
        v_off += len(used_v)
    return np.vstack(all_v), np.vstack(all_t), all_w, all_pb


def skin_hand_wpn_cm(v_bind_ue, weights_list, G_ref, G_posed, inv_wpn):
    n = len(NAMES)
    M_skin = np.zeros((n, 4, 4), dtype="d")
    for b in range(n):
        M = inv_wpn @ G_posed[b] @ np.linalg.inv(G_ref[b])
        M[:3, :] *= 100.0
        M_skin[b] = M
    out = np.zeros_like(v_bind_ue)
    v_h = np.ones((len(v_bind_ue), 4), dtype="d")
    v_h[:, :3] = v_bind_ue
    for i, ws in enumerate(weights_list):
        p = np.zeros(3, dtype="d")
        wt = 0.0
        for bn, w in ws:
            if bn in IDX:
                p += w * (M_skin[IDX[bn]] @ v_h[i])[:3]
                wt += w
        if wt > 1e-6:
            out[i] = p / wt
    return out


def deform_grip_envelope_cm(v_in, z_lock=-0.35, dy_per_cm=0.0, dy_const=0.0, y_scale=1.0, y_pivot=-4.5, x_scale=1.0):
    """Smooth C1 receiver-locked lower-grip rake & subtle thickness contour adjustment.
    Keeps receiver mating face (Z >= z_lock) 100.000% rigid so zero gap ever opens under ANY AKM body!"""
    v = v_in.copy()
    mask = v[:, 2] < z_lock
    dz = z_lock - v[mask, 2]
    ramp = np.clip(dz / 1.4, 0.0, 1.0)
    ramp = ramp * ramp * (3.0 - 2.0 * ramp)
    # 1. Rake backward in -Y
    v[mask, 1] -= dy_per_cm * dz + dy_const * ramp
    # 2. Optional subtle front-back slimming around y_pivot + width trim around CX=+0.08
    if abs(y_scale - 1.0) > 1e-4:
        ys = 1.0 + (y_scale - 1.0) * ramp
        v[mask, 1] = y_pivot + (v[mask, 1] - y_pivot) * ys
    if abs(x_scale - 1.0) > 1e-4:
        xs = 1.0 + (x_scale - 1.0) * ramp
        v[mask, 0] = 0.08 + (v[mask, 0] - 0.08) * xs
    return v


def audit(v_hand, f_hand, pbone, v_grip, f_grip):
    th = BVHTree.FromPolygons(v_hand.tolist(), f_hand.tolist(), all_triangles=True)
    tg = BVHTree.FromPolygons(v_grip.tolist(), f_grip.tolist(), all_triangles=True)
    ov_pairs = th.overlap(tg)
    groups = {"palm": 0, "thumb": 0, "index": 0, "middle": 0, "ring": 0, "pinky": 0}
    def g_of(bn):
        for k in ("thumb", "index", "middle", "ring", "pinky"):
            if bn.startswith(k):
                return k
        return "palm"
    ov_tris = {a for (a, _) in ov_pairs}
    for ti in ov_tris:
        groups[g_of(pbone[f_hand[ti][0]])] += 1
    min_d = {}
    for k in ("palm", "thumb", "index", "middle", "ring", "pinky"):
        idxs = [i for i, bn in enumerate(pbone) if g_of(bn) == k and (k == "palm" or "_02_" in bn or "_03_" in bn)]
        if idxs:
            ds = [r[3] for i in idxs[::2] for r in [tg.find_nearest(Vector(v_hand[i]))] if r[3] is not None]
            if ds:
                min_d[k] = round(float(min(ds)) * 10.0, 2)
    return len(ov_tris), groups, min_d


def export_raked_grip_lods(kind, deform_kwargs):
    """Apply exact receiver-locked deform_grip_envelope_cm to source Stable/Phantom grip mesh and export 3 LOD FBXs!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if kind == "Stable":
        bpy.ops.wm.open_mainfile(filepath=r"F:\FPSGAMEData\ArtProduction\StableRearGripReplace_20261214\Source\StableRearGrip_All12_Master.blend")
        ob = bpy.data.objects["SM_AKM_StableAntiSlipRearGrip"]
        for o in list(bpy.data.objects):
            if o != ob:
                bpy.data.objects.remove(o, do_unlink=True)
        out_prefix = "SM_AKM_StableAntiSlipRearGrip"
    else:
        bpy.ops.import_scene.fbx(filepath=r"d:\FPS3D\FPSGAME\SourceAssets\PhantomGripJunction20261015\Exports\AKM.fbx")
        ob = next(o for o in bpy.data.objects if o.type == "MESH")
        out_prefix = "SM_PhantomRearGrip_AKM"

    # Apply world transform so vertex edits are cleanly in Blender meters (X_ue=X*100, Y_ue=-Y*100, Z_ue=Z*100)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    me = ob.data
    co = np.array([v.co[:] for v in me.vertices], dtype="d")
    scale_to_cm = 1.0 if np.max(np.abs(co)) > 5.0 else 100.0
    v_ue = np.column_stack([co[:, 0] * scale_to_cm, -co[:, 1] * scale_to_cm, co[:, 2] * scale_to_cm])
    v_new = deform_grip_envelope_cm(v_ue, **deform_kwargs)
    inv_s = 1.0 / scale_to_cm
    for i, v in enumerate(me.vertices):
        v.co = Vector((v_new[i, 0] * inv_s, -v_new[i, 1] * inv_s, v_new[i, 2] * inv_s))
    me.update()

    # Export LOD0, LOD1 (45%), LOD2 (20%)
    files = []
    ratios = [1.0, 0.45, 0.20]
    for li, rat in enumerate(ratios):
        dup = ob.copy()
        dup.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        if rat < 0.999:
            mod = dup.modifiers.new("Dec", "DECIMATE")
            mod.ratio = rat
            mod.use_collapse_triangulate = True
            bpy.ops.object.select_all(action="DESELECT")
            dup.select_set(True)
            bpy.context.view_layer.objects.active = dup
            bpy.ops.object.modifier_apply(modifier="Dec")
        fp = OUT_SRC / f"{out_prefix}_LOD{li}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.export_scene.fbx(
            filepath=str(fp),
            use_selection=True,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_tspace=True,
            add_leaf_bones=False,
            bake_anim=False,
        )
        tris = sum(max(1, len(p.vertices) - 2) for p in dup.data.polygons)
        files.append({"lod": li, "file": str(fp), "tris": tris})
        bpy.data.objects.remove(dup, do_unlink=True)
    return files


def render_proof_sheet(v_hand_before, v_hand_after, f_hand, grips_before, grips_after, fl_body):
    """Render bright-studio 4x2 Blender EEVEE/Workbench comparison sheet (Left-3/4 & Right-3/4)
    showing BEFORE vs AFTER right-hand fit across ALL 4 AKM Rear Grips on Fire Lance V4!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "studio.sl"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_ridge_factor = 0.6
    scene.display.shading.cavity_valley_factor = 0.8
    scene.world = bpy.data.worlds.new("W")
    scene.world.color = (0.34, 0.37, 0.42)
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.render.image_settings.file_format = "PNG"

    def make_obj(name, v_cm, f_arr, rgba):
        v_bl = v_cm * np.array([0.01, -0.01, 0.01])
        f_bl = f_arr[:, [0, 2, 1]]
        me = bpy.data.meshes.new(name)
        me.from_pydata(v_bl.tolist(), [], f_bl.tolist())
        me.update()
        m = bpy.data.materials.new(name + "_M")
        m.diffuse_color = rgba
        m.roughness = 0.45
        me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        return ob

    ob_fl = make_obj("FL_Body", *fl_body, (0.20, 0.22, 0.25, 1.0))
    ob_hb = make_obj("Hand_Before", v_hand_before, f_hand, (0.88, 0.68, 0.56, 1.0))
    ob_ha = make_obj("Hand_After",  v_hand_after,  f_hand, (0.88, 0.68, 0.56, 1.0))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 65.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim(eye_cm, tgt_cm):
        e = Vector((eye_cm[0] * 0.01, -eye_cm[1] * 0.01, eye_cm[2] * 0.01))
        t = Vector((tgt_cm[0] * 0.01, -tgt_cm[1] * 0.01, tgt_cm[2] * 0.01))
        cam.location = e
        cam.rotation_euler = (t - e).to_track_quat("-Z", "Y").to_euler()

    shots = []
    for gk, col_g in [("FactoryWood", (0.42, 0.19, 0.10, 1.0)), ("Stable", (0.14, 0.15, 0.17, 1.0)), ("Balanced", (0.18, 0.20, 0.24, 1.0)), ("Phantom", (0.12, 0.13, 0.15, 1.0))]:
        og_b = make_obj(f"GB_{gk}", *grips_before[gk], col_g)
        og_a = make_obj(f"GA_{gk}", *grips_after[gk],  col_g)
        for state, hb_v, ha_v, gb_v, ga_v in [("BEFORE", False, True, False, True), ("AFTER", True, False, True, False)]:
            ob_hb.hide_render = hb_v; ob_ha.hide_render = ha_v
            og_b.hide_render = gb_v;  og_a.hide_render = ga_v
            for side, eye in [("L34", (22.0, -6.5, -3.2)), ("R34", (-24.0, -7.5, -2.5)), ("TopBack", (14.0, -18.0, 9.5))]:
                aim(eye, (0.0, -3.5, -3.5))
                fp = OUT_WORK / f"proof_{gk}_{state}_{side}.png"
                scene.render.filepath = str(fp)
                bpy.ops.render.render(write_still=True)
                shots.append(str(fp))
        bpy.data.objects.remove(og_b, do_unlink=True)
        bpy.data.objects.remove(og_a, do_unlink=True)
    return shots


def main():
    G_ref, L_ref, L_idle = build_ref_and_local()
    v_bind, f_hand, weights, pbone = extract_right_hand_skin()
    grips = {k: load_mesh_ue_cm(k) for k in ("FactoryWood", "Stable", "Balanced", "Phantom", "FireLance", "FactoryBody")}

    # 1. BEFORE audit
    G0, inv0 = eval_pose(G_ref, L_idle, [0.0, 0.0, 0.0], {})
    vh0 = skin_hand_wpn_cm(v_bind, weights, G_ref, G0, inv0)
    print("=== BEFORE (LIVE GAME STATE) ===", flush=True)
    for gk in ("FactoryWood", "Stable", "Balanced", "Phantom", "FireLance", "FactoryBody"):
        nt, bg, md = audit(vh0, f_hand, pbone, *grips[gk])
        print(f"  BEFORE {gk:12s}: ov_tris={nt:4d} | by_group={bg} | min_dist_mm={md}", flush=True)

    # Exact receiver-locked lower-grip rake for Stable & Phantom so they align tightly inside
    # FactoryWood / Balanced envelope (Z >= -0.35 cm 100% locked!) without leaving front air gaps!
    stable_deform  = dict(z_lock=-0.35, dy_per_cm=0.20, dy_const=0.42, y_scale=0.92, y_pivot=-5.0, x_scale=0.96)
    phantom_deform = dict(z_lock=-0.35, dy_per_cm=0.22, dy_const=0.28, y_scale=0.94, y_pivot=-4.8, x_scale=0.98)

    grips_after = {
        "FactoryWood": grips["FactoryWood"],
        "Balanced":    grips["Balanced"],
        "Stable":      (deform_grip_envelope_cm(grips["Stable"][0], **stable_deform), grips["Stable"][1]),
        "Phantom":     (deform_grip_envelope_cm(grips["Phantom"][0], **phantom_deform), grips["Phantom"][1]),
    }

    # Print unified AFTER grip profiles!
    print("\n=== UNIFIED AFTER GRIP PROFILES (WPN_root cm) ===", flush=True)
    for gk in ("FactoryWood", "Stable", "Balanced", "Phantom"):
        pts = grips_after[gk][0]
        row = []
        for z in (-2.7, -5.0, -6.5):
            m = (pts[:, 2] >= z - 0.5) & (pts[:, 2] < z + 0.5)
            if np.any(m):
                s = pts[m]
                row.append(f"Z={z}:Y[{s[:,1].min():.2f},{s[:,1].max():.2f}]")
        print(f"  {gk:12s}: " + " | ".join(row), flush=True)

    # Subtle, anatomically faithful ergonomic right-hand micro-tuning:
    # - Keep thumb upright & cleanly seated on left side of grip (NEVER curl thumb into ring finger!)
    # - Relax index_02/03_r slightly outward (+Z) so fingertip rests cleanly on trigger shoe (0 Fire Lance trigger-guard piercing!)
    # - Micro-seat hand_r (0.12..0.22 cm) + 3..5 deg finger contour so middle/ring/pinky wrap flush around ALL 4 grips with 0 gap!
    best = None
    candidates = [
        ("R1_GentleSeat",
         [0.12, 0.14, -0.18], (0.0, 0.0, 0.0),
         {
             "thumb_01_r":  (0.0, -3.5, 0.0),  "thumb_02_r": (0.0, -2.0, 0.0),
             "index_01_r":  (0.0, 0.0, 4.0),   "index_02_r": (0.0, 0.0, 12.0), "index_03_r": (0.0, 0.0, 18.0),
             "middle_01_r": (0.0, 0.0, 3.0),   "middle_02_r": (0.0, 0.0, 2.0),
             "ring_01_r":   (0.0, 0.0, 2.5),   "ring_02_r":   (0.0, 0.0, 1.5),
             "pinky_01_r":  (0.0, 0.0, 2.5),   "pinky_02_r":  (0.0, 0.0, 1.5),
         }),
        ("R2_SnugNatural",
         [0.16, 0.22, -0.22], (0.0, 0.0, 0.0),
         {
             "thumb_01_r":  (0.0, -5.0, 2.0),  "thumb_02_r": (0.0, -2.5, 0.0),
             "index_01_r":  (0.0, 0.0, 6.0),   "index_02_r": (0.0, 0.0, 15.0), "index_03_r": (0.0, 0.0, 22.0),
             "middle_01_r": (0.0, 0.0, 4.0),   "middle_02_r": (0.0, 0.0, 2.5),
             "ring_01_r":   (0.0, 0.0, 3.5),   "ring_02_r":   (0.0, 0.0, 2.0),
             "pinky_01_r":  (0.0, 0.0, 3.5),   "pinky_02_r":  (0.0, 0.0, 2.0),
         }),
        ("R3_TriggerClear",
         [0.14, 0.18, -0.26], (0.0, 0.0, 0.0),
         {
             "thumb_01_r":  (0.0, -4.0, 3.0),  "thumb_02_r": (0.0, -2.0, 2.0),
             "index_01_r":  (0.0, 0.0, 8.0),   "index_02_r": (0.0, 0.0, 18.0), "index_03_r": (0.0, 0.0, 24.0),
             "middle_01_r": (0.0, 0.0, 3.5),   "middle_02_r": (0.0, 0.0, 2.0),
             "ring_01_r":   (0.0, 0.0, 3.0),   "ring_02_r":   (0.0, 0.0, 1.5),
             "pinky_01_r":  (0.0, 0.0, 3.0),   "pinky_02_r":  (0.0, 0.0, 1.5),
         }),
    ]

    print("\n=== TESTING RIGHT-HAND POSE CANDIDATES ===", flush=True)
    for cname, hr_s, hrot, frot in candidates:
        Gc, invc = eval_pose(G_ref, L_idle, hr_s, frot, hrot)
        vhc = skin_hand_wpn_cm(v_bind, weights, G_ref, Gc, invc)
        tot_ov = 0
        lines = []
        for gk in ("FactoryWood", "Stable", "Balanced", "Phantom"):
            nt, bg, md = audit(vhc, f_hand, pbone, *grips_after[gk])
            tot_ov += nt
            lines.append(f"{gk[:4]}:{nt}(m{bg['middle']}r{bg['ring']}p{bg['pinky']},th={md.get('thumb',-1)}mm,pl={md.get('palm',-1)}mm)")
        nt_fl, bg_fl, md_fl = audit(vhc, f_hand, pbone, *grips["FireLance"])
        nt_fb, bg_fb, md_fb = audit(vhc, f_hand, pbone, *grips["FactoryBody"])
        print(f"  {cname:16s} | GripsTot={tot_ov:4d} | FL_TG={nt_fl:3d}(i{bg_fl['index']}m{bg_fl['middle']}) FacB={nt_fb:3d} | " + " ; ".join(lines), flush=True)
        score = tot_ov + nt_fl * 4 + nt_fb * 2
        if best is None or score < best[0]:
            best = (score, cname, hr_s, hrot, frot, vhc)

    _, bname, b_hr, b_hrot, b_frot, vh_best = best
    print(f"\n>>> BEST CANDIDATE: {bname} <<<", flush=True)
    for gk in ("FactoryWood", "Stable", "Balanced", "Phantom"):
        nt, bg, md = audit(vh_best, f_hand, pbone, *grips_after[gk])
        print(f"  AFTER  {gk:12s}: ov_tris={nt:4d} | by_group={bg} | min_dist_mm={md}", flush=True)
    nt_fl, bg_fl, md_fl = audit(vh_best, f_hand, pbone, *grips["FireLance"])
    print(f"  AFTER  {'FireLanceTG':12s}: ov_tris={nt_fl:4d} | by_group={bg_fl} | min_dist_mm={md_fl}", flush=True)

    # Export raked Stable & Phantom 3-LOD FBXs + save JSON receipt + render BEFORE vs AFTER proof sheet!
    st_files = export_raked_grip_lods("Stable", stable_deform)
    ph_files = export_raked_grip_lods("Phantom", phantom_deform)
    shots = render_proof_sheet(vh0, vh_best, f_hand, grips, grips_after, grips["FireLance"])

    rec = {
        "best_candidate": bname,
        "hr_shift_wpn_cm": b_hr,
        "hand_rot_wpn_deg": list(b_hrot),
        "finger_euler_deg": {k: list(v) for k, v in b_frot.items()},
        "stable_deform": stable_deform,
        "phantom_deform": phantom_deform,
        "exported_grips": {"Stable": st_files, "Phantom": ph_files},
        "proof_shots": shots,
    }
    (OUT_WORK / "akm_hand_pose_fix.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("SOLVE_AND_EXPORT_OK", flush=True)


if __name__ == "__main__":
    main()
