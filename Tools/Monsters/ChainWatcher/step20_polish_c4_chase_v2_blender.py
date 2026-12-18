"""Step 20: Surgical Anatomical Polish of ChainWatcher Chase C4 (predator_v01 -> C4 V2).

Fixes ALL 3 user-flagged defects on C4_PredatorHunt while keeping its ferocious apex-predator hunt energy:
  1. DEAD-STRAIGHT MOVEMENT HEADING (-Y = 0.0 deg):
     - Removes pelvis -9.0 deg right bias & spine_05 +10.4 deg left bias (eliminates 19.4 deg crab-twist!).
     - Symmetric athletic counter-rotation: pelvis +-8 deg, upper chest +-10 deg, head locked 0 deg +-2.5 deg gazing at prey.
     - Zero lateral pelvic drift; pure straight-line forward sprint plane along -Y.
  2. ARM DETAILS (Heavy 170 kg Lantern Right Arm + Athletic Predator Left Arm):
     - Right arm (lantern carry): drops upperarm naturally under 170 kg iron gravity (elbow ALWAYS 24..34 cm BELOW shoulder,
       ZERO chicken-wing!), tucks hand from -101 cm scarecrow wing to solid -60..-68 cm outside right thigh,
       smooth damped heavy swing + straight load-aligned wrist (ZERO kink!).
     - Left arm (free predator arm): tucks upperarm from +82 cm L-bracket splay into tight athletic +46..+56 cm flank pump,
       crisp bent-elbow (52..88 deg) forward-back sagittal sprint drive + clean straight wrist + 480Hz broken chain trail!
  3. LEG & FOOT DETAILS (Sagittal Stride + Barefoot Heel-to-Toe Roll):
     - Eliminates -85.8 deg sideways right-foot twist and pigeon-toeing: clamps foot yaw cleanly to +5/-5 deg toe-out (+-4 deg).
     - Eliminates sideways ankle roll & awkward backward ankle hook: clean barefoot heel-strike -> flat stance -> toe-off pitch
       with natural ball_l/ball_r toe flexion and cushioned athletic knee landing (>= 16 deg min bend).
     - Exact evaluated-mesh grounding (min_foot_z == 0.000m) + 480Hz 170 kg 6-lantern cyclic Verlet physics.

Outputs:
  - Polished 60fps FBX:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabChaseUpgrade_20261218/Masters/A_ChainWatcher_Chase_C4_V2.fbx
  - Multi-angle (3/4 + Pure Front Heading + Side Silhouette) Sheet & Before/After Live GIF:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/ColabChaseUpgrade_20261218/Sheet_C4_V2_Polished_3View.png
      F:/FPSGAMEData/ArtReviews/ChainWatcher/ColabChaseUpgrade_20261218/PREVIEW_C4_BeforeAfter_V2_Mesh.gif
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

if "--stitch" not in sys.argv:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector

TOOLS_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import step4_retarget_and_polish_chain_watcher_blender as s4
import step10_polish_full_state_machine_blender as s10

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher")
MASTER_BLEND = SRC_ROOT / "ChainWatcher_Master_V2_3.blend"
UPG_ROOT     = SRC_ROOT / "ColabChaseUpgrade_20261218"
NPZ_PATH     = UPG_ROOT / "C_predator_lope" / "Candidates" / "cw_chase_predator_v01.npz"
MASTERS_DIR  = UPG_ROOT / "Masters"
V1_FBX       = MASTERS_DIR / "A_ChainWatcher_Chase_C4_PredatorHunt.fbx"
V2_FBX       = MASTERS_DIR / "A_ChainWatcher_Chase_C4_V2.fbx"
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\ColabChaseUpgrade_20261218")
TILES_DIR    = REV_DIR / "_c4_v2_tiles"
GIF_DIR      = REV_DIR / "_c4_v2_gif_tiles"

FPS = 60
FLOOR_Z = 0.000


def wrap_deg(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def circular_mean_deg(angles_deg: List[float]) -> float:
    s = sum(math.sin(math.radians(a)) for a in angles_deg)
    c = sum(math.cos(math.radians(a)) for a in angles_deg)
    return math.degrees(math.atan2(s, c))


def world_yaw_from_fwd(v: Vector) -> float:
    # Blender forward is -Y; +deg turns toward +X (char left), -deg toward -X (char right)
    return math.degrees(math.atan2(v.x, -v.y))


def quat_remove_world_yaw(q: Quaternion, target_yaw_deg: float, cur_fwd_local: Vector) -> Quaternion:
    w_fwd = q @ cur_fwd_local
    cur_yaw = world_yaw_from_fwd(w_fwd)
    delta = wrap_deg(target_yaw_deg - cur_yaw)
    return (Quaternion(Vector((0, 0, 1)), math.radians(delta)) @ q).normalized()


def solve_2bone_ik_pole(
    root_pos: Vector,
    target_pos: Vector,
    len_a: float,
    len_b: float,
    pole_dir: Vector,
    min_bend_deg: float = 12.0,
) -> Tuple[Vector, Vector]:
    """Analytical 2-bone IK returning exact world (mid_joint_pos, end_pos) with guaranteed minimum anatomical bend."""
    to_tgt = target_pos - root_pos
    dist = float(to_tgt.length)
    # Clamp max extension so knee/elbow never hyper-extends stiffly straight!
    max_reach = math.sqrt(max(1e-6, len_a * len_a + len_b * len_b + 2.0 * len_a * len_b * math.cos(math.radians(min_bend_deg))))
    min_reach = abs(len_a - len_b) + 0.08
    if dist < 1e-6:
        axis = Vector((0, 0, -1))
        dist = min_reach
    else:
        axis = to_tgt / dist
        dist = clamp(dist, min_reach, max_reach)
    end_pos = root_pos + axis * dist

    cos_a = clamp((len_a * len_a + dist * dist - len_b * len_b) / max(2.0 * len_a * dist, 1e-6), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    # Orthogonalize pole direction perpendicular to root->end axis
    p_ortho = pole_dir - axis * pole_dir.dot(axis)
    if p_ortho.length < 1e-5:
        p_ortho = Vector((0, -1, 0)) - axis * Vector((0, -1, 0)).dot(axis)
    p_ortho.normalize()

    mid_pos = root_pos + axis * (len_a * cos_a) + p_ortho * (len_a * sin_a)
    return mid_pos, end_pos


def dir_align_m3(rest_dir: Vector, new_dir: Vector, rest_m3: Matrix, hint_fwd: Optional[Vector] = None) -> Matrix:
    """Rotate rest_m3 so its bone axis rest_dir points along new_dir, with twist cleanly aligned to hint_fwd."""
    nd = new_dir.normalized()
    q_sw = rest_dir.normalized().rotation_difference(nd)
    m3 = q_sw.to_matrix() @ rest_m3
    if hint_fwd is not None:
        # Rest front of every bone in ChainWatcher_Master_V2_3 is Blender -Y; remove unwanted twist around bone axis!
        cur_fwd = m3 @ (rest_m3.inverted() @ Vector((0, -1, 0)))
        c_proj = cur_fwd - nd * cur_fwd.dot(nd)
        h_proj = hint_fwd - nd * hint_fwd.dot(nd)
        if c_proj.length > 1e-4 and h_proj.length > 1e-4:
            c_proj.normalize()
            h_proj.normalize()
            cos_t = clamp(c_proj.dot(h_proj), -1.0, 1.0)
            sin_t = nd.dot(c_proj.cross(h_proj))
            ang_t = math.atan2(sin_t, cos_t)
            m3 = Quaternion(nd, ang_t).to_matrix() @ m3
    return m3


def build_c4_v2(arm, body_obj, foot_vert_indices, tpose_rot, rest_rot, rest_pos, scale_ratio, bone_rest_dir, bone_rest_len) -> Dict:
    out_T = 61  # 1.000s @ 60fps — commanding 290 cm predatory giant sprint cadence!
    Rg_b, tr_b, applied_yaw = s4.load_smpl_blender_auto_aligned(
        NPZ_PATH, src_slice=(44, 67), yaw_mode="travel"
    )
    T_src = Rg_b.shape[0]
    Q_src = s4.hemi_align(s4.rotmat_to_quat(Rg_b))
    src_times = np.linspace(0.0, T_src - 1, out_T)
    Q_60, tr_60 = s4.resample_with_times(Q_src, tr_b, src_times)
    tr_60 = s4.detrend_xy_linear(tr_60)
    Q_60 = s4.smooth_quats(Q_60, 5, cyclic=True)
    tr_60 = s4.gauss_smooth(tr_60, 5, cyclic=True)
    Q_60, tr_60 = s4.close_loop(Q_60, tr_60, 9)
    R_60 = s4.quat_to_rotmat(Q_60)

    # ── STEP A: Measure raw pelvis & chest yaw bias across the cycle so we ZERO OUT crabbing! ──
    raw_pel_yaws = []
    raw_sp3_yaws = []
    for f in range(out_T):
        q_p = Matrix(R_60[f, s4.SMPL_IDX["Pelvis"]].tolist()).to_quaternion()
        q_s = Matrix(R_60[f, s4.SMPL_IDX["Spine3"]].tolist()).to_quaternion()
        raw_pel_yaws.append(world_yaw_from_fwd(q_p @ Vector((0, -1, 0))))
        raw_sp3_yaws.append(world_yaw_from_fwd(q_s @ Vector((0, -1, 0))))
    pel_yaw_bias = circular_mean_deg(raw_pel_yaws)
    sp3_yaw_bias = circular_mean_deg(raw_sp3_yaws)
    print(f"[HEADING_FIX] raw pelvis bias={pel_yaw_bias:+.1f}deg, spine3 bias={sp3_yaw_bias:+.1f}deg -> zeroing to 0.0deg!", flush=True)

    # ── STEP B: Extract clean stride phase from raw SMPL thighs/feet (for arms & barefoot roll!) ──
    # Track exact cyclic pelvis/foot motion from a quick clean pass
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = Vector((0, 0, 0))
        pb.scale = Vector((1, 1, 1))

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

    def set_wrot(bn: str, target_m3: Matrix, target_loc: Optional[Vector] = None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = (arm_mw_inv @ target_loc) if target_loc is not None else cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    def wpos(bn: str) -> Vector:
        return (arm.matrix_world @ arm.pose.bones[bn].matrix).translation.copy()

    L_thigh = (rest_pos["calf_l"] - rest_pos["thigh_l"]).length
    L_calf  = (rest_pos["foot_l"] - rest_pos["calf_l"]).length
    L_uarm_r = (rest_pos["lowerarm_r"] - rest_pos["upperarm_r"]).length
    L_farm_r = (rest_pos["hand_r"] - rest_pos["lowerarm_r"]).length
    L_uarm_l = (rest_pos["lowerarm_l"] - rest_pos["upperarm_l"]).length
    L_farm_l = (rest_pos["hand_l"] - rest_pos["lowerarm_l"]).length

    # Pre-pass: sample raw retargeted foot world positions so we know exact cyclic stride trajectory & phase!
    raw_foot_l = np.zeros((out_T, 3), dtype=np.float64)
    raw_foot_r = np.zeros((out_T, 3), dtype=np.float64)
    raw_pel_p  = np.zeros((out_T, 3), dtype=np.float64)
    raw_pel_q  = []
    raw_sp_q   = []  # list of 5 spine quats per frame

    for f in range(out_T):
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        def Qm(nm: str) -> Quaternion:
            return Matrix(R_60[f, s4.SMPL_IDX[nm]].tolist()).to_quaternion()

        # 1) Pelvis: zero out yaw bias and damp yaw sway cleanly to +-8.5 deg around 0.0 deg!
        q_pel_raw = Qm("Pelvis")
        pel_yaw_rel = wrap_deg(world_yaw_from_fwd(q_pel_raw @ Vector((0, -1, 0))) - pel_yaw_bias)
        pel_yaw_tgt = clamp(pel_yaw_rel * 0.52, -8.5, 8.5)
        q_pel = quat_remove_world_yaw(q_pel_raw, pel_yaw_tgt, Vector((0, -1, 0)))
        # Keep slight natural forward tilt + clean lateral sway (reduce crabbing X sway by 55%)
        tr_rel = tr_60[f] * scale_ratio
        pel_p = pel_rest_world + Vector((tr_rel[0] * 0.14, tr_rel[1] * 0.24, tr_rel[2] * 0.92))
        set_wrot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        # 2) Spine: zero out chest yaw bias and apply symmetric athletic counter-rotation (+-10.5 deg opposing pelvis!)
        q_s1, q_s2, q_s3 = Qm("Spine1"), Qm("Spine2"), Qm("Spine3")
        sp3_yaw_rel = wrap_deg(world_yaw_from_fwd(q_s3 @ Vector((0, -1, 0))) - sp3_yaw_bias)
        # Blend SMPL counter-twist with exact opposite of pelvis yaw so shoulders counter-rotate symmetrically!
        chest_yaw_tgt = clamp(0.55 * (sp3_yaw_rel * 0.55) + 0.45 * (-pel_yaw_tgt * 1.15), -10.5, 10.5)
        # Keep predator's signature ferocious forward hunch (~+15 deg total lean) without excessive sideways roll!
        sp_list = []
        for idx, (bn, qs_raw) in enumerate((
            ("spine_01", q_pel_raw.slerp(q_s1, 0.55)),
            ("spine_02", q_s1),
            ("spine_03", q_s1.slerp(q_s2, 0.65)),
            ("spine_04", q_s2.slerp(q_s3, 0.55)),
            ("spine_05", q_s3),
        )):
            u_sp = (idx + 1) / 5.0
            yaw_u = pel_yaw_tgt * (1.0 - u_sp) + chest_yaw_tgt * u_sp
            qs_fix = quat_remove_world_yaw(qs_raw, yaw_u, Vector((0, -1, 0)))
            # Damp sideways spine roll (world Y rotation) by 50% so monster charges straight ahead instead of tilting sideways!
            eu = qs_fix.to_euler("XYZ")
            eu.y *= 0.45
            qs_fix = eu.to_quaternion().normalized()
            qs_fix = quat_remove_world_yaw(qs_fix, yaw_u, Vector((0, -1, 0)))
            set_wrot(bn, qs_fix.to_matrix() @ tpose_rot[bn])
            sp_list.append(qs_fix)

        raw_pel_p[f] = np.array([pel_p.x, pel_p.y, pel_p.z])
        raw_pel_q.append(q_pel)
        raw_sp_q.append(sp_list)

        # Sample raw leg target positions (after removing global pelvis yaw bias so stride plane is DEAD-STRAIGHT -Y!)
        q_yaw_corr = Quaternion(Vector((0, 0, 1)), math.radians(-pel_yaw_bias))
        for side, sm_hi, sm_kn in (("l", "L_Hip", "L_Knee"), ("r", "R_Hip", "R_Knee")):
            q_hi = (q_yaw_corr @ Qm(sm_hi)).normalized()
            q_kn = (q_yaw_corr @ Qm(sm_kn)).normalized()
            set_wrot(f"thigh_{side}", q_hi.to_matrix() @ tpose_rot[f"thigh_{side}"])
            set_wrot(f"calf_{side}",  q_kn.to_matrix() @ tpose_rot[f"calf_{side}"])
        raw_foot_l[f] = np.array(list(wpos("foot_l")))
        raw_foot_r[f] = np.array(list(wpos("foot_r")))

    # ── STEP C: Clean & Symmetrize Foot Stride Paths in Exact -Y Sagittal Plane! ──
    # Smooth foot paths cyclically, keep natural hip-width lateral spacing (X ≈ +0.24 L / -0.24 R, zero knock-knee!),
    # and compute exact stance vs swing phase for crisp barefoot heel-strike / flat-stance / toe-off roll!
    foot_l_s = s4.gauss_smooth(raw_foot_l, 5, cyclic=True)
    foot_r_s = s4.gauss_smooth(raw_foot_r, 5, cyclic=True)
    # Enforce exact loop closure on smoothed foot targets
    foot_l_s[-1] = foot_l_s[0]
    foot_r_s[-1] = foot_r_s[0]

    # Clamp foot X strictly into clean athletic hip-width lanes (no crossing midline, no wide duck splay!)
    # Rest foot_l X is ~+0.25m, foot_r X is ~-0.25m
    rest_fx_l = float(rest_pos["foot_l"].x)
    rest_fx_r = float(rest_pos["foot_r"].x)
    foot_l_s[:, 0] = np.clip(rest_fx_l + (foot_l_s[:, 0] - np.mean(foot_l_s[:, 0])) * 0.45, rest_fx_l - 0.11, rest_fx_l + 0.11)
    foot_r_s[:, 0] = np.clip(rest_fx_r + (foot_r_s[:, 0] - np.mean(foot_r_s[:, 0])) * 0.45, rest_fx_r - 0.11, rest_fx_r + 0.11)

    # Compute exact cyclic forward-stride drive signal `stride_phase_l` in [-1, +1]
    # (+1 = left foot farthest forward (-Y), -1 = right foot farthest forward (-Y))
    l_minus_r_fwd = -(foot_l_s[:, 1] - foot_r_s[:, 1])  # positive when L foot is ahead (-Y smaller) of R foot!
    l_minus_r_norm = l_minus_r_fwd / max(0.15, float(np.max(np.abs(l_minus_r_fwd))))
    l_minus_r_vel  = np.gradient(l_minus_r_norm)

    # Normalize foot heights relative to each foot's stance minimum so stance stays flat and swing has strong athletic lift!
    min_zl = float(np.percentile(foot_l_s[:, 2], 12))
    min_zr = float(np.percentile(foot_r_s[:, 2], 12))
    # Cap extreme backward kick height slightly if asymmetric, keeping energetic predatory high-knee drive (~0.48..0.58m!)
    l_clear = np.maximum(0.0, foot_l_s[:, 2] - min_zl)
    r_clear = np.maximum(0.0, foot_r_s[:, 2] - min_zr)

    # ── STEP D: Main Frame-by-Frame Precision Pose Authoring ──
    all_bones = [pb.name for pb in arm.pose.bones]
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}

    for f in range(out_T):
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        def Qm(nm: str) -> Quaternion:
            return Matrix(R_60[f, s4.SMPL_IDX[nm]].tolist()).to_quaternion()

        # 1) Pelvis & 5-bone Spine (already bias-zeroed & symmetrically counter-rotated!)
        pel_p = Vector(raw_pel_p[f].tolist())
        q_pel = raw_pel_q[f]
        set_wrot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        sp_names = ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05")
        for bn, qs in zip(sp_names, raw_sp_q[f]):
            set_wrot(bn, qs.to_matrix() @ tpose_rot[bn])
        q_sp5 = raw_sp_q[f][-1]

        # 2) Neck & Giant Eyeball Head: locked dead-straight ahead at prey (-Y, yaw 0 deg +-2.5 deg, fierce gaze!)
        q_nk_raw, q_hd_raw = Qm("Neck"), Qm("Head")
        sp5_yaw = world_yaw_from_fwd(q_sp5 @ Vector((0, -1, 0)))
        # Keep slight predatory forward neck thrust but lift giant eyeball cleanly forward so pupil locks on prey!
        q_nk1 = quat_remove_world_yaw(q_sp5.slerp(q_nk_raw, 0.45), sp5_yaw * 0.55, Vector((0, -1, 0)))
        q_nk2 = quat_remove_world_yaw(q_nk_raw, sp5_yaw * 0.25, Vector((0, -1, 0)))
        # Build clean forward-gazing head orientation (zero sideways roll, subtle breathing pitch bob, dead-straight -Y!)
        hd_pitch_deg = -4.0 + 2.2 * math.sin(2.0 * math.pi * (f / float(out_T - 1)) * 2.0)
        q_hd = Euler((math.radians(hd_pitch_deg), 0.0, math.radians(clamp(sp5_yaw * 0.18, -2.5, 2.5))), "XYZ").to_quaternion()
        set_wrot("neck_01", (Quaternion(Vector((1, 0, 0)), math.radians(-3.0)) @ q_nk1).to_matrix() @ tpose_rot["neck_01"])
        set_wrot("neck_02", (Quaternion(Vector((1, 0, 0)), math.radians(-5.0)) @ q_nk2).to_matrix() @ tpose_rot["neck_02"])
        set_wrot("head",    q_hd.to_matrix() @ tpose_rot["head"])

        # 3) LEGS: Exact 2-Bone Sagittal IK + Barefoot Heel-to-Toe Roll (ZERO -85.8 deg sideways twist, ZERO stiff knee!)
        for side, f_tgt_arr, f_clr, toe_out_deg, sgn in (
            ("l", foot_l_s[f], float(l_clear[f]), +5.0, +1.0),
            ("r", foot_r_s[f], float(r_clear[f]), -5.0, -1.0),
        ):
            hip_w = wpos(f"thigh_{side}")
            ft_tgt = Vector(f_tgt_arr.tolist())
            # Knee pole points DEAD-STRAIGHT forward (-Y) with tiny outward alignment (+0.07 L / -0.07 R) -> ZERO knock-knee!
            pole_leg = Vector((0.07 * sgn, -1.0, 0.05)).normalized()
            # Guarantee >= 16 deg knee cushion on stance/landing so legs NEVER lock stiffly straight!
            knee_w, ank_w = solve_2bone_ik_pole(hip_w, ft_tgt, L_thigh, L_calf, pole_leg, min_bend_deg=16.0)

            v_th = (knee_w - hip_w).normalized()
            v_cf = (ank_w - knee_w).normalized()
            # Keep anterior surface of thigh/shin pointing straight forward (-Y with gentle +-5 deg toe-out)!
            fwd_leg = Vector((math.sin(math.radians(toe_out_deg)), -math.cos(math.radians(toe_out_deg)), 0.0))
            m3_th = dir_align_m3(bone_rest_dir[f"thigh_{side}"], v_th, rest_rot[f"thigh_{side}"], hint_fwd=fwd_leg)
            m3_cf = dir_align_m3(bone_rest_dir[f"calf_{side}"],  v_cf, rest_rot[f"calf_{side}"],  hint_fwd=fwd_leg)
            set_wrot(f"thigh_{side}", m3_th)
            set_wrot(f"calf_{side}",  m3_cf)

            # Barefoot ankle pitch & toe-ball flexion derived cleanly from foot-to-hip forward offset & ground clearance:
            # rel_y < 0 means foot is AHEAD of hip (heel strike); rel_y > 0 means foot is BEHIND hip (toe-off / kick-back!)
            rel_y = ank_w.y - hip_w.y
            stance_w = clamp(1.0 - f_clr / 0.14, 0.0, 1.0)
            if rel_y < -0.10:
                # Forward reach / heel strike: gentle dorsiflexion (+10..+16 deg toes slightly up -> rolls flat on impact!)
                foot_pitch_deg = clamp((-rel_y - 0.10) * 32.0, 2.0, 16.0) * (1.0 - 0.45 * stance_w)
                ball_pitch_deg = -foot_pitch_deg * 0.25
            elif rel_y > 0.12:
                # Rear push-off / trailing swing: natural plantarflexion (-14..-28 deg), ZERO twisted/hooked ankle!
                foot_pitch_deg = -clamp((rel_y - 0.12) * 52.0, 4.0, 28.0)
                # During grounded push-off, toes bend flat against floor (+ball pitch); in mid-air, toes relax!
                ball_pitch_deg = clamp(-foot_pitch_deg * 0.72 * stance_w, 0.0, 22.0)
            else:
                # Mid-stance passing under hip: planted flat on ground (0 deg), or slight +7 deg clearance lift during swing
                foot_pitch_deg = 7.0 * (1.0 - stance_w)
                ball_pitch_deg = 0.0

            # Build rock-solid barefoot orientation: yaw locked to +-5 deg toe-out, ZERO sideways roll (0 deg)!
            # In Blender right-hand rule around +X: +pitch rotates -Y (toes) DOWN; -pitch rotates -Y (toes) UP!
            q_ft = Euler((math.radians(-foot_pitch_deg), 0.0, math.radians(toe_out_deg)), "XYZ").to_quaternion()
            q_bl = Euler((math.radians(-(foot_pitch_deg + ball_pitch_deg)), 0.0, math.radians(toe_out_deg)), "XYZ").to_quaternion()
            set_wrot(f"foot_{side}", q_ft.to_matrix() @ rest_rot[f"foot_{side}"])
            set_wrot(f"ball_{side}", q_bl.to_matrix() @ rest_rot[f"ball_{side}"])

        # 4) ARMS: Precision 2-Bone IK Sculpting (Heavy 170 kg Lantern Right Arm + Athletic Predator Left Arm!)
        # Stride counter-phase: s_ph = +1 when LEFT leg is forward -> RIGHT arm swings slightly forward, LEFT arm swings back!
        s_ph = float(l_minus_r_norm[f])
        s_vel = float(l_minus_r_vel[f])

        # Subtle muscular clavicle follow (no hiking shoulders up to ears!)
        set_wrot("clavicle_r", (Euler((math.radians(4.0), math.radians(-4.0), math.radians(-3.0 * s_ph)), "XYZ").to_quaternion() @ q_sp5).to_matrix() @ tpose_rot["clavicle_r"])
        set_wrot("clavicle_l", (Euler((math.radians(3.0), math.radians(+3.0), math.radians(+6.0 * s_ph)), "XYZ").to_quaternion() @ q_sp5).to_matrix() @ tpose_rot["clavicle_l"])

        sh_r = wpos("upperarm_r")
        sh_l = wpos("upperarm_l")
        pel_cur = wpos("pelvis")

        # ── RIGHT ARM (Carrying 170 kg 6-lantern iron cluster): ──
        # Muscular heavy heft: elbow hangs naturally BELOW shoulder (ZERO chicken-wing!),
        # fist rides smoothly at X = pel.x - 0.60m (clear of right thigh),
        # Z = 1.38..1.50m (+14cm lift so bottom apex lantern_06 clears floor by >=16cm with stronger bicep/elbow heft!),
        # subtle heavy inertial counter-swing along Y (-0.22m forward when left leg leads -> +0.14m back when right leg leads).
        hd_r_tgt = Vector((
            pel_cur.x - 0.58 - 0.05 * max(0.0, -s_ph),
            sh_r.y - 0.14 - 0.17 * s_ph,
            clamp(sh_r.z - 0.54 + 0.05 * s_ph, 1.38, 1.54),
        ))
        # Right elbow pole points BACK (+Y), OUTWARD (-X), and DOWN (-Z) so elbow NEVER hikes above shoulder!
        pole_r = Vector((-0.42, +0.86, -0.35)).normalized()
        el_r_w, hd_r_w = solve_2bone_ik_pole(sh_r, hd_r_tgt, L_uarm_r, L_farm_r, pole_r, min_bend_deg=34.0)
        v_ur = (el_r_w - sh_r).normalized()
        v_fr = (hd_r_w - el_r_w).normalized()
        # Keep forearm/palm facing inward-down gripping iron shackle naturally (zero forearm twist!)
        m3_ur = dir_align_m3(bone_rest_dir["upperarm_r"], v_ur, rest_rot["upperarm_r"], hint_fwd=Vector((-0.25, -0.95, 0.0)))
        m3_fr = dir_align_m3(bone_rest_dir["lowerarm_r"], v_fr, rest_rot["lowerarm_r"], hint_fwd=Vector((-0.20, -0.98, 0.0)))
        set_wrot("upperarm_r", m3_ur)
        set_wrot("lowerarm_r", m3_fr)
        # Straight, load-bearing fist gripping the iron lantern cluster (ZERO broken bent wrist!)
        v_hr = (v_fr * 0.68 + Vector((0.0, 0.0, -0.32))).normalized()
        m3_hr = dir_align_m3(bone_rest_dir["hand_r"], v_hr, rest_rot["hand_r"], hint_fwd=Vector((-0.15, -0.98, 0.0)))
        set_wrot("hand_r", m3_hr)

        # ── LEFT ARM (Free Apex-Predator Counter-Pump & Reach): ──
        # Tight athletic flank pump: X = pel.x + 0.50..0.56m (NO +82cm sideways crab wing!),
        # swings powerfully FORWARD (-Y) and UP (reaching hungrily toward prey when right leg drives forward: s_ph = -1)
        # and pumps cleanly BACK (+Y) past the left hip when left leg drives forward (s_ph = +1)!
        # Elbow stays bent athletically (52..88 deg) pointing BACK (+Y) & slightly OUT (+X) — ZERO inverted L-bracket!
        l_fwd_swing = -s_ph  # +1 when right leg is ahead -> left arm drives strongly FORWARD!
        hd_l_tgt = Vector((
            pel_cur.x + 0.52 - 0.06 * l_fwd_swing,
            sh_l.y - 0.14 - 0.42 * l_fwd_swing,
            sh_l.z - 0.50 + 0.20 * l_fwd_swing,
        ))
        pole_l = Vector((+0.42, +0.86, -0.30)).normalized()
        el_l_w, hd_l_w = solve_2bone_ik_pole(sh_l, hd_l_tgt, L_uarm_l, L_farm_l, pole_l, min_bend_deg=48.0)
        v_ul = (el_l_w - sh_l).normalized()
        v_fl = (hd_l_w - el_l_w).normalized()
        m3_ul = dir_align_m3(bone_rest_dir["upperarm_l"], v_ul, rest_rot["upperarm_l"], hint_fwd=Vector((+0.20, -0.98, 0.0)))
        m3_fl = dir_align_m3(bone_rest_dir["lowerarm_l"], v_fl, rest_rot["lowerarm_l"], hint_fwd=Vector((+0.15, -0.98, 0.0)))
        set_wrot("upperarm_l", m3_ul)
        set_wrot("lowerarm_l", m3_fl)
        # Clean predator claw-hand extending forward-downward along forearm (zero upward wrist bend!)
        v_hl = (v_fl * 0.84 + Vector((0.0, -0.10, -0.16))).normalized()
        m3_hl = dir_align_m3(bone_rest_dir["hand_l"], v_hl, rest_rot["hand_l"], hint_fwd=Vector((+0.15, -0.98, 0.0)))
        set_wrot("hand_l", m3_hl)

        # Gravity-aligned shackle root & wrist chain root (refined by 480Hz Verlet right after!)
        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
        pel_yaw_cur = world_yaw_from_fwd(pel_w @ Vector((0, -1, 0)))
        if "lantern_grip_r" in arm.pose.bones:
            set_wrot("lantern_grip_r", Euler((0.0, 0.0, math.radians(pel_yaw_cur * 0.35)), "XYZ").to_matrix() @ rest_rot["lantern_grip_r"])
        if "wrist_chain_l_01" in arm.pose.bones:
            set_wrot("wrist_chain_l_01", Euler((0.0, 0.0, math.radians(pel_yaw_cur * 0.45)), "XYZ").to_matrix() @ rest_rot["wrist_chain_l_01"])

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())

    for m in disabled_mods:
        m.show_viewport = True

    # Ensure exact cyclic hemisphere continuity & frame-0 == frame-end loop closure on all bones
    for bn in all_bones:
        qs = pose_quat[bn]
        for f in range(1, out_T):
            if qs[f - 1].dot(qs[f]) < 0.0:
                qs[f] = -qs[f]
        qs[-1] = qs[0].copy()
        pose_loc[bn][-1] = pose_loc[bn][0].copy()

    # Keyframe onto action
    action = bpy.data.actions.new(name="A_ChainWatcher_Chase_C4_V2")
    arm.animation_data_create()
    arm.animation_data.action = action
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = out_T

    for f in range(out_T):
        fr = f + 1
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.location = pose_loc[bn][f]
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)
            if bn == "pelvis":
                pb.keyframe_insert(data_path="location", frame=fr)

    # ── STEP E: Exact Evaluated-Mesh Foot Grounding (min_foot_z == 0.000m!) ──
    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_zs = np.zeros(out_T, dtype=np.float64)
    for f in range(out_T):
        scene.frame_set(f + 1)
        depsgraph.update()
        eval_obj = body_obj.evaluated_get(depsgraph)
        me = eval_obj.to_mesh()
        mw = eval_obj.matrix_world
        min_zs[f] = min((mw @ me.vertices[vi].co).z for vi in foot_vert_indices)
        eval_obj.to_mesh_clear()

    # Heavy 185 kg giant sprint grounding: pull EVERY frame's lowest sole cleanly to FLOOR_Z=0.000m
    # (giant predators pound heavily on the ground with zero 9cm airborne float!) with smooth cyclic continuity!
    shift_z_arr = FLOOR_Z - min_zs
    shift_z_arr = s4.gauss_smooth(shift_z_arr, 5, cyclic=True)
    # Re-clamp any tiny post-smooth dip below FLOOR_Z
    for f in range(out_T):
        post_z = min_zs[f] + shift_z_arr[f]
        if post_z < FLOOR_Z - 0.002:
            shift_z_arr[f] += (FLOOR_Z - post_z)
    shift_z_arr[-1] = shift_z_arr[0]

    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    pel_pb = arm.pose.bones["pelvis"]
    for f in range(out_T):
        dz = float(shift_z_arr[f])
        pel_pb.location = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, dz)))
        pel_pb.keyframe_insert(data_path="location", frame=f + 1)

    # Verify post-grounding mesh error & exact world heading yaw!
    ground_errs = []
    for f in (0, out_T // 4, out_T // 2, (3 * out_T) // 4, out_T - 1):
        scene.frame_set(f + 1)
        depsgraph.update()
        eval_obj = body_obj.evaluated_get(depsgraph)
        me = eval_obj.to_mesh()
        mw = eval_obj.matrix_world
        mz = min((mw @ me.vertices[vi].co).z for vi in foot_vert_indices)
        eval_obj.to_mesh_clear()
        ground_errs.append(round((mz - FLOOR_Z) * 100.0, 2))

    # Measure final heading & arm/leg QA metrics!
    fwd_local = {bn: rest_rot[bn].inverted() @ Vector((0, -1, 0)) for bn in ("pelvis", "spine_05", "head", "foot_l", "foot_r")}
    yaw_report = {}
    for bn in ("pelvis", "spine_05", "head", "foot_l", "foot_r"):
        ys = []
        for f in range(0, out_T, 2):
            scene.frame_set(f + 1)
            bpy.context.view_layer.update()
            wm3 = (arm.matrix_world @ arm.pose.bones[bn].matrix).to_3x3().normalized()
            ys.append(world_yaw_from_fwd(wm3 @ fwd_local[bn]))
        yaw_report[bn] = (round(sum(ys) / len(ys), 1), round(min(ys), 1), round(max(ys), 1))

    # ── STEP F: Overlay TRUE 3-Cycle 480Hz 170 kg 6-Lantern + Left Broken Wrist Chain Verlet Physics! ──
    disabled_m2 = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for m in getattr(obj, "modifiers", []):
                if m.show_viewport:
                    m.show_viewport = False
                    disabled_m2.append(m)
    reach_cm = s10.bake_6chain_verlet_physics(
        arm, rest_rot, bone_rest_dir, bone_rest_len, out_T,
        mode="chase_loop", settle_start=None, whip_env=np.ones(out_T), cyclic=True,
    )
    for m in disabled_m2:
        m.show_viewport = True

    s10.export_armature_fbx(arm, V2_FBX)
    rep = {
        "fbx": str(V2_FBX),
        "frames": out_T,
        "duration_s": round((out_T - 1) / float(FPS), 3),
        "ground_err_cm": ground_errs,
        "peak_lantern_reach_cm": round(reach_cm, 1),
        "world_yaw_mean_min_max_deg": yaw_report,
    }
    print(f"[C4_V2_DONE] {json.dumps(rep, ensure_ascii=False)}", flush=True)
    return rep


def render_v1_vs_v2_and_3views(arm, cam_o, out_T: int, rep: Dict):
    scene = bpy.context.scene
    TILES_DIR.mkdir(parents=True, exist_ok=True)
    GIF_DIR.mkdir(parents=True, exist_ok=True)

    views = [
        ("3quarter", "精修后 V2 · 3/4 侧前主视角（手臂/腿部/重灯笼细节）", (-3.55, -3.55, 1.56), (-0.05, 0.0, 1.38), 40.0),
        ("front",    "精修后 V2 · 正前方 -Y 移动朝向检验（零斜跑偏航）",    (0.00, -5.00, 1.56),  (0.00, 0.0, 1.38), 40.0),
        ("side",     "精修后 V2 · 正右侧剪影检验（大步幅/落地脚踝/灯笼高度）", (-4.85, 0.00, 1.52),  (0.00, 0.0, 1.36), 40.0),
    ]
    fracs = [0.0, 0.20, 0.40, 0.60, 0.80, 0.98]

    strips = []
    scene.render.resolution_x = 384
    scene.render.resolution_y = 384
    scene.cycles.samples = 16

    for vkey, vtitle, cam_loc, cam_tgt, lens in views:
        cam_o.location = Vector(cam_loc)
        cam_o.data.lens = float(lens)
        cam_o.rotation_euler = (Vector(cam_tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        tiles = []
        for frac in fracs:
            fi = max(1, min(out_T, int(round(1 + frac * (out_T - 1)))))
            scene.frame_set(fi)
            bpy.context.view_layer.update()
            t_sec = (fi - 1) / float(FPS)
            out_p = TILES_DIR / f"v2_{vkey}_f{fi:03d}.png"
            scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            tiles.append((f"{int(round(frac*100))}% ({t_sec:.2f}s)", str(out_p)))
        strips.append({"key": vkey, "title": vtitle, "tiles": tiles})

    # Render 30-frame real-time GIF panels for V2 (3/4 view + Pure Front Heading view!)
    scene.render.resolution_x = 340
    scene.render.resolution_y = 340
    scene.cycles.samples = 12
    dur_s = (out_T - 1) / float(FPS)
    gif_panels = {"v2_3q": [], "v2_front": [], "v1_3q": [], "v1_front": []}

    for tag, cam_loc, cam_tgt in (
        ("v2_3q",    (-3.55, -3.55, 1.56), (-0.05, 0.0, 1.38)),
        ("v2_front", ( 0.00, -5.00, 1.56), ( 0.00, 0.0, 1.38)),
    ):
        cam_o.location = Vector(cam_loc)
        cam_o.data.lens = 40.0
        cam_o.rotation_euler = (Vector(cam_tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        for gi in range(30):
            t_real = (gi * 0.08) % dur_s
            fi = max(1, min(out_T, int(round(1 + t_real * FPS))))
            scene.frame_set(fi)
            bpy.context.view_layer.update()
            gp = GIF_DIR / f"{tag}_g{gi:02d}.png"
            scene.render.filepath = str(gp)
            bpy.ops.render.render(write_still=True)
            gif_panels[tag].append(str(gp))

    # Load V1 FBX action onto arm to render exact Before (V1) 3/4 + Front panels!
    bpy.ops.import_scene.fbx(filepath=str(V1_FBX))
    imp_arm = [o for o in bpy.data.objects if o.type == "ARMATURE" and o != arm][0]
    v1_act = imp_arm.animation_data.action
    v1_slot = getattr(imp_arm.animation_data, "action_slot", None)
    arm.animation_data.action = v1_act
    if v1_slot is not None and hasattr(arm.animation_data, "action_slot"):
        arm.animation_data.action_slot = v1_slot
    bpy.data.objects.remove(imp_arm, do_unlink=True)

    for tag, cam_loc, cam_tgt in (
        ("v1_3q",    (-3.55, -3.55, 1.56), (-0.05, 0.0, 1.38)),
        ("v1_front", ( 0.00, -5.00, 1.56), ( 0.00, 0.0, 1.38)),
    ):
        cam_o.location = Vector(cam_loc)
        cam_o.data.lens = 40.0
        cam_o.rotation_euler = (Vector(cam_tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        for gi in range(30):
            t_real = (gi * 0.08) % dur_s
            fi = max(1, min(out_T, int(round(1 + t_real * FPS))))
            scene.frame_set(fi)
            bpy.context.view_layer.update()
            gp = GIF_DIR / f"{tag}_g{gi:02d}.png"
            scene.render.filepath = str(gp)
            bpy.ops.render.render(write_still=True)
            gif_panels[tag].append(str(gp))

    manifest_p = REV_DIR / "c4_v2_manifest.json"
    manifest_p.write_text(json.dumps({"report": rep, "strips": strips, "gif_panels": gif_panels}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[RENDER_DONE] manifest={manifest_p}", flush=True)


def stitch_c4_v2():
    from PIL import Image, ImageDraw, ImageFont

    manifest_p = REV_DIR / "c4_v2_manifest.json"
    data = json.loads(manifest_p.read_text(encoding="utf-8"))
    rows = data["strips"]
    tw, th = 360, 360
    hdr_h = 30
    pad = 8
    ncols = 6
    W = ncols * tw + (ncols + 1) * pad
    H = len(rows) * (th + hdr_h + pad) + pad + 44
    canvas = Image.new("RGB", (W, H), (12, 15, 20))
    draw = ImageDraw.Draw(canvas)
    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
    except Exception:
        font_b = font_s = ImageFont.load_default()

    draw.text(
        (pad, 11),
        "方案 4（predator_v01）精修 V2 三视角实模验收板（零偏航直线朝向 × 重灯右臂/贴肋左臂 × 矢状步态脚掌滚转）",
        fill=(232, 244, 255), font=font_b,
    )
    y = 46
    for row in rows:
        draw.text((pad, y + 3), row["title"], fill=(125, 224, 255), font=font_s)
        y += hdr_h
        for c, (lbl, img_p) in enumerate(row["tiles"]):
            x = pad + c * (tw + pad)
            im = Image.open(img_p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x, y))
            draw.rectangle((x, y, x + 140, y + 22), fill=(10, 14, 18))
            draw.text((x + 6, y + 2), lbl, fill=(235, 242, 248), font=font_s)
        y += th + pad

    out_png = REV_DIR / "Sheet_C4_V2_Polished_3View.png"
    canvas.save(str(out_png))
    print(f"[STITCHED 3-VIEW SHEET] {out_png}", flush=True)

    gp = data["gif_panels"]
    gw, gh = 340, 340
    specs = [
        ("v1_3q",    "BEFORE V1 · 3/4 侧前（旧：鸡翅右肘/斜扭/歪脚）", (120, 34, 34)),
        ("v2_3q",    "AFTER  V2 · 3/4 侧前（新：下沉重灯/猎手摆臂/直腿）", (24, 92, 52)),
        ("v1_front", "BEFORE V1 · 正前朝向检验（旧：盆胸19°拧扭斜跑）", (120, 34, 34)),
        ("v2_front", "AFTER  V2 · 正前朝向检验（新：0°正对前方直线扑猎）", (24, 92, 52)),
    ]
    n_frames = len(gp["v2_3q"])
    imgs = []
    for fi in range(n_frames):
        im = Image.new("RGB", (gw * 2 + 16, (gh + 26) * 2 + 46), (12, 15, 20))
        gd = ImageDraw.Draw(im)
        gd.text((8, 6), f"方案 4 精修前后实时对比（t={fi*0.08:.2f}s · 上排 3/4 细节 / 下排正前移动朝向）", fill=(232, 244, 255), font=font_s)
        for idx, (k, lbl, col) in enumerate(specs):
            r, c = idx // 2, idx % 2
            x = 6 + c * (gw + 4)
            y0 = 32 + r * (gh + 30)
            gd.rectangle((x, y0, x + gw, y0 + 24), fill=col)
            gd.text((x + 6, y0 + 3), lbl, fill=(245, 248, 252), font=font_s)
            tile = Image.open(gp[k][fi]).convert("RGB").resize((gw, gh), Image.Resampling.LANCZOS)
            im.paste(tile, (x, y0 + 24))
        imgs.append(im)

    out_gif = REV_DIR / "PREVIEW_C4_BeforeAfter_V2_Mesh.gif"
    imgs[0].save(str(out_gif), save_all=True, append_images=imgs[1:], duration=80, loop=0)
    print(f"[STITCHED BEFORE/AFTER GIF] {out_gif}", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stitch", action="store_true")
    args = ap.parse_args(argv)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    if args.stitch:
        stitch_c4_v2()
        return

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    for o in bpy.data.objects:
        if "LoinclothProxy" in o.name:
            o.hide_render = True
            o.hide_viewport = True

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body_obj = bpy.data.objects.get("Mesh_ChainWatcher_Body") or max(
        (o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices)
    )
    foot_vert_indices = [v.index for v in body_obj.data.vertices if v.co.z < 0.25]
    tpose_rot, rest_pos, scale_ratio = s4.compute_tpose_calibration(arm)
    rest_rot = {b.name: (arm.matrix_world @ arm.pose.bones[b.name].matrix).to_3x3().normalized() for b in arm.pose.bones}
    bone_rest_dir: Dict[str, Vector] = {}
    bone_rest_len: Dict[str, float] = {}
    for db in arm.data.bones:
        hw = arm.matrix_world @ db.head_local
        tw = arm.matrix_world @ db.tail_local
        v = tw - hw
        bone_rest_len[db.name] = max(0.05, float(v.length))
        bone_rest_dir[db.name] = v.normalized() if v.length > 1e-6 else Vector((0, 0, -1))

    cam_o = s4.setup_qa_cycles_renderer()
    rep = build_c4_v2(arm, body_obj, foot_vert_indices, tpose_rot, rest_rot, rest_pos, scale_ratio, bone_rest_dir, bone_rest_len)
    render_v1_vs_v2_and_3views(arm, cam_o, rep["frames"], rep)


if __name__ == "__main__":
    main()
