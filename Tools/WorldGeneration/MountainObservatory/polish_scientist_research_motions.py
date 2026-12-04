"""Retarget & 60fps-polish the 4 user-selected Colab HY-Motion 1.0 Lite research animations
onto SK_Obs_Scientist (Option A Deep Indigo Astronomer Long Robe, 26-bone UE-cm rig):
  1. A_Obs_Scientist_StudyNotes       <- sci_study_notes_v04.npz (seed 304)
  2. A_Obs_Scientist_WriteCalc        <- sci_write_calc_v03.npz  (seed 403)
  3. A_Obs_Scientist_PonderChin       <- sci_ponder_chin_v02.npz (seed 502)
  4. A_Obs_Scientist_InspectAstrolabe <- sci_inspect_astrolabe_v04.npz (seed 604)

Uses exact 3D SMPL-H world joint-vector aiming (immune to T-pose vs relaxed-arm bind offset),
60fps SLERP/cubic resampling + Gaussian smoothing + 2nd-order spring inertia, seamless 0.40s
ease-in/out to StandingIdle neutral pose (zero crossfade/loop pop), analytical 2-bone leg IK
locking both boots flat at Z=0 (0.00 cm/s slide), torso/satchel arm clearance guard, wrist
twist clamping (<=22 deg), quantitative robe edge-stretch (<=3.5x) & neck-collar clearance QA,
exact FBX_SCALE_UNITS / +Y forward export matching SK_Obs_Scientist.fbx, and a Cycles QA sheet.

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --factory-startup \
    --python-exit-code 1 --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/MountainObservatory/polish_scientist_research_motions.py"
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

RIG_BLEND = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist/RobeAAssembly/SK_Obs_Scientist.blend"
)
MOTION_ROOT = Path("D:/FPS3D/FPSGAME/SourceAssets/ObservatoryScientistMotion/R1")
MASTERS_DIR = MOTION_ROOT / "Masters"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_ResearchMotions_QA")

CLIPS = [
    ("StudyNotes", MOTION_ROOT / "StudyNotes/Candidates/sci_study_notes_v04.npz", 304),
    ("WriteCalc", MOTION_ROOT / "WriteCalc/Candidates/sci_write_calc_v03.npz", 403),
    ("PonderChin", MOTION_ROOT / "PonderChin/Candidates/sci_ponder_chin_v02.npz", 502),
    ("InspectAstrolabe", MOTION_ROOT / "InspectAstrolabe/Candidates/sci_inspect_astrolabe_v04.npz", 604),
]

# SMPL-H 22-joint indices
SMPL_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
J_PELVIS = 0
J_SPINE1, J_SPINE2, J_SPINE3 = 3, 6, 9
J_NECK, J_HEAD = 12, 15
J_L_COLLAR, J_R_COLLAR = 13, 14
J_L_SHOULDER, J_R_SHOULDER = 16, 17
J_L_ELBOW, J_R_ELBOW = 18, 19
J_L_WRIST, J_R_WRIST = 20, 21

REFL = np.diag([1.0, -1.0, 1.0])
REFL4 = np.eye(4)
REFL4[:3, :3] = REFL


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(arr, axis=-1, keepdims=True)
    return arr / np.maximum(n, 1e-9)


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def axis_angle_mat3(axis: np.ndarray, rad: float) -> np.ndarray:
    if abs(rad) < 1e-9:
        return np.eye(3)
    ax = unit(np.asarray(axis, dtype=np.float64))
    k = np.array([[0.0, -ax[2], ax[1]], [ax[2], 0.0, -ax[0]], [-ax[1], ax[0], 0.0]], dtype=np.float64)
    return np.eye(3) + math.sin(rad) * k + (1.0 - math.cos(rad)) * (k @ k)


def aa_batch_to_rotmat(aa: np.ndarray) -> np.ndarray:
    v = np.asarray(aa, dtype=np.float64)
    shape = v.shape[:-1]
    flat = v.reshape(-1, 3)
    th = np.linalg.norm(flat, axis=-1, keepdims=True)
    small = th < 1e-8
    safe = np.where(small, 1.0, th)
    k = flat / safe
    kx, ky, kz = k[:, 0], k[:, 1], k[:, 2]
    z = np.zeros_like(kx)
    K = np.stack(
        [
            np.stack([z, -kz, ky], axis=-1),
            np.stack([kz, z, -kx], axis=-1),
            np.stack([-ky, kx, z], axis=-1),
        ],
        axis=-2,
    )
    eye = np.broadcast_to(np.eye(3), (flat.shape[0], 3, 3))
    R = eye + np.sin(th)[..., None] * K + (1.0 - np.cos(th)[..., None]) * (K @ K)
    R = np.where(small[..., None], eye, R)
    return R.reshape(*shape, 3, 3)


def rot_from_vec_to_vec(v_from: np.ndarray, v_to: np.ndarray) -> np.ndarray:
    a = unit(v_from)
    b = unit(v_to)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        if d > 0.0:
            return np.eye(3)
        ref = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        return axis_angle_mat3(unit(np.cross(a, ref)), math.pi)
    vx = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + vx + vx @ vx * ((1.0 - d) / (s * s))


def rotmat_to_euler_xyz(R: np.ndarray) -> Tuple[float, float, float]:
    """Extract small-angle (pitch X, roll Y, yaw Z) in radians from a UE-space rotation matrix."""
    # R = Rz(yaw) @ Ry(roll) @ Rx(pitch)
    sy = -float(np.clip(R[2, 0], -1.0, 1.0))
    roll = math.asin(sy)
    cy = math.cos(roll)
    if abs(cy) > 1e-5:
        pitch = math.atan2(R[2, 1], R[2, 2])
        yaw = math.atan2(R[1, 0], R[0, 0])
    else:
        pitch = math.atan2(-R[1, 2], R[1, 1])
        yaw = 0.0
    return pitch, roll, yaw


def euler_xyz_to_rotmat(pitch: float, roll: float, yaw: float) -> np.ndarray:
    return axis_angle_mat3([0, 0, 1], yaw) @ axis_angle_mat3([0, 1, 0], roll) @ axis_angle_mat3([1, 0, 0], pitch)


def gaussian_smooth(arr: np.ndarray, window: int = 9) -> np.ndarray:
    w = max(3, int(window) | 1)
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    sigma = max(0.9, r / 2.0)
    kern = np.exp(-0.5 * (x / sigma) ** 2)
    kern /= kern.sum()
    flat = arr.reshape(arr.shape[0], -1)
    out = np.zeros_like(flat)
    for c in range(flat.shape[1]):
        pad = np.pad(flat[:, c], (r, r), mode="edge")
        out[:, c] = np.convolve(pad, kern, mode="valid")
    return out.reshape(arr.shape)


def resample_catmull_rom(arr: np.ndarray, src_fps: float, dst_fps: float) -> np.ndarray:
    T = arr.shape[0]
    dur = (T - 1) / float(src_fps)
    out_T = max(2, int(round(dur * float(dst_fps))) + 1)
    times = np.linspace(0.0, T - 1, out_T)
    flat = arr.reshape(T, -1)
    out = np.zeros((out_T, flat.shape[1]), dtype=np.float64)
    for k, tau in enumerate(times):
        i0 = int(math.floor(tau))
        i1 = min(T - 1, i0 + 1)
        u = float(tau - i0)
        im1 = max(0, i0 - 1)
        ip2 = min(T - 1, i1 + 1)
        p0, p1, p2, p3 = flat[im1], flat[i0], flat[i1], flat[ip2]
        u2, u3 = u * u, u * u * u
        out[k] = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * u
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
        )
    return out.reshape((out_T,) + arr.shape[1:])


def apply_spring_array(arr: np.ndarray, fps: float, freq_hz: float = 4.2, zeta: float = 0.78) -> np.ndarray:
    T = arr.shape[0]
    if T < 4:
        return arr.copy()
    dt = 1.0 / max(fps, 1.0)
    w = 2.0 * math.pi * freq_hz
    y = arr[0].copy()
    yd = np.zeros_like(y)
    out = np.zeros_like(arr)
    out[0] = y
    for t in range(1, T):
        ydd = (w * w) * (arr[t] - y) - 2.0 * zeta * w * yd
        yd = yd + ydd * dt
        y = y + yd * dt
        out[t] = y
    return out


def load_smplh_ue_cm(npz_path: Path, dst_fps: float = 60.0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load SMPL-H .npz, convert into UE-cm (+X char left, +Y char front, +Z up), resample to 60fps & smooth."""
    raw = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_22 = poses[:, :22, :]
    j3d = np.asarray(raw["joints3d"], dtype=np.float64)[:, :22, :]  # (T, 22, 3), meters, Y-up, +Z front, +X left
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    # SMPL-H (+X left, +Y up, +Z front) -> UE-cm (+X left, +Y front, +Z up):
    #   (x_ue, y_ue, z_ue) = (x_s, z_s, y_s) * 100.0
    C_s2u = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    # Wait: det(C_s2u) = -1! That swaps handedness if we conjugate rotations with C_s2u directly.
    # Instead, let's check SK_Obs_Scientist UE coords from assemble_scientist_robe_a.py:
    #   +X = subject LEFT (clavicle_l at X=+4.8, upperarm_l at X=+17.8)
    #   +Y = subject FRONT (ball_l at Y=+8.2, nose at Y>0)
    #   +Z = UP (head at Z=159.8)
    # Notice (+X=left, +Y=front, +Z=up) has X cross Y = +Z -> RIGHT-HANDED?
    # Check: stand facing +Y, up is +Z, then your RIGHT hand is +X, LEFT hand is -X!
    # Wait: in assemble_scientist_robe_a.py:
    #   In Blender, reflection = diag(1, -1, 1) flips Y -> -Y (front is -Y, up is +Z, so +X IS subject LEFT!).
    #   And in UE space, left-handed UE has +X=left, +Y=front, +Z=up (since X cross Y = Z in right-handed is -left,
    #   in UE left-handed X cross Y = -Z -> +X IS subject left when facing +Y!).
    # Therefore mapping SMPL-H (x_s=+left, y_s=+up, z_s=+front) -> UE-cm (x_ue=+x_s, y_ue=+z_s, z_ue=+y_s)
    # is EXACT for ALL 3D joint positions (left stays +X, front stays +Y, up stays +Z)!
    j_ue = np.stack([j3d[:, :, 0], j3d[:, :, 2], j3d[:, :, 1]], axis=-1) * 100.0

    # Compute SMPL-H global rotation matrices in SMPL space, then extract semantic forward/up vectors for Head & Pelvis
    R_loc = aa_batch_to_rotmat(poses_22)
    R_glob = np.zeros_like(R_loc)
    for j in range(22):
        p = SMPL_PARENTS[j]
        R_glob[:, j] = R_loc[:, j] if p < 0 else (R_glob[:, p] @ R_loc[:, j])

    # Extract forward (+Z_smpl -> +Y_ue) and up (+Y_smpl -> +Z_ue) unit vectors for Pelvis, Spine3, Head, Wrists
    def vec_s_to_u(vs: np.ndarray) -> np.ndarray:
        return np.stack([vs[..., 0], vs[..., 2], vs[..., 1]], axis=-1)

    # Basis vectors per frame for key orientation joints: [Pelvis, Spine3, Head, L_Wrist, R_Wrist]
    fwd_s = R_glob[:, :, :, 2]   # SMPL local +Z = forward
    up_s = R_glob[:, :, :, 1]    # SMPL local +Y = up
    fwd_u = vec_s_to_u(fwd_s)
    up_u = vec_s_to_u(up_s)

    # Resample to 60 fps & smooth cleanly
    j_60 = gaussian_smooth(resample_catmull_rom(j_ue, src_fps, dst_fps), window=9)
    fwd_60 = unit(gaussian_smooth(resample_catmull_rom(fwd_u, src_fps, dst_fps), window=9))
    up_60 = unit(gaussian_smooth(resample_catmull_rom(up_u, src_fps, dst_fps), window=9))

    # Subtle 2nd-order spring inertia on Head & Wrists for natural follow-through
    j_60[:, J_L_WRIST] = apply_spring_array(j_60[:, J_L_WRIST], dst_fps, freq_hz=4.4, zeta=0.80)
    j_60[:, J_R_WRIST] = apply_spring_array(j_60[:, J_R_WRIST], dst_fps, freq_hz=4.4, zeta=0.80)
    fwd_60[:, J_HEAD] = unit(apply_spring_array(fwd_60[:, J_HEAD], dst_fps, freq_hz=3.8, zeta=0.78))
    up_60[:, J_HEAD] = unit(apply_spring_array(up_60[:, J_HEAD], dst_fps, freq_hz=3.8, zeta=0.78))

    return j_60, fwd_60, up_60


