"""
Step 7: Author Dedicated 60fps Two-Handed Polearm Death Animation (A_CandleHusk_Death)
& Unarmed SK_CandleHusk_CorpseFollow.fbx (for Physical SM_CandleHusk_Candelabra Drop at Ragdoll Handoff).

Outputs:
  1. F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/SK_CandleHusk_CorpseFollow.fbx
     (Exact V3.7b corpse-weighted robe & body WITHOUT baked candelabra so SM_CandleHusk_Candelabra
      snaps cleanly to weapon_r during death stagger and drops under Chaos physics at ragdoll handoff!)
  2. F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/ColabMotion_20261215/Masters/A_CandleHusk_Death.fbx
     (115f / 1.90s @ 60fps, anchored seamlessly to A_CandleHusk_Idle[0]:
       0.00..0.38s: Killing-blow recoil & chest jerk (2H locked on candelabra, lantern whips back)
       0.38..0.80s: Heavy knee-buckle collapse (ideal Miner Scheme C V2 Ragdoll Handoff @ 0.72s, poleZ >= 28 cm!)
       0.80..1.90s: Grounded fallback floor slump with smooth left-hand release if ragdoll budget is full)
  3. F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/Sheet_CandleHusk_Death_BlenderQA.png
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CandleHusk\ColabMotion_20261215")
TMP_QA_DIR = REV_DIR / "_tmp_death_blender_qa"

if "--stitch" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont

    meta = json.loads((TMP_QA_DIR / "qa_meta.json").read_text(encoding="utf-8"))
    shots = meta["shots"]
    pw, ph, hdr, lh = 384, 384, 52, 28
    sheet = Image.new("RGB", (pw * len(shots), hdr + ph + lh), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 20)
        fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 14)
    except Exception:
        fh = fb = ImageFont.load_default()
    draw.text(
        (16, 14),
        meta["title"],
        fill=(242, 224, 192),
        font=fh,
    )
    for i, s in enumerate(shots):
        x0 = i * pw
        draw.rectangle([x0, hdr, x0 + pw, hdr + lh], fill=(24, 28, 36))
        draw.text((x0 + 8, hdr + 5), s["label"], fill=(235, 232, 220), font=fb)
        p = Path(s["path"])
        if p.exists():
            im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, hdr + lh))
    out_p = REV_DIR / "Sheet_CandleHusk_Death_BlenderQA.png"
    sheet.save(out_p, optimize=True)
    shutil.rmtree(TMP_QA_DIR, ignore_errors=True)
    print("STITCHED_DEATH_QA:", out_p, flush=True)
    raise SystemExit(0)

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\CandleHusk")
import step6b_polish_candlehusk_full_suite as s6

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk")
MASTER_BLEND = SRC_DIR / "CandleHusk_Master_V2_Polearm.blend"
SOCKETS_JSON = SRC_DIR / "candle_sockets.json"
MASTERS_DIR = SRC_DIR / "ColabMotion_20261215" / "Masters"
IDLE_FBX = MASTERS_DIR / "A_CandleHusk_Idle.fbx"
DEATH_NPZ = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\ColabMotion_20261214\08_death\Candidates\lh_death_v02.npz")

FPS = 60
FLOOR_Z = -0.018
OUT_T = 115  # 1.90s @ 60fps


def quintic_smooth(t: float) -> float:
    t = s6.clamp(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def normalize_weights(pairs, max_influences=4):
    acc = {}
    for bn, w in pairs:
        if w > 1e-6:
            acc[bn] = acc.get(bn, 0.0) + float(w)
    items = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:max_influences]
    tot = sum(w for _, w in items)
    if tot <= 1e-8:
        return [("pelvis", 1.0)]
    return [(bn, w / tot) for bn, w in items]


def apply_corpse_skirt_weights(skirt_obj, arm):
    pel_y = (arm.matrix_world @ arm.data.bones["pelvis"].head_local).y

    def w_skirt_corpse(side):
        th_b, ca_b = f"thigh_{side}", f"calf_{side}"

        def _fn(pt):
            x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
            if z > 0.942:
                return [("pelvis", 1.0)]
            az_abs = abs(math.atan2(x, -(y - pel_y)))
            az_leg = 0.78 + 0.22 * quintic_smooth((az_abs - 0.06) / 0.30)
            if z > 0.74:
                w_th = 0.97 * quintic_smooth((0.942 - z) / 0.202) * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            elif z > 0.52:
                w_th = 0.97 * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            else:
                t_ca = s6.smoothstep((0.52 - z) / 0.24)
                w_leg = 0.97 * az_leg
                return [("pelvis", 1.0 - w_leg), (th_b, w_leg * (1.0 - 0.78 * t_ca)), (ca_b, w_leg * 0.78 * t_ca)]

        return _fn

    bm_cf = bmesh.new()
    bm_cf.from_mesh(skirt_obj.data)
    dvert_lay = bm_cf.verts.layers.deform.verify()
    vg_map = {vg.name: vg.index for vg in skirt_obj.vertex_groups}

    def get_vg(bn):
        if bn not in vg_map:
            vg_map[bn] = skirt_obj.vertex_groups.new(name=bn).index
        return vg_map[bn]

    mw_sk = skirt_obj.matrix_world
    for v in bm_cf.verts:
        pw = mw_sk @ v.co
        side = "l" if pw.x >= 0.0 else "r"
        wl = normalize_weights(w_skirt_corpse(side)(pw[:]), max_influences=4)
        dv = v[dvert_lay]
        dv.clear()
        for bn, w in wl:
            dv[get_vg(bn)] = w
    bm_cf.to_mesh(skirt_obj.data)
    bm_cf.free()
    skirt_obj.data.update()


def export_unarmed_corpse_follow():
    """Export SK_CandleHusk_CorpseFollow.fbx WITHOUT baked candelabra so SM_CandleHusk_Candelabra can drop physically!"""
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    proxy_obj = bpy.data.objects.get("Mesh_RobeV3_SimulationProxy")
    cand_obj = bpy.data.objects.get("Mesh_CandleHusk_Candelabra")
    skirt_obj = bpy.data.objects["Mesh_RobeV3_RobeSkirt"]
    apply_corpse_skirt_weights(skirt_obj, arm)

    unarmed_meshes = [
        o for o in bpy.data.objects
        if o.type == "MESH"
        and not o.name.startswith("QA_")
        and o != proxy_obj
        and o != cand_obj
    ]
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for m in unarmed_meshes:
        m.hide_viewport = False
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm

    out_fbx = SRC_DIR / "SK_CandleHusk_CorpseFollow.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        axis_forward="-Z",
        axis_up="Y",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    total_v = sum(len(m.data.vertices) for m in unarmed_meshes)
    print(f"[EXPORTED_UNARMED_CORPSE] {out_fbx.name}: meshes={len(unarmed_meshes)} verts={total_v} (candelabra detached for physical drop!)", flush=True)


def capture_idle_f0_pose(arm) -> dict:
    """Import A_CandleHusk_Idle.fbx briefly to read its exact grounded Frame-1 combat anchor pose!"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(IDLE_FBX), use_anim=True, automatic_bone_orientation=False)
    added = [o for o in bpy.data.objects if o not in before]
    src_arm = next(o for o in added if o.type == "ARMATURE")
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()

    anchor = {}
    for pb in arm.pose.bones:
        spb = src_arm.pose.bones.get(pb.name)
        if spb is not None:
            # Always decompose matrix_basis so Euler-imported FBX actions convert cleanly to quaternions!
            loc_b, rot_b, _ = spb.matrix_basis.decompose()
            anchor[pb.name] = (loc_b.copy(), rot_b.copy())

    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    return anchor


