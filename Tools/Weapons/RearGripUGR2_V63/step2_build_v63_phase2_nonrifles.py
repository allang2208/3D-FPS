r"""Production Step 2 (V6.3): Build ALL 4 Phase-2 Non-Rifle SkeletalMeshes (M249, PKM, LMG-201, Saiga 12K)
with Approved V6.3 Clean Rounded-Rectangular Beveled Trigger Guard + Unified Pure Classic Forged Crescent Trigger
+ Class-A C² Stock Grip Convergence (preserving Saiga 12K's 0-poly slots [0..3] -> [4,5] bare arms & 21/21 morphs!)
AND upgrade `SM_M24_AdvancedFront_ForIndependentGrip` to V6.3 clean stepped rectangular guard!
(`SK_M24_MotionV9` & `SM_M24_m24_advanced_action` are NEVER touched — 100% SHA-256 preserved!)
"""
import json, os, sys, time
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector

RIFLE_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_Rifles")
V63_TOOLS   = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_V63")
for p in (str(RIFLE_TOOLS), str(V63_TOOLS)):
    if p not in sys.path: sys.path.insert(0, p)

from step2_build_all18_rifles_blender import (
    L_HW_REAR, L_HW_FRONT, L_Y_REAR, L_R_REAR, CAP_UV,
    compose_mount, load_source_grip_fbx, export_ue_bin,
)
from ugr2_cnc_guard_builder_v2 import quat_to_mat3
from ugr2_smooth_conformal import make_c2_conformal_grip_deformer, smootherstep5
from ugr2_v63_core import build_v63_rectangular_guard, build_v63_crescent_trigger

t0 = time.time()
P2_WORK  = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Phase2")
V63_WORK = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_V63")
MESH_DIR = V63_WORK / "Meshes"
FBX_DIR  = V63_WORK / "Phase2FBX"
for d in (MESH_DIR, FBX_DIR):
    d.mkdir(parents=True, exist_ok=True)

P2_MAN = json.loads((P2_WORK / "phase2_export_manifest.json").read_text(encoding="utf-8"))


def append_part_to_bm(bm, part_ob, wpn_to_ob, mat_idx: int, vg_idx_target: int, dvert_lay, uv_layers, sk_layers):
    pme = part_ob.data; puv = pme.uv_layers[0].data
    vmap = {}
    for vi, pv in enumerate(pme.vertices):
        co_ob = wpn_to_ob @ pv.co
        nv = bm.verts.new(co_ob); nv[dvert_lay][vg_idx_target] = 1.0
        for skl in sk_layers: nv[skl] = co_ob
        vmap[vi] = nv
    added = 0
    for poly in pme.polygons:
        try:
            nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
            nf.material_index = mat_idx; nf.smooth = True
            for lp, li in zip(nf.loops, poly.loop_indices):
                for uvl in uv_layers: lp[uvl].uv = puv[li].uv
            added += 1
        except ValueError:
            pass
    bpy.data.objects.remove(part_ob, do_unlink=True)
    return added