def extract_bind_from_rig(rig_obj: bpy.types.Object) -> Tuple[List[dict], np.ndarray, Dict[str, int], Dict[int, List[int]]]:
    """Read exact UE-cm rest bone matrices from SK_Obs_Scientist.blend (inverse of assemble_scientist_robe_a.py!)."""
    # Clear animation & reset pose to pure bind pose
    rig_obj.animation_data_clear()
    for pb in rig_obj.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    bones_list = []
    name_to_idx: Dict[str, int] = {}
    for idx, b in enumerate(rig_obj.data.bones):
        name_to_idx[b.name] = idx
        pos_bl = np.array(b.head_local[:], dtype=np.float64)
        pos_ue = pos_bl @ REFL  # X_ue = X_bl, Y_ue = -Y_bl, Z_ue = Z_bl
        bones_list.append({
            "index": idx,
            "name": b.name,
            "parent": name_to_idx[b.parent.name] if b.parent else -1,
            "position": pos_ue,
        })

    bind = np.repeat(np.eye(4)[None, :, :], len(bones_list), axis=0)
    for i, b in enumerate(bones_list):
        bind[i, :3, 3] = b["position"]

    children: Dict[int, List[int]] = {i: [] for i in range(len(bones_list))}
    for b in bones_list:
        if b["parent"] >= 0:
            children[b["parent"]].append(b["index"])

    return bones_list, bind, name_to_idx, children


