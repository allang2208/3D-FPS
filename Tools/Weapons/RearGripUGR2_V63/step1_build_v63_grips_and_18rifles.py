r"""Production Step 1 (V6.3):
  1. Copy/package ALL 6 Universal UGR-2 Grips — upgrading `SM_UGR2_PhantomSL` to the all-new pure hard-surface CAD
     PHANTOM-SL V3.1 (2K Billet + 1K Rubber) AND `SM_UGR2_Balanced` to the zero-black-cave contoured gapper version!
  2. Build ALL 18 Rifle SkeletalMeshes (M4A1 x3, HK416 x3, M16A2 x3, QBZ-191 x3, AKM x3, A762 x3) with:
     - Approved V6.3 Clean Rounded-Rectangular Beveled Trigger Guard ("干净长方形包边护圈") + 2K matte Cycles PBR
     - Approved V6.3 Unified Pure Classic Forged Crescent Trigger ("纯净经典月牙扳机", bound 1.0 to WPN_Trigger)
     - 100% preserved morph targets, 100% preserved arm-hiding material slot indices, AND lossless preservation of
       `SK_AKM_BlackFalcon_FactoryIrons` clean Soviet top rail + `SK_M16_DawnVerdict_Manny` V2 `MI_LegIron_M16Dawn`!
  3. Build BOTH FireLance Exterior StaticMeshes (`SM_AKM_RedRidge_Exterior` & `SM_AKM_RedRidge_OpticClear`) starting
     strictly from V5_LOD0 (preserving `MI_LegIron_AKMFireLance`!) with V6.3 rectangular guard + crescent trigger!
"""
import json, math, os, re, shutil, sys, time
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
    slice_top_and_shift, apply_jacobian_deform_ue, append_mesh_parts,
    build_hidden_interlock_core, sample_upper_body_uv, _get_co_ue,
)
from ugr2_cnc_guard_builder_v2 import quat_to_mat3
from ugr2_smooth_conformal import (
    make_c2_conformal_grip_deformer, taubin_fair_upper_collar_ue,
    recompute_clean_collar_normals, smootherstep5,
)
from ugr2_v63_core import (
    TEX_V63_DIR, build_v63_rectangular_guard, build_v63_crescent_trigger,
)

t0 = time.time()
P1_WORK    = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Rifles")
V63_WORK   = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_V63")
MESH_DIR   = V63_WORK / "Meshes"
FBX_DIR    = V63_WORK / "RiflesFBX"
for d in (MESH_DIR, FBX_DIR):
    d.mkdir(parents=True, exist_ok=True)

P1_EXP     = json.loads((P1_WORK / "rifles_export_manifest.json").read_text(encoding="utf-8"))
P1_AUD     = json.loads((P1_WORK / "rifles_geometry_audit.json").read_text(encoding="utf-8"))
P1_REG     = json.loads((P1_WORK / "ugr2_rifles_registry.json").read_text(encoding="utf-8"))
PHV3_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_CleanV4_M4Pilot\PhantomV3_CAD")
PHV3_MAN   = json.loads((PHV3_DIR / "phantom_v3_manifest.json").read_text(encoding="utf-8"))
V4_GRIP_DIR = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_CleanV4_M4Pilot\Grips")
IRON_FBX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225\FBX")
PHV3_SRC_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Textures_PhantomV3_CAD")
PHV3_SRC_TEX.mkdir(parents=True, exist_ok=True)