def build_v63_phase2_sk(spec: dict):
    key = spec["key"]
    info = P2_MAN["skeletal"][key]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.fbx(filepath=info["fbx_path"], use_anim=False)

    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    me  = ob.data
    n_sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0

    bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    loc_w, rot_w, _ = bm_wpn.decompose()
    wpn_ortho = rot_w.to_matrix().to_4x4(); wpn_ortho.translation = loc_w
    ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
    wpn_to_ob = ob_to_wpn.inverted()

    vg_idx = {g.name: g.index for g in ob.vertex_groups}
    wr_i = vg_idx["WPN_root"]
    trig_bone_name = spec.get("trigger_bone", "WPN_Trigger")
    wt_i = vg_idx.get(trig_bone_name, -1)
    assert wt_i >= 0, f"Missing trigger bone {trig_bone_name} on {key}!"

    pts_ue = np.zeros((len(me.vertices), 3), dtype=np.float64)
    is_wr  = np.zeros(len(me.vertices), dtype=bool)
    is_wt  = np.zeros(len(me.vertices), dtype=bool)
    for v in me.vertices:
        pl = ob_to_wpn @ v.co
        pts_ue[v.index] = (pl.x * 100.0, -pl.y * 100.0, pl.z * 100.0)
        for g in v.groups:
            if g.weight > 0.5:
                if g.group == wr_i: is_wr[v.index] = True
                elif g.group == wt_i: is_wt[v.index] = True

    mount = spec["mount"]
    R = quat_to_mat3(mount["q"]); S = np.array(mount["s"], dtype=np.float64); T = np.array(mount["t"], dtype=np.float64)
    loc_all = ((pts_ue - T) @ R) / S

    fg_mi = set(spec["fg_slot_indices"])
    protect_slots = set(spec.get("protect_slot_indices", []))
    del_rule = spec["delete_old_guard"]
    tmode = spec.get("delete_trigger_mode", "wt_all")
    y_t_max = spec.get("wt_loc_y_max", 99.0)
    z_t_max = spec.get("wt_loc_z_max", 99.0)

    del_guard_faces = set()
    del_trig_faces  = set()
    for p in me.polygons:
        vs = list(p.vertices)
        if p.material_index in fg_mi or p.material_index in protect_slots:
            continue
        fc_ue  = pts_ue[vs].mean(axis=0)
        fc_loc = loc_all[vs].mean(axis=0)

        if tmode == "wt_all" and any(is_wt[vi] for vi in vs):
            del_trig_faces.add(p.index); continue
        elif tmode == "wt_bounded" and any(is_wt[vi] for vi in vs):
            if (fc_loc[1] <= y_t_max) and (fc_loc[2] <= z_t_max):
                del_trig_faces.add(p.index); continue

        if all(is_wr[vi] for vi in vs) and not any(is_wt[vi] for vi in vs):
            in_main = (del_rule["y_min"] <= fc_ue[1] <= del_rule["y_max"]
                       and del_rule.get("z_min", -99.0) <= fc_ue[2] <= del_rule["z_max"]
                       and abs(fc_ue[0] - del_rule.get("x_center", 0.0)) <= del_rule["x_abs_max"])
            extra_rule = spec.get("delete_old_guard_extra")
            in_extra = (extra_rule is not None
                        and extra_rule["y_min"] <= fc_ue[1] <= extra_rule["y_max"]
                        and extra_rule.get("z_min", -99.0) <= fc_ue[2] <= extra_rule["z_max"]
                        and abs(fc_ue[0] - extra_rule.get("x_center", 0.0)) <= extra_rule["x_abs_max"])
            in_loc = any(
                (lr["y_min"] <= fc_loc[1] <= lr["y_max"]
                 and lr["z_min"] <= fc_loc[2] <= lr["z_max"]
                 and abs(fc_loc[0]) <= lr["x_abs_max"])
                for lr in spec.get("delete_old_guard_loc", ())
            )
            if in_main or in_extra or in_loc:
                del_guard_faces.add(p.index)

    rebake_keys = {k.strip() for k in os.environ.get("V63_REBAKE_KEYS", "").split(",") if k.strip()}
    g_ob, g_tex = build_v63_rectangular_guard(spec, force_rebake=(spec["tex_key"] in rebake_keys))
    # Reuse already-baked shared 1K trigger PBRs from Step 1 (or bake if requested/missing!)
    tpal_k = spec["trigger_cfg"].get("pal", "trig_dlc_dark")
    t_ob, t_tex = build_v63_crescent_trigger(spec, force_rebake=(tpal_k in rebake_keys))

    orig_mat_count = len(me.materials)
    me.materials.append(bpy.data.materials.get(spec["mat_name"]) or bpy.data.materials.new(spec["mat_name"]))
    g_mat_idx = len(me.materials) - 1
    me.materials.append(bpy.data.materials.get(t_tex["mat_name"]) or bpy.data.materials.new(t_tex["mat_name"]))
    t_mat_idx = len(me.materials) - 1

    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    dvert_lay = bm.verts.layers.deform.verify()
    uv_layers = list(bm.loops.layers.uv); sk_layers = list(bm.verts.layers.shape)

    # Class-A C² Smooth Conformal Convergence of built-in STOCK ("标准") factory rear grip
    stk_moved = 0
    stk_cfg = spec.get("converge_stock_grip")
    if stk_cfg and fg_mi:
        fg_verts = sorted({vi for p in me.polygons if p.material_index in fg_mi for vi in p.vertices if not is_wt[vi]})
        if fg_verts:
            out_pts = loc_all[fg_verts].copy()
            z_crown_lift = stk_cfg.get("z_crown_lift", 0.0)
            if z_crown_lift > 1e-4:
                out_pts[:, 2] += z_crown_lift * smootherstep5(-1.80, -0.05, out_pts[:, 2])
            z_top_max = stk_cfg.get("z_top_max", 0.010)
            z_max_nat = float(out_pts[:, 2].max())
            if z_max_nat > z_top_max + 0.004:
                z_anchor = -2.00
                sz_top = (z_top_max - z_anchor) / max(z_max_nat - z_anchor, 0.5)
                wz_z = smootherstep5(z_anchor, z_max_nat, out_pts[:, 2])
                out_pts[:, 2] = out_pts[:, 2] * (1.0 - wz_z) + (z_anchor + (out_pts[:, 2] - z_anchor) * sz_top) * wz_z
            deform_stk, _ = make_c2_conformal_grip_deformer(
                out_pts, z_blend_bot=stk_cfg.get("z_blend_bot", -4.60),
                z_ear_bot=max(spec.get("guard_z_bot", -3.45), -3.55), z_env_lo=-1.05,
                hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, y_front_tgt=+0.02, r_rear=L_R_REAR,
            )
            out_pts = deform_stk(out_pts)
            new_w = (out_pts * S) @ R.T + T
            for idx_f, vi in enumerate(fg_verts):
                if np.linalg.norm(new_w[idx_f] - pts_ue[vi]) > 1e-4:
                    v = bm.verts[vi]; nw = new_w[idx_f]
                    new_ob = wpn_to_ob @ Vector((float(nw[0])*0.01, -float(nw[1])*0.01, float(nw[2])*0.01))
                    delta = new_ob - v.co; v.co = new_ob
                    for skl in sk_layers: v[skl] = v[skl] + delta
                    stk_moved += 1

    all_del = [bm.faces[fi] for fi in (del_guard_faces | del_trig_faces) if fi < len(bm.faces)]
    if all_del:
        bmesh.ops.delete(bm, geom=all_del, context="FACES")

    add_g = append_part_to_bm(bm, g_ob, wpn_to_ob, g_mat_idx, wr_i, dvert_lay, uv_layers, sk_layers)
    add_t = append_part_to_bm(bm, t_ob, wpn_to_ob, t_mat_idx, wt_i, dvert_lay, uv_layers, sk_layers)

    # Preserve 0-polygon legacy slots (CRITICAL for Saiga 12K slots 0..3 -> keeps [4,5] bare arms exact!)
    used_mis = {f.material_index for f in bm.faces}
    for mi in range(orig_mat_count):
        if mi not in used_mis:
            ax, ay, az = spec.get("empty_slot_anchor_ue", (0.0, 4.0, 3.0))
            dx = (mi - 1.5) * 0.08
            av = []
            for px, py, pz in ((ax+dx, ay, az), (ax+dx+0.05, ay, az), (ax+dx, ay+0.05, az)):
                co_ob = wpn_to_ob @ Vector((px*0.01, -py*0.01, pz*0.01))
                nv = bm.verts.new(co_ob); nv[dvert_lay][wr_i] = 1.0
                for skl in sk_layers: nv[skl] = co_ob
                av.append(nv)
            nf = bm.faces.new(av); nf.material_index = mi; nf.smooth = False
            for lp in nf.loops:
                for uvl in uv_layers: lp[uvl].uv = CAP_UV

    bm.to_mesh(me); bm.free(); me.update()
    n_sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    assert n_sk_after == n_sk_before, f"SHAPE KEY LOSS on {key}: {n_sk_after} != {n_sk_before}!"

    for o in bpy.data.objects: o.select_set(False)
    arm.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = arm
    fbx_out = FBX_DIR / f"{key}_v63.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    print(f"V63_P2SK {key:10s}: delG={len(del_guard_faces):4d} delT={len(del_trig_faces):4d} addG={add_g:4d} addT={add_t:4d} stk={stk_moved:4d} sk={n_sk_after}/{n_sk_before} mats={len(me.materials)}", flush=True)
    return {
        "key": key, "ue_path": info["ue_path"], "skeleton": info["skeleton"],
        "lod_settings": info["lod_settings"], "fbx_out": str(fbx_out),
        "expected_morphs": n_sk_before, "expected_bones": info["num_bones"],
        "trigger_bone": trig_bone_name, "guard_tex": g_tex, "trig_tex": t_tex,
        "mount": mount, "orig_materials": info["materials"],
    }