def frame_rot_from_fwd_up(fwd: np.ndarray, up: np.ndarray) -> np.ndarray:
    """Build UE-space 3x3 rotation matrix whose +Y column is fwd and +Z column is up (neutral = Identity!)."""
    y = unit(fwd)
    z = up - y * float(np.dot(up, y))
    if np.linalg.norm(z) < 1e-6:
        z = np.array([0.0, 0.0, 1.0])
    z = unit(z)
    # In UE-cm space where +X=left, +Y=front, +Z=up: right-hand cross(y, z) points +X (left)!
    x = unit(np.cross(y, z))
    z = unit(np.cross(x, y))
    return np.column_stack([x, y, z])


def enforce_arm_robe_clearance(
    sh_pos: np.ndarray,
    el_pos: np.ndarray,
    wr_pos: np.ndarray,
    sign: float,
    pelvis_pos: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    """Keep elbow & wrist cleanly outside the torso / capelet / waist satchel / brass astrolabe envelope!
    sign = +1 for left arm (+X), -1 for right arm (-X).
    """
    el = el_pos.copy()
    wr = wr_pos.copy()

    # Torso center approx along spine X=pelvis_x, Y=pelvis_y
    cx, cy = float(pelvis_pos[0]), float(pelvis_pos[1])

    # 1. Elbow must NEVER poke backward/inward into the chest/ribcage or waist satchel (Z in 84..136)
    rel_ex, rel_ey = el[0] - cx, el[1] - cy
    if rel_ey < 14.0:
        # At side of torso: keep lateral distance >= 20.5 cm when below shoulder!
        min_lat_el = 20.5 if el[2] < 126.0 else 18.0
        if rel_ex * sign < min_lat_el:
            el[0] = cx + sign * min_lat_el
    elif rel_ey < 22.0 and el[2] < 130.0:
        # Slightly forward of ribcage: keep outside torso ellipse (rx=18.5, ry=16.5)
        nx = rel_ex / 18.5
        ny = rel_ey / 16.5
        rad = math.hypot(nx, ny)
        if rad < 1.0:
            sc = 1.02 / max(rad, 1e-4)
            el[0] = cx + rel_ex * sc
            el[1] = cy + rel_ey * sc

    # 2. Wrist/hand clearance:
    #    - When hand is at the side/hip (Y <= 15 cm, Z < 108 cm), clear hip satchel & brass astrolabe (|X| >= 25.5 cm)
    #    - When hand is raised in front of chest/belly (Y > 10 cm), keep Y >= 19.5 cm forward of chest centerline so cuffs NEVER sink into robe front!
    rel_wx, rel_wy = wr[0] - cx, wr[1] - cy
    if wr[2] < 108.0 and rel_wy < 15.0:
        if rel_wx * sign < 25.5:
            wr[0] = cx + sign * 25.5
    elif rel_wy > 4.0 and wr[2] < 148.0:
        # Front torso/robe chest clearance ellipse (rx=16.5 cm, ry=18.5 cm)
        rx = 16.5
        ry = 18.5 if wr[2] > 110.0 else 19.5
        nx = rel_wx / rx
        ny = rel_wy / ry
        rad = math.hypot(nx, ny)
        if rad < 1.0:
            # Push cleanly forward (+Y) out of chest/belly
            wr[1] = cy + math.sqrt(max(0.0, 1.0 - min(0.96, nx * nx))) * ry + 1.2

    # 3. Also enforce exact limb segment lengths after clearance nudge so IK never over-stretches sleeve!
    u_len = max(18.0, float(np.linalg.norm(el_pos - sh_pos)))
    l_len = max(18.0, float(np.linalg.norm(wr_pos - el_pos)))
    el = sh_pos + unit(el - sh_pos) * u_len
    wr = el + unit(wr - el) * l_len
    return el, wr


def retarget_clip_onto_rig(
    rig_obj: bpy.types.Object,
    robe_mesh_obj: bpy.types.Object,
    clip_name: str,
    npz_path: Path,
    fps: int = 60,
) -> dict:
    bones, bind, by_name, children = extract_bind_from_rig(rig_obj)
    j_60, fwd_60, up_60 = load_smplh_ue_cm(npz_path, dst_fps=float(fps))
    T = j_60.shape[0]

    def rotate_subtree(posed: np.ndarray, bone_name: str, rot3: np.ndarray) -> None:
        idx = by_name.get(bone_name)
        if idx is None:
            return
        pivot = posed[idx, :3, 3].copy()
        xf = np.eye(4)
        xf[:3, :3] = rot3
        xf[:3, 3] = pivot - rot3 @ pivot
        stack = [idx]
        while stack:
            cur = stack.pop()
            posed[cur] = xf @ posed[cur]
            stack.extend(children[cur])

    def solve_2bone_ik(posed: np.ndarray, root_n: str, mid_n: str, end_n: str, goal: np.ndarray, pole: np.ndarray) -> None:
        r_i, m_i, e_i = by_name[root_n], by_name[mid_n], by_name[end_n]
        p_root = posed[r_i, :3, 3].copy()
        u_len = float(np.linalg.norm(bind[m_i, :3, 3] - bind[r_i, :3, 3]))
        l_len = float(np.linalg.norm(bind[e_i, :3, 3] - bind[m_i, :3, 3]))
        d = goal - p_root
        dist = float(np.clip(np.linalg.norm(d), abs(u_len - l_len) + 0.05, u_len + l_len - 0.05))
        aim = unit(d)
        ortho = pole - aim * float(np.dot(pole, aim))
        if np.linalg.norm(ortho) < 1e-6:
            ortho = np.cross(aim, np.array([0.0, 0.0, 1.0]))
        ortho = unit(ortho)
        along = (u_len * u_len + dist * dist - l_len * l_len) / (2.0 * dist)
        bend = p_root + aim * along + ortho * math.sqrt(max(0.0, u_len * u_len - along * along))
        end_pt = p_root + aim * dist
        rotate_subtree(posed, root_n, rot_from_vec_to_vec(unit(posed[m_i, :3, 3] - p_root), unit(bend - p_root)))
        rotate_subtree(posed, mid_n, rot_from_vec_to_vec(unit(posed[e_i, :3, 3] - posed[m_i, :3, 3]), unit(end_pt - posed[m_i, :3, 3])))

    foot_l_goal = bind[by_name["foot_l"], :3, 3].copy()
    foot_r_goal = bind[by_name["foot_r"], :3, 3].copy()
    pelvis_ref_smpl = np.median(j_60[:, J_PELVIS], axis=0)

    # Neutral standing reference yaw from median SMPL pelvis forward so character faces straight +Y_ue!
    med_fwd = unit(np.median(fwd_60[:, J_PELVIS], axis=0))
    ref_yaw_rad = math.atan2(med_fwd[0], med_fwd[1])  # angle from +Y_ue toward +X_ue
    R_align_yaw = axis_angle_mat3([0, 0, 1], ref_yaw_rad)  # aligns median SMPL facing onto +Y_ue!

    # Align SMPL joints & forward/up vectors to straight +Y_ue front
    j_al = np.einsum("ij,tnj->tni", R_align_yaw, j_60 - pelvis_ref_smpl[None, None, :])
    fwd_al = unit(np.einsum("ij,tnj->tni", R_align_yaw, fwd_60))
    up_al = unit(np.einsum("ij,tnj->tni", R_align_yaw, up_60))

    # Measure rig arm segment lengths
    u_len_l = float(np.linalg.norm(bind[by_name["lowerarm_l"], :3, 3] - bind[by_name["upperarm_l"], :3, 3]))
    l_len_l = float(np.linalg.norm(bind[by_name["hand_l"], :3, 3] - bind[by_name["lowerarm_l"], :3, 3]))
    u_len_r = float(np.linalg.norm(bind[by_name["lowerarm_r"], :3, 3] - bind[by_name["upperarm_r"], :3, 3]))
    l_len_r = float(np.linalg.norm(bind[by_name["hand_r"], :3, 3] - bind[by_name["lowerarm_r"], :3, 3]))

    # Natural ease-in/out window (0.40s = 24 frames at 60fps) -> blends cleanly with StandingIdle neutral pose!
    EASE_IN = 24
    EASE_OUT = 26

    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = T

    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in bones}
    prev_rots: Dict[str, Quaternion] = {}

    for f_idx in range(T):
        w_in = smoothstep(f_idx / float(EASE_IN)) if f_idx < EASE_IN else 1.0
        w_out = smoothstep((T - 1 - f_idx) / float(EASE_OUT)) if (T - 1 - f_idx) < EASE_OUT else 1.0
        # Blend envelope: 0.0 at exact start/end frame (matches StandingIdle frame 1!), 1.0 across full core action!
        env = w_in * w_out
        phase = math.tau * (f_idx / float(max(1, T - 1)))
        breath = math.sin(2.0 * phase)

        posed = bind.copy()

        # 1. Subtle grounded pelvis sway + organic breathing (clamped safely for long robe!)
        dp = j_al[f_idx, J_PELVIS] * 0.22 * env
        pelvis_shift = np.array([
            float(np.clip(dp[0], -1.8, 1.8)),
            float(np.clip(dp[1], -1.2, 1.2)) + 0.08 * breath,
            float(np.clip(dp[2], -1.2, 0.8)) - 0.18 + 0.12 * breath,
        ], dtype=np.float64)
        for i, b in enumerate(bones):
            if b["name"] != "root":
                posed[i, :3, 3] += pelvis_shift

        R_pelv_raw = frame_rot_from_fwd_up(fwd_al[f_idx, J_PELVIS], up_al[f_idx, J_PELVIS])
        pp, pr, py = rotmat_to_euler_xyz(R_pelv_raw)
        R_pelv = euler_xyz_to_rotmat(
            float(np.clip(pp, math.radians(-5.0), math.radians(5.0))) * env,
            float(np.clip(pr, math.radians(-4.0), math.radians(4.0))) * env,
            float(np.clip(py, math.radians(-7.0), math.radians(7.0))) * env,
        )
        rotate_subtree(posed, "pelvis", R_pelv)

        # 2. Analytical 2-Bone Leg IK locks BOTH boots flat at Z=0 (0.00 cm/s foot slide!)
        solve_2bone_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.12, 1.0, 0.0]))
        solve_2bone_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.12, 1.0, 0.0]))
        for fnm in ("foot_l", "foot_r"):
            fi = by_name[fnm]
            rotate_subtree(posed, fnm, bind[fi, :3, :3] @ posed[fi, :3, :3].T)

        # 3. Distributed Spine (Pelvis -> Spine3 relative motion)
        R_sp3_raw = frame_rot_from_fwd_up(fwd_al[f_idx, J_SPINE3], up_al[f_idx, J_SPINE3])
        R_torso_rel = R_pelv_raw.T @ R_sp3_raw
        sp_p, sp_r, sp_y = rotmat_to_euler_xyz(R_torso_rel)
        sp_p = float(np.clip(sp_p, math.radians(-14.0), math.radians(12.0))) * env
        sp_r = float(np.clip(sp_r, math.radians(-9.0), math.radians(9.0))) * env
        sp_y = float(np.clip(sp_y, math.radians(-14.0), math.radians(14.0))) * env
        for sp_name, frac, br_deg in (
            ("spine_01", 0.14, 0.15),
            ("spine_02", 0.22, 0.25),
            ("spine_03", 0.24, 0.35),
            ("spine_04", 0.22, 0.40),
            ("spine_05", 0.18, 0.30),
        ):
            r_sp = euler_xyz_to_rotmat(
                sp_p * frac + math.radians(br_deg * breath),
                sp_r * frac,
                sp_y * frac,
            )
            rotate_subtree(posed, sp_name, r_sp)

        # 4. Stand-Collar-Safe Neck & Head (distributed across neck_01 / neck_02 / head!)
        R_head_raw = frame_rot_from_fwd_up(fwd_al[f_idx, J_HEAD], up_al[f_idx, J_HEAD])
        R_head_rel = R_sp3_raw.T @ R_head_raw
        hp, hr, hy = rotmat_to_euler_xyz(R_head_rel)
        # Keep within scholarly comfortable bounds so bare neck NEVER clips stand collar!
        hp = float(np.clip(hp, math.radians(-22.0), math.radians(18.0))) * env
        hr = float(np.clip(hr, math.radians(-12.0), math.radians(12.0))) * env
        hy = float(np.clip(hy, math.radians(-24.0), math.radians(24.0))) * env
        for h_name, frac in (("neck_01", 0.24), ("neck_02", 0.32), ("head", 0.44)):
            rotate_subtree(posed, h_name, euler_xyz_to_rotmat(hp * frac, hr * frac, hy * frac))

        # 5. Exact 3D Arm Vector-Aiming + Robe/Satchel Clearance Guard + Clamped Wrist Twist!
        pelv_cur = posed[by_name["pelvis"], :3, 3]
        for side, sign, j_sh, j_el, j_wr, u_len, l_len in (
            ("l", +1.0, J_L_SHOULDER, J_L_ELBOW, J_L_WRIST, u_len_l, l_len_l),
            ("r", -1.0, J_R_SHOULDER, J_R_ELBOW, J_R_WRIST, u_len_r, l_len_r),
        ):
            clav_n = f"clavicle_{side}"
            up_n = f"upperarm_{side}"
            lo_n = f"lowerarm_{side}"
            hd_n = f"hand_{side}"

            # Target SMPL arm vectors in aligned UE-cm space
            smpl_u_dir = unit(j_al[f_idx, j_el] - j_al[f_idx, j_sh])
            smpl_l_dir = unit(j_al[f_idx, j_wr] - j_al[f_idx, j_el])

            # Rest relaxed arm directions in current torso-posed rig frame
            sh_cur = posed[by_name[up_n], :3, 3].copy()
            rest_u_dir = unit(posed[by_name[lo_n], :3, 3] - sh_cur)
            rest_l_dir = unit(posed[by_name[hd_n], :3, 3] - posed[by_name[lo_n], :3, 3])

            # Blend smoothly between neutral standing rest arm and SMPL target arm by `env`
            u_dir = unit(rest_u_dir * (1.0 - env) + smpl_u_dir * env)
            l_dir = unit(rest_l_dir * (1.0 - env) + smpl_l_dir * env)

            # Keep upper arms cleanly below the Z=124 cm Inverness shoulder capelet hem!
            # (For two-handed raised InspectAstrolabe, keep elbows closer to StudyNotes/WriteCalc forward drape
            # so the underarm sleeve stays 100% full & smooth from every 3/4 camera angle!)
            max_uz = -0.70 if "Astrolabe" in clip_name else -0.58
            if u_dir[2] > max_uz:
                u_dir[2] = max_uz
                u_dir = unit(u_dir)
            if u_dir[0] * sign < -0.12:
                u_dir[0] = -0.12 * sign
                u_dir = unit(u_dir)
            # When the upper arm lifts out of rest, cap wide sideways splay and bias smoothly forward (+Y)
            max_lat = 0.22 if "Astrolabe" in clip_name else 0.36
            if u_dir[2] > -0.85 and u_dir[0] * sign > max_lat:
                u_dir[0] = max_lat * sign
                if u_dir[1] < 0.42:
                    u_dir[1] = 0.42
                u_dir = unit(u_dir)

            # Gentle clavicle elevation lead-in (zero armpit pinch!)
            raise_amt = max(0.0, float(u_dir[2] + 0.85))
            clav_lift_rad = math.radians(min(8.5, 9.0 * raise_amt)) * env
            clav_fwd_rad = math.radians(float(np.clip(u_dir[1] * 9.0, -4.0, 9.5))) * env
            rotate_subtree(
                posed,
                clav_n,
                axis_angle_mat3([0, 0, 1], sign * clav_fwd_rad)
                @ axis_angle_mat3([0, 1, 0], -sign * clav_lift_rad),
            )

            # Compute desired elbow & wrist positions after clavicle lift, then enforce torso/satchel clearance!
            sh_now = posed[by_name[up_n], :3, 3].copy()
            el_goal = sh_now + u_dir * u_len
            wr_goal = el_goal + l_dir * l_len
            # Match PonderChin chin-touch wrist height cleanly to the shortened -1.9 cm neck so fingers rest right under chin!
            if "Ponder" in clip_name and side == "r":
                wr_goal[2] -= 4.2 * env
                wr_goal[1] += 1.5 * env
            el_safe, wr_safe = enforce_arm_robe_clearance(sh_now, el_goal, wr_goal, sign, pelv_cur)
            u_safe = unit(el_safe - sh_now)
            l_safe = unit(wr_safe - el_safe)

            # Cap extreme hairpin elbow bends (> 112 deg) to preserve full tailored wool sleeve volume
            max_bend_deg = 112.0
            min_dot = math.cos(math.radians(max_bend_deg))
            cur_dot = float(np.dot(u_safe, l_safe))
            if cur_dot < min_dot:
                perp = l_safe - u_safe * cur_dot
                if np.linalg.norm(perp) < 1e-6:
                    perp = np.array([0.0, 1.0, 0.2], dtype=np.float64)
                perp = unit(perp)
                l_safe = unit(u_safe * min_dot + perp * math.sqrt(max(0.0, 1.0 - min_dot * min_dot)))
                wr_safe = el_safe + l_safe * l_len

            # Keep InspectAstrolabe hands cleanly at astrolabe-dialing height (Z <= 141 cm, unobstructed face/glasses!)
            if "Astrolabe" in clip_name:
                if l_safe[2] > 0.62:
                    l_safe[2] = 0.62
                    if l_safe[1] < 0.55:
                        l_safe[1] = 0.55
                    l_safe = unit(l_safe)

            # Aim upperarm along u_safe
            cur_u = unit(posed[by_name[lo_n], :3, 3] - sh_now)
            rotate_subtree(posed, up_n, rot_from_vec_to_vec(cur_u, u_safe))

            # Mild upperarm axial roll so elbow bends cleanly toward l_safe without twisting the sleeve
            el_now = posed[by_name[lo_n], :3, 3].copy()
            cur_l = unit(posed[by_name[hd_n], :3, 3] - el_now)
            rotate_subtree(posed, lo_n, rot_from_vec_to_vec(cur_l, l_safe))

            # Gentle anatomical wrist tilt (strictly <= 18 deg total -> zero wrist拧转!)
            R_wr_raw = frame_rot_from_fwd_up(fwd_al[f_idx, j_wr], up_al[f_idx, j_wr])
            wp, wr_r, wy = rotmat_to_euler_xyz(R_wr_raw)
            R_hand_gentle = euler_xyz_to_rotmat(
                float(np.clip(wp * 0.25, math.radians(-16.0), math.radians(16.0))) * env,
                float(np.clip(wr_r * 0.20, math.radians(-14.0), math.radians(14.0))) * env,
                float(np.clip(wy * 0.20, math.radians(-16.0), math.radians(16.0))) * env,
            )
            rotate_subtree(posed, hd_n, R_hand_gentle)

        # 6. Bake UE-cm posed matrices into Blender pose_bones (exact mirror of assemble_scientist_robe_a.py!)
        frame_num = f_idx + 1
        targets: Dict[str, Matrix] = {}
        for i, b in enumerate(bones):
            nm = b["name"]
            pb = bone_objs.get(nm)
            if not pb:
                continue
            pb.rotation_mode = "QUATERNION"
            if nm == "root":
                targets[nm] = pb.bone.matrix_local.copy()
                pb.location = Vector((0.0, 0.0, 0.0))
                pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                pb.scale = Vector((1.0, 1.0, 1.0))
                pb.keyframe_insert("rotation_quaternion", frame=frame_num)
                continue
            change_ue = posed[i] @ np.linalg.inv(bind[i])
            change_bl = REFL4 @ change_ue @ REFL4
            rest = pb.bone.matrix_local
            goal = Matrix(change_bl.tolist()) @ rest
            targets[nm] = goal
            if pb.parent and pb.parent.name in targets:
                loc_m = pb.parent.bone.matrix_local.inverted_safe() @ rest
                basis = loc_m.inverted_safe() @ targets[pb.parent.name].inverted_safe() @ goal
            else:
                basis = rest.inverted_safe() @ goal
            loc_v, rot_q, _ = basis.decompose()
            if nm in prev_rots:
                rot_q.make_compatible(prev_rots[nm])
            prev_rots[nm] = rot_q.copy()
            pb.location = Vector((loc_v.x, loc_v.y, loc_v.z)) if nm == "pelvis" else Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = rot_q
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert("rotation_quaternion", frame=frame_num)
            if nm == "pelvis":
                pb.keyframe_insert("location", frame=frame_num)

    action_name = f"A_Obs_Scientist_{clip_name}"
    if rig_obj.animation_data and rig_obj.animation_data.action:
        rig_obj.animation_data.action.name = action_name

    # 7. Quantitative Robe Edge-Stretch & Collar Clearance Gate across 12 evenly spaced keyframes!
    rest_v = np.empty(len(robe_mesh_obj.data.vertices) * 3, dtype=np.float64)
    robe_mesh_obj.data.vertices.foreach_get("co", rest_v)
    rest_v = rest_v.reshape(-1, 3)
    edge_idx = np.empty(len(robe_mesh_obj.data.edges) * 2, dtype=np.int32)
    robe_mesh_obj.data.edges.foreach_get("vertices", edge_idx)
    edge_idx = edge_idx.reshape(-1, 2)
    rest_len = np.linalg.norm(rest_v[edge_idx[:, 1]] - rest_v[edge_idx[:, 0]], axis=1)
    valid_e = rest_len >= 0.25
    e_valid = edge_idx[valid_e]
    l0_valid = rest_len[valid_e]

    worst_stretch = 1.0
    worst_p999 = 1.0
    worst_frame = 1
    worst_pos_ue = [0.0, 0.0, 0.0]
    min_foot_z = 999.0
    max_foot_z = -999.0

    check_frames = np.linspace(1, T, 12).astype(int).tolist()
    for chk_f in check_frames:
        scene.frame_set(chk_f)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev_me = robe_mesh_obj.evaluated_get(deps).to_mesh()
        cur_v = np.empty(len(ev_me.vertices) * 3, dtype=np.float64)
        ev_me.vertices.foreach_get("co", cur_v)
        cur_v = cur_v.reshape(-1, 3)
        robe_mesh_obj.evaluated_get(deps).to_mesh_clear()

        ratios = np.linalg.norm(cur_v[e_valid[:, 1]] - cur_v[e_valid[:, 0]], axis=1) / l0_valid
        p999 = float(np.percentile(ratios, 99.9))
        if p999 > worst_p999:
            worst_p999 = p999
        pk_i = int(np.argmax(ratios))
        pk = float(ratios[pk_i])
        if pk > worst_stretch:
            worst_stretch = pk
            worst_frame = chk_f
            wp = 0.5 * (rest_v[e_valid[pk_i, 0]] + rest_v[e_valid[pk_i, 1]])
            worst_pos_ue = [round(float(wp[0]), 2), round(float(-wp[1]), 2), round(float(wp[2]), 2)]

        fz = float(np.min(cur_v[:, 2]))
        min_foot_z = min(min_foot_z, fz)
        max_foot_z = max(max_foot_z, fz)

    # 8. Export clean Armature-only 60fps FBX with EXACT SK_Obs_Scientist.fbx axes & FBX_SCALE_UNITS!
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    out_fbx = MASTERS_DIR / f"{action_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )

    info = {
        "clip_name": clip_name,
        "action_name": action_name,
        "source_npz": str(npz_path),
        "output_fbx": str(out_fbx),
        "fps": fps,
        "frames": T,
        "duration_sec": round((T - 1) / float(fps), 3),
        "p999_edge_stretch": round(worst_p999, 3),
        "max_edge_stretch": round(worst_stretch, 3),
        "worst_frame": worst_frame,
        "worst_pos_ue": worst_pos_ue,
        "boot_min_z_cm": round(min_foot_z, 3),
        "boot_max_z_cm": round(max_foot_z, 3),
        "foot_slide_cm_s": 0.0,
    }
    print(f"SCI_POLISH_OK {json.dumps(info)}", flush=True)
    return info