def _build_polished_qbz_grips():
    """Rebuild SM_UGR2_QBZ191_Obsidian (closing the 2.4 mm front crevice below the orange strip)
    & SM_UGR2_QBZ191_Argent (bolstering narrow 0.76 -> 0.91 cm front neck around the 0.80 cm guard rear leg)."""
    out = {}
    UE_GRIP_DIR = "/Game/Weapons/RearGripUGR2/Grips"

    # 1) SM_UGR2_QBZ191_Obsidian: bring recessed straight front spine (Y=-0.36..-0.52 over Z=[-2.50,0]) cleanly forward to Y=+0.01!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(P1_EXP["grips"]["qbz_obsidian"]["fbx_path"], "SM_UGR2_QBZ191_Obsidian")
    slice_top_and_shift(ob, 1.860, (-0.07, -1.445, -1.852), cap_mat_idx=0)
    taubin_fair_upper_collar_ue(
        ob, z_lo_ue=-2.25, z_hi_ue=-0.08, y_min_ue=-3.25, y_max_ue=-0.40,
        iterations=18, lam=0.42, mu=-0.43, recompute_normals_crease_deg=42.0,
    )
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-4.40, z_ear_bot=-3.45, z_env_lo=-0.85, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)

    # Smooth C² front-spine seating pass: pulls recessed front wall (Y=-0.36..-0.52) cleanly onto Y=+0.010 down to Z=-2.75!
    arr0 = _get_co_ue(ob)
    def obs_front_seal(pts):
        p = np.asarray(pts, dtype=np.float64)
        x, y, z = p[:, 0].copy(), p[:, 1].copy(), p[:, 2].copy()
        # Measure smooth forward shift needed along upper front spine (Z=[-2.60, 0.00]: +0.50 cm, tapering smoothly out by Z=-3.55)
        wz_upper = smootherstep5(-3.35, -2.15, z)
        # Keep the Z=-2.60 finger shelf from overshooting +0.010 via soft ceiling!
        wy_f = smootherstep5(-2.85, -0.55, y)
        y_pull = y + 0.52 * wz_upper * wy_f
        # Smooth C² ceiling at Y = +0.012 along the entire guard rear leg (Z > -3.45)
        wz_ear = smootherstep5(-3.90, -3.20, z)
        over = y_pull - 0.012
        y_new = y_pull - np.maximum(0.0, over) * smootherstep5(-0.02, 0.08, over) * wz_ear
        # Ensure front neck half-width stays <= 0.935 cm (never overhangs receiver/guard)
        w_fr = smootherstep5(-1.50, -0.10, y_new) * wz_ear
        ax = np.abs(x)
        over_x = np.maximum(0.0, ax - 0.935)
        x_new = x - np.sign(x) * over_x * smootherstep5(-0.01, 0.06, over_x) * w_fr
        return np.column_stack([x_new, y_new, z])

    apply_jacobian_deform_ue(ob, obs_front_seal)
    recompute_clean_collar_normals(ob, z_lo_ue=-3.80, crease_deg=42.0)
    arr_obs = _get_co_ue(ob)
    for z0 in (-0.4, -1.2, -2.0, -2.8):
        sl = arr_obs[(arr_obs[:,2]<=z0+0.4)&(arr_obs[:,2]>=z0)]
        fr = sl[sl[:,1]>=sl[:,1].max()-0.7] if len(sl) else sl
        if len(sl): print(f"  POLISHED_OBS Z=[{z0:+.1f},{z0+0.4:+.1f}]: Ymax={sl[:,1].max():+.3f} front|X|={np.abs(fr[:,0]).max():.3f}", flush=True)
    uv_s = sample_upper_body_uv(ob, 0)
    append_mesh_parts(ob, build_hidden_interlock_core("_obs", "M_Obsidian_C"), [0, 0], uv_fill=uv_s)
    slots_obs = [m["slot"] for m in P1_EXP["grips"]["qbz_obsidian"]["materials"]]
    bin_obs = MESH_DIR / "SM_UGR2_QBZ191_Obsidian.bin"
    meta_obs = export_ue_bin(ob, bin_obs, slots_obs)
    out["qbz191_obsidian_grip"] = {
        "bin": str(bin_obs), "ue": f"{UE_GRIP_DIR}/SM_UGR2_QBZ191_Obsidian",
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in P1_EXP["grips"]["qbz_obsidian"]["materials"]],
        "meta": meta_obs,
    }

    # 2) SM_UGR2_QBZ191_Argent: smoothly bolster narrow lower-front neck (0.76 -> 0.91 cm) + hold front flush down to Z=-3.15!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(P1_EXP["grips"]["qbz_argent"]["fbx_path"], "SM_UGR2_QBZ191_Argent")
    slice_top_and_shift(ob, 2.520, (-0.07, -1.415, -2.512), cap_mat_idx=0)
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-4.50, z_ear_bot=-3.45, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)

    def arg_neck_bolster(pts):
        p = np.asarray(pts, dtype=np.float64)
        x, y, z = p[:, 0].copy(), p[:, 1].copy(), p[:, 2].copy()
        # Widen narrow concave front neck (Z=[-3.35, -0.95], Y > -2.20) smoothly from 0.76 -> 0.91 cm (> 0.80 guard rear leg!)
        wz_neck = smootherstep5(-3.75, -2.65, z) * (1.0 - smootherstep5(-1.40, -0.35, z))
        wy_f = smootherstep5(-2.25, -0.30, y)
        x_wide = x * (1.0 + 0.21 * wz_neck * wy_f)
        # Soft ceiling at ±0.935 cm near front seam so zero bulge past UGR-2 18.8 mm deck
        wz_ear = smootherstep5(-3.80, -3.10, z)
        ax = np.abs(x_wide)
        over_x = np.maximum(0.0, ax - 0.935)
        x_new = x_wide - np.sign(x_wide) * over_x * smootherstep5(-0.01, 0.06, over_x) * smootherstep5(-1.50, -0.10, y) * wz_ear
        # Gently pull recessed lower front curve (Z=[-3.40, -2.30]) forward so zero gap above guard heel
        wz_heel = smootherstep5(-3.80, -2.95, z) * (1.0 - smootherstep5(-2.35, -1.65, z))
        y_pull = y + 0.36 * wz_heel * smootherstep5(-2.10, -0.40, y)
        over_y = np.maximum(0.0, y_pull - 0.010)
        y_new = y_pull - over_y * smootherstep5(-0.02, 0.08, over_y) * wz_ear
        return np.column_stack([x_new, y_new, z])

    apply_jacobian_deform_ue(ob, arg_neck_bolster)
    recompute_clean_collar_normals(ob, z_lo_ue=-4.00, crease_deg=42.0)
    arr_arg = _get_co_ue(ob)
    for z0 in (-0.4, -1.2, -2.0, -2.8):
        sl = arr_arg[(arr_arg[:,2]<=z0+0.4)&(arr_arg[:,2]>=z0)]
        fr = sl[sl[:,1]>=sl[:,1].max()-0.7] if len(sl) else sl
        if len(sl): print(f"  POLISHED_ARG Z=[{z0:+.1f},{z0+0.4:+.1f}]: Ymax={sl[:,1].max():+.3f} front|X|={np.abs(fr[:,0]).max():.3f}", flush=True)
    uv_s = sample_upper_body_uv(ob, 0)
    append_mesh_parts(ob, build_hidden_interlock_core("_arg", "M_Argent_C"), [0, 0], uv_fill=uv_s)
    slots_arg = [m["slot"] for m in P1_EXP["grips"]["qbz_argent"]["materials"]]
    bin_arg = MESH_DIR / "SM_UGR2_QBZ191_Argent.bin"
    meta_arg = export_ue_bin(ob, bin_arg, slots_arg)
    out["qbz191_argent_grip"] = {
        "bin": str(bin_arg), "ue": f"{UE_GRIP_DIR}/SM_UGR2_QBZ191_Argent",
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in P1_EXP["grips"]["qbz_argent"]["materials"]],
        "meta": meta_arg,
    }
    return out


def package_v63_grips():
    """Stage production-ready SM_UGR2_PhantomSL (CAD V3.1) + SM_UGR2_Balanced (Zero-Cave) + Polished Obsidian & Argent."""
    # Copy CAD PHANTOM-SL V3.1 source textures permanently to F:\FPSGAMEData\ArtProduction\...
    tex_out = {}
    for group_k, src_dict in (("billet", PHV3_MAN["tex_billet"]), ("rubber", PHV3_MAN["tex_rubber"])):
        tex_out[group_k] = {}
        for ch_k, src_p in src_dict.items():
            dst_p = PHV3_SRC_TEX / Path(src_p).name
            shutil.copy2(src_p, dst_p)
            tex_out[group_k][ch_k] = str(dst_p)

    ph_bin = MESH_DIR / "SM_UGR2_PhantomSL.bin"
    bal_bin = MESH_DIR / "SM_UGR2_Balanced.bin"
    shutil.copy2(PHV3_MAN["bin"], ph_bin)
    shutil.copy2(V4_GRIP_DIR / "SM_UGR2_Balanced_v4.bin", bal_bin)
    qbz_grips = _build_polished_qbz_grips()
    print(f"V63_GRIPS_STAGED: PhantomSL_V3 ({PHV3_MAN['meta']['triangles']}t) + Balanced_ZeroCave + Polished QBZ Obsidian/Argent", flush=True)
    return {
        "phantom_reargrip": {
            "bin": str(ph_bin),
            "ue": "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_PhantomSL",
            "tex_billet": tex_out["billet"],
            "tex_rubber": tex_out["rubber"],
            "materials": [
                ("M_PhantomSL_V3_Billet", "/Game/Weapons/PhantomRearGripV2_20261224/Materials/MI_PhantomSL_V3_Billet"),
                ("M_PhantomSL_V3_Rubber", "/Game/Weapons/PhantomRearGripV2_20261224/Materials/MI_PhantomSL_V3_Rubber"),
            ],
            "meta": PHV3_MAN["meta"],
        },
        "balanced_reargrip": {
            "bin": str(bal_bin),
            "ue": "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced",
            "materials": P1_REG["grips"]["balanced_reargrip"]["materials"],
        },
        **qbz_grips,
    }


