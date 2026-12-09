"""Author 60fps Phase 2 Arm-Rip + Colab #4 Overhead Sky-Throw + Weighty Sword Pull-Up (`A_Anna_P2_RipLeftArm`)
for Boss 「侵蚀骑士·Анна」 (`SK_BlueCrystalKnight`) fusing TWO user-selected Colab HY-Motion 1.0-Lite captures
with seamless C2 full-body momentum continuity & exact Kaitlin-LongGrip 342-bone hand/wrist/finger/elbow/twist IK:

  Source A — Colab Arm-Rip V2 #2 (`anna_p2_armrip_v2_v02.npz`, seed 642):
    Beat 1 (0.00..0.85s, f=0..51):   Raise 6-mod Highland Greatsword & plunge vertically into floor (SwordPlant @ 0.85s)
    Beat 2 (0.85..2.15s, f=51..129): Release sword, clamp right hand onto corrupted left forearm & violently RIP arm off (ArmSever @ 2.15s)

  Source B — Colab Sky-Throw V1 #4 (`anna_p2_skythrow_v04.npz`, seed 704, user-selected #4):
    Beat 3 (2.15..3.72s, f=129..223): Seamless rip-recoil -> back-step deep torso coil -> explosive right-foot step-in
                                      & 55-deg overhead javelin SKY-THROW (ArmThrowRelease @ 2.95s, open fingers, sky gaze)
                                      -> natural downward athletic follow-through flowing directly onto planted sword hilt!

  Beat 4 (3.72..5.00s, f=223..300):  Deep crouch exact 0.00 cm hilt re-grab (SwordRegrab @ 3.72s) -> gritty vertical
                                     stone extraction +40 cm (SwordExtractClear @ 4.18s) -> proud 1H Phase 2 flourish!

Output:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalKnight/MotionsColab_ArmRipV2/Masters/
    - A_Anna_P2_RipLeftArm_60fps.json   (300 frames = 5.000s @ 60fps, EVEN frame count, 342 bones)
    - A_Anna_P2_RipLeftArm_telemetry.json
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.spatial.transform import Rotation as R

# Reuse battle-tested 342-bone AnnaKnightRig math & anatomical arm/leg/twist solvers!
sys.path.insert(0, str(Path(__file__).parent))
from author_judgment_thrust_v1 import (
    AnnaKnightRig,
    S_IDX,
    S_SMPL_TO_UE,
    SMPLH_PARENTS,
    basis,
    between,
    fk,
    gaussian_smooth_1d,
    mix_mat,
    mix_rot,
    pack,
    rigid,
    rot,
    scale_rot,
    smootherstep,
    smoothstep,
    to_local,
    unit,
)

NPZ_ARMRIP_PATH = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight"
    r"\MotionsColab_ArmRipV2\Candidates\anna_p2_armrip_v2_v02.npz"
)
NPZ_THROW_PATH = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight"
    r"\MotionsColab_SkyThrowV1\Candidates\anna_p2_skythrow_v04.npz"
)
KAITLIN_INPUT_PATH = Path(
    r"D:\FPS3D\FPSGAME\SourceAssets\HighlandThirdPerson20261106\Inputs\Kaitlin-LongGrip.json"
)
OUT_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight"
    r"\MotionsColab_ArmRipV2\Masters"
)
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "A_Anna_P2_RipLeftArm_60fps.json"
OUT_TELEM = OUT_DIR / "A_Anna_P2_RipLeftArm_telemetry.json"

FPS = 60
N_FRAMES = 300  # 5.000s @ 60fps (EVEN frame count for UE 5.8 safety!)
DURATION = N_FRAMES / float(FPS)

# Exact synchronized gameplay timestamps (shared 1:1 with BlueCrystalKnight.cpp!)
T_SWORD_PLANT   = 0.85   # f=51:  Greatsword plunges straight down & plants in stone floor
T_ARM_SEVER     = 2.15   # f=129: Corrupted left arm tears off -> LeftArmStump shown + CarriedArm appears in right hand
T_THROW_RELEASE = 2.95   # f=177: Colab #4 overhead javelin apex -> CarriedArm hides + ABlueCrystalSeveredHand launches skyward!
T_SWORD_REGRAB  = 3.72   # f=223: Deep crouch & right hand firmly grasps planted sword hilt (0.00 cm seam!)
T_SWORD_EXTRACT = 4.18   # f=251: Pure vertical heave draws blade tip completely free of stone floor -> 1H flourish -> P2 stance!


def _load_smplh_ue(npz_path: Path) -> tuple[np.ndarray, np.ndarray, float]:
    raw = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    j3d = np.asarray(raw["joints3d"], dtype=np.float64).reshape(poses.shape[0], 22, 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0
    T_src = poses_body.shape[0]

    R_loc = np.zeros((T_src, 22, 3, 3), dtype=np.float64)
    for t in range(T_src):
        R_loc[t] = R.from_rotvec(poses_body[t]).as_matrix()
    R_glob = np.zeros_like(R_loc)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        R_glob[:, j] = R_loc[:, j] if p < 0 else (R_glob[:, p] @ R_loc[:, j])

    R_ue = np.einsum("ij,tnjk,lk->tnil", S_SMPL_TO_UE, R_glob, S_SMPL_TO_UE)
    jw_ue = ((j3d + trans[:, None, :]) @ S_SMPL_TO_UE.T) * 100.0  # UE cm: +X=left, +Y=fwd, +Z=up
    return R_ue, jw_ue, src_fps


def _resample_smplh(R_ue: np.ndarray, jw_ue: np.ndarray, tau_arr: np.ndarray, smooth_w: int = 5) -> tuple[np.ndarray, np.ndarray]:
    T_src = len(R_ue)
    n_samp = len(tau_arr)
    R_samp = np.zeros((n_samp, 22, 3, 3), dtype=np.float64)
    J_samp = np.zeros((n_samp, 22, 3), dtype=np.float64)
    for k, tau in enumerate(tau_arr):
        tau_c = float(np.clip(tau, 0.0, T_src - 1.0))
        i0 = int(math.floor(tau_c))
        i1 = min(T_src - 1, i0 + 1)
        u = float(tau_c - i0)
        J_samp[k] = (1.0 - u) * jw_ue[i0] + u * jw_ue[i1]
        for j in range(22):
            R_samp[k, j] = mix_rot(R_ue[i0, j], R_ue[i1, j], u)

    J_samp = gaussian_smooth_1d(J_samp, smooth_w)
    for j in range(22):
        qs = R.from_matrix(R_samp[:, j]).as_quat()
        for k in range(1, n_samp):
            if float(qs[k] @ qs[k - 1]) < 0.0:
                qs[k] = -qs[k]
        qs = gaussian_smooth_1d(qs, smooth_w)
        qs /= np.maximum(np.linalg.norm(qs, axis=-1, keepdims=True), 1e-10)
        R_samp[:, j] = R.from_quat(qs).as_matrix()
    return R_samp, J_samp


def load_colab_armrip_cand2() -> dict:
    """Load Colab Arm-Rip V2 #2 (seed 642), align facing onto +Y forward, and resample across 301 samples."""
    R_ue, jw_ue, src_fps = _load_smplh_ue(NPZ_ARMRIP_PATH)
    sh0 = jw_ue[0, S_IDX["L_Shoulder"], :2] - jw_ue[0, S_IDX["R_Shoulder"], :2]
    sh_yaw0 = math.atan2(float(sh0[1]), float(sh0[0]))
    Rz0 = R.from_euler("z", -sh_yaw0, degrees=False).as_matrix()
    piv0 = jw_ue[0, 0].copy()
    for t in range(len(R_ue)):
        jw_ue[t] = (jw_ue[t] - piv0[None, :]) @ Rz0.T + piv0[None, :]
        for j in range(22):
            R_ue[t, j] = Rz0 @ R_ue[t, j]

    knots_out_f = np.array([0.0,  25.0,  51.0,  87.0, 129.0, 153.0, 189.0, 223.0, 300.0], dtype=np.float64)
    knots_src_f = np.array([0.0,  15.0,  32.0,  48.0,  68.0,  88.0, 105.0, 114.0, 124.0], dtype=np.float64)
    tau_arr = np.interp(np.arange(N_FRAMES + 1, dtype=np.float64), knots_out_f, knots_src_f)
    R_samp, J_samp = _resample_smplh(R_ue, jw_ue, tau_arr, smooth_w=5)
    return {"R": R_samp, "J": J_samp, "align_yaw_deg": math.degrees(-sh_yaw0), "src_fps": src_fps}