def build_v63_m24_adv_front():
    """Upgrade ONLY `SM_M24_AdvancedFront_ForIndependentGrip` to V6.3 clean stepped rectangular guard!"""
    m24_mount = compose_mount(0.00, -4.60, +8.40, yaw_z=180.0, sx=1.00, sy=1.00, sz=1.00)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(P2_MAN["static"]["m24_adv_front"]["fbx_path"], "SM_M24_AdvancedFront_ForIndependentGrip")
    me = ob.data; me.calc_loop_triangles()
    pts_ue = np.array([(v.co.x*100.0, -v.co.y*100.0, v.co.z*100.0) for v in me.vertices], dtype=np.float64)

    del_idx = {
        p.index for p in me.polygons
        if (-11.35 <= pts_ue[list(p.vertices)].mean(axis=0)[1] <= -5.50)
        and (pts_ue[list(p.vertices)].mean(axis=0)[2] <= 5.35)
        and (abs(pts_ue[list(p.vertices)].mean(axis=0)[0]) <= 1.25)
    }

    m24_spec = {
        "key": "m24_adv_front", "guard_style": "m24_esr24m_graphite", "tex_key": "m24_esr24m_graphite",
        "mat_name": "MI_UGR2_M24_ESR24M", "mount": m24_mount,
        "m24_stepped": True, "guard_y_front": 6.72, "guard_z_top": 0.24, "guard_z_bot": -6.38, "guard_front_z_top": -1.55,
        "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.06, "mag_hw": 0.90,
        "collar_h": 0.24, "collar_top_hw_r": 1.06, "collar_top_hw_f": 1.06, "collar_top_yr": -3.45,
        "seal_ceiling": False,
    }
    g_ob, g_tex = build_v63_rectangular_guard(m24_spec, force_rebake=False)

    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    lnx = bm.loops.layers.float.new("cnx"); lny = bm.loops.layers.float.new("cny"); lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z; li += 1
    del_faces = [bm.faces[fi] for fi in del_idx if fi < len(bm.faces)]
    if del_faces: bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    me.materials.append(bpy.data.materials.new("M_UGR2_TriggerGuard")); g_mi = len(me.materials) - 1
    uv_layers = list(bm.loops.layers.uv)
    pme = g_ob.data; pme.calc_loop_triangles()
    puv = pme.uv_layers[0].data
    pn  = [Vector(n.vector).normalized() for n in pme.corner_normals]
    vmap = {vi: bm.verts.new(pv.co) for vi, pv in enumerate(pme.vertices)}
    added = 0
    for poly in pme.polygons:
        try:
            nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
            nf.material_index = g_mi; nf.smooth = True
            for lp, lidx in zip(nf.loops, poly.loop_indices):
                nv = pn[lidx]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
                for uvl in uv_layers: lp[uvl].uv = puv[lidx].uv
            added += 1
        except ValueError:
            pass
    bpy.data.objects.remove(g_ob, do_unlink=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    out_n = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            vv = Vector((lp[lnx], lp[lny], lp[lnz]))
            out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
    bm.loops.layers.float.remove(lnx); bm.loops.layers.float.remove(lny); bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(out_n)
    orig_slots = [m["slot"] for m in P2_MAN["static"]["m24_adv_front"]["materials"]]
    bin_path = MESH_DIR / "SM_M24_AdvancedFront_V63.bin"
    meta = export_ue_bin(ob, bin_path, orig_slots + ["M_UGR2_TriggerGuard"])
    print(f"V63_M24  m24_adv_front: del={len(del_faces):4d} add={added:4d} tris={meta['triangles']} slots={len(orig_slots)+1}", flush=True)
    return {
        "ue_path": P2_MAN["static"]["m24_adv_front"]["ue_path"],
        "bin": str(bin_path), "mount": m24_mount,
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in P2_MAN["static"]["m24_adv_front"]["materials"]]
                     + [("M_UGR2_TriggerGuard", "/Game/Weapons/RearGripUGR2/Materials/MI_UGR2_M24_ESR24M")],
        "guard_tex": g_tex, "meta": meta,
    }