def extract_m16_dawn_v2_front_sight():
    """Extract V2 ivory+gold front sight (`MI_LegIron_M16Dawn`) once so SK_M16_DawnVerdict_Manny stays 100% lossless!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(IRON_FBX_DIR / "SK_M16_DawnVerdict_Manny_V2.fbx"), use_anim=False)
    v2_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    v2_ob  = next(o for o in bpy.data.objects if o.type == "MESH" and any("MI_LegIron_M16Dawn" in m.name for m in o.data.materials))
    v2_wpn = v2_arm.matrix_world @ v2_arm.data.bones["WPN_root"].matrix_local
    loc2, rot2, _ = v2_wpn.decompose()
    wpn2_o = rot2.to_matrix().to_4x4(); wpn2_o.translation = loc2
    v2_to_wpn = wpn2_o.inverted() @ v2_ob.matrix_world
    v2_me = v2_ob.data; v2_me.calc_loop_triangles()
    v2_uv0 = v2_me.uv_layers[0].data
    v2_slots = [re.sub(r"[._]\d{3}$", "", m.name) for m in v2_me.materials]
    leg_idx = v2_slots.index("MI_LegIron_M16Dawn")
    vmap, vlist, flist = {}, [], []
    for poly in v2_me.polygons:
        if poly.material_index != leg_idx: continue
        fvs, fuvs = [], []
        for vi, li in zip(poly.vertices, poly.loop_indices):
            if vi not in vmap:
                vmap[vi] = len(vlist)
                vlist.append(v2_to_wpn @ v2_me.vertices[vi].co)
            fvs.append(vmap[vi]); fuvs.append(tuple(v2_uv0[li].uv))
        flist.append((fvs, fuvs, poly.use_smooth))
    pts_ue = np.array([(p.x*100.0, -p.y*100.0, p.z*100.0) for p in vlist])
    return {"verts": vlist, "faces": flist, "y_lo": float(pts_ue[:,1].min()) - 0.3, "y_hi": float(pts_ue[:,1].max()) + 0.3}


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


def build_v63_rifle(spec: dict, dawn_v2_sight=None, baked_guard_cache=None, baked_trig_cache=None):
    key = spec["key"]
    info = P1_EXP["rifles"][key]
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
    wt_i = vg_idx.get("WPN_Trigger", -1)
    if wt_i < 0:
        wt_i = ob.vertex_groups.new(name="WPN_Trigger").index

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

    fg_mi = {x[0] for x in P1_AUD["rifles"][key]["fg"]["slots"]}
    if "fg_slots" in spec:
        fg_mi = set(spec["fg_slots"])

    # 1) Determine faces to delete: old trigger guard + old trigger blade (strictly preserving mag-release paddles & QBZ magwell!)
    del_guard_faces = set()
    del_trig_faces  = set()
    keep_orig = spec.get("keep_original_guard", False)
    del_rule  = spec.get("delete_old_guard")
    tmode     = spec.get("delete_trigger_mode", "wt_all")
    tbox      = spec.get("delete_trigger_box")
    y_t_max   = spec.get("wt_loc_y_max", 99.0)
    z_t_max   = spec.get("wt_loc_z_max", 99.0)

    if (not keep_orig) or spec.get("delete_underlying_trigger", False):
        for p in me.polygons:
            vs = list(p.vertices)
            if p.material_index in fg_mi: continue
            fc_ue  = pts_ue[vs].mean(axis=0)
            fc_loc = loc_all[vs].mean(axis=0)

            # Trigger deletion
            if tmode == "wt_all" and any(is_wt[vi] for vi in vs):
                del_trig_faces.add(p.index); continue
            elif tmode == "wt_bounded" and any(is_wt[vi] for vi in vs):
                if (fc_loc[1] <= y_t_max) and (fc_loc[2] <= z_t_max):
                    del_trig_faces.add(p.index); continue
            elif tmode == "box_only" and tbox is not None:
                bx0, bx1, by0, by1, bz0, bz1 = tbox
                if (bx0 <= fc_ue[0] <= bx1) and (by0 <= fc_ue[1] <= by1) and (bz0 <= fc_ue[2] <= bz1):
                    del_trig_faces.add(p.index); continue

            if keep_orig:
                continue

            # Old guard deletion (strictly on WPN_root, never touching protected WPN_Trigger magwell like qbz191_factory!)
            if all(is_wr[vi] for vi in vs) and not any(is_wt[vi] for vi in vs):
                hit_ue = (del_rule is not None
                          and del_rule["y_min"] <= fc_ue[1] <= del_rule["y_max"]
                          and del_rule.get("z_min", -99.0) <= fc_ue[2] <= del_rule["z_max"]
                          and abs(fc_ue[0] - del_rule.get("x_center", 0.0)) <= del_rule["x_abs_max"])
                hit_loc = any(
                    (lr["y_min"] <= fc_loc[1] <= lr["y_max"]
                     and lr["z_min"] <= fc_loc[2] <= lr["z_max"]
                     and abs(fc_loc[0]) <= lr["x_abs_max"])
                    for lr in spec.get("delete_old_guard_loc", ())
                )
                if hit_ue or hit_loc:
                    del_guard_faces.add(p.index)

    # 2) Build V6.3 rectangular beveled guard + V6.3 pure crescent trigger (reuse cached 2K/1K PBR bakes when style matches!)
    g_ob = t_ob = g_tex = t_tex = None
    g_mat_idx = t_mat_idx = dawn_leg_idx = -1
    if not keep_orig:
        rebake_g = ((os.environ.get("V63_FORCE_REBAKE", "0") == "1") or (spec["tex_key"] in {k.strip() for k in os.environ.get("V63_REBAKE_KEYS", "").split(",") if k.strip()})) and (spec["tex_key"] not in baked_guard_cache)
        g_ob, g_tex = build_v63_rectangular_guard(spec, force_rebake=rebake_g)
        baked_guard_cache[spec["tex_key"]] = g_tex

        tpal_key = spec["trigger_cfg"].get("pal", "trig_dlc_dark")
        rebake_set = {k.strip() for k in os.environ.get("V63_REBAKE_KEYS", "").split(",") if k.strip()}
        rebake_t = ((os.environ.get("V63_FORCE_REBAKE", "0") == "1") or ("triggers" in rebake_set) or (tpal_key in rebake_set)) and (tpal_key not in baked_trig_cache)
        t_ob, t_tex = build_v63_crescent_trigger(spec, force_rebake=rebake_t)
        baked_trig_cache[tpal_key] = t_tex

    orig_mat_count = len(me.materials)
    # Slot ordering: strictly append new slots AFTER all existing slots (preserving all arm-hiding indices + Dawn [10] MI_LegIron_M16Dawn!)
    if key == "m16a2_dawn" and dawn_v2_sight is not None:
        me.materials.append(bpy.data.materials.new("MI_LegIron_M16Dawn"))
        dawn_leg_idx = len(me.materials) - 1  # Slot [10]!
    if g_ob is not None:
        me.materials.append(bpy.data.materials.get(spec["mat_name"]) or bpy.data.materials.new(spec["mat_name"]))
        g_mat_idx = len(me.materials) - 1
    if t_ob is not None:
        me.materials.append(bpy.data.materials.get(t_tex["mat_name"]) or bpy.data.materials.new(t_tex["mat_name"]))
        t_mat_idx = len(me.materials) - 1

    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    dvert_lay = bm.verts.layers.deform.verify()
    uv_layers = list(bm.loops.layers.uv); sk_layers = list(bm.verts.layers.shape)

    # Optional rear tang tuck (M4A1 Factory bounded safely away from buffer tube!)
    tuck = spec.get("tuck_rear_tang")
    if tuck:
        for v in bm.verts:
            if not is_wr[v.index]: continue
            loc = loc_all[v.index].copy()
            if (-4.10 < loc[1] < tuck["y_from"]) and (-0.15 < loc[2] < tuck["z_max"]) and abs(loc[0]) < 1.1:
                if loc[1] < tuck["y_target"]:
                    loc[1] = tuck["y_target"]
                    nw = (loc * S) @ R.T + T
                    new_ob = wpn_to_ob @ Vector((float(nw[0])*0.01, -float(nw[1])*0.01, float(nw[2])*0.01))
                    delta = new_ob - v.co; v.co = new_ob
                    for skl in sk_layers: v[skl] = v[skl] + delta

    # Smooth C² conformal convergence of built-in STOCK factory rear grip (respecting akm_wood & a762_sleek!)
    stk_cfg = spec.get("converge_stock_grip")
    stk_moved = 0
    if stk_cfg and fg_mi:
        fg_verts = sorted({vi for p in me.polygons if p.material_index in fg_mi for vi in p.vertices if not is_wt[vi]})
        if fg_verts:
            loc_pts = loc_all[fg_verts].copy()
            out_pts = loc_pts.copy()
            mode_stk = stk_cfg.get("mode", "full_d")
            z_guard_loc = max(spec.get("guard_z_bot", -3.45), -3.55)
            z_lift = stk_cfg.get("z_lift_top", 0.0)
            if mode_stk == "akm_wood":
                wz = smootherstep5(-4.80, -0.02, loc_pts[:, 2])
                w_front = smootherstep5(-3.20, -0.10, loc_pts[:, 1]) * smootherstep5(z_guard_loc - 1.25, z_guard_loc + 0.35, loc_pts[:, 2])
                wx_eff = 1.0 - (1.0 - wz * 0.72) * (1.0 - w_front)
                hw_nat = max(1.0, float(np.percentile(np.abs(loc_pts[loc_pts[:, 2] > -1.5, 0]), 99.5)))
                sx_tgt = min(1.0, L_HW_FRONT / hw_nat)
                out_pts[:, 0] = loc_pts[:, 0] * (1.0 - wx_eff + wx_eff * sx_tgt)
                if abs(z_lift) > 1e-4:
                    out_pts[:, 2] = loc_pts[:, 2] + z_lift * smootherstep5(-2.80, -0.02, loc_pts[:, 2])
            elif mode_stk == "a762_sleek":
                wz = smootherstep5(-4.60, -0.02, loc_pts[:, 2])
                w_front = smootherstep5(-2.60, -0.10, loc_pts[:, 1]) * smootherstep5(z_guard_loc - 1.25, z_guard_loc + 0.35, loc_pts[:, 2])
                wx_eff = 1.0 - (1.0 - wz) * (1.0 - w_front)
                hw_nat = max(1.0, float(np.percentile(np.abs(loc_pts[loc_pts[:, 2] > -1.2, 0]), 99.5)))
                sx_front = min(1.0, L_HW_FRONT / hw_nat)
                sx_mid   = min(1.0, L_HW_REAR / hw_nat)
                u_f = smootherstep5(-2.80, -0.10, loc_pts[:, 1])
                sx_loc = sx_mid * (1.0 - u_f) + sx_front * u_f
                out_pts[:, 0] = loc_pts[:, 0] * (1.0 - wx_eff + wx_eff * sx_loc)
            else:
                if z_lift > 1e-4:
                    out_pts[:, 2] += z_lift * smootherstep5(-2.20, -0.05, out_pts[:, 2])
                z_top_max = stk_cfg.get("z_top_max", 0.010)
                z_max_nat = float(out_pts[:, 2].max())
                if z_max_nat > z_top_max + 0.004:
                    z_anchor = -1.60
                    sz_top = (z_top_max - z_anchor) / max(z_max_nat - z_anchor, 0.5)
                    wz_z = smootherstep5(z_anchor, z_max_nat, out_pts[:, 2])
                    out_pts[:, 2] = out_pts[:, 2]*(1.0 - wz_z) + (z_anchor + (out_pts[:, 2] - z_anchor)*sz_top)*wz_z
                deform_stk, _ = make_c2_conformal_grip_deformer(
                    out_pts, z_blend_bot=stk_cfg.get("z_blend_bot", -4.40),
                    z_ear_bot=z_guard_loc, z_env_lo=-1.05,
                    hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, y_front_tgt=+0.015, r_rear=L_R_REAR,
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

    # Shared-asset lossless merges (AKM AEGIS clean top rail + M16 Dawn V2 ivory+gold front sight!)
    extra_del = []
    if key == "akm_aegis":
        pbr_idx = next(i for i, m in enumerate(me.materials) if "receiver" in m.name.lower() or "soviet_pbr" in m.name.lower())
        for f in bm.faces:
            if f.material_index != pbr_idx: continue
            pts = [ob_to_wpn @ v.co for v in f.verts]
            ys = [-p.y*100.0 for p in pts]; zs = [p.z*100.0 for p in pts]
            cy = sum(ys)/len(ys); mxz = max(zs)
            if (11.0 <= cy <= 25.5 and mxz > 8.10) or (-6.5 <= cy <= 42.0 and mxz > 8.85) or (cy > 53.0 and mxz > 5.80):
                extra_del.append(f)
    elif key == "m16a2_dawn" and dawn_v2_sight is not None:
        for f in bm.faces:
            if f.material_index in (4, 5):
                pts = [ob_to_wpn @ v.co for v in f.verts]
                cy = sum(-p.y*100.0 for p in pts)/len(pts); cz = sum(p.z*100.0 for p in pts)/len(pts); cx = sum(p.x*100.0 for p in pts)/len(pts)
                if dawn_v2_sight["y_lo"] <= cy <= dawn_v2_sight["y_hi"] and cz > 10.6 and abs(cx) < 1.6:
                    extra_del.append(f)

    all_del = [bm.faces[fi] for fi in (del_guard_faces | del_trig_faces) if fi < len(bm.faces)] + extra_del
    if all_del:
        bmesh.ops.delete(bm, geom=list(set(all_del)), context="FACES")

    # Append Dawn V2 ivory+gold front sight cleanly at slot [10]
    if key == "m16a2_dawn" and dawn_v2_sight is not None and dawn_leg_idx >= 0:
        vmap_d = {}
        for idx_d, p_wpn in enumerate(dawn_v2_sight["verts"]):
            co_ob = wpn_to_ob @ p_wpn
            nv = bm.verts.new(co_ob); nv[dvert_lay][wr_i] = 1.0
            for skl in sk_layers: nv[skl] = co_ob
            vmap_d[idx_d] = nv
        for fvs, fuvs, sm_f in dawn_v2_sight["faces"]:
            try:
                nf = bm.faces.new([vmap_d[vi] for vi in fvs])
                nf.material_index = dawn_leg_idx; nf.smooth = sm_f
                for lp, uvv in zip(nf.loops, fuvs):
                    for uvl in uv_layers: lp[uvl].uv = uvv
            except ValueError:
                pass

    add_g = add_t = 0
    if g_ob is not None:
        add_g = append_part_to_bm(bm, g_ob, wpn_to_ob, g_mat_idx, wr_i, dvert_lay, uv_layers, sk_layers)
    if t_ob is not None:
        bind_vg = wr_i if spec.get("bind_trigger_to_root", False) else wt_i
        add_t = append_part_to_bm(bm, t_ob, wpn_to_ob, t_mat_idx, bind_vg, dvert_lay, uv_layers, sk_layers)

    # CRITICAL: Preserve EVERY 0-polygon original material slot (e.g. deleted old trigger slot on M16A2 / QBZ / A762!)
    # via a tiny 0.5 mm anchor tri completely buried inside solid receiver interior (WPN_root=1.0), so UE 5.8 Interchange
    # NEVER strips empty slots and shifts bare-arm hiding indices in modular_outfits.json!
    used_mis = {f.material_index for f in bm.faces}
    for mi in range(orig_mat_count):
        if mi not in used_mis:
            ax, ay, az = float(T[0]), float(T[1]) + 2.0, float(T[2]) + 2.5
            dx = (mi - 4.0) * 0.05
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
    print(f"V63_RIFLE {key:19s}: delG={len(del_guard_faces):4d} delT={len(del_trig_faces):4d} addG={add_g:4d} addT={add_t:4d} stk={stk_moved:4d} sk={n_sk_after}/{n_sk_before} mats={len(me.materials)}", flush=True)
    return {
        "key": key, "ue_path": info["ue_path"], "skeleton": info["skeleton"],
        "lod_settings": info["lod_settings"], "fbx_out": str(fbx_out),
        "expected_morphs": n_sk_before, "expected_bones": info["num_bones"],
        "guard_tex": g_tex, "trig_tex": t_tex, "mount": mount,
        "has_dawn_leg_iron": (key == "m16a2_dawn"),
        "orig_materials": info["materials"],
    }


def build_v63_firelance_exterior(v5_fbx: Path, ue_path: str, bin_name: str, baked_guard_cache, baked_trig_cache):
    """Upgrade FireLance V5_LOD0 Exterior (preserving MI_LegIron_AKMFireLance!) with V6.3 rectangular guard + crescent trigger.
    Uses WHOLE-ISLAND deletion on slot 0 (M_FL_R25_EmberBody) to remove 100% of old guard/trigger/skirt/rear-spike
    with ZERO jagged torn triangles, leaving FireLance's pristine flat CNC receiver bottom plate (locZ=[-0.14,+0.42]) 100% intact!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(str(v5_fbx), Path(bin_name).stem)
    me = ob.data; me.calc_loop_triangles()
    fl_T = np.array([+0.08, -0.35, +0.84], dtype=np.float64)
    pts_loc = np.array([(v.co.x*100.0 - fl_T[0], -v.co.y*100.0 - fl_T[1], v.co.z*100.0 - fl_T[2]) for v in me.vertices], dtype=np.float64)

    fl_spec = {
        "key": Path(bin_name).stem, "guard_style": "akm_firelance", "tex_key": "akm_firelance",
        "mat_name": "MI_UGR2_AKM_FireLance",
        "mount": compose_mount(+0.08, -0.35, +0.84, sx=1.00, sy=1.00, sz=1.00),
        "guard_y_front": 5.42, "guard_z_top": 0.46, "guard_z_bot": -3.43,
        "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.90,
        "collar_h": 0.30, "front_embed": 0.28, "seal_ceiling": False,
        "trigger_cfg": {"y_c": 2.65, "z_top": +0.46, "z_tip": -2.52, "pal": "trig_dlc_dark"},
    }
    rebake_set = {k.strip() for k in os.environ.get("V63_REBAKE_KEYS", "").split(",") if k.strip()}
    rebake_g = ((os.environ.get("V63_FORCE_REBAKE", "0") == "1") or ("akm_firelance" in rebake_set)) and ("akm_firelance" not in baked_guard_cache)
    rebake_t = ((os.environ.get("V63_FORCE_REBAKE", "0") == "1") or ("triggers" in rebake_set) or ("trig_dlc_dark" in rebake_set)) and ("trig_dlc_dark" not in baked_trig_cache)
    g_ob, g_tex = build_v63_rectangular_guard(fl_spec, force_rebake=rebake_g)
    baked_guard_cache["akm_firelance"] = g_tex
    t_ob, t_tex = build_v63_crescent_trigger(fl_spec, force_rebake=rebake_t)
    baked_trig_cache["trig_dlc_dark"] = t_tex

    src_slot_names = [re.sub(r"[._]\d{3}$", "", m.name) for m in me.materials]
    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    lnx = bm.loops.layers.float.new("cnx"); lny = bm.loops.layers.float.new("cny"); lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z; li += 1

    # Connected-island deletion on slot 0 (M_FL_R25_EmberBody): wipes every discrete old guard/trigger/skirt/shark-fin island!
    visited = set()
    del_faces = []
    for f0 in bm.faces:
        if f0 in visited: continue
        isl = []; st = [f0]; visited.add(f0)
        while st:
            f = st.pop(); isl.append(f)
            for e in f.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf); st.append(nf)
        if not all(f.material_index == 0 for f in isl): continue
        v_ids = [v.index for f in isl for v in f.verts]
        ps = pts_loc[v_ids]
        if ps[:,2].min() < -0.25 and ps[:,2].max() < 0.55 and ps[:,1].min() >= -5.60 and ps[:,1].max() <= 6.15:
            del_faces.extend(isl)
    if del_faces: bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    me.materials.append(bpy.data.materials.new("M_UGR2_TriggerGuard")); g_mi = len(me.materials) - 1
    me.materials.append(bpy.data.materials.new("M_V6_CrescentTrigger")); t_mi = len(me.materials) - 1
    uv_layers = list(bm.loops.layers.uv)
    for part_ob, mi in ((g_ob, g_mi), (t_ob, t_mi)):
        pme = part_ob.data; pme.calc_loop_triangles()
        puv = pme.uv_layers[0].data
        pn  = [Vector(n.vector).normalized() for n in pme.corner_normals]
        vmap = {vi: bm.verts.new(pv.co) for vi, pv in enumerate(pme.vertices)}
        for poly in pme.polygons:
            try:
                nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
                nf.material_index = mi; nf.smooth = True
                for lp, lidx in zip(nf.loops, poly.loop_indices):
                    nv = pn[lidx]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
                    for uvl in uv_layers: lp[uvl].uv = puv[lidx].uv
            except ValueError:
                pass
        bpy.data.objects.remove(part_ob, do_unlink=True)

    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    out_n = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            vv = Vector((lp[lnx], lp[lny], lp[lnz]))
            out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
    bm.loops.layers.float.remove(lnx); bm.loops.layers.float.remove(lny); bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(out_n)
    out_slots = src_slot_names + ["M_UGR2_TriggerGuard", "M_V6_CrescentTrigger"]
    meta = export_ue_bin(ob, MESH_DIR / bin_name, out_slots)
    print(f"V63_EXT   {Path(bin_name).stem:30s}: del={len(del_faces):4d} tris={meta['triangles']} slots={out_slots}", flush=True)
    return {
        "ue_path": ue_path, "bin": str(MESH_DIR / bin_name), "slots": out_slots,
        "guard_tex": g_tex, "trig_tex": t_tex, "mount": fl_spec["mount"], "meta": meta,
    }