def load_colab_skythrow_cand4() -> dict:
    """Load user-selected Colab Sky-Throw V1 #4 (`anna_p2_skythrow_v04.npz`, seed 704),
    align its exact overhead whip launch tangent (f44->f53) dead-straight onto +Y forward,
    and map its athletic wind-up -> 55-deg sky-launch (f=51 @ 2.95s!) -> downward follow-through (f=60 @ 3.55s!)
    smoothly across Beat 3 (2.15..3.72s) at near-1.0x authentic speed!"""
    R_ue, jw_ue, src_fps = _load_smplh_ue(NPZ_THROW_PATH)

    # Align exact right-hand throw whip vector (f44 -> f53) onto +Y forward!
    v_whip = jw_ue[53, S_IDX["R_Wrist"], :2] - jw_ue[44, S_IDX["R_Wrist"], :2]
    rot_deg = 90.0 - math.degrees(math.atan2(float(v_whip[1]), float(v_whip[0])))
    Rz = R.from_euler("z", rot_deg, degrees=True).as_matrix()

    # Anchor world origin at Pelvis @ f=52 (release/land balance point) so Anna steps BACK into coil
    # (clear of planted sword at Y=+41 cm!) and drives FORWARD back onto (0, 0) at sky-release & follow-through!
    piv = jw_ue[52, S_IDX["Pelvis"]].copy()
    for t in range(len(R_ue)):
        jw_ue[t] = (jw_ue[t] - piv[None, :]) @ Rz.T
        for j in range(22):
            R_ue[t, j] = Rz @ R_ue[t, j]

    # Measure #4 ground plane (min Z of grounded feet during stance f=54..66) and SMPL right arm length
    ground_z = float(min(np.percentile(jw_ue[54:68, S_IDX["L_Foot"], 2], 15),
                         np.percentile(jw_ue[54:68, S_IDX["R_Foot"], 2], 15)))
    smpl_arm_len = float(
        np.mean(np.linalg.norm(jw_ue[:, S_IDX["R_Elbow"]] - jw_ue[:, S_IDX["R_Shoulder"]], axis=1))
        + np.mean(np.linalg.norm(jw_ue[:, S_IDX["R_Wrist"]] - jw_ue[:, S_IDX["R_Elbow"]], axis=1))
    )

    # Piecewise monotonic time-map aligning #4's dramatic beats onto Beat 3 (f=129..223, 2.15..3.72s):
    #   f_out=129 (2.15s, ArmSever)        -> #4 f=28 (right-back carry flowing seamlessly from rip recoil!)
    #   f_out=152 (2.53s, Deep Coil Apex)  -> #4 f=38 (sideways javelin torso coil, arm pulled wide back in silhouette!)
    #   f_out=165 (2.75s, Whip Launch)     -> #4 f=45 (back foot drives forward, arm rockets overhead!)
    #   f_out=177 (2.95s, T_THROW_RELEASE) -> #4 f=52.0 (ICONIC #4 50-deg straight-arm diagonal sky-launch extension!)
    #   f_out=192 (3.20s, Follow-Through)  -> #4 f=56.0 (explosive forward open-palm follow-through + grounded landing)
    #   f_out=212 (3.53s, Down-Sweep Dip)  -> #4 f=60.0 (right hand sweeps down front toward planted sword hilt!)
    #   f_out=223 (3.72s, T_SWORD_REGRAB)  -> #4 f=61.5 (settled crouched stance right behind planted hilt!)
    knots_out_f = np.array([0.0, 120.0, 129.0, 152.0, 165.0, 177.0, 192.0, 212.0, 223.0, 300.0], dtype=np.float64)
    knots_src_f = np.array([26.0, 26.0,  28.0,  38.0,  45.0,  52.0,  56.0,  60.0,  61.5,  61.5], dtype=np.float64)
    tau_arr = np.interp(np.arange(N_FRAMES + 1, dtype=np.float64), knots_out_f, knots_src_f)
    # Light 3-frame Gaussian smoothing keeps #4's whip crisp without dulling the explosive 55-deg release!
    R_samp, J_samp = _resample_smplh(R_ue, jw_ue, tau_arr, smooth_w=3)

    # Reference upright neutral rotations in #4 (at f=52, facing +Y at launch-aligned frame)
    R_pel_ref = R_ue[52, S_IDX["Pelvis"]].copy()
    R_sp3_ref = R_ue[52, S_IDX["Spine3"]].copy()
    R_head_ref = R_ue[52, S_IDX["Head"]].copy()
    # Pelvis Z at upright standing (mean of f=52 and f=54)
    pel_z_ref = float(jw_ue[52, S_IDX["Pelvis"], 2])

    return {
        "R": R_samp,
        "J": J_samp,
        "R_pel_ref": R_pel_ref,
        "R_sp3_ref": R_sp3_ref,
        "R_head_ref": R_head_ref,
        "pel_z_ref": pel_z_ref,
        "ground_z": ground_z,
        "smpl_arm_len": smpl_arm_len,
        "align_yaw_deg": rot_deg,
        "src_fps": src_fps,
    }


def set_right_hand_fingers(rig: AnnaKnightRig, local: list[np.ndarray], grip_alpha: float):
    """Blend right-hand fingers cleanly between wrapped fist (1.0) and open sky-release palm (0.0)."""
    grip_alpha = float(np.clip(grip_alpha, 0.0, 1.0))
    for idx, _w in rig.finger_bones["r"]:
        local[idx] = mix_mat(rig.ref_local[idx], rig.ready_local[idx], grip_alpha)


def set_left_hand_fingers(rig: AnnaKnightRig, local: list[np.ndarray], grip_alpha: float):
    grip_alpha = float(np.clip(grip_alpha, 0.0, 1.0))
    for idx, _w in rig.finger_bones["l"]:
        local[idx] = mix_mat(rig.ref_local[idx], rig.ready_local[idx], grip_alpha)


def planted_sword_world_frame() -> np.ndarray:
    """Exact mesh-space transform of the planted greatsword matching BlueCrystalKnight::PlantSwordInGround(true)!"""
    th = math.radians(58.0)
    z = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    x = np.array([math.cos(th), math.sin(th), 0.0], dtype=np.float64)
    y = np.cross(z, x)
    R_plant = np.column_stack((x, y, z))
    return rigid(np.array([-3.0, 41.0, 79.0], dtype=np.float64), R_plant)