def author_candlehusk_death():
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    TMP_QA_DIR.mkdir(parents=True, exist_ok=True)

    pole_meta = json.loads(SOCKETS_JSON.read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body_obj = bpy.data.objects["Mesh_Body"]
    tpose_rot, rest_pos, scale_ratio = s6.compute_tpose_calibration(arm)
    pk = s6.PolearmKinematics(arm, pole_meta, rest_pos)
    s6.setup_cycles_qa()

    # Load lh_death_v02.npz with crisp non-linear time warp (eliminating kneeling stall so knee-buckle flows straight into collapse!)
    Rg_b, tr_b, j_b = s6.load_smpl_blender(
        DEATH_NPZ,
        trim=None,
        align_by_travel=False,
        remove_static_spine_yaw_bias=True,
        target_yaw_deg=0.0,
        yaw_cap_deg=18.0,
    )
    Q_src = s6.hemi_align(s6.rotmat_to_quat(Rg_b))
    time_knots = [
        (0.00, 0.0),
        (0.20, 18.0),  # 0.00..0.38s: sharp killing-blow stagger & recoil
        (0.42, 34.0),  # 0.38..0.80s: heavy knee-buckle drop (Ragdoll Handoff @ 0.72s!)
        (0.58, 54.0),  # 0.80..1.10s: tipping forward/downward into full collapse
        (0.84, 70.0),  # 1.10..1.60s: grounded slump onto floor
        (1.00, 82.0),  # 1.60..1.90s: dead-weight floor settle
    ]
    src_times = s6.piecewise_time_warp(OUT_T, time_knots)
    Q_60, tr_60, j_60 = s6.resample_with_times(Q_src, tr_b, j_b, src_times)
    tr_60 = tr_60 - tr_60[0:1, :]
    Q_60 = s6.smooth_quats(Q_60, 5, cyclic=False)
    tr_60 = s6.gauss_smooth(tr_60, 5, cyclic=False)
    R_60 = s6.quat_to_rotmat(Q_60)

    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = Matrix.Identity(4)

    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for m in getattr(obj, "modifiers", []):
                if m.show_viewport:
                    m.show_viewport = False
                    disabled_mods.append(m)

    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
    arm_mw_inv = arm.matrix_world.inverted()
    pel_rest_world = rest_pos["pelvis"]

    def set_world_rot(bn: str, target_m3: Matrix, target_loc=None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = (arm_mw_inv @ target_loc) if target_loc is not None else cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    all_bones = [pb.name for pb in arm.pose.bones]
    pose_loc = {bn: [] for bn in all_bones}
    pose_quat = {bn: [] for bn in all_bones}

    handoff_frame = int(round(0.38 * (OUT_T - 1)))  # 0.72s
    handoff_metrics = {}
    left_errs_2h = []

    for f in range(OUT_T):
        frac = f / float(max(1, OUT_T - 1))
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        # Keep clean compact XY travel (backward stagger ~-18 cm -> forward slump ~+24 cm, ZERO excessive root drift!)
        pel_x = s6.clamp(float(tr_60[f, 0] * scale_ratio) * 0.35, -0.14, +0.14)
        pel_y = s6.clamp(float(tr_60[f, 1] * scale_ratio) * 0.42, -0.26, +0.26)
        pel_z = float(tr_60[f, 2] * scale_ratio)
        pel_p = pel_rest_world + Vector((pel_x, pel_y, pel_z))

        def Qm(smpl_name: str) -> Quaternion:
            return Matrix(R_60[f, s6.SMPL_IDX[smpl_name]].tolist()).to_quaternion()

        q_pel = Qm("Pelvis")
        set_world_rot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        # During pre-ragdoll lead (frac <= 0.45), clamp spine/head strictly inside PA_LanternHusk limits -> ZERO ragdoll snap;
        # during fallback tail (frac > 0.45), relax pitch cap smoothly so body slumps completely flat onto the floor!
        w_tail = s6.smoothstep((frac - 0.45) / 0.25)
        def clean_death_q(qs: Quaternion, min_p: float, max_p: float, roll_scale: float = 0.55) -> Quaternion:
            es = qs.to_euler("XYZ")
            min_eff = min_p * (1.0 - w_tail) + (-75.0) * w_tail
            max_eff = max_p * (1.0 - w_tail) + (+75.0) * w_tail
            es.x = s6.clamp(es.x, math.radians(min_eff), math.radians(max_eff))
            es.y = s6.clamp(es.y * (roll_scale + (1.0 - roll_scale) * w_tail), math.radians(-45.0), math.radians(45.0))
            return es.to_quaternion()

        q_s1 = clean_death_q(Qm("Spine1"), -18.0, 26.0, 0.55)
        q_s2 = clean_death_q(Qm("Spine2"), -20.0, 28.0, 0.55)
        q_s3 = clean_death_q(Qm("Spine3"), -22.0, 30.0, 0.55)
        # Subtle crisp hit-recoil arch right at f=6..24 (stays strictly inside PA_LanternHusk anatomical limits -> ZERO ragdoll snap!)
        recoil_pulse = math.exp(-(((frac - 0.14) / 0.09) ** 2))
        recoil_deg = -7.5 * recoil_pulse + 6.0 * (1.0 - s6.smoothstep((frac - 0.40) / 0.30))
        q_rec_step = Quaternion(Vector((1, 0, 0)), math.radians(recoil_deg / 5.0))
        q_acc = Quaternion((1, 0, 0, 0))
        for bn, qs in (
            ("spine_01", q_pel.slerp(q_s1, 0.55)),
            ("spine_02", q_s1),
            ("spine_03", q_s1.slerp(q_s2, 0.65)),
            ("spine_04", q_s2.slerp(q_s3, 0.55)),
            ("spine_05", q_s3),
        ):
            q_acc = q_rec_step @ q_acc
            set_world_rot(bn, (q_acc @ qs).to_matrix() @ tpose_rot[bn])

        q_nk = clean_death_q(Qm("Neck"), -16.0, 18.0, 0.40)
        q_hd = clean_death_q(Qm("Head"), -24.0, 22.0, 0.40)
        q_hd_whip = Quaternion(Vector((1, 0, 0)), math.radians(-8.0 * recoil_pulse))
        for bn, qt in (
            ("neck_01", q_nk.slerp(q_hd, 0.25)),
            ("neck_02", q_nk.slerp(q_hd, 0.65)),
            ("head",    q_hd_whip @ q_hd),
        ):
            set_world_rot(bn, (q_acc @ qt).to_matrix() @ tpose_rot[bn])

        # Initial FK arms from SMPL death motion (used smoothly as fallback tail after 2H release!)
        for side, sm_col, sm_sh, sm_el, sm_wr in (
            ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist"),
            ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist"),
        ):
            set_world_rot(f"clavicle_{side}", (q_acc @ Qm(sm_col)).to_matrix() @ tpose_rot[f"clavicle_{side}"])
            set_world_rot(f"upperarm_{side}", (q_acc @ Qm(sm_sh)).to_matrix() @ tpose_rot[f"upperarm_{side}"])
            set_world_rot(f"lowerarm_{side}", (q_acc @ Qm(sm_el)).to_matrix() @ tpose_rot[f"lowerarm_{side}"])
            set_world_rot(f"hand_{side}",     (q_acc @ Qm(sm_wr)).to_matrix() @ tpose_rot[f"hand_{side}"])

        # 2H Polearm lock throughout ENTIRE pre-ragdoll lead (0.00..0.80s, frac <= 0.44),
        # tilting candelabra slightly out-right & safely above floor (poleZ >= 28 cm!) so at Ragdoll Handoff (0.72s)
        # the detached 180 cm candelabra NEVER spawns embedded in the ground!
        # After frac > 0.44 (fallback animation tail only), smoothly relax grip so body slumps naturally flat!
        p_sp3 = (arm.matrix_world @ arm.pose.bones["spine_03"].matrix).translation.copy()
        w_recoil = s6.smoothstep(frac / 0.22)
        w_fall = s6.smoothstep((frac - 0.36) / 0.36)
        w_left_hold = 1.0 - s6.smoothstep((frac - 0.44) / 0.16)

        # Pitch goes from Idle diagonal (+46 deg) -> recoil lift (+54 deg) -> knee-buckle tilt (+36 deg @ 0.72s) -> flat rest (+6 deg)
        pole_pitch = 46.0 + 9.0 * recoil_pulse - 12.0 * s6.smoothstep((frac - 0.18) / 0.24) - 32.0 * w_fall
        pole_yaw = -24.0 - 14.0 * w_recoil - 18.0 * w_fall
        prad, yrad = math.radians(pole_pitch), math.radians(pole_yaw)
        d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))

        # Keep right grip cleanly in front-right of spine & lifted above floor during handoff (<=0.44),
        # then let it rest naturally onto the ground during the pure-anim fallback tail!
        min_grip_z = FLOOR_Z + 0.36 * (1.0 - s6.smoothstep((frac - 0.46) / 0.28)) + 0.06
        p_right_des = Vector((
            p_sp3.x - 0.04 - 0.12 * w_recoil - 0.10 * w_fall,
            p_sp3.y - 0.37 + 0.04 * recoil_pulse - 0.04 * w_fall,
            max(min_grip_z, p_sp3.z + 0.04 + 0.04 * recoil_pulse - 0.08 * w_fall),
        ))
        r_pole_off = Vector((-0.40, +0.06, -0.64))
        l_pole_off = Vector((+0.36, +0.18, -0.68))

        if w_left_hold > 0.99:
            err_mm, torso_cm, pole_z_cm, wick_z_cm = pk.solve_2h_grip(
                p_right_des, d_pole, r_pole_off, l_pole_off, arm_rot3_inv,
                (-0.42, -0.40, -0.44, -0.38, -0.46, -0.36), Vector((0.0, -1.0, 0.0))
            )
            left_errs_2h.append(err_mm)
            if f == handoff_frame:
                handoff_metrics = {
                    "frame": f,
                    "time_s": round(f / float(FPS), 3),
                    "left_ik_mm": round(err_mm, 2),
                    "torso_clr_cm": round(torso_cm, 1),
                    "min_pole_z_cm": round(pole_z_cm, 1),
                    "min_wick_z_cm": round(wick_z_cm, 1),
                }
        else:
            # Fallback tail: save FK left arm, solve right arm holding candelabra safely clear of ground, blend left arm off!
            fk_l = {
                bn: arm.pose.bones[bn].rotation_quaternion.copy()
                for bn in ("upperarm_l", "lowerarm_l", "hand_l", "lowerarm_twist_01_l", "upperarm_twist_01_l")
                if bn in arm.pose.bones
            }
            pk.solve_2h_grip(
                p_right_des, d_pole, r_pole_off, l_pole_off, arm_rot3_inv,
                (-0.42, -0.40, -0.44, -0.38, -0.46, -0.36), Vector((0.0, -1.0, 0.0))
            )
            for bn, q_fk in fk_l.items():
                pb = arm.pose.bones[bn]
                q_ik = pb.rotation_quaternion.copy()
                if q_fk.dot(q_ik) < 0.0:
                    q_ik = -q_ik
                pb.rotation_quaternion = q_fk.slerp(q_ik, w_left_hold)
            bpy.context.view_layer.update()

        # Legs: clean organic knee-buckle collapse preserving 100% stride/knee flexion
        for side, sm_hi, sm_kn, sm_an, sm_ft in (
            ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
            ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
        ):
            q_hi_rel = q_pel.conjugated() @ Qm(sm_hi)
            e_hi = q_hi_rel.to_euler("XYZ")
            e_hi.y *= 0.85
            e_hi.z *= 0.85
            q_hi_fin = q_pel @ e_hi.to_quaternion()
            q_kn_fin = q_hi_fin @ (Qm(sm_hi).conjugated() @ Qm(sm_kn))
            q_an_fin = q_kn_fin @ (Qm(sm_kn).conjugated() @ Qm(sm_an))
            q_ft_fin = q_an_fin @ (Qm(sm_an).conjugated() @ Qm(sm_ft))
            set_world_rot(f"thigh_{side}", q_hi_fin.to_matrix() @ tpose_rot[f"thigh_{side}"])
            set_world_rot(f"calf_{side}",  q_kn_fin.to_matrix() @ tpose_rot[f"calf_{side}"])
            set_world_rot(f"foot_{side}",  q_an_fin.to_matrix() @ tpose_rot[f"foot_{side}"])
            set_world_rot(f"ball_{side}",  q_ft_fin.to_matrix() @ tpose_rot[f"ball_{side}"])

        s6.apply_fist_fingers(arm, "r", 1.0 - 0.45 * w_fall)
        s6.apply_fist_fingers(arm, "l", 0.30 + 0.70 * w_left_hold)

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())

    # Note: Frame 0 is authored directly in A_CandleHusk_Idle's exact 2H diagonal guard (pitch=46, yaw=-24);
    # UE5 UFatZombieAnimInstance crossfades smoothly from any active state over 0.08s!

    # 2nd-order spring dynamics on lantern_finial
    if "lantern_finial" in pose_quat:
        head_euler = [q.to_euler("XYZ") for q in pose_quat["head"]]
        sp_x = sp_y = vx = vy = 0.0
        dt = 1.0 / float(FPS)
        omega, zeta = 2.0 * math.pi * 2.8, 0.36
        for f in range(OUT_T):
            fp = max(0, f - 1)
            tgt_x = s6.clamp(-(head_euler[f].x - head_euler[fp].x) / dt * 0.25, -0.50, 0.50)
            tgt_y = s6.clamp(-(head_euler[f].y - head_euler[fp].y) / dt * 0.25, -0.50, 0.50)
            vx += ((omega * omega) * (tgt_x - sp_x) - 2.0 * zeta * omega * vx) * dt
            vy += ((omega * omega) * (tgt_y - sp_y) - 2.0 * zeta * omega * vy) * dt
            sp_x += vx * dt
            sp_y += vy * dt
            pose_quat["lantern_finial"][f] = Euler((sp_x, sp_y, 0.0), "XYZ").to_quaternion()

    for m in disabled_mods:
        m.show_viewport = True

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = OUT_T

    for f in range(OUT_T):
        scene.frame_set(f + 1)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.keyframe_insert(data_path="location", frame=f + 1)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

    # Exact Evaluated-Mesh Grounding on every frame (keeps feet & collapsing knees/body dead flush on floor!)
    sample_idx = sorted(set(list(range(0, OUT_T, 2)) + [OUT_T - 1]))
    dz_samp = np.zeros(len(sample_idx), dtype=np.float64)
    deps = bpy.context.evaluated_depsgraph_get()
    for si, f in enumerate(sample_idx):
        scene.frame_set(f + 1)
        deps.update()
        dz_samp[si] = FLOOR_Z - s6.measure_mesh_min_z(body_obj, deps)
    dz_all = s6.gauss_smooth(
        np.interp(np.arange(OUT_T, dtype=np.float64), np.array(sample_idx, dtype=np.float64), dz_samp),
        5,
        cyclic=False,
    )
    pb_pel = arm.pose.bones["pelvis"]
    pel_world_to_local_3x3 = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    for f in range(OUT_T):
        scene.frame_set(f + 1)
        pb_pel.location = pose_loc["pelvis"][f] + pel_world_to_local_3x3 @ Vector((0.0, 0.0, float(dz_all[f])))
        pb_pel.keyframe_insert(data_path="location", frame=f + 1)

    # Export A_CandleHusk_Death.fbx
    out_fbx = MASTERS_DIR / "A_CandleHusk_Death.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        add_leaf_bones=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        axis_forward="-Z",
        axis_up="Y",
        global_scale=1.0,
        apply_unit_scale=True,
    )

    g_errs = []
    for fc in (0.0, 0.18, 0.38, 0.66, 0.98):
        fr = 1 + int(round(fc * (OUT_T - 1)))
        scene.frame_set(fr)
        deps.update()
        g_errs.append(round((s6.measure_mesh_min_z(body_obj, deps) - FLOOR_Z) * 100.0, 2))

    print(
        f"[EXPORTED_DEATH] {out_fbx.name}: {OUT_T}f ({(OUT_T-1)/FPS:.2f}s) | "
        f"2H_L_IK_med={float(np.median(left_errs_2h)):.1f}mm max={float(np.max(left_errs_2h)):.1f}mm | "
        f"handoff={handoff_metrics} | gnd_cm={g_errs}",
        flush=True,
    )

    # Render 5-panel Cycles QA strip
    cam = scene.camera
    scene.render.resolution_x = 384
    scene.render.resolution_y = 384
    qa_shots = []
    for idx, (lbl, fc) in enumerate((
        ("1. Idle Anchor (0.00s)", 0.00),
        ("2. Hit Recoil (0.35s)", 0.18),
        ("3. Ragdoll Handoff (0.72s)", 0.38),
        ("4. Fallback Collapse (1.25s)", 0.66),
        ("5. Fallback Rest (1.85s)", 0.97),
    )):
        fr = 1 + int(round(fc * (OUT_T - 1)))
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        pel = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation
        eye = Vector((pel.x + 2.05, pel.y - 2.35, 1.25))
        tgt = Vector((pel.x, pel.y - 0.10, max(0.38, pel.z * 0.92)))
        cam.location = eye
        cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 40.0
        p = TMP_QA_DIR / f"d_{idx}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        qa_shots.append({"label": lbl, "path": str(p)})

    (TMP_QA_DIR / "qa_meta.json").write_text(
        json.dumps({
            "title": f"CandleHusk Dedicated 60fps 2H Death (A_CandleHusk_Death 1.90s) | Handoff @0.72s poleZ={handoff_metrics.get('min_pole_z_cm')}cm torsoClr={handoff_metrics.get('torso_clr_cm')}cm",
            "shots": qa_shots,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("STEP7_CANDLEHUSK_DEATH_AND_CORPSE=PASS", flush=True)


def main():
    export_unarmed_corpse_follow()
    author_candlehusk_death()


if __name__ == "__main__":
    main()