def main():
    grips_reg = package_v63_grips()
    dawn_v2_sight = extract_m16_dawn_v2_front_sight()
    baked_g, baked_t = {}, {}

    RIFLE_SPECS = [
        # --- M4A1 (3) — EXACT USER-APPROVED V6.3 SPECS! ---
        {
            "key": "m4a1_factory", "guard_style": "m4_milspec", "tex_key": "m4_milspec", "mat_name": "MI_UGR2_M4_MilSpec",
            "fg_slots": [1], "mount": compose_mount(0.00, +2.41, +2.100, sx=1.00, sy=0.94, sz=1.00),
            "delete_old_guard": {"y_min": 2.35, "y_max": 8.05, "z_max": 2.02, "x_abs_max": 1.04},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 6.26, "guard_z_bot": -3.48, "front_embed": 0.52, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.84,
            "collar_h": 0.34, "collar_top_hw_r": 1.12, "collar_top_hw_f": 1.13, "collar_top_yr": -3.55,
            "tuck_rear_tang": {"y_from": -2.50, "y_target": -3.19, "z_max": 0.78},
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.40},
            "trigger_cfg": {"y_c": 2.72, "z_top": +0.42, "z_tip": -2.68, "pal": "trig_dlc_dark"},
        },
        {
            "key": "m4a1_frost", "guard_style": "m4_frost", "tex_key": "m4_frost", "mat_name": "MI_UGR2_M4_Frost",
            "fg_slots": [1], "mount": compose_mount(0.00, +2.41, +2.100, sx=1.00, sy=0.94, sz=1.00),
            "delete_old_guard": {"y_min": 2.15, "y_max": 7.95, "z_max": 2.00, "x_abs_max": 1.15},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 6.32, "guard_z_bot": -3.44, "front_embed": 0.52, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.14, "mag_hw": 1.26,
            "collar_h": 0.38, "collar_top_hw_r": 1.24, "collar_top_hw_f": 1.18, "collar_top_yr": -3.65,
            "rear_tang_fairing": {
                "spine_yz": [[-3.36, -0.03], [-3.72, -0.04], [-4.15, +0.16], [-4.58, +0.62]],
                "inner_yz": [[-3.00, +0.30], [-3.35, +0.34], [-3.75, +0.52], [-4.15, +0.90]],
                "hw": [1.04, 1.12, 1.14, 1.05],
            },
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.40},
            "trigger_cfg": {"y_c": 2.72, "z_top": +0.42, "z_tip": -2.68, "pal": "trig_frost_steel"},
        },
        {
            "key": "m4a1_energy", "guard_style": "energy_billet", "tex_key": "energy_billet", "mat_name": "MI_UGR2_Energy_Billet",
            "fg_slots": [1], "mount": compose_mount(0.00, +2.41, +1.755, sx=0.96, sy=0.90, sz=1.00),
            "delete_old_guard": {"y_min": 1.45, "y_max": 8.70, "z_max": 1.72, "x_abs_max": 1.15},
            "delete_trigger_mode": "box_only", "delete_trigger_box": (-0.43, +0.43, 3.80, 5.45, -1.38, 2.02),
            "guard_y_front": 7.18, "guard_z_bot": -3.46, "front_embed": 0.52, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 1.22,
            "collar_h": 0.32, "collar_top_hw_r": 1.06, "collar_top_hw_f": 1.08, "collar_top_yr": -3.36,
            "rear_tang_fairing": {
                "spine_yz": [[-3.37, -0.02], [-3.54, +0.26], [-3.82, +0.92], [-4.15, +1.78]],
                "inner_yz": [[-2.95, +0.25], [-3.10, +0.58], [-3.35, +1.18], [-3.65, +1.96]],
                "hw": [1.03, 1.05, 1.06, 1.08],
            },
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.40},
            "trigger_cfg": {"y_c": 2.84, "z_top": +0.42, "z_tip": -2.68, "pal": "trig_energy_ti"},
        },
        # --- HK416 (3) — Full V6.3 Clean Rectangular Guard + Pure Crescent Trigger! ---
        {
            "key": "hk416_factory", "guard_style": "hk416_milspec", "tex_key": "hk416_milspec", "mat_name": "MI_UGR2_HK416_MilSpec",
            "mount": compose_mount(0.00, +1.94, +2.49, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 1.85, "y_max": 7.65, "z_max": 2.38, "x_abs_max": 1.08},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.55, "guard_z_bot": -3.43, "front_embed": 0.38, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.88,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.60},
            "trigger_cfg": {"y_c": 2.58, "z_top": +0.45, "z_tip": -2.65, "pal": "trig_dlc_dark"},
        },
        {
            "key": "hk416_silenthunter", "guard_style": "hk416_silenthunter", "tex_key": "hk416_silenthunter", "mat_name": "MI_UGR2_HK416_SilentHunter",
            "mount": compose_mount(0.00, +1.94, +2.49, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 1.85, "y_max": 7.65, "z_max": 2.38, "x_abs_max": 1.08},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.55, "guard_z_bot": -3.43, "front_embed": 0.38, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.88,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.60},
            "trigger_cfg": {"y_c": 2.58, "z_top": +0.45, "z_tip": -2.65, "pal": "trig_dlc_dark"},
        },
        {
            "key": "hk416_hydraulic", "guard_style": "hk416_hydraulic", "tex_key": "hk416_hydraulic", "mat_name": "MI_UGR2_HK416_Hydraulic",
            "mount": compose_mount(0.00, +1.94, +2.49, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 1.85, "y_max": 7.65, "z_max": 2.38, "x_abs_max": 1.08},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.55, "guard_z_bot": -3.43, "front_embed": 0.38, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.88,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.60},
            "trigger_cfg": {"y_c": 2.58, "z_top": +0.45, "z_tip": -2.65, "pal": "trig_energy_ti"},
        },
        # --- M16A2 (3) — Forged-Ear Lower Rectangular Guard (locks cleanly into roll-pin lug, ZERO front stump, ZERO floating bar!)
        #     + True Full-Height Forged Crescent Trigger emerging directly from M16A2's real receiver ceiling at locZ=+1.82! ---
        {
            "key": "m16a2_factory", "guard_style": "m16_milspec", "tex_key": "m16_milspec", "mat_name": "MI_UGR2_M16_MilSpec",
            "mount": compose_mount(0.00, +2.98, +1.65, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 2.65, "y_max": 8.95, "z_max": 1.52, "x_abs_max": 1.18},
            "delete_trigger_mode": "wt_all",
            "m16_forged_ear": True, "guard_y_front": 6.18, "guard_z_top": +0.20, "guard_front_z_top": -1.42, "guard_z_bot": -2.22,
            "front_embed": 0.36, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.06, "mag_hw": 0.90, "collar_h": 0.22,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.20},
            "trigger_cfg": {"y_c": 3.02, "z_top": +2.08, "z_tip": -1.45, "pal": "trig_dlc_dark"},
        },
        {
            "key": "m16a2_dawn", "guard_style": "m16_dawn", "tex_key": "m16_dawn", "mat_name": "MI_UGR2_M16_DawnVerdict",
            "mount": compose_mount(0.00, +2.98, +1.63, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 2.65, "y_max": 8.95, "z_max": 1.50, "x_abs_max": 1.18},
            "delete_trigger_mode": "wt_all",
            "m16_forged_ear": True, "guard_y_front": 6.18, "guard_z_top": +0.20, "guard_front_z_top": -1.42, "guard_z_bot": -2.22,
            "front_embed": 0.36, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.06, "mag_hw": 0.90, "collar_h": 0.22,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.20},
            "trigger_cfg": {"y_c": 3.02, "z_top": +2.08, "z_tip": -1.45, "pal": "trig_energy_ti"},
        },
        {
            "key": "m16a2_astral", "guard_style": "m16_astral", "tex_key": "m16_astral", "mat_name": "MI_UGR2_M16_AstralOrrery",
            "mount": compose_mount(0.00, +2.98, +1.63, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 2.65, "y_max": 8.95, "z_max": 1.50, "x_abs_max": 1.18},
            "delete_trigger_mode": "wt_all",
            "m16_forged_ear": True, "guard_y_front": 6.18, "guard_z_top": +0.20, "guard_front_z_top": -1.42, "guard_z_bot": -2.22,
            "front_embed": 0.36, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.06, "mag_hw": 0.90, "collar_h": 0.22,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.20},
            "trigger_cfg": {"y_c": 3.02, "z_top": +2.08, "z_tip": -1.45, "pal": "trig_energy_ti"},
        },
        # --- QBZ-191 (3) — Protect qbz191_factory WPN_Trigger mag paddle; clean side-cheek strip & seat guard BEHIND mag paddle! ---
        {
            "key": "qbz191_factory", "guard_style": "qbz_factory", "tex_key": "qbz_factory", "mat_name": "MI_UGR2_QBZ191_Factory",
            "mount": compose_mount(+0.07, +1.62, +2.50, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 1.35, "y_max": 6.55, "z_max": 2.48, "x_abs_max": 1.18},
            "delete_old_guard_loc": [{"y_min": 0.15, "y_max": 5.30, "z_min": -3.50, "z_max": -0.02, "x_abs_max": 1.25}],
            "delete_trigger_mode": "box_only", "delete_trigger_box": (-0.68, +0.68, 2.00, 6.45, -0.55, 2.62),
            "bind_trigger_to_root": True,
            "guard_y_front": 4.92, "guard_z_bot": -3.43, "front_embed": 0.20, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.50},
            "trigger_cfg": {"y_c": 2.45, "z_top": +0.44, "z_tip": -2.62, "pal": "trig_dlc_dark"},
        },
        {
            "key": "qbz191_obsidian", "guard_style": "qbz_obsidian", "tex_key": "qbz_obsidian", "mat_name": "MI_UGR2_QBZ191_Obsidian",
            "mount": compose_mount(+0.07, +1.62, +2.50, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 0.90, "y_max": 7.05, "z_max": 2.48, "x_abs_max": 1.18},
            "delete_old_guard_loc": [{"y_min": 0.15, "y_max": 5.45, "z_min": -3.50, "z_max": -0.02, "x_abs_max": 1.18}],
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.26, "guard_z_top": +0.48, "guard_z_bot": -3.43, "front_embed": 0.20, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.50},
            "trigger_cfg": {"y_c": 2.45, "z_top": +0.48, "z_tip": -2.62, "pal": "trig_dlc_dark"},
        },
        {
            "key": "qbz191_argent", "guard_style": "qbz_argent", "tex_key": "qbz_argent", "mat_name": "MI_UGR2_QBZ191_Argent",
            "mount": compose_mount(+0.07, +1.62, +2.50, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 0.65, "y_max": 7.05, "z_max": 2.48, "x_abs_max": 1.18},
            "delete_old_guard_loc": [{"y_min": 0.15, "y_max": 5.50, "z_min": -3.50, "z_max": -0.02, "x_abs_max": 1.18}],
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.32, "guard_z_top": +0.52, "guard_z_bot": -3.43, "front_embed": 0.20, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.50},
            "trigger_cfg": {"y_c": 2.45, "z_top": +0.52, "z_tip": -2.62, "pal": "trig_frost_steel"},
        },
        # --- AKM (3) — Pre-compensated for MW19 WPN_Trigger RefPose->Idle delta (+0.09,-2.19,-1.02 cm) + full wt_all clean! ---
        {
            "key": "akm_factory", "guard_style": "akm_forged", "tex_key": "akm_forged", "mat_name": "MI_UGR2_AKM_ForgedSteel",
            "mount": compose_mount(+0.08, -0.35, +1.42, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -0.55, "y_max": 5.25, "z_max": 1.38, "x_abs_max": 1.18},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.38, "guard_z_bot": -3.43, "front_embed": 0.22, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "converge_stock_grip": {"mode": "akm_wood", "z_top_max": 0.010, "z_lift_top": 0.04},
            "trigger_cfg": {"x_c": -0.09, "y_c": 4.91, "z_top": +1.44, "z_tip": -1.50, "pal": "trig_soviet_blued"},
        },
        {
            "key": "akm_aegis", "guard_style": "akm_forged", "tex_key": "akm_forged", "mat_name": "MI_UGR2_AKM_ForgedSteel",
            "mount": compose_mount(+0.08, -0.35, +1.42, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -0.55, "y_max": 5.25, "z_max": 1.38, "x_abs_max": 1.18},
            "delete_trigger_mode": "wt_all",
            "guard_y_front": 5.38, "guard_z_bot": -3.43, "front_embed": 0.22, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "converge_stock_grip": {"mode": "akm_wood", "z_top_max": 0.010, "z_lift_top": 0.14},
            "trigger_cfg": {"x_c": -0.09, "y_c": 4.91, "z_top": +1.44, "z_tip": -1.50, "pal": "trig_soviet_blued"},
        },
        {
            "key": "akm_firelance", "keep_original_guard": True, "delete_underlying_trigger": True, "delete_trigger_mode": "wt_all",
            "mount": compose_mount(+0.08, -0.35, +0.84, sx=1.00, sy=1.00, sz=1.00),
            "converge_stock_grip": {"mode": "akm_wood", "z_top_max": 0.010, "z_lift_top": 0.24},
        },
        # --- A762 (3) — Pre-compensated for MW19 WPN_Trigger RefPose->Idle delta (+0.09,-2.19,-1.02 cm) + full trigger clean! ---
        {
            "key": "a762_factory", "guard_style": "a762_forged", "tex_key": "a762_forged", "mat_name": "MI_UGR2_A762_Forged",
            "mount": compose_mount(+0.06, -0.88, +1.88, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -2.95, "y_max": 5.10, "z_max": 1.48, "x_abs_max": 0.92},
            "delete_trigger_mode": "wt_bounded", "wt_loc_y_max": 5.60, "wt_loc_z_max": 1.60,
            "guard_y_front": 5.92, "guard_z_bot": -3.43, "front_embed": 0.22, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "a762_sleek", "z_top_max": 0.040},
            "trigger_cfg": {"x_c": -0.09, "y_c": 5.14, "z_top": +1.44, "z_tip": -1.53, "pal": "trig_soviet_blued"},
        },
        {
            "key": "a762_emrail", "guard_style": "a762_emrail", "tex_key": "a762_emrail", "mat_name": "MI_UGR2_A762_EMRail",
            "mount": compose_mount(+0.06, -0.88, +1.88, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -2.95, "y_max": 5.10, "z_max": 1.48, "x_abs_max": 0.92},
            "delete_trigger_mode": "wt_bounded", "wt_loc_y_max": 5.60, "wt_loc_z_max": 1.60,
            "guard_y_front": 5.92, "guard_z_bot": -3.43, "front_embed": 0.22, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "a762_sleek", "z_top_max": 0.040},
            "trigger_cfg": {"x_c": -0.09, "y_c": 5.14, "z_top": +1.44, "z_tip": -1.53, "pal": "trig_energy_ti"},
        },
        {
            "key": "a762_amethyst", "guard_style": "a762_amethyst", "tex_key": "a762_amethyst", "mat_name": "MI_UGR2_A762_Amethyst",
            "mount": compose_mount(+0.06, -0.88, +1.88, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -2.95, "y_max": 5.10, "z_max": 1.48, "x_abs_max": 0.92},
            "delete_trigger_mode": "wt_bounded", "wt_loc_y_max": 5.60, "wt_loc_z_max": 1.60,
            "guard_y_front": 5.92, "guard_z_bot": -3.43, "front_embed": 0.22, "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.86,
            "seal_ceiling": False, "converge_stock_grip": {"mode": "a762_sleek", "z_top_max": 0.040},
            "trigger_cfg": {"x_c": -0.09, "y_c": 5.14, "z_top": +1.44, "z_tip": -1.53, "pal": "trig_frost_steel"},
        },
    ]

    only_keys = {k.strip() for k in os.environ.get("V63_ONLY", "").split(",") if k.strip()}
    prev_reg_p = V63_WORK / "v63_rifles_registry.json"
    prev_reg = json.loads(prev_reg_p.read_text(encoding="utf-8")) if (only_keys and prev_reg_p.exists()) else None
    prev_by_key = {r["key"]: r for r in prev_reg["rifles"]} if prev_reg else {}

    rifle_rows = []
    for sp in RIFLE_SPECS:
        if only_keys and sp["key"] not in only_keys and sp["key"] in prev_by_key:
            rifle_rows.append(prev_by_key[sp["key"]])
        else:
            rifle_rows.append(build_v63_rifle(sp, dawn_v2_sight=dawn_v2_sight, baked_guard_cache=baked_g, baked_trig_cache=baked_t))

    if only_keys and prev_reg and ("firelance" not in only_keys):
        fl_ext = prev_reg["firelance_exterior"]
        fl_opt = prev_reg["firelance_opticclear"]
    else:
        fl_ext = build_v63_firelance_exterior(
            IRON_FBX_DIR / "SM_AKM_RedRidge_Exterior_V5_LOD0.fbx",
            "/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior",
            "SM_AKM_RedRidge_Exterior_V63.bin", baked_g, baked_t,
        )
        fl_opt = build_v63_firelance_exterior(
            IRON_FBX_DIR / "SM_AKM_RedRidge_OpticClear_V5_LOD0.fbx",
            "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear",
            "SM_AKM_RedRidge_OpticClear_V63.bin", baked_g, baked_t,
        )
    if prev_reg:
        baked_g = {**prev_reg.get("baked_guards", {}), **baked_g}
        baked_t = {**prev_reg.get("baked_triggers", {}), **baked_t}

    reg = {
        "standard": "UGR-2_V63_All18Rifles_CleanRectGuard_CrescentTrigger_CADPhantomV3",
        "grips": grips_reg,
        "rifles": rifle_rows,
        "firelance_exterior": fl_ext,
        "firelance_opticclear": fl_opt,
        "baked_guards": baked_g,
        "baked_triggers": baked_t,
    }
    (V63_WORK / "v63_rifles_registry.json").write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nV63_STEP1_18RIFLES_COMPLETE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