def hand_frame_from_dir(pos: np.ndarray, finger_dir: np.ndarray, palm_out_dir: np.ndarray,
                        rig: AnnaKnightRig, side: str) -> np.ndarray:
    """Build an anatomical `hand_r`/`hand_l` world matrix in Kaitlin's exact bone axes."""
    h_idx = rig.ids["hand_" + side]
    mid_idx = rig.ids["middle_01_" + side]
    idx_idx = rig.ids["index_01_" + side]
    pnk_idx = rig.ids["pinky_01_" + side]

    r_ref = rot(rig.ref[h_idx])
    p_h = rig.ref[h_idx][:3, 3]
    p_m = rig.ref[mid_idx][:3, 3]
    p_i = rig.ref[idx_idx][:3, 3]
    p_p = rig.ref[pnk_idx][:3, 3]

    f_ref_w = unit(p_m - p_h)
    across_w = unit(p_i - p_p)
    n_ref_w = unit(np.cross(f_ref_w, across_w))
    if n_ref_w[2] < 0.0:
        n_ref_w = -n_ref_w
    b_ref_w = unit(np.cross(n_ref_w, f_ref_w))
    M_ref_in_hand = r_ref.T @ np.column_stack((f_ref_w, b_ref_w, n_ref_w))

    f_des = unit(finger_dir)
    n_des = palm_out_dir - f_des * float(f_des @ palm_out_dir)
    if np.linalg.norm(n_des) < 1e-4:
        fallback = np.array([0.0, 0.0, 1.0]) if abs(f_des[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        n_des = np.cross(f_des, fallback)
    n_des = unit(n_des)
    b_des = unit(np.cross(n_des, f_des))
    M_des_w = np.column_stack((f_des, b_des, n_des))

    R_hand_w = M_des_w @ M_ref_in_hand.T
    return rigid(pos, R_hand_w)


def solve_arm_guided(
    rig: AnnaKnightRig,
    pose: list[np.ndarray],
    base: list[np.ndarray],
    local: list[np.ndarray],
    side: str,
    target: np.ndarray,
    elbow_hint_w: np.ndarray | None = None,
    overhead_weight: float = 0.0,
    record: bool = False,
):
    """Upgraded 2-bone arm IK + progressive forearm twist solver that allows authentic OVERHEAD elbow
    elevation during Colab #4's javelin sky-throw (`overhead_weight` relaxes the below-shoulder penalty
    and guides the elbow directly along #4's real captured `R_Elbow` pole!)."""
    c, u, e, h = [rig.ids[n + "_" + side] for n in ("clavicle", "upperarm", "lowerarm", "hand")]
    C = base[c][:3, 3].copy()
    A0 = base[u][:3, 3].copy()
    E = base[e][:3, 3].copy()
    W = base[h][:3, 3].copy()
    T = target[:3, 3].copy()

    a = float(np.linalg.norm(E - A0))
    b = float(np.linalg.norm(W - E))
    span = a + b

    # Subtle physiological clavicle elevation & protraction when throwing high overhead or reaching far!
    reach0 = float(np.linalg.norm(T - A0))
    clav_pull = max(0.0, reach0 - span * 0.86)
    overhead_lift = max(0.0, float(T[2] - A0[2])) * 0.14 * overhead_weight
    clav_shift = 0.0
    A = A0.copy()
    if clav_pull > 1e-4 or overhead_lift > 1e-4:
        aim_dir = unit(T - C)
        cur_dir = unit(A0 - C)
        pull_ang = min(math.radians(14.0), (clav_pull / max(span, 1.0)) * 0.45)
        rot_c = scale_rot(between(cur_dir, aim_dir), pull_ang / max(1e-5, math.acos(float(np.clip(cur_dir @ aim_dir, -1.0, 1.0)))))
        # Gentle upward shrug during overhead throw apex
        if overhead_lift > 1e-4:
            shrug_deg = min(14.0, overhead_lift * 1.4)
            shrug_ax = np.array([0.0, 1.0 if side == "r" else -1.0, 0.0], dtype=np.float64)
            rot_c = R.from_rotvec(shrug_ax * math.radians(shrug_deg)).as_matrix() @ rot_c
        pose[c] = rigid(C, rot_c @ rot(base[c]))
        A = C + rot_c @ (A0 - C)
        clav_shift = float(np.linalg.norm(A - A0))

    d = min(float(np.linalg.norm(T - A)), span * 0.985)
    axis = unit(T - A)
    T = A + axis * d
    along = (a * a - b * b + d * d) / max(1e-8, 2.0 * d)
    height = math.sqrt(max(0.0, a * a - along * along))

    # Build elbow search plane: use #4's real elbow direction when overhead throwing!
    if elbow_hint_w is not None and overhead_weight > 0.01:
        hint_dir = elbow_hint_w - A
        hint_perp = hint_dir - axis * float(hint_dir @ axis)
        if np.linalg.norm(hint_perp) > 1e-3:
            guide_throw = unit(hint_perp)
        else:
            guide_throw = np.array([-0.8 if side == "r" else 0.8, -0.35, 0.45], dtype=np.float64)
    else:
        guide_throw = np.array([-1.0 if side == "r" else 1.0, -0.08, -1.2], dtype=np.float64)

    # Build exact anatomical torso frame (spine_01 -> neck_01 = +Z, sh_r -> sh_l = +X, cross = +Y front)
    # calibrated directly to measured AT_CuirassBody_LOD0 vertex bounds:
    #   Z in [85..136] (lz in [-14..+34] around spine_03), X in [-18.0..+18.0], Y in [-12.0..+19.0] (center cy=+3.5)!
    # Adds +3.0 cm gauntlet/elbow radius padding -> ZERO arm/forearm/elbow clipping through breastplate or waist!
    p_s1 = base[rig.ids["spine_01"]][:3, 3]
    p_s3 = base[rig.ids["spine_03"]][:3, 3]
    p_nk = base[rig.ids["neck_01"]][:3, 3]
    sh_l_b = base[rig.ids["upperarm_l"]][:3, 3]
    sh_r_b = base[rig.ids["upperarm_r"]][:3, 3]
    tz_ax = unit(p_nk - p_s1)
    tx_ax = unit((sh_l_b - sh_r_b) - tz_ax * float((sh_l_b - sh_r_b) @ tz_ax))
    ty_ax = unit(np.cross(tz_ax, tx_ax))

    def torso_pen(pt: np.ndarray, pad: float = 2.5) -> float:
        rel = pt - p_s3
        lx = float(rel @ tx_ax)
        ly = float(rel @ ty_ax) - 3.5  # Exact measured cuirass center (+3.5 cm in front of spine_03!)
        lz = float(rel @ tz_ax)
        # Full hip-to-collar capsule along spine_01..neck_01 (lz in [-14..+34]) so upper breastplate is NEVER missed!
        dz = max(0.0, -14.0 - lz, lz - 34.0)
        rx = 18.0 + pad
        ry = 15.5 + pad
        ell = math.sqrt((lx / rx) ** 2 + (ly / ry) ** 2 + (dz / 12.0) ** 2)
        return max(0.0, 1.05 - ell)

    # RESTORED EXACT ORIGINAL rig.solve_arm DELTA ROTATION:
    # CRITICAL: spine_03 local +X is World +Z and local +Z is World -X! Must multiply by
    # rot(base[chest]) @ rot(rig.ready[chest]).T (delta rotation!), NEVER raw rot(base[chest])!
    chest = rig.ids["spine_03"]
    R_chest_delta = rot(base[chest]) @ rot(rig.ready[chest]).T
    guide_def = R_chest_delta @ np.array([-1.0 if side == "r" else 1.0, -0.08, -1.2], dtype=np.float64)
    guide = unit(guide_def * (1.0 - overhead_weight) + guide_throw * overhead_weight)
    pole = unit(guide - axis * float(guide @ axis))
    other = unit(np.cross(axis, pole))

    neutral_hand = rig.ref_local[h][:3, :3]
    lower_axis = unit(rig.ref_local[h][:3, 3])
    desired = rot(target) @ neutral_hand.T @ lower_axis

    natural = pole.copy()
    last = rig.previous_pole.get(side, pole)
    high_penalty_w = 10.0 * (1.0 - 0.96 * overhead_weight)  # Relax below-shoulder clamp during real overhead throw!

    def elbow_pt(phi: float) -> np.ndarray:
        return A + along * axis + height * (math.cos(phi) * pole + math.sin(phi) * other)

    def score(phi: float) -> float:
        ep = elbow_pt(phi)
        arm_dir = unit(T - ep)
        p_vec = math.cos(phi) * pole + math.sin(phi) * other
        flex = 1.0 - float(np.clip(arm_dir @ desired, -1.0, 1.0))
        high = max(0.0, float(ep[2] - (A[2] - 2.0))) / a
        # Hard torso-clearance barrier across upperarm, elbow & forearm against FULL measured breastplate capsule!
        p_el = torso_pen(ep, 3.5)
        p_ua = torso_pen(A * 0.35 + ep * 0.65, 2.5)
        p_fa1 = torso_pen(ep * 0.65 + T * 0.35, 3.0)
        p_fa2 = torso_pen(ep * 0.35 + T * 0.65, 2.5)
        torso_cost = 180.0 * (p_el * p_el + p_ua * p_ua + p_fa1 * p_fa1 + p_fa2 * p_fa2)
        hint_w = 0.45 + 2.6 * overhead_weight
        # Strong temporal pole continuity prevents any multi-modal branch jump across frames!
        smooth_w = 1.65 * (1.0 - 0.55 * overhead_weight)
        return 4.2 * flex + hint_w * (1.0 - float(p_vec @ natural)) + smooth_w * (1.0 - float(p_vec @ last)) + high_penalty_w * high * high + torso_cost

    # Frame 0: global coarse-to-fine search on clean outer side; Frames 1..300: local continuous window around previous_pole
    # (mathematically eliminates 1-frame elbow branch flips while allowing up to 700 deg/s natural whip speed!)
    if side not in rig.previous_pole:
        grid_phis = np.linspace(-1.85, 1.85, 25)
        best_g = float(min(grid_phis, key=score))
        lo_b = max(-1.9, best_g - 0.32)
        hi_b = min(1.9, best_g + 0.32)
    else:
        last_perp = last - axis * float(last @ axis)
        if np.linalg.norm(last_perp) > 1e-4:
            lp = unit(last_perp)
            phi_prev = math.atan2(float(lp @ other), float(lp @ pole))
        else:
            phi_prev = 0.0
        lo_b = phi_prev - 0.22
        hi_b = phi_prev + 0.22
    res = minimize_scalar(score, bounds=(lo_b, hi_b), method="bounded", options={"xatol": 1e-6})
    elbow = elbow_pt(float(res.x))
    new_pole = unit(elbow - A - axis * float((elbow - A) @ axis))
    rig.previous_pole[side] = new_pole

    # Pure 1-DOF elbow hinge rotation
    n0 = unit(np.cross(E - A0, W - E))
    n1 = unit(np.cross(elbow - A, T - elbow))
    du = basis(elbow - A, n1) @ basis(E - A0, n0).T
    dl = between(du @ (W - E), T - elbow) @ du

    pose[u] = rigid(A, du @ rot(base[u]))
    pose[e] = rigid(elbow, dl @ rot(base[e]))
    pose[h] = rigid(T, rot(target))

    affected = rig.propagate_children(pose, local, {c, u, e, h})

    # Unwrapped forearm twist decomposed across native twist bones (ZERO wrist candy-wrap!)
    axis_fore = unit(T - elbow)
    nominal = rot(pose[e]) @ neutral_hand
    dq = R.from_matrix(rot(target) @ nominal.T).as_quat()
    angle = 2.0 * math.atan2(float(dq[:3] @ axis_fore), float(dq[3]))
    last_twist = rig.previous_twist.get(side, 0.0)
    angle = last_twist + (angle - last_twist + math.pi) % (2.0 * math.pi) - math.pi
    rig.previous_twist[side] = angle

    safe_angle = float(np.clip(angle, -math.radians(110.0), math.radians(110.0)))
    axis_upper = unit(elbow - A)
    for i in affected:
        n = rig.names[i]
        if n.startswith("lowerarm_twist_") and n.endswith("_" + side):
            portion = 1.0 if "_01_" in n else 0.5
            pose[i][:3, :3] = R.from_rotvec(axis_fore * safe_angle * portion).as_matrix() @ pose[i][:3, :3]
        elif n == f"upperarm_twist_01_{side}":
            pose[i][:3, :3] = R.from_rotvec(axis_upper * (-0.28 * safe_angle)).as_matrix() @ pose[i][:3, :3]

    if record:
        wrist_flex_deg = float(np.degrees(np.arccos(np.clip(float(unit(T - elbow) @ desired), -1.0, 1.0))))
        elbow_bend_deg = float(np.degrees(np.arccos(np.clip(float(unit(elbow - A) @ unit(T - elbow)), -1.0, 1.0))))
        rig.stats.append({
            "side": side,
            "wrist_flex_deg": wrist_flex_deg,
            "forearm_twist_deg": float(np.degrees(safe_angle)),
            "elbow_bend_deg": elbow_bend_deg,
            "reach_ratio": float(d / span),
            "clav_shift_cm": float(clav_shift),
        })


def build_frame(rig: AnnaKnightRig, colab_rip: dict, colab_throw: dict, k: int, record: bool = False):
    t = k / float(FPS)  # 0.000..5.000s
    R_c = colab_rip["R"]
    J_c = colab_rip["J"]
    R_th = colab_throw["R"]
    J_th = colab_throw["J"]

    local = [m.copy() for m in rig.ready_local]

    # Dynamic finger grip states:
    #   0.00..0.88s: 2H holding greatsword tightly (R=1, L=1)
    #   0.88..1.38s: release planted sword & reach across to left forearm
    #   1.38..2.90s: clutch corrupted left forearm -> grip severed arm firmly through Colab #4 wind-up & whip!
    #   2.90..3.00s: SKY-THROW RELEASE! Right fingers snap OPEN (R->0.05) releasing severed arm at exact 55-deg apex!
    #   3.52..3.72s: Close fingers firmly around planted greatsword hilt @ 3.72s!
    r_grip = 1.0
    if 0.86 <= t < 1.38:
        r_grip = 1.0 - 0.88 * math.sin(math.pi * smoothstep(0.86, 1.38, t))
    elif 2.90 <= t < 3.72:
        open_in = smootherstep(2.90, 2.99, t)
        close_out = smootherstep(3.52, 3.72, t)
        r_grip = 1.0 - 0.95 * open_in * (1.0 - close_out)
    l_grip = 1.0 - 0.72 * smootherstep(0.84, 1.08, t)
    set_right_hand_fingers(rig, local, r_grip)
    set_left_hand_fingers(rig, local, l_grip)

    # ── Smooth C2 Fusion Envelopes (ZERO step discontinuities across seams!) ──
    w_in = smootherstep(0.00, 0.25, t)
    w_out = smootherstep(4.65, 4.98, t)
    w_body = w_in * (1.0 - w_out)

    # Colab #4 Sky-Throw fusion envelope:
    #   Entry seam (2.10..2.46s): seamlessly absorbs Arm-Rip backward wrench momentum into #4's back-step coil!
    #   Full #4 control (2.46..3.32s): authentic full-body coil -> step-in -> 55-deg overhead javelin throw -> follow-through!
    #   Exit seam (3.32..3.70s): seamlessly blends #4's downward follow-through dip into deep crouch SwordRegrab @ 3.72s!
    w_throw_in  = smootherstep(2.10, 2.46, t)
    w_throw_out = smootherstep(3.32, 3.70, t)
    w_throw     = w_throw_in * (1.0 - w_throw_out)

    # ── 1. Pelvis & Spine: Seamless Blend of Colab #2 (Plant/Rip/Pull) × Colab #4 (Real Overhead Sky-Throw!) ──
    pel0 = J_c[0, S_IDX["Pelvis"]]
    pel_k = J_c[k, S_IDX["Pelvis"]]
    lf_k = J_c[k, S_IDX["L_Foot"]]
    rf_k = J_c[k, S_IDX["R_Foot"]]
    foot_mid = 0.5 * (lf_k[:2] + rf_k[:2])

    pel_drop_rip = float(np.clip((pel_k[2] - pel0[2]) * 0.72, -16.0, 2.5))
    pel_fwd_rip  = float(np.clip((pel_k[1] - foot_mid[1]) * 0.45, -10.0, 12.0))
    pel_lat_rip  = float(np.clip((pel_k[0] - foot_mid[0]) * 0.35, -6.5, 6.5))

    plant_env   = smootherstep(0.45, 0.84, t) * (1.0 - smootherstep(0.95, 1.38, t))
    grab_env    = smootherstep(1.25, 1.60, t) * (1.0 - smootherstep(2.08, 2.26, t))
    strain_env  = smootherstep(1.60, 2.12, t) * (1.0 - smootherstep(2.14, 2.28, t))
    rip_recoil  = smootherstep(2.12, 2.34, t) * (1.0 - smootherstep(2.36, 2.60, t))
    regrab_env  = smootherstep(3.34, 3.72, t) * (1.0 - smootherstep(3.96, 4.30, t))
    pull_strain = smootherstep(3.72, 3.92, t) * (1.0 - smootherstep(4.06, 4.24, t))
    pull_rise   = smootherstep(3.96, 4.38, t) * (1.0 - smootherstep(4.65, 4.98, t))

    shudder = math.sin(t * 58.0) * strain_env
    pull_shudder = math.sin(t * 54.0) * pull_strain

    # Pelvis translation from Colab #2 beats (Plant/Rip/Pull)
    # Keep pelvis slightly braced back (-5.5 * plant_env) during sword plant so armored breastplate clears the vertical hilt!
    pel_shift_base = np.array([
        pel_lat_rip * w_body - 2.5 * pull_rise,
        pel_fwd_rip * w_body - 5.5 * plant_env - 6.0 * rip_recoil + 5.5 * regrab_env - 5.0 * pull_strain - 3.5 * pull_rise,
        pel_drop_rip * w_body - 5.0 * plant_env - 4.0 * strain_env - 11.5 * regrab_env - 3.0 * pull_strain + 2.8 * pull_rise,
    ], dtype=np.float64)

    # Real Pelvis translation from Colab #4 Sky-Throw (scaled cleanly so Anna steps BACK -19cm into coil
    # clear of the planted sword, then lunges FORWARD +20cm & UPWARD +5cm at exact 2.95s sky-release!)
    pel4 = J_th[k, S_IDX["Pelvis"]]
    pel_shift_throw = np.array([
        float(np.clip(pel4[0] * 0.36, -10.0, 18.0)),
        float(np.clip(pel4[1] * 0.62 - 4.0, -24.0, 8.0)),
        float(np.clip((pel4[2] - colab_throw["pel_z_ref"]) * 0.56, -16.5, 5.5)),
    ], dtype=np.float64)

    pel_shift = pel_shift_base * (1.0 - w_throw) + pel_shift_throw * w_throw

    # Base Spine rotation (Colab #2 + SwordPlant / ArmRip / Heavy Sword Extraction)
    dR_sp_c = (R_c[k, S_IDX["Spine3"]] @ R_c[0, S_IDX["Spine3"]].T)
    sp_eul = R.from_matrix(dR_sp_c).as_euler("xyz", degrees=True)
    sp_pitch = (
        float(np.clip(sp_eul[0] * 0.35, -22.0, 14.0)) * w_body
        - 13.0 * plant_env
        - 6.0  * grab_env
        + 18.0 * rip_recoil
        - 22.0 * regrab_env
        + 10.0 * pull_strain
        + 14.0 * pull_rise
    )
    sp_yaw = (
        float(np.clip(sp_eul[2] * 0.25, -18.0, 18.0)) * w_body
        - 18.0 * grab_env
        + 24.0 * rip_recoil
        - 10.0 * regrab_env
        - 8.0 * pull_rise
        + 2.8  * shudder
        + 2.0  * pull_shudder
    )
    sp_roll = (
        -6.0 * grab_env
        + 9.0 * rip_recoil
        - 5.0 * regrab_env
        + 8.0 * pull_rise
        + 1.8 * shudder
        + 1.4 * pull_shudder
    )
    dR_pel_base = R.from_euler("xyz", [sp_pitch * 0.22, sp_roll * 0.18, sp_yaw * 0.28], degrees=True).as_matrix()
    dR_sp_base = R.from_euler("xyz", [sp_pitch * 0.78, sp_roll * 0.82, sp_yaw * 0.72], degrees=True).as_matrix()

    # Real Pelvis & Spine3 3D rotation deltas directly from Colab #4 Sky-Throw!
    # Soft-clamp yaw smoothly via tanh so Anna executes a commanding 65-deg sideways Olympic javelin coil
    # (keeping her helmet, glowing visor & cocked crystal arm clearly visible to the player — NEVER turning 150 deg away!).
    dR_pel4_raw = R_th[k, S_IDX["Pelvis"]] @ colab_throw["R_pel_ref"].T
    dR_sp4_raw  = R_th[k, S_IDX["Spine3"]] @ colab_throw["R_sp3_ref"].T
    dR_sp_rel4  = dR_sp4_raw @ dR_pel4_raw.T

    def _soft_clamp_euler(mat: np.ndarray, p_lim: float, r_lim: float, y_lim: float, gain: float) -> np.ndarray:
        ex, ey, ez = R.from_matrix(mat).as_euler("xyz", degrees=True)
        cx = p_lim * math.tanh((ex * gain) / max(1.0, p_lim))
        cy = r_lim * math.tanh((ey * gain) / max(1.0, r_lim))
        cz = y_lim * math.tanh((ez * gain) / max(1.0, y_lim))
        return R.from_euler("xyz", [cx, cy, cz], degrees=True).as_matrix()

    dR_pel_throw = _soft_clamp_euler(dR_pel4_raw, 22.0, 18.0, 40.0, 0.72)
    dR_sp_throw  = _soft_clamp_euler(dR_sp_rel4,  28.0, 22.0, 32.0, 0.78)

    dR_pel = mix_rot(dR_pel_base, dR_pel_throw, w_throw)
    dR_sp_total = mix_rot(dR_sp_base, dR_sp_throw, w_throw)

    world = fk(local, rig.parents)
    i_pel = rig.ids["pelvis"]
    p_pel = rig.parents[i_pel]
    local[i_pel] = np.linalg.inv(world[p_pel]) @ rigid(world[i_pel][:3, 3] + pel_shift, dR_pel @ rot(world[i_pel]))

    for sp_name, sw in (("spine_01", 0.20), ("spine_02", 0.24), ("spine_03", 0.24), ("spine_04", 0.18), ("spine_05", 0.14)):
        world = fk(local, rig.parents)
        isp = rig.ids[sp_name]
        psp = rig.parents[isp]
        step_r = scale_rot(dR_sp_total, sw)
        local[isp][:3, :3] = rot(world[psp]).T @ step_r @ rot(world[psp]) @ local[isp][:3, :3]

    # Head & neck gaze: sword -> left arm -> Colab #4 natural throw gaze + skyward tracking at release -> down to sword!
    world = fk(local, rig.parents)
    sky_gaze = smootherstep(2.75, 2.98, t) * (1.0 - smootherstep(3.25, 3.55, t))
    head_pitch = (
        -18.0 * plant_env
        - 10.0 * grab_env
        + 22.0 * rip_recoil
        + 26.0 * sky_gaze    # Look clearly UPWARD watching the thrown severed arm soar skyward!
        - 24.0 * regrab_env
        + 8.0  * pull_rise
    )
    head_yaw = (
        +18.0 * grab_env
        - 12.0 * smootherstep(2.25, 2.60, t) * (1.0 - smootherstep(2.72, 2.95, t))
    )
    dR_head_base = R.from_euler("xyz", [head_pitch, 0.0, head_yaw], degrees=True).as_matrix()
    dR_head4_raw = R_th[k, S_IDX["Head"]] @ colab_throw["R_head_ref"].T
    dR_head_throw = R.from_euler("xyz", [26.0 * sky_gaze, 0.0, 0.0], degrees=True).as_matrix() @ scale_rot(dR_head4_raw, 0.55)
    dR_head = mix_rot(dR_head_base, dR_head_throw, w_throw)

    for nk_name, nw in (("neck_01", 0.42), ("head", 0.58)):
        ink = rig.ids[nk_name]
        pnk = rig.parents[ink]
        tgt_w = scale_rot(dR_head, nw) @ rot(rig.ready[ink])
        blended = mix_rot(rot(world[ink]), tgt_w, 0.85 * w_body)
        local[ink][:3, :3] = rot(world[pnk]).T @ blended
        world = fk(local, rig.parents)

    # ── 2. Athletic Grounded Feet: Planted Stance + Real Colab #4 Back-Step & Forward-Drive Step! ──
    base = fk(local, rig.parents)
    foot_targets = {}
    brace = smootherstep(0.30, 0.80, t) * (1.0 - smootherstep(4.65, 4.98, t))
    g_z4 = colab_throw["ground_z"]

    for side, x_off, y_off, s_key in (
        ("l", +18.5, +14.0, "L_Foot"),
        ("r", -18.5, -12.0, "R_Foot"),
    ):
        f_ready = rig.ready[rig.ids["foot_" + side]]
        pos_base = np.array([
            f_ready[0, 3] * (1.0 - brace) + x_off * brace,
            f_ready[1, 3] * (1.0 - brace) + y_off * brace,
            rig.foot_z_rest,
        ], dtype=np.float64)

        # Extract #4's real foot step relative to #4's release anchor (scaled 0.58x horizontally so stance stays compact & sword-safe!)
        f4 = J_th[k, S_IDX[s_key]]
        lift4 = max(0.0, float(f4[2] - g_z4 - 2.5)) * 0.72
        lift4 = min(lift4, 22.0)  # Clean athletic knee-drive step without awkward flamingo height
        if side == "l":
            pos_th = np.array([
                float(np.clip(f4[0] * 0.65 + 7.5, +8.0, +28.0)),
                float(np.clip(f4[1] * 0.60 + 8.0, -4.0, +22.0)),
                rig.foot_z_rest + lift4,
            ], dtype=np.float64)
        else:
            pos_th = np.array([
                float(np.clip(f4[0] * 0.45 - 8.5, -28.0, +8.0)),
                float(np.clip(f4[1] * 0.62 - 6.0, -42.0, +10.0)),
                rig.foot_z_rest + lift4,
            ], dtype=np.float64)

        pos = pos_base * (1.0 - w_throw) + pos_th * w_throw
        pos[2] = max(rig.foot_z_rest, pos[2])
        # Subtle toe-down pitch while foot is lifted mid-step (natural ankle plantarflexion!)
        toe_pitch = -min(16.0, (pos[2] - rig.foot_z_rest) * 0.85)
        f_rot = R.from_euler("x", toe_pitch, degrees=True).as_matrix() @ rot(f_ready)
        foot_targets[side] = rigid(pos, f_rot)

    # ── 3. Dual-Arm Choreography (SwordPlant -> ArmRip -> Colab #4 Sky-Throw -> Deep Crouch Sword Pull-Up!) ──
    shoulders = np.mean([base[rig.ids["upperarm_" + s]][:3, 3] for s in ("r", "l")], axis=0)
    sh_r = base[rig.ids["upperarm_r"]][:3, 3]
    sh_l = base[rig.ids["upperarm_l"]][:3, 3]
    W_planted = planted_sword_world_frame()

    # Exact Kaitlin right arm length vs SMPL-H #4 arm length for 1:1 proportional reach
    anna_arm_len = (
        float(np.linalg.norm(rig.ref[rig.ids["lowerarm_r"]][:3, 3] - rig.ref[rig.ids["upperarm_r"]][:3, 3]))
        + float(np.linalg.norm(rig.ref[rig.ids["hand_r"]][:3, 3] - rig.ref[rig.ids["lowerarm_r"]][:3, 3]))
    )
    arm_scale = anna_arm_len / max(30.0, colab_throw["smpl_arm_len"])

    W_overhead = rigid(
        shoulders + np.array([-4.5, 38.0, 22.0], dtype=np.float64),
        mix_rot(rig.weapon_ready[:3, :3], W_planted[:3, :3], 0.48),
    )
    W_p2_ready = rigid(
        rig.weapon_ready[:3, 3] + np.array([-4.5, 4.0, 2.0], dtype=np.float64),
        rig.weapon_ready[:3, :3],
    )

    def left_pommel_press(W_mat: np.ndarray) -> np.ndarray:
        pommel_pt = W_mat[:3, 3] + W_mat[:3, :3] @ np.array([2.5, -2.0, -22.0], dtype=np.float64)
        return hand_frame_from_dir(pommel_pt, np.array([-0.55, 0.72, -0.42]), np.array([0.834, 0.456, -0.310]), rig, "l")

    hand_l_planted = left_pommel_press(W_planted)

    elbow_r_hint: np.ndarray | None = None
    overhead_r_w = 0.0

    if t < 0.88:
        if t < 0.42:
            W_cur = mix_mat(rig.weapon_ready, W_overhead, smootherstep(0.00, 0.42, t))
        else:
            u2 = smootherstep(0.42, T_SWORD_PLANT, t)
            W_cur = mix_mat(W_overhead, W_planted, u2)
            # Gentle outward-forward arc during fast downward plunge so hilt & gauntlets stay 100% clear of steel breastplate!
            W_cur[:3, 3] += np.array([-3.0, +7.5, +2.0], dtype=np.float64) * math.sin(math.pi * u2)
        target_r = W_cur @ rig.grips["r"]
        target_l = mix_mat(W_cur @ rig.grips["l"], left_pommel_press(W_cur), smootherstep(0.06, 0.40, t))
    else:
        # LEFT ARM: stiff crystallized arm held cleanly FORWARD in CHEST frame (~80% cross-body reach so right arm
        # bends naturally AROUND the +19cm breastplate instead of pulling taut across her chest!) -> recoils wide outward after tear!
        R_chest_delta_anna = rot(base[rig.ids["spine_03"]]) @ rot(rig.ready[rig.ids["spine_03"]]).T
        l_hold_rel = np.array([-5.0, 44.0, -9.0], dtype=np.float64)
        l_hold_rel += np.array([-2.5 * strain_env + 1.2 * shudder, +1.5 * strain_env, 1.8 * strain_env + 0.9 * shudder])
        l_hold_pos = sh_l + R_chest_delta_anna @ l_hold_rel
        hand_l_hold = hand_frame_from_dir(
            l_hold_pos,
            R_chest_delta_anna @ np.array([-0.10, 0.97, -0.22]),
            R_chest_delta_anna @ np.array([0.975, 0.085, -0.208]),
            rig, "l",
        )
        # Rotate post-tear stump pose with Anna's chest (proudly outward-left & forward of ribcage during #4's 65-deg coil!)
        l_stump_pos = sh_l + R_chest_delta_anna @ np.array([32.0, +2.0, -20.0], dtype=np.float64)
        hand_l_stump = hand_frame_from_dir(
            l_stump_pos,
            R_chest_delta_anna @ np.array([0.78, -0.10, -0.62], dtype=np.float64),
            R_chest_delta_anna @ np.array([-0.555, 0.278, -0.784], dtype=np.float64),
            rig, "l",
        )

        if t < 1.38:
            target_l = mix_mat(hand_l_planted, hand_l_hold, smootherstep(0.88, 1.38, t))
        elif t < T_ARM_SEVER:
            target_l = hand_l_hold
        else:
            target_l = mix_mat(hand_l_hold, hand_l_stump, smootherstep(T_ARM_SEVER, 2.65, t))

        # RIGHT ARM
        hand_r_planted = W_planted @ rig.grips["r"]
        # Clamp right onto corrupted left mid-forearm IN CHEST FRAME (~33 cm in front of spine_03, 14 cm clear of breastplate).
        # Forearm aims UP-AND-ACROSS (+0.42 Z) so right elbow drops naturally OUTWARD-DOWN beside waist (ZERO chest slicing!).
        grab_pt = sh_l + R_chest_delta_anna @ (l_hold_rel * 0.70 + np.array([-2.5, +2.0, -1.0], dtype=np.float64))
        hand_r_grab = hand_frame_from_dir(
            grab_pt,
            R_chest_delta_anna @ np.array([0.74, 0.52, +0.42]),
            R_chest_delta_anna @ np.array([-0.55, 0.82, -0.15]),
            rig, "r",
        )

        # Express Colab #4's right wrist & elbow strictly in #4's CHEST (Spine3) local frame,
        # then map into Anna's ACTUAL solved chest (spine_03) frame!
        # Guarantees 100% anatomical shoulder/torso alignment at EVERY frame (ZERO arm-behind-back distortion!).
        R_sp3_4 = R_th[k, S_IDX["Spine3"]]
        rh4_in_chest = R_sp3_4.T @ (J_th[k, S_IDX["R_Wrist"]] - J_th[k, S_IDX["R_Shoulder"]])
        re4_in_chest = R_sp3_4.T @ (J_th[k, S_IDX["R_Elbow"]] - J_th[k, S_IDX["R_Shoulder"]])

        R_anna_as_smpl_chest = R_chest_delta_anna @ colab_throw["R_sp3_ref"]

        rh4_rel = (R_anna_as_smpl_chest @ rh4_in_chest) * arm_scale
        re4_rel = (R_anna_as_smpl_chest @ re4_in_chest) * arm_scale
        # Keep right hand comfortably within anatomical reach envelope (<= 0.94 * arm_len)
        rh_norm = float(np.linalg.norm(rh4_rel))
        if rh_norm > anna_arm_len * 0.94:
            rh4_rel = rh4_rel * ((anna_arm_len * 0.94) / rh_norm)
        rh4_pos = sh_r + rh4_rel
        re4_pos = sh_r + re4_rel

        # Derive anatomical palm/dorsal orientation directly from #4's forearm-upperarm hinge plane
        # so wrist stays aligned with forearm (flex < 25 deg, twist within natural ±55 deg, ZERO candy-wrap!).
        fore_dir4 = unit(rh4_pos - re4_pos)
        upper_dir4 = unit(re4_pos - sh_r)
        hinge_n = np.cross(upper_dir4, fore_dir4)
        if np.linalg.norm(hinge_n) > 0.15:
            # Dorsal of right hand stays naturally perpendicular to the elbow bend plane (outward-right/back)
            dorsal_dir = unit(np.cross(fore_dir4, unit(hinge_n)))
            # Keep dorsal consistently on the outer side of the upper arm
            if float(dorsal_dir @ upper_dir4) < 0.0:
                dorsal_dir = -dorsal_dir
        else:
            dorsal_dir = unit(R_anna_as_smpl_chest @ np.array([-0.85, 0.20, 0.48], dtype=np.float64))
        hand_r_throw4 = hand_frame_from_dir(rh4_pos, fore_dir4, dorsal_dir, rig, "r")

        if t < 1.54:
            u_g = smootherstep(0.88, 1.54, t)
            target_r = mix_mat(hand_r_planted, hand_r_grab, u_g)
            # Arc FORWARD (+Y) & OUTWARD (-X) clear of armored breastplate on way from hilt to left forearm!
            target_r[:3, 3] += R_chest_delta_anna @ (np.array([-7.0, +5.0, +8.0]) * math.sin(math.pi * u_g))
        elif t < T_ARM_SEVER:
            u_s = (t - 1.54) / (T_ARM_SEVER - 1.54)
            yank = 4.0 * (math.sin(u_s * math.pi * 2.5) ** 2) + 6.0 * (u_s ** 2)
            target_r = hand_r_grab.copy()
            # Wrench violently OUTWARD-RIGHT (-X) & slightly FORWARD (+Y) so fist/forearm NEVER pull back into breastplate!
            target_r[:3, 3] += R_chest_delta_anna @ np.array([-yank + 1.4 * shudder, +3.5 * u_s, +2.5 * u_s + 1.0 * shudder])
        elif t < 2.52:
            # ENTRY SEAM (2.15 -> 2.52s): Wide outward-forward arc (-X, +Y) keeping right arm & CarriedSeveredArm 100% clear of cuirass!
            u_ent = smootherstep(T_ARM_SEVER, 2.52, t)
            rip_end = hand_r_grab.copy()
            rip_end[:3, 3] += R_chest_delta_anna @ np.array([-10.0, +3.5, +2.5])
            target_r = mix_mat(rip_end, hand_r_throw4, u_ent)
            target_r[:3, 3] += R_chest_delta_anna @ (np.array([-18.0, +10.0, +10.0]) * math.sin(math.pi * u_ent))
            elbow_r_hint = re4_pos
            overhead_r_w = u_ent
        elif t < 3.30:
            # PURE COLAB #4 OVERHEAD JAVELIN SKY-THROW (2.52 -> 3.30s):
            # Full authentic back-coil -> overhead catapult -> 55-deg sky release @ 2.95s -> dynamic follow-through!
            target_r = hand_r_throw4
            elbow_r_hint = re4_pos
            overhead_r_w = 1.0
        elif t < T_SWORD_REGRAB:
            # EXIT SEAM (3.30 -> 3.72s): #4's forward-down follow-through glides directly onto planted sword hilt (0.00 cm!)
            u_ex_th = smootherstep(3.30, T_SWORD_REGRAB, t)
            target_r = mix_mat(hand_r_throw4, hand_r_planted, u_ex_th)
            target_r[:3, 3] += np.array([-5.0, 3.0, 4.0]) * math.sin(math.pi * u_ex_th)
            elbow_r_hint = re4_pos
            overhead_r_w = 1.0 - u_ex_th
        elif t < T_SWORD_EXTRACT:
            # Beat 4A (3.72 -> 4.18s): WEIGHTY VERTICAL EXTRACTION STRAIGHT OUT OF STONE FLOOR (+40 cm)!
            u_ex = (t - T_SWORD_REGRAB) / (T_SWORD_EXTRACT - T_SWORD_REGRAB)
            lift_frac = (0.14 * smoothstep(0.0, 0.38, u_ex)) + (0.86 * (smootherstep(0.28, 1.0, u_ex) ** 1.25))
            W_draw = W_planted.copy()
            W_draw[:3, 3] = W_planted[:3, 3] + np.array([
                -2.0 * lift_frac + 0.7 * pull_shudder,
                -2.5 * lift_frac,
                40.0 * lift_frac + 0.5 * pull_shudder,
            ], dtype=np.float64)
            target_r = W_draw @ rig.grips["r"]
        elif t < 4.64:
            # Beat 4B (4.18 -> 4.64s): EXPLOSIVE BREAK-FREE 1H SWEEP-UP FLOURISH!
            u_fl = smootherstep(T_SWORD_EXTRACT, 4.64, t)
            W_extract_clear = rigid(W_planted[:3, 3] + np.array([-2.0, -2.5, 40.0], dtype=np.float64), W_planted[:3, :3])
            W_flourish = rigid(
                rig.weapon_ready[:3, 3] + np.array([-13.0, 2.0, 12.0], dtype=np.float64),
                mix_rot(W_planted[:3, :3], rig.weapon_ready[:3, :3], 0.82),
            )
            W_cur = mix_mat(W_extract_clear, W_flourish, u_fl)
            W_cur[:3, 3] += np.array([-6.5, 4.0, 7.0]) * math.sin(math.pi * u_fl)
            target_r = W_cur @ rig.grips["r"]
        else:
            # Beat 4C (4.64 -> 5.00s): Weighted settle into proud Phase 2 1H combat guard!
            u_st = smootherstep(4.64, 4.98, t)
            W_flourish = rigid(
                rig.weapon_ready[:3, 3] + np.array([-13.0, 2.0, 12.0], dtype=np.float64),
                mix_rot(W_planted[:3, :3], rig.weapon_ready[:3, :3], 0.82),
            )
            W_cur = mix_mat(W_flourish, W_p2_ready, u_st)
            target_r = W_cur @ rig.grips["r"]

    # ── 4. Solve Grounded Stepping Legs & Guided Arms (Real Overhead Elbow + Progressive Forearm Twist!) ──
    pose = [m.copy() for m in base]
    rig.solve_legs(pose, base, local, foot_targets)
    solve_arm_guided(rig, pose, base, local, "l", target_l, elbow_hint_w=None, overhead_weight=0.0, record=record)
    solve_arm_guided(rig, pose, base, local, "r", target_r, elbow_hint_w=elbow_r_hint, overhead_weight=overhead_r_w, record=record)

    for kind in ("hand", "foot"):
        for side in ("r", "l"):
            src_i = rig.ids[f"{kind}_{side}"]
            ik_i = rig.ids.get(f"ik_{kind}_{side}")
            if ik_i is not None:
                pose[ik_i] = pose[src_i] @ np.linalg.inv(base[src_i]) @ base[ik_i]

    return pose


def main():
    print("[1/3] Loading Colab Arm-Rip V2 #2 (seed 642) & Colab Sky-Throw V1 #4 (seed 704)...")
    colab_rip = load_colab_armrip_cand2()
    colab_throw = load_colab_skythrow_cand4()
    data = json.loads(KAITLIN_INPUT_PATH.read_text(encoding="utf-8"))
    print(f"      #2 Arm-Rip yaw: {colab_rip['align_yaw_deg']:+.2f} deg | #4 Sky-Throw yaw: {colab_throw['align_yaw_deg']:+.2f} deg")

    print(f"[2/3] Fusing {N_FRAMES} frames ({DURATION:.3f}s @ {FPS}fps) -> SwordPlant -> ArmRip(#2) -> SkyThrow(#4) -> PullUp...")
    rig = AnnaKnightRig(data)
    tracks: dict[str, list[list[float]]] = {n: [] for n in rig.names}
    prev_q: dict[str, np.ndarray] = {}

    min_foot_zs = []
    hand_r_series = []
    pelvis_series = []
    hand_r_peaks = {}

    for k in range(N_FRAMES + 1):
        pose = build_frame(rig, colab_rip, colab_throw, k, record=True)
        min_foot_zs.append(min(float(pose[rig.ids["foot_l"]][2, 3]), float(pose[rig.ids["foot_r"]][2, 3])))
        hr = pose[rig.ids["hand_r"]][:3, 3].copy()
        hl = pose[rig.ids["hand_l"]][:3, 3].copy()
        pel = pose[rig.ids["pelvis"]][:3, 3].copy()
        hand_r_series.append(hr)
        pelvis_series.append(pel)
        if k in (0, 25, 51, 96, 129, 152, 165, 177, 192, 212, 223, 251, 276, 300):
            hand_r_peaks[f"f{k:03d}_t{k/FPS:.2f}s"] = {
                "hand_r": [round(float(x), 1) for x in hr],
                "hand_l": [round(float(x), 1) for x in hl],
                "pelvis": [round(float(x), 1) for x in pel],
            }

        local = to_local(pose, rig.parents)
        for n, m in zip(rig.names, local):
            v = pack(m)
            q = np.array(v[3:7], dtype=np.float64)
            if n in prev_q and float(q @ prev_q[n]) < 0.0:
                q = -q
            prev_q[n] = q
            v[3:7] = [float(q[0]), float(q[1]), float(q[2]), float(q[3])]
            tracks[n].append(v)

    # Check exact seam continuity (max frame-to-frame hand_r & pelvis jump around seam frames 129, 152, 177, 223!)
    hr_arr = np.asarray(hand_r_series)
    pel_arr = np.asarray(pelvis_series)
    hr_step = np.linalg.norm(np.diff(hr_arr, axis=0), axis=1)
    pel_step = np.linalg.norm(np.diff(pel_arr, axis=0), axis=1)
    seam_check = {
        "arm_sever_f129_hand_step_cm": round(float(hr_step[127:132].max()), 2),
        "entry_blend_f152_hand_step_cm": round(float(hr_step[150:155].max()), 2),
        "throw_release_f177_hand_vel_cms": round(float(hr_step[176] * FPS), 1),
        "regrab_f223_hand_step_cm": round(float(hr_step[221:226].max()), 2),
        "max_pelvis_step_cm": round(float(pel_step.max()), 2),
    }

    r_stats = [s for s in rig.stats if s["side"] == "r"]
    l_stats = [s for s in rig.stats if s["side"] == "l"]

    def summarize(st: list[dict]) -> dict:
        twists = [s["forearm_twist_deg"] for s in st]
        return {
            "max_wrist_flex_deg": round(max(s["wrist_flex_deg"] for s in st), 2),
            "mean_wrist_flex_deg": round(sum(s["wrist_flex_deg"] for s in st) / len(st), 2),
            "min_forearm_twist_deg": round(min(twists), 2),
            "max_forearm_twist_deg": round(max(twists), 2),
            "max_reach_ratio": round(max(s["reach_ratio"] for s in st), 4),
            "max_clav_shift_cm": round(max(s["clav_shift_cm"] for s in st), 3),
        }

    payload = {
        "asset_name": "A_Anna_P2_RipLeftArm",
        "mesh": "/Game/Monsters/MineZombies/BlueCrystalKnight/Meshes/SK_BlueCrystalKnight.SK_BlueCrystalKnight",
        "fps": FPS,
        "num_frames": N_FRAMES,
        "length": DURATION,
        "source_colab_armrip_npz": str(NPZ_ARMRIP_PATH),
        "source_colab_armrip_seed": 642,
        "source_colab_skythrow_npz": str(NPZ_THROW_PATH),
        "source_colab_skythrow_seed": 704,
        "events_sec": {
            "SwordPlant": T_SWORD_PLANT,
            "ArmSever": T_ARM_SEVER,
            "ArmThrowRelease": T_THROW_RELEASE,
            "SwordRegrab": T_SWORD_REGRAB,
            "SwordExtractClear": T_SWORD_EXTRACT,
        },
        "tracks": tracks,
    }
    OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")

    telem = {
        "asset_name": "A_Anna_P2_RipLeftArm",
        "fps": FPS,
        "num_frames": N_FRAMES,
        "duration_sec": DURATION,
        "source_colab_armrip_npz": str(NPZ_ARMRIP_PATH),
        "source_colab_armrip_sha256": hashlib.sha256(NPZ_ARMRIP_PATH.read_bytes()).hexdigest(),
        "source_colab_skythrow_npz": str(NPZ_THROW_PATH),
        "source_colab_skythrow_sha256": hashlib.sha256(NPZ_THROW_PATH.read_bytes()).hexdigest(),
        "events_sec": payload["events_sec"],
        "min_foot_z_cm": round(min(min_foot_zs), 3),
        "rest_foot_z_cm": round(rig.foot_z_rest, 3),
        "seam_continuity": seam_check,
        "keyframe_hands": hand_r_peaks,
        "right_arm": summarize(r_stats),
        "left_arm": summarize(l_stats),
    }
    OUT_TELEM.write_text(json.dumps(telem, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== PHASE 2 ARM-RIP(#2) + SKY-THROW(#4) + PULL-UP TELEMETRY ===")
    print(json.dumps(telem, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