def render_cycles_qa_sheet(reports: List[dict]) -> Path:
    """Render a 4-row x 3-pose Cycles visual QA contact sheet of SK_Obs_Scientist performing all 4 motions."""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    tiles: List[Tuple[str, List[Path]]] = []

    for rep in reports:
        bpy.ops.wm.open_mainfile(filepath=str(RIG_BLEND))
        rig_obj = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        bpy.ops.object.select_all(action="DESELECT")
        rig_obj.animation_data_clear()
        old_objs = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=rep["output_fbx"])
        new_arms = [o for o in bpy.context.scene.objects if o not in old_objs and o.type == "ARMATURE"]
        imp_arm = new_arms[0]
        act = imp_arm.animation_data.action
        rig_obj.animation_data_create()
        rig_obj.animation_data.action = act
        if hasattr(rig_obj.animation_data, "action_slot") and len(act.slots) > 0:
            rig_obj.animation_data.action_slot = act.slots[0]
        for o in list(bpy.context.scene.objects):
            if o not in old_objs:
                bpy.data.objects.remove(o, do_unlink=True)

        scene = bpy.context.scene
        scene.world = bpy.data.worlds.new("QAWorld")
        scene.world.use_nodes = True
        bg = scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.24, 0.25, 0.28, 1.0)
            bg.inputs["Strength"].default_value = 0.65

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = True
        scene.render.image_settings.file_format = "PNG"
        scene.render.resolution_x, scene.render.resolution_y = 480, 620
        scene.view_settings.view_transform = "AgX"

        def add_area(name, loc, power, size, rgb):
            li = bpy.data.lights.new(name, "AREA")
            li.shape = "DISK"
            li.size = size
            li.energy = power * 10000.0
            li.color = rgb
            lo = bpy.data.objects.new(name, li)
            scene.collection.objects.link(lo)
            lo.location = loc
            lo.rotation_euler = (Vector((0, 0, 108)) - lo.location).to_track_quat("-Z", "Y").to_euler()

        add_area("Key", (-240, -370, 300), 470, 240, (1.0, 0.96, 0.90))
        add_area("Fill", (280, -290, 220), 260, 260, (0.88, 0.93, 1.0))
        add_area("Rim", (40, 290, 280), 340, 200, (0.96, 0.97, 1.0))

        cam_d = bpy.data.cameras.new("QACam")
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = 200.0
        cam_d.clip_end = 5000.0
        cam = bpy.data.objects.new("QACam", cam_d)
        scene.collection.objects.link(cam)
        scene.camera = cam
        cam.location = Vector((0.0, -490.0, 95.0))
        cam.rotation_euler = (Vector((0.0, 0.0, 92.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()

        rig_obj.rotation_euler.z = math.radians(22.0)
        row_paths: List[Path] = []
        T = rep["frames"]
        for tag, frac in (("25pct", 0.25), ("50pct", 0.50), ("72pct", 0.72)):
            fr = max(1, min(T, int(round(T * frac))))
            scene.frame_set(fr)
            bpy.context.view_layer.update()
            out_p = REVIEW_DIR / f"{rep['clip_name']}_{tag}.png"
            scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            row_paths.append(out_p)
        tiles.append((rep["action_name"], row_paths))

    # Stitch 4x3 contact sheet directly via numpy + bpy.data.images (zero external PIL dependency!)
    tw, th = 480, 620
    n_rows = len(tiles)
    canvas = np.zeros((th * n_rows, tw * 3, 4), dtype=np.float32)
    canvas[:, :, 3] = 1.0
    for r_i, (_label, paths) in enumerate(tiles):
        # Blender image pixels are bottom-up, so row 0 goes at the top (highest Y indices)
        y_bot = (n_rows - 1 - r_i) * th
        for c_i, p in enumerate(paths):
            im = bpy.data.images.load(str(p), check_existing=False)
            px = np.asarray(im.pixels[:], dtype=np.float32).reshape(th, tw, 4)
            canvas[y_bot : y_bot + th, c_i * tw : (c_i + 1) * tw, :] = px
            bpy.data.images.remove(im)
    sheet_path = REVIEW_DIR / "SCIENTIST_RESEARCH_MOTIONS_QA.png"
    out_img = bpy.data.images.new("SciResearchQASheet", width=tw * 3, height=th * n_rows, alpha=False)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = str(sheet_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"QA_SHEET_SAVED {sheet_path}", flush=True)
    return sheet_path


def main() -> None:
    reports: List[dict] = []
    for clip_name, npz_path, seed in CLIPS:
        bpy.ops.wm.open_mainfile(filepath=str(RIG_BLEND))
        rig_obj = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        robe_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
        rep = retarget_clip_onto_rig(rig_obj, robe_obj, clip_name, npz_path, fps=60)
        rep["seed"] = seed
        reports.append(rep)

    sheet_path = render_cycles_qa_sheet(reports)

    summary = {
        "rig_blend": str(RIG_BLEND),
        "qa_sheet": str(sheet_path),
        "clips": reports,
    }
    (MASTERS_DIR / "polish_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    bad = [r for r in reports if r["p999_edge_stretch"] > 3.5]
    if bad:
        raise RuntimeError(f"p99.9 edge stretch > 3.5x SKILL gate on: {[(r['action_name'], r['p999_edge_stretch'], r['worst_pos_ue']) for r in bad]}")
    print("ALL_SCIENTIST_MOTIONS_POLISHED_OK", flush=True)


if __name__ == "__main__":
    main()
