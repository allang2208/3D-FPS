"""Step 11: Blender 5.1 Headless 60fps Retarget, 2-Bone IK, Whole-Body Supine Grounding,
30-Finger Choreography & V4 Midline Cranial Fissure Polish for SK_SteleCantor's 9 Basic Motions:
  1. A_SC_Idle_Closed  (193f / 3.20s, Loop)   - MotionBricks FP16 neural statue breathing + head-listen twitch
  2. A_SC_Idle_Open    (157f / 2.60s, Loop)   - MotionBricks FP16 predatory split-skull stalker breathing
  3. A_SC_Walk         ( 91f / 1.50s, Loop)   - MotionBricks FP16 tall solemn oracle patrol stride (In-Place)
  4. A_SC_Chase        ( 58f / 0.95s, Loop)   - MotionBricks FP16 frenzied forward-leaning split-skull sprint (In-Place)
  5. A_SC_Knockdown    ( 82f / 1.35s, NoLoop) - MotionBricks FP16 explosive backward launch -> supine slam
  6. A_SC_GetUp        (127f / 2.10s, NoLoop) - MotionBricks FP16 1:1 chained from Knockdown -> spider hand-plant rise
  7. A_SC_HitReact     ( 40f / 0.65s, NoLoop) - MotionBricks FP16 sharp 0.65s chest/head impact recoil
  8. A_SC_Stun_Loop    (145f / 2.40s, Loop)   - MotionBricks FP16 continuous posture-broken vertigo sway clutching skull
  9. A_SC_Death        (133f / 2.20s, NoLoop) - MotionBricks FP16 colossal knee-buckle sideways-back collapse (Ragdoll V3 ready)

Preserves existing dual-form & combat special clips inside `SK_SteleCantor_Anims_V1.blend`,
exports all 9 UE5-ready 60fps FBXs, updates `motion_contract_v1.json`, and renders real-mesh QA sheets & 4 GIFs.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

TOOLS_CW = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
if str(TOOLS_CW) not in sys.path:
    sys.path.insert(0, str(TOOLS_CW))

import step4_retarget_and_polish_chain_watcher_blender as ret

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
ANIM_DIR     = ROOT / "Animations"
RECEIPTS_DIR = ROOT / "Receipts"
MB_CAND_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\MotionBricks_BasicSuite_20261224\Candidates")
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261224-SteleCantor-BasicAnims-V1")
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\basic_qa")

for d in (ANIM_DIR, RECEIPTS_DIR, REV_DIR, SCRATCH_DIR):
    d.mkdir(parents=True, exist_ok=True)

FPS = 60
FLOOR_Z = 0.0  # cm-native SK_SteleCantor (scale_length=0.01, 340.0cm tall)
SMPL_IDX = ret.SMPL_IDX


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def sstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def knots(t: float, pts: List[Tuple[float, float]]) -> float:
    if t <= pts[0][0]:
        return float(pts[0][1])
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0)
            return float(v0 + (v1 - v0) * sstep(u))
    return float(pts[-1][1])


def rot_world_euler(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Matrix:
    return Euler((math.radians(x), math.radians(y), math.radians(z)), "XYZ").to_matrix()


def set_v4_fissure(arm, rest_mat: Dict[str, Matrix], open_alpha: float, chatter: float = 0.0, rib_extra: float = 0.0, pulse: float = 0.0):
    """Drive 64-bone V4 True Midline Cranial Fissure + Ribcage Chasm cleanly (ZERO flapping faceplates!)."""
    oa = clamp(open_alpha, 0.0, 1.15)
    yaw_deg = 23.5 * oa + (chatter * 2.4 if oa > 0.12 else 0.0)
    splay_deg = 4.5 * oa

    def set_wdelta(bn: str, wrot3: Matrix):
        pb = arm.pose.bones[bn]
        R_rest = rest_mat[bn].to_3x3()
        R_loc = R_rest.inverted() @ wrot3 @ R_rest
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = R_loc.to_quaternion()

    if abs(yaw_deg) > 1e-3:
        set_wdelta("head_split_l", rot_world_euler(0.0, -splay_deg, yaw_deg))
        set_wdelta("head_split_r", rot_world_euler(0.0, splay_deg, -yaw_deg))
    else:
        for bn in ("head_split_l", "head_split_r"):
            arm.pose.bones[bn].rotation_quaternion = Quaternion((1, 0, 0, 0))

    rib_deg = -24.0 + 42.0 * oa + rib_extra
    set_wdelta("rib_cage_l", rot_world_euler(0.0, 0.0, rib_deg))
    set_wdelta("rib_cage_r", rot_world_euler(0.0, 0.0, -rib_deg))

    ch = arm.pose.bones["chasm_core"]
    ch.location = Vector((0.0, -4.5 + 8.5 * oa + pulse * 1.8, 0.0))
    ch.scale = Vector((0.80 + 0.30 * oa + pulse * 0.06, 1.0, 0.94 + 0.10 * oa))


def set_30_fingers(arm, side: str, thumb_c, idx_c, mid_c, rng_c, pnk_c, splay_deg: float = 0.0):
    """Exact 15-phalanx palmar curl & MCP splay per hand (negative local X = palmar curl)."""
    specs = [
        ("thumb", thumb_c, 0.0),
        ("index", idx_c, -1.2 * splay_deg),
        ("middle", mid_c, -0.35 * splay_deg),
        ("ring", rng_c, 0.55 * splay_deg),
        ("pinky", pnk_c, 1.35 * splay_deg),
    ]
    for fn, (c1, c2, c3), sp in specs:
        for idx, deg, sl in ((1, c1, sp), (2, c2, 0.0), (3, c3, 0.0)):
            pb = arm.pose.bones[f"{fn}_0{idx}_{side}"]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Euler((math.radians(-deg), 0.0, math.radians(sl)), "XYZ").to_quaternion()


def apply_clip_fissure_and_fingers(arm, rest_mat: Dict[str, Matrix], clip_name: str, u: float):
    """Per-clip creature personality layer: V4 midline skull fissure + ribcage chasm + 30 precision fingers!"""
    if clip_name == "A_SC_Idle_Closed":
        # Sealed marble statue with tiny 3.5% blood-glinting tremor during head-listen moments
        twitch = math.exp(-((u - 0.25) / 0.05) ** 2) + 0.7 * math.exp(-((u - 0.75) / 0.05) ** 2)
        set_v4_fissure(arm, rest_mat, 0.035 * twitch, chatter=0.0, rib_extra=1.2 * math.sin(2 * math.pi * u))
        for s, ph in (("l", 0.0), ("r", 1.1)):
            c = 20.0 + 3.5 * math.sin(2 * math.pi * u + ph)
            set_30_fingers(arm, s, (16, 18, 12), (c, c + 12, c + 6), (c + 3, c + 15, c + 8), (c + 6, c + 18, c + 10), (c + 9, c + 20, c + 12), splay_deg=2.5)
    elif clip_name == "A_SC_Idle_Open":
        br = math.sin(2 * math.pi * u)
        ch = math.sin(10 * math.pi * u) * 0.6 + math.sin(16 * math.pi * u) * 0.4
        set_v4_fissure(arm, rest_mat, 0.96 + 0.08 * br, chatter=ch, rib_extra=5.0 * br, pulse=0.8 * br)
        for s, ph in (("l", 0.0), ("r", 1.6)):
            w1 = 8.0 * math.sin(2 * math.pi * u + ph)
            w2 = 8.0 * math.sin(2 * math.pi * u + ph + 1.0)
            set_30_fingers(arm, s, (26, 30, 22), (24 + w1, 46 + w1, 34), (30 + w2, 54 + w2, 40), (36 - w1, 58 - w1, 44), (42 - w2, 62 - w2, 46), splay_deg=8.0)
    elif clip_name == "A_SC_Walk":
        # Hairline 10% glowing blood-fissure crack as veiled statue stalks forward
        br = math.sin(4 * math.pi * u)
        set_v4_fissure(arm, rest_mat, 0.10 + 0.04 * br, chatter=0.0, rib_extra=2.0 * br)
        for s, ph in (("l", 0.0), ("r", math.pi)):
            c = 24.0 + 6.0 * math.sin(2 * math.pi * u + ph)
            set_30_fingers(arm, s, (20, 22, 14), (c, c + 16, c + 10), (c + 4, c + 20, c + 14), (c + 8, c + 22, c + 16), (c + 11, c + 24, c + 18), splay_deg=4.0)
    elif clip_name == "A_SC_Chase":
        # Wide-open roaring vertical fissure chasing down prey!
        br = math.sin(4 * math.pi * u)
        ch = math.sin(12 * math.pi * u)
        set_v4_fissure(arm, rest_mat, 1.02 + 0.06 * br, chatter=ch, rib_extra=6.0 * br, pulse=0.7 * br)
        for s, ph in (("l", 0.0), ("r", math.pi)):
            c = 34.0 + 10.0 * math.sin(2 * math.pi * u + ph)
            set_30_fingers(arm, s, (30, 34, 24), (c, c + 24, c + 16), (c + 4, c + 26, c + 18), (c + 8, c + 28, c + 20), (c + 12, c + 30, c + 22), splay_deg=9.5)
    elif clip_name == "A_SC_Knockdown":
        # Bursts wide on blast impact -> rattles half-open supine on stone floor!
        oa = knots(u, [(0.0, 0.85), (0.18, 1.05), (0.58, 0.62), (0.78, 0.42), (1.0, 0.45)])
        ch = math.sin(16 * math.pi * u) * max(0.0, 1.0 - u * 1.15)
        set_v4_fissure(arm, rest_mat, oa, chatter=ch, rib_extra=-6.0 * sstep(u))
        # Shock-splayed claws on launch -> curling slightly on floor impact
        sp = knots(u, [(0.0, 8.0), (0.25, 14.0), (0.65, 5.0), (1.0, 3.0)])
        c = knots(u, [(0.0, 28.0), (0.25, 10.0), (0.65, 34.0), (1.0, 26.0)])
        for s in ("l", "r"):
            set_30_fingers(arm, s, (c * 0.7, c * 0.8, c * 0.5), (c, c + 14, c + 8), (c + 3, c + 16, c + 10), (c + 6, c + 18, c + 12), (c + 8, c + 20, c + 14), splay_deg=sp)
    elif clip_name == "A_SC_GetUp":
        # Exact 0.45 match to Knockdown end -> clenches tight during floor push-off -> rips wide roaring on rise!
        oa = knots(u, [(0.0, 0.45), (0.25, 0.25), (0.55, 0.35), (0.80, 1.06), (1.0, 0.96)])
        ch = math.sin(14 * math.pi * u) * sstep((u - 0.65) / 0.25)
        set_v4_fissure(arm, rest_mat, oa, chatter=ch, rib_extra=knots(u, [(0.0, -6.0), (0.55, -2.0), (0.82, 8.0), (1.0, 2.0)]))
        # Flat splayed palm/fingers bracing stone floor during u in [0.22..0.60], then spider-claws re-curling!
        plant = sstep((u - 0.16) / 0.14) * (1.0 - sstep((u - 0.56) / 0.14))
        c = 28.0 * (1.0 - plant) + 8.0 * plant
        sp = 6.0 + 7.5 * plant
        for s in ("l", "r"):
            set_30_fingers(arm, s, (c * 0.8, c * 0.8, c * 0.5), (c, c + 18 * (1 - plant), c + 10 * (1 - plant)),
                           (c + 3, c + 22 * (1 - plant), c + 12 * (1 - plant)), (c + 5, c + 24 * (1 - plant), c + 14 * (1 - plant)),
                           (c + 7, c + 26 * (1 - plant), c + 16 * (1 - plant)), splay_deg=sp)
    elif clip_name == "A_SC_HitReact":
        # Violent impact shock snap -> jagged shudder -> return to ready fissure!
        oa = knots(u, [(0.0, 0.95), (0.16, 0.35), (0.34, 1.08), (0.65, 0.82), (1.0, 0.96)])
        ch = math.sin(18 * math.pi * u) * (1.0 - u)
        set_v4_fissure(arm, rest_mat, oa, chatter=ch, rib_extra=-10.0 * math.exp(-((u - 0.18) / 0.14) ** 2))
        c = knots(u, [(0.0, 30.0), (0.18, 12.0), (0.45, 42.0), (1.0, 30.0)])
        sp = knots(u, [(0.0, 7.0), (0.18, 13.0), (1.0, 7.5)])
        for s in ("l", "r"):
            set_30_fingers(arm, s, (22, 26, 18), (c, c + 18, c + 12), (c + 4, c + 22, c + 14), (c + 8, c + 24, c + 16), (c + 10, c + 26, c + 18), splay_deg=sp)
    elif clip_name == "A_SC_Stun_Loop":
        # Agonizing rhythmic cranial fissure spasm synced to vertigo sway!
        spasm = 0.5 + 0.5 * math.sin(4 * math.pi * u)
        ch = math.sin(14 * math.pi * u)
        set_v4_fissure(arm, rest_mat, 0.30 + 0.58 * spasm, chatter=ch, rib_extra=-8.0 + 12.0 * spasm, pulse=0.8 * spasm)
        # Tight agonized clutching claws grabbing head & chest chasm!
        c = 44.0 + 12.0 * math.sin(4 * math.pi * u)
        for s in ("l", "r"):
            set_30_fingers(arm, s, (34, 38, 28), (c, c + 20, c + 14), (c + 4, c + 22, c + 16), (c + 6, c + 24, c + 18), (c + 8, c + 26, c + 20), splay_deg=4.0)
    elif clip_name == "A_SC_Death":
        # Lethal gasp flare -> slumps slackly half-open (0.45) on floor, fingers relaxing limp!
        oa = knots(u, [(0.0, 0.96), (0.20, 1.08), (0.62, 0.58), (1.0, 0.44)])
        ch = math.sin(14 * math.pi * u) * max(0.0, 1.0 - u * 1.4)
        set_v4_fissure(arm, rest_mat, oa, chatter=ch, rib_extra=-10.0 * sstep(u))
        c = knots(u, [(0.0, 34.0), (0.22, 54.0), (0.68, 26.0), (1.0, 16.0)])
        for s in ("l", "r"):
            set_30_fingers(arm, s, (c * 0.7, c * 0.7, c * 0.4), (c, c + 10, c + 6), (c + 2, c + 12, c + 8), (c + 4, c + 14, c + 10), (c + 6, c + 16, c + 12), splay_deg=3.0)


def distribute_arm_twists(arm, side: str):
    """Distribute upperarm & lowerarm axial twist smoothly onto twist helper bones so shoulders & wrists never pinch."""
    ax_y = Vector((0.0, 1.0, 0.0))
    # Upperarm anti-twist (-35% axial roll absorbed cleanly)
    pb_ua = arm.pose.bones[f"upperarm_{side}"]
    pb_uat = arm.pose.bones.get(f"upperarm_twist_01_{side}")
    if pb_uat:
        _, tw_u = ret.swing_twist_decompose(pb_ua.rotation_quaternion.copy(), ax_y)
        ang_u = tw_u.angle * (1.0 if Vector((tw_u.x, tw_u.y, tw_u.z)).dot(ax_y) >= 0 else -1.0)
        pb_uat.rotation_mode = "QUATERNION"
        pb_uat.rotation_quaternion = Quaternion(ax_y, -0.35 * ang_u)

    # Hand pronation/supination twist shared onto lowerarm_twist_01 (+55%)
    pb_h = arm.pose.bones[f"hand_{side}"]
    pb_lat = arm.pose.bones.get(f"lowerarm_twist_01_{side}")
    if pb_lat:
        sw_h, tw_h = ret.swing_twist_decompose(pb_h.rotation_quaternion.copy(), ax_y)
        ang_h = tw_h.angle * (1.0 if Vector((tw_h.x, tw_h.y, tw_h.z)).dot(ax_y) >= 0 else -1.0)
        ang_h = max(math.radians(-65.0), min(math.radians(65.0), ang_h))
        pb_lat.rotation_mode = "QUATERNION"
        pb_lat.rotation_quaternion = Quaternion(ax_y, 0.55 * ang_h)
        # Keep remaining 45% twist + clamped swing on hand
        if sw_h.angle > math.radians(28.0):
            sw_h = Quaternion((1, 0, 0, 0)).slerp(sw_h, math.radians(28.0) / sw_h.angle)
        pb_h.rotation_quaternion = sw_h @ Quaternion(ax_y, 0.45 * ang_h)


def load_smpl_exact_c0(npz_path: Path, src_slice: Optional[Tuple[int, int]] = None) -> Tuple[np.ndarray, np.ndarray, float]:
    """Exact SOMA (+X left, +Y up, +Z fwd) -> Blender (+X left, -Y fwd, +Z up) with ZERO noisy supine yaw jitter."""
    d = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(d["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses = poses[:, :22, :]
    trans = np.asarray(d["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    if src_slice is not None:
        a, b = src_slice
        poses = poses[a : b + 1]
        trans = trans[a : b + 1]
    Rl = ret.aa_to_rotmat(poses)
    Rg_s = np.zeros_like(Rl)
    for j in range(22):
        p = ret.SMPLH_PARENTS[j]
        Rg_s[:, j] = Rl[:, j] if p < 0 else (Rg_s[:, p] @ Rl[:, j])
    C0 = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    return np.einsum("ij,tnjk,lk->tnil", C0, Rg_s, C0), trans @ C0.T, 0.0


def build_sc_clip(
    arm,
    body_obj,
    foot_vert_indices: List[int],
    tpose_rot: Dict[str, Matrix],
    rest_rot: Dict[str, Matrix],
    rest_pos: Dict[str, Vector],
    rest_mat: Dict[str, Matrix],
    scale_ratio: float,
    spec: Dict,
    chain_end_pose: Optional[Dict[str, Tuple[Vector, Quaternion]]] = None,
) -> Tuple[bpy.types.Action, Dict, Dict[str, Tuple[Vector, Quaternion]]]:
    name = spec["asset_name"]
    npz_path = MB_CAND_DIR / spec["npz"]
    if spec.get("yaw_mode", "exact_c0") == "exact_c0":
        Rg_b, tr_b, applied_yaw = load_smpl_exact_c0(npz_path, src_slice=spec.get("src_slice"))
    else:
        Rg_b, tr_b, applied_yaw = ret.load_smpl_blender_auto_aligned(
            npz_path,
            src_slice=spec.get("src_slice"),
            yaw_mode=spec.get("yaw_mode", "travel"),
            extra_yaw_deg=float(spec.get("extra_yaw_deg", 0.0)),
        )
    Q_src = ret.hemi_align(ret.rotmat_to_quat(Rg_b))
    T_src = Q_src.shape[0]
    out_T = int(spec["out_frames"])

    if "time_knots" in spec:
        src_times = ret.piecewise_time_warp(out_T, spec["time_knots"]) * (T_src - 1)
    else:
        src_times = np.linspace(0.0, T_src - 1, out_T)
    Q_60, tr_60 = ret.resample_with_times(Q_src, tr_b, src_times)

    is_loop = bool(spec.get("loop", False))
    root_mode = spec.get("root_mode", "in_place")
    if root_mode == "in_place" and is_loop:
        tr_60 = ret.detrend_xy_linear(tr_60)
    else:
        tr_60 = tr_60 - tr_60[0:1, :]

    sw = int(spec.get("smooth_win", 5))
    if sw >= 3:
        Q_60 = ret.smooth_quats(Q_60, sw, cyclic=is_loop)
        tr_60 = ret.gauss_smooth(tr_60, sw, cyclic=is_loop)

    if is_loop:
        Q_60, tr_60 = ret.close_loop(Q_60, tr_60, int(spec.get("loop_blend", 12)))

    R_60 = ret.quat_to_rotmat(Q_60)

    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
    arm_mw_inv = arm.matrix_world.inverted()
    pel_rest_world = rest_pos["pelvis"].copy()
    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()

    def set_world_rot(bn: str, target_m3: Matrix, target_loc: Optional[Vector] = None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        rot_local = arm_rot3_inv @ target_m3
        mat_local = rot_local.to_4x4()
        mat_local.translation = (arm_mw_inv @ target_loc) if target_loc is not None else cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    all_bones = [pb.name for pb in arm.pose.bones]
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}
    pose_scale: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}

    xy_scale = float(spec.get("xy_scale", 0.35))
    lock_both_feet = bool(spec.get("lock_both_feet", False))
    whole_body_ground = bool(spec.get("whole_body_ground", False))
    allow_air_window = spec.get("allow_air_window", None)  # (u0, u1) for brief Knockdown airborne arc!

    L_thigh = (rest_pos["calf_l"] - rest_pos["thigh_l"]).length
    L_calf  = (rest_pos["foot_l"] - rest_pos["calf_l"]).length
    locked_foot_l: Optional[Vector] = None
    locked_foot_r: Optional[Vector] = None

    # Disable Armature modifier during fast FK retarget pass, re-enable for exact depsgraph floor grounding!
    arm_mod = body_obj.modifiers["Armature"]
    arm_mod.show_viewport = False

    # Base Pelvis Z offset for chained GetUp (starts supine at Knockdown's final Pelvis position!)
    pel_start_override: Optional[Vector] = None
    if chain_end_pose is not None:
        # World translation of pelvis at end of Knockdown
        pel_loc_l, _ = chain_end_pose["pelvis"]
        R_pel_rest = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3()
        pel_start_override = pel_rest_world + R_pel_rest @ pel_loc_l

    for f in range(out_T):
        u = f / float(max(1, out_T - 1))
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        tr_rel = tr_60[f] * scale_ratio
        if pel_start_override is not None:
            pel_p = pel_start_override + Vector((tr_rel[0] * xy_scale, tr_rel[1] * xy_scale, tr_rel[2]))
        else:
            pel_p = pel_rest_world + Vector((tr_rel[0] * xy_scale, tr_rel[1] * xy_scale, tr_rel[2]))

        def Qm(smpl_name: str) -> Quaternion:
            return Matrix(R_60[f, SMPL_IDX[smpl_name]].tolist()).to_quaternion()

        q_pel = Qm("Pelvis")
        set_world_rot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        # 3-bone spine + neck + head
        q_s1, q_s2, q_s3 = Qm("Spine1"), Qm("Spine2"), Qm("Spine3")
        set_world_rot("spine_01", q_pel.slerp(q_s1, 0.70).to_matrix() @ tpose_rot["spine_01"])
        set_world_rot("spine_02", q_s2.to_matrix() @ tpose_rot["spine_02"])
        set_world_rot("spine_03", q_s3.to_matrix() @ tpose_rot["spine_03"])
        set_world_rot("neck_01",  Qm("Neck").to_matrix() @ tpose_rot["neck_01"])
        set_world_rot("head",     Qm("Head").to_matrix() @ tpose_rot["head"])

        # Rigid back yoke stays 100% locked to spine_03!
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # Arms + twist distribution + rigid right forearm ring!
        for side, sm_col, sm_sh, sm_el, sm_wr in (
            ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist"),
            ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist"),
        ):
            set_world_rot(f"clavicle_{side}", Qm(sm_col).to_matrix() @ tpose_rot[f"clavicle_{side}"])
            set_world_rot(f"upperarm_{side}", Qm(sm_sh).to_matrix() @ tpose_rot[f"upperarm_{side}"])
            set_world_rot(f"lowerarm_{side}", Qm(sm_el).to_matrix() @ tpose_rot[f"lowerarm_{side}"])
            set_world_rot(f"hand_{side}",     Qm(sm_wr).to_matrix() @ tpose_rot[f"hand_{side}"])
            distribute_arm_twists(arm, side)

        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # Legs (Hip -> Knee -> Ankle -> subtle Ball)
        for side, sm_hp, sm_kn, sm_an, sm_ft in (
            ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
            ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
        ):
            set_world_rot(f"thigh_{side}", Qm(sm_hp).to_matrix() @ tpose_rot[f"thigh_{side}"])
            set_world_rot(f"calf_{side}",  Qm(sm_kn).to_matrix() @ tpose_rot[f"calf_{side}"])
            q_an = Qm(sm_an)
            set_world_rot(f"foot_{side}",  q_an.to_matrix() @ tpose_rot[f"foot_{side}"])
            q_bl = q_an.slerp(Qm(sm_ft), 0.35)
            set_world_rot(f"ball_{side}",  q_bl.to_matrix() @ tpose_rot[f"ball_{side}"])

        # Analytical 2-Bone Dual-Foot IK Lock for stationary/dizzy/hit clips (0.00 cm foot slide!)
        if lock_both_feet:
            fl_cur = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).translation.copy()
            fr_cur = (arm.matrix_world @ arm.pose.bones["foot_r"].matrix).translation.copy()
            if locked_foot_l is None:
                # Anchor both feet at exact resting ankle Z!
                locked_foot_l = Vector((fl_cur.x, fl_cur.y, rest_pos["foot_l"].z))
                locked_foot_r = Vector((fr_cur.x, fr_cur.y, rest_pos["foot_r"].z))
            for side, tgt_f in (("l", locked_foot_l), ("r", locked_foot_r)):
                hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
                kn_cur = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
                ft_cur = (arm.matrix_world @ arm.pose.bones[f"foot_{side}"].matrix).translation.copy()
                pole = (kn_cur - 0.5 * (hip_w + ft_cur))
                if pole.length < 1.0:
                    pole = Vector((0.0, -1.0, 0.0))
                kn_t, an_t = ret.solve_two_bone_leg_ik(hip_w, tgt_f, L_thigh, L_calf, pole)

                # Rotate thigh & calf to hit exact IK targets while keeping clean forward knee roll
                cur_th_dir = (kn_cur - hip_w).normalized()
                tgt_th_dir = (kn_t - hip_w).normalized()
                q_d_th = cur_th_dir.rotation_difference(tgt_th_dir)
                th_m = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).to_3x3().normalized()
                set_world_rot(f"thigh_{side}", q_d_th.to_matrix() @ th_m)

                kn_now = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
                ft_now = (arm.matrix_world @ arm.pose.bones[f"foot_{side}"].matrix).translation.copy()
                q_d_ca = (ft_now - kn_now).normalized().rotation_difference((an_t - kn_now).normalized())
                ca_m = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).to_3x3().normalized()
                set_world_rot(f"calf_{side}", q_d_ca.to_matrix() @ ca_m)

                # Keep foot sole cleanly level with stone ground!
                set_world_rot(f"foot_{side}", rest_rot[f"foot_{side}"])
                set_world_rot(f"ball_{side}", rest_rot[f"ball_{side}"])

        # Layer V4 True Midline Cranial Fissure + Ribcage + 30 Precision Fingers!
        apply_clip_fissure_and_fingers(arm, rest_mat, name, u)
        bpy.context.view_layer.update()

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless 6-frame start blend from Knockdown's exact end pose into GetUp!
    if chain_end_pose is not None:
        blend_n = 8
        for f in range(blend_n):
            w = sstep(f / float(blend_n - 1))
            for bn in all_bones:
                if bn in chain_end_pose:
                    l0, q0 = chain_end_pose[bn]
                    pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
                    pose_quat[bn][f] = q0.slerp(pose_quat[bn][f], w)

    # Exact Evaluated-Depsgraph Grounding Pass (`minZ == 0.00 cm` — ZERO air gap, ZERO floor sink!)
    arm_mod.show_viewport = True
    max_floor_err = 0.0
    min_z_all = 999.0

    for f in range(out_T):
        u = f / float(max(1, out_T - 1))
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.scale = pose_scale[bn][f]
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        mz = ret.measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=whole_body_ground)

        in_air = (allow_air_window is not None) and (allow_air_window[0] <= u <= allow_air_window[1])
        # If airborne during Knockdown launch, only prevent sinking (<0); otherwise snap dead-flush to Z=0.00!
        if (not in_air and abs(mz - FLOOR_Z) > 0.02) or (in_air and mz < FLOOR_Z):
            dz = FLOOR_Z - mz
            pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, dz)))
            arm.pose.bones["pelvis"].location = pose_loc["pelvis"][f]
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            mz = ret.measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=whole_body_ground)

        if not in_air:
            max_floor_err = max(max_floor_err, abs(mz - FLOOR_Z))
        min_z_all = min(min_z_all, mz)

    # Smooth tiny pelvis Z micro-jitter on Knockdown/GetUp/Death without allowing negative Z
    if whole_body_ground:
        pz = np.array([v.copy() for v in pose_loc["pelvis"]], dtype=np.float64)
        pz_s = ret.gauss_smooth(pz, 3, cyclic=False)
        for f in range(out_T):
            pose_loc["pelvis"][f] = Vector(pz_s[f].tolist())
            for bn in all_bones:
                pb = arm.pose.bones[bn]
                pb.location = pose_loc[bn][f]
                pb.rotation_quaternion = pose_quat[bn][f]
                pb.scale = pose_scale[bn][f]
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            mz = ret.measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=True)
            if mz < 0.0:
                pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, -mz)))

    # Write Action with fake_user=True + export UE5-ready 60fps FBX!
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = out_T - 1

    for f in range(out_T):
        scene.frame_set(f)
        for bn in all_bones:
            if bn == "root":
                continue
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.scale = pose_scale[bn][f]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if bn in ("pelvis", "chasm_core"):
                pb.keyframe_insert(data_path="location", frame=f)
            if bn == "chasm_core":
                pb.keyframe_insert(data_path="scale", frame=f)

    # Export clean UE5 60fps Armature-only FBX (exact SteleCantor convention!)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    fbx_path = ANIM_DIR / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE"},
        add_leaf_bones=False,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
    )

    end_pose = {bn: (pose_loc[bn][-1].copy(), pose_quat[bn][-1].copy()) for bn in all_bones}
    info = {
        "frames": out_T,
        "duration_s": round((out_T - 1) / float(FPS), 2),
        "loop": is_loop,
        "source": "motionbricks_soma_fp16",
        "max_floor_err_cm": round(float(max_floor_err), 4),
        "min_z_cm": round(float(min_z_all), 3),
        "fbx": str(fbx_path),
        "description": spec["description"],
    }
    print(f"[POLISHED 60FPS] {name:18s} {out_T:3d}f ({info['duration_s']:.2f}s) loop={str(is_loop):5s} "
          f"yaw={applied_yaw:+5.1f}deg floor_err={max_floor_err:.4f}cm minZ={min_z_all:+.2f}cm fbx={fbx_path.stat().st_size:,}B", flush=True)
    return act, info, end_pose


def setup_studio(scene):
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 16
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("BasicQAWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        nt.nodes.clear()
        bg = nt.nodes.new("ShaderNodeBackground")
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[0].default_value = (0.24, 0.26, 0.29, 1.0)
    bg.inputs[1].default_value = 1.05

    if "QA_Floor" not in bpy.data.objects:
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=320.0, depth=4.0, location=(0, 0, -2.0))
        fl = bpy.context.active_object
        fl.name = "QA_Floor"
        fmat = bpy.data.materials.new("M_QAFloor")
        fmat.use_nodes = True
        bsdf = next((n for n in fmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs[0].default_value = (0.20, 0.21, 0.23, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.78
        fl.data.materials.append(fmat)

    for nm, loc, rot, e, sz in [
        ("QA_Key", (280, -480, 400), (58, 0, 30), 1250, 280),
        ("QA_Fill", (-360, -340, 260), (68, 0, -42), 720, 320),
        ("QA_Rim", (40, 440, 360), (62, 0, 174), 800, 240),
    ]:
        if nm not in bpy.data.objects:
            ld = bpy.data.lights.new(nm, type="AREA")
            ld.energy = e
            ld.size = sz
            lo = bpy.data.objects.new(nm, ld)
            scene.collection.objects.link(lo)
            lo.location = loc
            lo.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")

    cam_d = bpy.data.cameras.new("BasicQACam")
    cam_d.clip_start = 1.0
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("BasicQACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def render_basic_qa(arm, actions_meta: Dict[str, Tuple[bpy.types.Action, int]]):
    scene = bpy.context.scene
    cam = setup_studio(scene)

    def aim(eye, tgt, lens=46.0, res=(540, 620)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    def shoot(cname, u, eye, tgt, fname, lens=46.0, res=(540, 620)):
        act, n_f = actions_meta[cname]
        arm.animation_data.action = act
        scene.frame_set(int(round(clamp(u) * (n_f - 1))))
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=lens, res=res)
        scene.render.filepath = str(SCRATCH_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # Sheet A (12 panels: Idle_Closed x3, Idle_Open x3, Walk x3, Chase x3)
    sheet_a = [
        ("A_SC_Idle_Closed", 0.00, (90, -520, 185),  (0, 0, 172), "1. IDLE CLOSED: STATUE POISE"),
        ("A_SC_Idle_Closed", 0.25, (75, -360, 260),  (0, 0, 245), "2. IDLE CLOSED: LISTEN TILT"),
        ("A_SC_Idle_Closed", 0.75, (-75, -360, 260), (0, 0, 245), "3. IDLE CLOSED: RIGHT LISTEN"),
        ("A_SC_Idle_Open",   0.00, (95, -520, 185),  (0, 0, 172), "4. IDLE OPEN: SPLIT SKULL"),
        ("A_SC_Idle_Open",   0.25, (85, -360, 255),  (0, 0, 240), "5. IDLE OPEN: ABYSS INHALE"),
        ("A_SC_Idle_Open",   0.52, (-95, -500, 185), (0, 0, 170), "6. IDLE OPEN: PREDATOR CROUCH"),
        ("A_SC_Walk",        0.00, (430, -250, 180), (0, 0, 168), "7. WALK: RIGHT CONTACT (SIDE)"),
        ("A_SC_Walk",        0.25, (430, -250, 180), (0, 0, 168), "8. WALK: PASSING STRIDE"),
        ("A_SC_Walk",        0.50, (240, -450, 180), (0, 0, 168), "9. WALK: LEFT CONTACT (3/4)"),
        ("A_SC_Chase",       0.00, (440, -240, 180), (0, 0, 165), "10. CHASE: HIGH-KNEE SPRINT"),
        ("A_SC_Chase",       0.25, (440, -240, 180), (0, 0, 165), "11. CHASE: FORWARD HUNCH"),
        ("A_SC_Chase",       0.50, (220, -460, 180), (0, 0, 165), "12. CHASE: SPLIT-SKULL POUNCE"),
    ]
    for i, (cn, u, eye, tgt, _) in enumerate(sheet_a):
        shoot(cn, u, eye, tgt, f"sa_{i:02d}.png")

    # Sheet B (16 panels: Knockdown x4, GetUp x4, HitReact x2, Stun_Loop x3, Death x3)
    sheet_b = [
        ("A_SC_Knockdown", 0.22, (460, -220, 175), (0, 70, 145),  "1. KNOCKDOWN: BLAST LAUNCH"),
        ("A_SC_Knockdown", 0.48, (460, -220, 160), (0, 110, 115), "2. KNOCKDOWN: BACK SLAM"),
        ("A_SC_Knockdown", 0.72, (460, -220, 145), (0, 140, 80),  "3. KNOCKDOWN: LEG REBOUND"),
        ("A_SC_Knockdown", 1.00, (460, -220, 135), (0, 150, 55),  "4. KNOCKDOWN: SUPINE DOWNED"),
        ("A_SC_GetUp",     0.22, (460, -220, 145), (0, 145, 75),  "5. GETUP: KNEES TUCK + ARMS"),
        ("A_SC_GetUp",     0.46, (450, -250, 155), (0, 110, 105), "6. GETUP: HANDS PLANT CROUCH"),
        ("A_SC_GetUp",     0.72, (380, -340, 170), (0, 95, 145),  "7. GETUP: SPIDER RISE SURGE"),
        ("A_SC_GetUp",     1.00, (220, -470, 180), (0, 90, 168),  "8. GETUP: STANDING ROAR READY"),
        ("A_SC_HitReact",  0.22, (160, -480, 190), (0, 15, 175),  "9. HIT REACT: CHEST/HEAD JOLT"),
        ("A_SC_HitReact",  0.55, (160, -480, 190), (0, 10, 175),  "10. HIT REACT: SNAP RECOVER"),
        ("A_SC_Stun_Loop", 0.25, (140, -470, 180), (0, 0, 165),   "11. STUN LOOP: VERTIGO LEFT"),
        ("A_SC_Stun_Loop", 0.50, (110, -460, 180), (0, 0, 160),   "12. STUN LOOP: CLUTCH SKULL"),
        ("A_SC_Stun_Loop", 0.75, (-140, -470, 180),(0, 0, 165),   "13. STUN LOOP: VERTIGO RIGHT"),
        ("A_SC_Death",     0.28, (360, -340, 175), (0, 40, 140),  "14. DEATH: KNEE BUCKLE"),
        ("A_SC_Death",     0.60, (440, -280, 160), (20, 95, 95),  "15. DEATH: TOPPLE (RAGDOLL 60%)"),
        ("A_SC_Death",     1.00, (440, -280, 145), (30, 130, 50), "16. DEATH: FLOOR SPRAWL (0.00cm)"),
    ]
    for i, (cn, u, eye, tgt, _) in enumerate(sheet_b):
        shoot(cn, u, eye, tgt, f"sb_{i:02d}.png")

    # 4 Real-time animated 3D GIF sequences (100% live motion inspection!)
    gif_specs = [
        ("BASIC_01_Idle_Closed_Open",  [("A_SC_Idle_Closed", 20), ("A_SC_Idle_Open", 18)], (105, -490, 190), (0, 0, 175), (420, 480)),
        ("BASIC_02_Walk_vs_Chase",     [("A_SC_Walk", 18), ("A_SC_Chase", 14)],            (440, -250, 180), (0, 0, 168), (420, 480)),
        ("BASIC_03_Knockdown_GetUp",   [("A_SC_Knockdown", 18), ("A_SC_Knockdown", 4, 1.0), ("A_SC_GetUp", 26)], (480, -240, 165), (0, 95, 125), (440, 460)),
        ("BASIC_04_Hit_Stun_Death",    [("A_SC_HitReact", 12), ("A_SC_Stun_Loop", 20), ("A_SC_Death", 22)], (340, -390, 180), (0, 50, 140), (420, 480)),
    ]
    gif_meta = {}
    for gname, seqs, eye, tgt, res in gif_specs:
        aim(eye, tgt, lens=44.0, res=res)
        frames = []
        fi = 0
        for item in seqs:
            cname = item[0]
            n_samp = item[1]
            hold_u = item[2] if len(item) > 2 else None
            act, n_f = actions_meta[cname]
            arm.animation_data.action = act
            for k in range(n_samp):
                u = hold_u if hold_u is not None else (k / float(max(1, n_samp - 1)))
                scene.frame_set(int(round(u * (n_f - 1))))
                bpy.context.view_layer.update()
                outp = SCRATCH_DIR / f"{gname}_{fi:03d}.png"
                scene.render.filepath = str(outp)
                bpy.ops.render.render(write_still=True)
                frames.append(str(outp))
                fi += 1
        gif_meta[gname] = frames

    (SCRATCH_DIR / "basic_meta.json").write_text(
        json.dumps({
            "sa": [x[4] for x in sheet_a],
            "sb": [x[4] for x in sheet_b],
            "gifs": gif_meta,
        }, indent=2),
        encoding="utf-8",
    )
    print("[QA] Rendered 28 basic keyframe shots + 4 live 3D GIF sequences!", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    scene = bpy.context.scene
    scene.render.fps = FPS
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]

    # Calibrate T-pose & foot vertex indices (Z < 14.0 cm)
    tpose_rot, rest_pos, scale_ratio = ret.compute_tpose_calibration(arm)
    rest_rot = {b.name: (arm.matrix_world @ arm.data.bones[b.name].matrix_local).to_3x3().normalized() for b in arm.data.bones}
    rest_mat = {b.name: arm.data.bones[b.name].matrix_local.copy() for b in arm.data.bones}
    foot_verts = [v.index for v in body.data.vertices if v.co.z < 14.0]
    print(f"[CALIB] scale_ratio={scale_ratio:.2f} (cm/m) pel_z={rest_pos['pelvis'].z:.1f}cm foot_verts={len(foot_verts)}", flush=True)

    specs = [
        {
            "asset_name": "A_SC_Idle_Closed",
            "npz": "sc_mb_idle_closed.npz",
            "out_frames": 193,
            "loop": True,
            "loop_blend": 16,
            "smooth_win": 7,
            "yaw_mode": "exact_c0",
            "xy_scale": 0.30,
            "lock_both_feet": True,
            "description": "闭合完整石像待机（MotionBricks FP16 神经呼吸 + 诡异偏头倾听，双足 IK 死锁）",
        },
        {
            "asset_name": "A_SC_Idle_Open",
            "npz": "sc_mb_idle_open.npz",
            "out_frames": 157,
            "loop": True,
            "loop_blend": 14,
            "smooth_win": 5,
            "yaw_mode": "exact_c0",
            "xy_scale": 0.35,
            "lock_both_feet": True,
            "description": "裂颅深渊待机（MotionBricks FP16 捕食呼吸 + V4 整颅中缝全裂 + 蛛爪律动）",
        },
        {
            "asset_name": "A_SC_Walk",
            "npz": "sc_mb_walk.npz",
            "src_slice": (68, 136),
            "out_frames": 91,
            "loop": True,
            "loop_blend": 12,
            "smooth_win": 5,
            "yaw_mode": "travel",
            "root_mode": "in_place",
            "xy_scale": 0.45,
            "description": "神谕石像巡游潜步（MotionBricks FP16 稳态大步 + 中缝 10% 血隙，In-Place 零滑步）",
        },
        {
            "asset_name": "A_SC_Chase",
            "npz": "sc_mb_chase.npz",
            "src_slice": (68, 136),
            "out_frames": 58,
            "loop": True,
            "loop_blend": 10,
            "smooth_win": 3,
            "yaw_mode": "travel",
            "root_mode": "in_place",
            "xy_scale": 0.55,
            "description": "裂颅前倾狂奔疾追（MotionBricks FP16 高抬膝爆发大步 + V4 整颅全裂）",
        },
        {
            "asset_name": "A_SC_Knockdown",
            "npz": "sc_mb_knockdown.npz",
            "out_frames": 82,
            "loop": False,
            "smooth_win": 3,
            "yaw_mode": "exact_c0",
            "root_mode": "pelvis",
            "xy_scale": 0.85,
            "whole_body_ground": True,
            "allow_air_window": (0.10, 0.36),
            "time_knots": [(0.0, 0.0), (0.28, 0.38), (0.58, 0.74), (1.0, 1.0)],
            "description": "击倒（MotionBricks FP16 重创轰飞腾空 → 仰背重砸反弹 → 摊地待起，零穿地）",
        },
        {
            "asset_name": "A_SC_GetUp",
            "npz": "sc_mb_getup.npz",
            "chain_from": "A_SC_Knockdown",
            "out_frames": 127,
            "loop": False,
            "smooth_win": 5,
            "yaw_mode": "exact_c0",
            "root_mode": "pelvis",
            "xy_scale": 0.85,
            "whole_body_ground": True,
            "time_knots": [(0.0, 0.0), (0.28, 0.28), (0.56, 0.56), (0.82, 0.84), (1.0, 1.0)],
            "description": "击倒恢复（1:1 无缝衔接击倒末帧 → 双爪撑地屈膝诡异反张爬起 → 重张裂颅）",
        },
        {
            "asset_name": "A_SC_HitReact",
            "npz": "sc_mb_hitreact.npz",
            "out_frames": 40,
            "loop": False,
            "smooth_win": 3,
            "yaw_mode": "exact_c0",
            "xy_scale": 0.55,
            "lock_both_feet": True,
            "time_knots": [(0.0, 0.0), (0.22, 0.45), (0.48, 0.66), (1.0, 1.0)],
            "description": "受击反馈（MotionBricks FP16 0.65s 爆发胸头后仰拧肩 + 中缝震颤 → 干脆回防）",
        },
        {
            "asset_name": "A_SC_Stun_Loop",
            "npz": "sc_mb_stun_loop.npz",
            "out_frames": 145,
            "loop": True,
            "loop_blend": 14,
            "smooth_win": 5,
            "yaw_mode": "exact_c0",
            "xy_scale": 0.65,
            "lock_both_feet": True,
            "description": "眩晕循环（MotionBricks FP16 破韧/破碑反噬佝偻抱头 8 字晕晃 + 中缝痉挛）",
        },
        {
            "asset_name": "A_SC_Death",
            "npz": "sc_mb_death.npz",
            "out_frames": 133,
            "loop": False,
            "smooth_win": 3,
            "yaw_mode": "exact_c0",
            "root_mode": "pelvis",
            "xy_scale": 0.85,
            "whole_body_ground": True,
            "time_knots": [(0.0, 0.0), (0.24, 0.22), (0.64, 0.74), (1.0, 1.0)],
            "description": "死亡（MotionBricks FP16 膝软失力 → 侧仰崩塌砸地零穿地，60% 交接 Powered Ragdoll V3）",
        },
    ]

    contract_path = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8")) if contract_path.exists() else {"skeleton": "SK_SteleCantor (64 bones, V4 True Midline Cranial Fissure)", "fps": 60, "clips": {}}

    actions_meta: Dict[str, Tuple[bpy.types.Action, int]] = {}
    end_poses: Dict[str, Dict[str, Tuple[Vector, Quaternion]]] = {}

    for spec in specs:
        chain_pose = end_poses.get(spec.get("chain_from", "")) if "chain_from" in spec else None
        act, info, end_p = build_sc_clip(
            arm, body, foot_verts, tpose_rot, rest_rot, rest_pos, rest_mat, scale_ratio, spec, chain_end_pose=chain_pose
        )
        actions_meta[spec["asset_name"]] = (act, spec["out_frames"])
        end_poses[spec["asset_name"]] = end_p
        contract["clips"][spec["asset_name"]] = info

    # Save updated multi-action blend BEFORE adding QA studio floor/lights so master blend stays pristine!
    for a in bpy.data.actions:
        a.use_fake_user = True
    arm.animation_data.action = actions_meta["A_SC_Idle_Closed"][0]
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(ANIMS_BLEND))
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[SAVE OK] Updated {ANIMS_BLEND} ({len(bpy.data.actions)} total actions) + {contract_path}", flush=True)

    render_basic_qa(arm, actions_meta)


if __name__ == "__main__":
    main()