def main():
    P2_SPECS = [
        {
            "key": "m249", "guard_style": "m249_parksteel", "tex_key": "m249_parksteel", "mat_name": "MI_UGR2_M249_ParkSteel",
            "trigger_bone": "PKM_Trigger", "fg_slot_indices": [16],
            "protect_slot_indices": [i for i, m in enumerate(P2_MAN["skeletal"]["m249"]["materials"]) if any(w in m["slot"].lower() for w in ("box", "belt", "bullet", "ammo", "mag"))],
            "mount": compose_mount(+0.06, +2.75, +1.50, roll_y=-5.00, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 2.55, "y_max": 8.40, "z_min": -2.60, "z_max": 1.05, "x_center": 0.06, "x_abs_max": 1.15},
            "delete_old_guard_loc": [
                {"y_min": 0.40, "y_max": 5.45, "z_min": -3.80, "z_max": -0.02, "x_abs_max": 1.08},
                {"y_min": 0.50, "y_max": 4.40, "z_min": -3.80, "z_max": +0.25, "x_abs_max": 0.95},
                {"y_min": -6.00, "y_max": -3.40, "z_min": -1.20, "z_max": -0.03, "x_abs_max": 1.35},
            ],
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.55, "guard_z_top": 0.50, "guard_z_bot": -3.88, "front_embed": 0.26,
            "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.90, "seal_ceiling": False,
            "converge_stock_grip": {"z_top_max": 0.010, "z_blend_bot": -4.60},
            "trigger_cfg": {"y_c": 2.55, "z_top": +0.48, "z_tip": -3.02, "pal": "trig_dlc_dark"},
        },
        {
            "key": "pkm", "guard_style": "pkm_sovietsteel", "tex_key": "pkm_sovietsteel", "mat_name": "MI_UGR2_PKM_SovietSteel",
            "trigger_bone": "PKM_Trigger", "fg_slot_indices": [10],
            "protect_slot_indices": [i for i, m in enumerate(P2_MAN["skeletal"]["pkm"]["materials"]) if any(w in m["slot"].lower() for w in ("box", "belt", "ammo", "mag", "safety"))],
            "mount": compose_mount(0.00, +2.05, +1.95, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 1.85, "y_max": 7.65, "z_min": -2.35, "z_max": 2.65, "x_center": 0.00, "x_abs_max": 0.85},
            "delete_old_guard_extra": {"y_min": 1.85, "y_max": 9.05, "z_min": -2.35, "z_max": 1.75, "x_center": 0.00, "x_abs_max": 1.22},
            "delete_old_guard_loc": [
                {"y_min": 6.80, "y_max": 8.05, "z_min": -3.20, "z_max": -1.00, "x_abs_max": 0.85},
            ],
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.55, "guard_z_top": 0.96, "guard_z_bot": -3.95, "front_embed": 0.24,
            "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.06, "mag_hw": 0.88,
            "collar_h": 0.92, "collar_top_hw_r": 1.06, "collar_top_hw_f": 1.06, "collar_top_yr": -3.45,
            "upper_bridge_h": 0.92,
            "converge_stock_grip": {"z_top_max": 0.010, "z_blend_bot": -4.80},
            "trigger_cfg": {"y_c": 2.60, "z_top": +0.55, "z_tip": -3.05, "pal": "trig_soviet_blued"},
        },
        {
            "key": "lmg201", "guard_style": "lmg201_billet", "tex_key": "lmg201_billet", "mat_name": "MI_UGR2_LMG201_Billet",
            "trigger_bone": "WPN_Trigger", "fg_slot_indices": [7],
            "protect_slot_indices": [i for i, m in enumerate(P2_MAN["skeletal"]["lmg201"]["materials"]) if any(w in m["slot"].lower() for w in ("magazine", "cloth", "feed", "belt"))],
            "mount": compose_mount(+0.08, +1.46, -0.58, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 1.00, "y_max": 8.25, "z_min": -4.40, "z_max": -0.52, "x_center": 0.08, "x_abs_max": 1.10},
            "delete_old_guard_extra": {"y_min": 1.90, "y_max": 6.45, "z_min": -0.55, "z_max": +0.02, "x_center": 0.08, "x_abs_max": 0.92},
            "delete_old_guard_loc": [
                {"y_min": 0.45, "y_max": 4.30, "z_min": -3.60, "z_max": +0.74, "x_abs_max": 0.78},
            ],
            "delete_trigger_mode": "wt_bounded", "wt_loc_y_max": 99.0, "wt_loc_z_max": 1.55,
            "guard_y_front": 5.15, "guard_z_top": 0.95, "guard_z_bot": -3.52, "front_embed": 0.24,
            "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.88, "collar_h": 0.48, "seal_ceiling": False,
            "converge_stock_grip": {"z_top_max": 0.16, "z_crown_lift": 0.20, "z_blend_bot": -4.60},
            "trigger_cfg": {"x_c": -0.09, "y_c": 4.81, "z_top": +1.95, "z_tip": -1.66, "pal": "trig_dlc_dark"},
        },
        {
            "key": "saiga12k", "guard_style": "saiga12k_forged", "tex_key": "saiga12k_forged", "mat_name": "MI_UGR2_Saiga12K_Forged",
            "trigger_bone": "WPN_Trigger", "fg_slot_indices": [11], "protect_slot_indices": [9, 10],
            "mount": compose_mount(+0.08, -0.87, +0.65, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -0.95, "y_max": 6.40, "z_min": -2.90, "z_max": 0.50, "x_center": 0.08, "x_abs_max": 0.98},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.65, "guard_z_top": 0.42, "guard_z_bot": -3.35, "front_embed": 0.22,
            "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86, "seal_ceiling": False,
            "converge_stock_grip": {"z_top_max": 0.010, "z_blend_bot": -4.60},
            "trigger_cfg": {"x_c": -0.09, "y_c": 4.99, "z_top": +1.44, "z_tip": -1.48, "pal": "trig_soviet_blued"},
        },
    ]

    sk_rows = [build_v63_phase2_sk(sp) for sp in P2_SPECS]
    m24_row = build_v63_m24_adv_front()

    reg = {
        "standard": "UGR-2_V63_Phase2_NonRifles_CleanRectGuard_CrescentTrigger",
        "skeletal": sk_rows,
        "m24_adv_front": m24_row,
    }
    (V63_WORK / "v63_phase2_registry.json").write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nV63_STEP2_PHASE2_COMPLETE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
